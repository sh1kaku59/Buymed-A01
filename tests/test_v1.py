"""Automated tests for Task 2 (v1): order pricing validation, formulas, and CLI."""

from __future__ import annotations

import json
import subprocess
import sys
from fractions import Fraction
from pathlib import Path
from typing import Any

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.pricing_v1 import calculate_order_v1, process_orders_v1

V1_SCRIPT = PROJECT_ROOT / "src" / "pricing_v1.py"
SAMPLE_V1 = PROJECT_ROOT / "data" / "sample_v1.json"

VALID_KEYS = {"id", "automatic_discount", "voucher_discount", "shipping", "total"}
ERROR_KEYS = {"id", "error"}


class TestV1BoundariesAndRules:
    @pytest.mark.parametrize(
        ("subtotal", "shipping", "exp_discount", "exp_shipping", "exp_total"),
        [
            (0, 30_000, 0, 30_000, 30_000),
            (1, 30_000, 0, 30_000, 30_001),
            (419_999, 30_000, 0, 30_000, 449_999),
            (420_000, 30_000, 0, 30_000, 450_000),              # strictly > 420,000
            (420_001, 30_000, 37_800, 30_000, 412_201),         # floor(420,001 * 9 / 100)
            (777_777, 30_000, 69_999, 30_000, 737_778),         # 1 VND below cap
            (777_778, 30_000, 70_000, 30_000, 737_778),         # cap reached (70,000)
            (929_999, 30_000, 70_000, 30_000, 889_999),         # 1 VND below freeship
            (930_000, 30_000, 70_000, 0, 860_000),              # freeship threshold (>=)
            (1_000_000_000, 1_000_000_000, 70_000, 0, 999_930_000),  # max range, no overflow
            (0, 0, 0, 0, 0),
        ],
    )
    def test_boundary_values(
        self,
        subtotal: int,
        shipping: int,
        exp_discount: int,
        exp_shipping: int,
        exp_total: int,
    ) -> None:
        res = calculate_order_v1({"id": "B1", "subtotal": subtotal, "shipping": shipping})
        assert set(res.keys()) == VALID_KEYS
        assert res == {
            "id": "B1",
            "automatic_discount": exp_discount,
            "voucher_discount": 0,
            "shipping": exp_shipping,
            "total": exp_total,
        }

    def test_never_discounts_shipping(self) -> None:
        res = calculate_order_v1({"id": "SH1", "subtotal": 420_000, "shipping": 500_000})
        assert res["automatic_discount"] == 0
        assert res["shipping"] == 500_000
        assert res["total"] == 920_000

    def test_exact_integer_arithmetic_matches_rational_floor(self) -> None:
        sample_subtotals = [
            420_001,
            420_011,
            420_012,
            499_999,
            500_000,
            511_100,
            666_666,
            777_777,
            777_778,
            999_999_999,
            1_000_000_000,
        ]
        for subtotal in sample_subtotals:
            res = calculate_order_v1({"id": f"EXACT_{subtotal}", "subtotal": subtotal, "shipping": 0})
            expected_discount = min(int(Fraction(subtotal * 9, 100)), 70_000)
            assert res["automatic_discount"] == expected_discount
            assert res["total"] == subtotal - expected_discount

    def test_extra_fields_are_ignored(self) -> None:
        res = calculate_order_v1(
            {
                "id": "EX1",
                "subtotal": 500_000,
                "shipping": 25_000,
                "extra": 123,
                "voucher": "PROMO50",
                "note": "ignore me",
            }
        )
        assert set(res.keys()) == VALID_KEYS
        assert res == {
            "id": "EX1",
            "automatic_discount": 45_000,
            "voucher_discount": 0,
            "shipping": 25_000,
            "total": 480_000,
        }


class TestV1ValidationAndBatchResilience:
    @pytest.mark.parametrize(
        "bad_value",
        [
            True,
            False,
            0.0,
            100.0,
            420_001.5,
            "500000",
            "0",
            None,
            -1,
            -100_000,
            1_000_000_001,
            [100],
            {"amount": 100},
        ],
    )
    def test_invalid_subtotal_and_shipping_values(self, bad_value: Any) -> None:
        res_sub = calculate_order_v1({"id": "BAD_SUB", "subtotal": bad_value, "shipping": 30_000})
        assert set(res_sub.keys()) == ERROR_KEYS
        assert res_sub == {"id": "BAD_SUB", "error": "INVALID_INPUT"}

        res_ship = calculate_order_v1({"id": "BAD_SHIP", "subtotal": 500_000, "shipping": bad_value})
        assert set(res_ship.keys()) == ERROR_KEYS
        assert res_ship == {"id": "BAD_SHIP", "error": "INVALID_INPUT"}

    @pytest.mark.parametrize(
        ("bad_item", "expected_id"),
        [
            ({"id": "NO_SUB", "shipping": 30_000}, "NO_SUB"),
            ({"id": "NO_SHIP", "subtotal": 500_000}, "NO_SHIP"),
            ({"subtotal": 500_000, "shipping": 30_000}, None),
            ({"id": None, "subtotal": 500_000, "shipping": 30_000}, None),
            ("not-a-dict", None),
            (123, None),
            (None, None),
            ([], None),
        ],
    )
    def test_missing_keys_and_non_dict_items(self, bad_item: Any, expected_id: Any) -> None:
        res = calculate_order_v1(bad_item)
        assert set(res.keys()) == ERROR_KEYS
        assert res == {"id": expected_id, "error": "INVALID_INPUT"}

    def test_mixed_batch_preserves_order_and_isolates_errors(self) -> None:
        batch = [
            {"id": "OK1", "subtotal": 500_000, "shipping": 30_000},
            {"id": "ERR_BOOL", "subtotal": True, "shipping": 30_000},
            {"id": "ERR_FLOAT", "subtotal": 500_000.0, "shipping": 30_000},
            {"subtotal": 500_000, "shipping": 30_000},
            {"id": "OK2", "subtotal": 930_000, "shipping": 40_000},
        ]
        results = process_orders_v1(batch)
        assert len(results) == 5
        assert results[0] == {
            "id": "OK1",
            "automatic_discount": 45_000,
            "voucher_discount": 0,
            "shipping": 30_000,
            "total": 485_000,
        }
        assert results[1] == {"id": "ERR_BOOL", "error": "INVALID_INPUT"}
        assert set(results[1].keys()) == ERROR_KEYS
        assert results[2] == {"id": "ERR_FLOAT", "error": "INVALID_INPUT"}
        assert results[3] == {"id": None, "error": "INVALID_INPUT"}
        assert results[4] == {
            "id": "OK2",
            "automatic_discount": 70_000,
            "voucher_discount": 0,
            "shipping": 0,
            "total": 860_000,
        }


class TestV1CLI:
    def test_cli_with_file_argument_and_stdin(self) -> None:
        expected = [
            {
                "id": "S1",
                "automatic_discount": 0,
                "voucher_discount": 0,
                "shipping": 30_000,
                "total": 30_000,
            },
            {
                "id": "S2",
                "automatic_discount": 0,
                "voucher_discount": 0,
                "shipping": 30_000,
                "total": 30_001,
            },
            {
                "id": "S3",
                "automatic_discount": 0,
                "voucher_discount": 0,
                "shipping": 30_000,
                "total": 449_999,
            },
        ]

        proc_file = subprocess.run(
            [sys.executable, str(V1_SCRIPT), str(SAMPLE_V1)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
        )
        assert json.loads(proc_file.stdout) == expected

        sample_raw = SAMPLE_V1.read_text(encoding="utf-8")
        proc_stdin = subprocess.run(
            [sys.executable, str(V1_SCRIPT)],
            input=sample_raw,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
        )
        assert json.loads(proc_stdin.stdout) == expected
