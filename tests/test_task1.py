"""Automated tests for Task 1: orders.csv cleaning and reconciliation."""

from __future__ import annotations

import csv
import json
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.task1_reconcile import (
    REASON_CURRENCY,
    REASON_DUPLICATE,
    REASON_INVALID_AMOUNT,
    REASON_MISSING_AMOUNT,
    REASON_NEGATIVE_AMOUNT,
    REASON_STATUS,
    reconcile_orders,
    write_outputs,
)

REAL_ORDERS_CSV = PROJECT_ROOT / "data" / "orders.csv"
TASK1_SCRIPT = PROJECT_ROOT / "src" / "task1_reconcile.py"


def _write_csv(path: Path, rows: list[list[str]]) -> Path:
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(["order_id", "customer_id", "status", "amount", "currency"])
        writer.writerows(rows)
    return path


class TestTask1RealDataset:
    def test_reconcile_real_orders_exact_benchmarks(self) -> None:
        result = reconcile_orders(REAL_ORDERS_CSV)

        assert result.total_rows == 50
        assert result.summary["valid_orders"] == 20
        assert len(result.clean_orders) == 20
        assert len(result.excluded_orders) == 30
        assert len(result.clean_orders) + len(result.excluded_orders) == 50
        assert result.summary["revenue_vnd"] == 8_796_100

        assert result.summary["revenue_by_customer"] == {
            "C01": 1_240_000,
            "C02": 1_890_000,
            "C03": 1_440_000,
            "C04": 1_210_000,
            "C05": 1_210_000,
            "C06": 440_000,
            "C07": 1_366_100,
        }
        assert list(result.summary["revenue_by_customer"].keys()) == [
            "C01",
            "C02",
            "C03",
            "C04",
            "C05",
            "C06",
            "C07",
        ]

    def test_excluded_breakdown_and_tricky_rows(self) -> None:
        result = reconcile_orders(REAL_ORDERS_CSV)

        assert result.excluded_counts == {
            REASON_STATUS: 22,
            REASON_DUPLICATE: 5,
            REASON_NEGATIVE_AMOUNT: 1,
            REASON_MISSING_AMOUNT: 1,
            REASON_CURRENCY: 1,
        }

        excluded_by_row = {item.row: (item.order_id, item.reason) for item in result.excluded_orders}
        duplicate_rows = [item.row for item in result.excluded_orders if item.reason == REASON_DUPLICATE]
        assert duplicate_rows == [14, 28, 31, 42, 47]

        # Key trap checks
        assert excluded_by_row[4] == ("O018", REASON_NEGATIVE_AMOUNT)
        assert excluded_by_row[35] == ("O012", REASON_MISSING_AMOUNT)
        assert excluded_by_row[42] == ("O012", REASON_DUPLICATE)
        assert excluded_by_row[38] == ("O024", REASON_CURRENCY)
        assert excluded_by_row[47] == ("O030", REASON_DUPLICATE)

        clean_by_id = {item.order_id: (item.customer_id, item.revenue_vnd) for item in result.clean_orders}
        assert clean_by_id["O030"] == ("C03", 0)
        assert clean_by_id["O006"] == ("C07", 506_100)

    def test_reconciliation_bridge_matches_report_txt(self) -> None:
        result = reconcile_orders(REAL_ORDERS_CSV)

        assert result.raw_total_amount == 20_600_142
        assert result.excluded_raw_sum_by_reason[REASON_STATUS] == 11_640_000
        assert result.excluded_raw_sum_by_reason[REASON_DUPLICATE] == 670_021
        assert result.excluded_raw_sum_by_reason[REASON_NEGATIVE_AMOUNT] == -100
        assert result.excluded_raw_sum_by_reason[REASON_MISSING_AMOUNT] == 0
        assert result.excluded_raw_sum_by_reason[REASON_CURRENCY] == 200
        assert result.fx_adjustment_vnd == 506_079  # 21 * 24,100 - 21
        assert result.bridge_revenue_vnd == 8_796_100
        assert result.bridge_revenue_vnd == result.summary["revenue_vnd"]

    def test_write_outputs_and_cli_execution(self, tmp_path: Path) -> None:
        proc = subprocess.run(
            [
                sys.executable,
                str(TASK1_SCRIPT),
                "--input",
                str(REAL_ORDERS_CSV),
                "--output-dir",
                str(tmp_path),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
        )
        assert "Bridge matches summary.json  : True" in proc.stdout

        with (tmp_path / "clean.csv").open("r", encoding="utf-8", newline="") as fh:
            clean_rows = list(csv.reader(fh))
        assert clean_rows[0] == ["order_id", "customer_id", "revenue_vnd"]
        assert len(clean_rows) == 21

        with (tmp_path / "excluded.csv").open("r", encoding="utf-8", newline="") as fh:
            excluded_rows = list(csv.reader(fh))
        assert excluded_rows[0] == ["row", "order_id", "reason"]
        assert len(excluded_rows) == 31
        allowed_reasons = {
            REASON_DUPLICATE,
            REASON_STATUS,
            REASON_MISSING_AMOUNT,
            REASON_NEGATIVE_AMOUNT,
            REASON_CURRENCY,
        }
        assert {row[2] for row in excluded_rows[1:]} == allowed_reasons

        summary = json.loads((tmp_path / "summary.json").read_text(encoding="utf-8"))
        assert set(summary.keys()) == {"valid_orders", "revenue_vnd", "revenue_by_customer"}
        assert summary["valid_orders"] == 20
        assert summary["revenue_vnd"] == 8_796_100


class TestTask1UnitRules:
    def test_exclusion_priority_order(self, tmp_path: Path) -> None:
        csv_path = _write_csv(
            tmp_path / "priority.csv",
            [
                # Row 2: First seen O1 -> fails MISSING_AMOUNT (beats EUR)
                ["O1", "C1", "COMPLETED", "", "EUR"],
                # Row 3: Second seen O1 with CANCELLED + missing + EUR -> DUPLICATE wins all
                ["O1", "C1", "CANCELLED", "", "EUR"],
                # Row 4: CANCELLED + negative + EUR -> STATUS beats NEGATIVE_AMOUNT & CURRENCY
                ["O2", "C1", "CANCELLED", "-500", "EUR"],
                # Row 5: PENDING + missing + GBP -> STATUS beats MISSING_AMOUNT & CURRENCY
                ["O3", "C1", "PENDING", "", "GBP"],
                # Row 6: COMPLETED + negative + EUR -> NEGATIVE_AMOUNT beats CURRENCY
                ["O4", "C1", "COMPLETED", "-1", "EUR"],
                # Row 7: COMPLETED + valid int + EUR -> CURRENCY
                ["O5", "C1", "COMPLETED", "100", "EUR"],
            ],
        )

        result = reconcile_orders(csv_path)
        assert result.summary["valid_orders"] == 0
        assert result.summary["revenue_vnd"] == 0
        assert result.summary["revenue_by_customer"] == {}
        assert [(e.row, e.order_id, e.reason) for e in result.excluded_orders] == [
            (2, "O1", REASON_MISSING_AMOUNT),
            (3, "O1", REASON_DUPLICATE),
            (4, "O2", REASON_STATUS),
            (5, "O3", REASON_STATUS),
            (6, "O4", REASON_NEGATIVE_AMOUNT),
            (7, "O5", REASON_CURRENCY),
        ]

    def test_zero_amount_usd_conversion_and_malformed_numbers(self, tmp_path: Path) -> None:
        csv_path = _write_csv(
            tmp_path / "edge_amounts.csv",
            [
                ["O1", "C01", "COMPLETED", "0", "VND"],          # valid: 0 VND
                ["O2", "C02", "COMPLETED", "10", "USD"],         # valid: 241,000 VND
                ["O3", "C03", "COMPLETED", "100", "EUR"],        # excluded: CURRENCY
                ["O4", "C03", "COMPLETED", "-5", "VND"],         # excluded: NEGATIVE_AMOUNT
                ["O5", "C04", "COMPLETED", "12.5", "VND"],       # excluded: INVALID_AMOUNT
                ["O6", "C04", "COMPLETED", "abc", "VND"],        # excluded: INVALID_AMOUNT
                ["O7", "C04", "COMPLETED", "100_000", "VND"],    # excluded: INVALID_AMOUNT
                ["O1", "C01", "COMPLETED", "0", "VND"],          # excluded: DUPLICATE
            ],
        )

        result = reconcile_orders(csv_path)
        assert result.summary["valid_orders"] == 2
        assert result.summary["revenue_vnd"] == 241_000
        # C01 has valid 0 VND order -> included; C03 & C04 only have excluded orders -> omitted
        assert result.summary["revenue_by_customer"] == {
            "C01": 0,
            "C02": 241_000,
        }
        assert [(e.row, e.order_id, e.reason) for e in result.excluded_orders] == [
            (4, "O3", REASON_CURRENCY),
            (5, "O4", REASON_NEGATIVE_AMOUNT),
            (6, "O5", REASON_INVALID_AMOUNT),
            (7, "O6", REASON_INVALID_AMOUNT),
            (8, "O7", REASON_INVALID_AMOUNT),
            (9, "O1", REASON_DUPLICATE),
        ]

        write_outputs(result, tmp_path)
        written_summary = json.loads((tmp_path / "summary.json").read_text(encoding="utf-8"))
        assert "C03" not in written_summary["revenue_by_customer"]
        assert "C04" not in written_summary["revenue_by_customer"]
