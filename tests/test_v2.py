"""Automated tests for Task 3 (v2): eligible discount base, regression parity, and CLI."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.pricing_v1 import process_orders_v1
from src.pricing_v2 import calculate_order_v2, process_orders_v2

V2_SCRIPT = PROJECT_ROOT / "src" / "pricing_v2.py"
SAMPLE_V2 = PROJECT_ROOT / "data" / "sample_v2.json"

VALID_KEYS = {"id", "automatic_discount", "voucher_discount", "shipping", "total"}
ERROR_KEYS = {"id", "error"}


class TestV2EligibleSeparation:
    @pytest.mark.parametrize(
        ("subtotal", "eligible", "shipping", "exp_discount", "exp_shipping", "exp_total"),
        [
            # Freeship from subtotal >= 930,000, but 0 discount because eligible == 420,000
            (950_000, 420_000, 30_000, 0, 0, 950_000),
            # Freeship from subtotal, partial discount from eligible
            (1_000_000, 500_000, 40_000, 45_000, 0, 955_000),
            # Cap discount from eligible, NO freeship because subtotal == 929,999
            (929_999, 800_000, 30_000, 70_000, 30_000, 889_999),
            # Eligible == 0 with freeship subtotal
            (930_000, 0, 50_000, 0, 0, 930_000),
            # Eligible just above discount threshold (420,001)
            (930_000, 420_001, 20_000, 37_800, 0, 892_200),
            # Eligible 1 VND below cap vs at cap
            (900_000, 777_777, 25_000, 69_999, 25_000, 855_001),
            (900_000, 777_778, 25_000, 70_000, 25_000, 855_000),
            # Max subtotal with small eligible
            (1_000_000_000, 511_100, 100_000, 45_999, 0, 999_954_001),
        ],
    )
    def test_eligible_vs_subtotal_rules(
        self,
        subtotal: int,
        eligible: int,
        shipping: int,
        exp_discount: int,
        exp_shipping: int,
        exp_total: int,
    ) -> None:
        res = calculate_order_v2(
            {
                "id": "V2",
                "subtotal": subtotal,
                "eligible": eligible,
                "shipping": shipping,
            }
        )
        assert set(res.keys()) == VALID_KEYS
        assert res == {
            "id": "V2",
            "automatic_discount": exp_discount,
            "voucher_discount": 0,
            "shipping": exp_shipping,
            "total": exp_total,
        }

    def test_extra_fields_ignored_in_v2(self) -> None:
        res = calculate_order_v2(
            {
                "id": "EX2",
                "subtotal": 1_000_000,
                "eligible": 500_000,
                "shipping": 40_000,
                "campaign": "FLASH",
            }
        )
        assert set(res.keys()) == VALID_KEYS
        assert res == {
            "id": "EX2",
            "automatic_discount": 45_000,
            "voucher_discount": 0,
            "shipping": 0,
            "total": 955_000,
        }


class TestV2Validation:
    @pytest.mark.parametrize(
        "bad_eligible",
        [
            -1,
            -500,
            500_001,  # eligible > subtotal
            1_000_000_001,
            True,
            False,
            0.0,
            100.0,
            "0",
            "500000",
            None,
            [0],
            {"v": 0},
        ],
    )
    def test_invalid_eligible_values(self, bad_eligible: Any) -> None:
        res = calculate_order_v2(
            {
                "id": "BAD_EL",
                "subtotal": 500_000,
                "shipping": 30_000,
                "eligible": bad_eligible,
            }
        )
        assert set(res.keys()) == ERROR_KEYS
        assert res == {"id": "BAD_EL", "error": "INVALID_INPUT"}

    def test_missing_eligible_is_invalid(self) -> None:
        res = calculate_order_v2({"id": "MISS_EL", "subtotal": 500_000, "shipping": 30_000})
        assert set(res.keys()) == ERROR_KEYS
        assert res == {"id": "MISS_EL", "error": "INVALID_INPUT"}

    def test_eligible_greater_than_zero_subtotal_is_invalid(self) -> None:
        res = calculate_order_v2({"id": "GT0", "subtotal": 0, "shipping": 30_000, "eligible": 1})
        assert res == {"id": "GT0", "error": "INVALID_INPUT"}

    def test_mixed_batch_resilience_v2(self) -> None:
        batch = [
            {"id": "OK1", "subtotal": 950_000, "eligible": 420_000, "shipping": 30_000},
            {"id": "ERR1", "subtotal": 500_000, "eligible": 500_001, "shipping": 30_000},
            {"id": "ERR2", "subtotal": 500_000, "shipping": 30_000},
            {"id": "OK2", "subtotal": 1_000_000, "eligible": 500_000, "shipping": 40_000},
        ]
        results = process_orders_v2(batch)
        assert results == [
            {
                "id": "OK1",
                "automatic_discount": 0,
                "voucher_discount": 0,
                "shipping": 0,
                "total": 950_000,
            },
            {"id": "ERR1", "error": "INVALID_INPUT"},
            {"id": "ERR2", "error": "INVALID_INPUT"},
            {
                "id": "OK2",
                "automatic_discount": 45_000,
                "voucher_discount": 0,
                "shipping": 0,
                "total": 955_000,
            },
        ]


class TestV2RegressionEquivalenceWithV1:
    def test_v2_matches_v1_exactly_when_eligible_equals_subtotal(self) -> None:
        v1_cases: list[Any] = [
            # Boundary and normal valid orders
            {"id": "R1", "subtotal": 0, "shipping": 0},
            {"id": "R2", "subtotal": 0, "shipping": 30_000},
            {"id": "R3", "subtotal": 1, "shipping": 30_000},
            {"id": "R4", "subtotal": 419_999, "shipping": 30_000},
            {"id": "R5", "subtotal": 420_000, "shipping": 30_000},
            {"id": "R6", "subtotal": 420_001, "shipping": 30_000},
            {"id": "R7", "subtotal": 511_100, "shipping": 15_000},
            {"id": "R8", "subtotal": 777_777, "shipping": 30_000},
            {"id": "R9", "subtotal": 777_778, "shipping": 30_000},
            {"id": "R10", "subtotal": 929_999, "shipping": 30_000},
            {"id": "R11", "subtotal": 930_000, "shipping": 30_000},
            {"id": "R12", "subtotal": 1_000_000_000, "shipping": 1_000_000_000},
            {"id": "R13", "subtotal": 420_000, "shipping": 500_000, "extra": "ok"},
            # Invalid orders (must fail identically in both v1 and v2)
            {"id": "I1", "subtotal": -1, "shipping": 30_000},
            {"id": "I2", "subtotal": 1_000_000_001, "shipping": 30_000},
            {"id": "I3", "subtotal": True, "shipping": 30_000},
            {"id": "I4", "subtotal": 500_000.0, "shipping": 30_000},
            {"id": "I5", "subtotal": "500000", "shipping": 30_000},
            {"id": "I6", "subtotal": 500_000, "shipping": False},
            {"id": "I7", "subtotal": 500_000, "shipping": -1},
            {"id": "I8", "subtotal": 500_000, "shipping": None},
            {"id": "I9", "shipping": 30_000},
            {"id": "I10", "subtotal": 500_000},
            {"subtotal": 500_000, "shipping": 30_000},
            None,
            "invalid",
        ]

        v2_cases: list[Any] = []
        for item in v1_cases:
            if isinstance(item, dict) and "subtotal" in item:
                v2_cases.append({**item, "eligible": item["subtotal"]})
            else:
                v2_cases.append(item)

        assert process_orders_v2(v2_cases) == process_orders_v1(v1_cases)


class TestV2CLI:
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
            [sys.executable, str(V2_SCRIPT), str(SAMPLE_V2)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
        )
        assert json.loads(proc_file.stdout) == expected

        sample_raw = SAMPLE_V2.read_text(encoding="utf-8")
        proc_stdin = subprocess.run(
            [sys.executable, str(V2_SCRIPT)],
            input=sample_raw,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
        )
        assert json.loads(proc_stdin.stdout) == expected
