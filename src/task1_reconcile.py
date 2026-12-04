"""Task 1: Clean, validate, and reconcile orders.csv against report.txt.

Uses only the Python Standard Library.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

USD_TO_VND_RATE = 24_100
SUPPORTED_CURRENCIES: dict[str, int] = {
    "VND": 1,
    "USD": USD_TO_VND_RATE,
}
VALID_STATUS = "COMPLETED"

REASON_DUPLICATE = "DUPLICATE"
REASON_STATUS = "STATUS"
REASON_MISSING_AMOUNT = "MISSING_AMOUNT"
REASON_NEGATIVE_AMOUNT = "NEGATIVE_AMOUNT"
REASON_INVALID_AMOUNT = "INVALID_AMOUNT"
REASON_CURRENCY = "CURRENCY"

_STRICT_INT_PATTERN = re.compile(r"^-?[0-9]+$", re.ASCII)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INPUT_PATH = PROJECT_ROOT / "data" / "orders.csv"
DEFAULT_OUTPUT_DIR = PROJECT_ROOT


@dataclass(frozen=True)
class CleanOrder:
    order_id: str
    customer_id: str
    revenue_vnd: int


@dataclass(frozen=True)
class ExcludedOrder:
    row: int
    order_id: str
    reason: str
    raw_amount: int = 0


@dataclass(frozen=True)
class ReconciliationResult:
    total_rows: int
    clean_orders: list[CleanOrder]
    excluded_orders: list[ExcludedOrder]
    summary: dict[str, Any]
    raw_total_amount: int
    excluded_counts: dict[str, int]
    excluded_raw_sum_by_reason: dict[str, int]
    fx_adjustment_vnd: int
    bridge_revenue_vnd: int


def parse_strict_int(raw_value: str) -> int | None:
    """Parse an ASCII base-10 integer string strictly (rejects decimals, letters, underscores)."""
    if not _STRICT_INT_PATTERN.match(raw_value):
        return None
    return int(raw_value)


def reconcile_orders(csv_path: Path) -> ReconciliationResult:
    """Process orders CSV sequentially with strict exclusion priority rules.

    Exclusion priority (highest to lowest):
      1. DUPLICATE (first occurrence is recorded immediately in seen_order_ids)
      2. STATUS (only COMPLETED is accepted)
      3. MISSING_AMOUNT (empty after stripping)
      4. NEGATIVE_AMOUNT (or INVALID_AMOUNT if non-integer text/decimal)
      5. CURRENCY (only VND and USD are supported)
    """
    seen_order_ids: set[str] = set()
    clean_orders: list[CleanOrder] = []
    excluded_orders: list[ExcludedOrder] = []
    revenue_by_customer: dict[str, int] = {}

    total_rows = 0
    raw_total_amount = 0
    fx_adjustment_vnd = 0
    excluded_counts: Counter[str] = Counter()
    excluded_raw_sum_by_reason: Counter[str] = Counter()

    with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        for row_num, row in enumerate(reader, start=2):
            total_rows += 1
            order_id = (row.get("order_id") or "").strip()
            customer_id = (row.get("customer_id") or "").strip()
            status = (row.get("status") or "").strip()
            amount_raw = (row.get("amount") or "").strip()
            currency = (row.get("currency") or "").strip()

            parsed_amount = parse_strict_int(amount_raw) if amount_raw != "" else None
            raw_numeric = parsed_amount if parsed_amount is not None else 0
            raw_total_amount += raw_numeric

            # 1. DUPLICATE check (register first occurrence immediately)
            if order_id in seen_order_ids:
                excluded_orders.append(
                    ExcludedOrder(
                        row=row_num,
                        order_id=order_id,
                        reason=REASON_DUPLICATE,
                        raw_amount=raw_numeric,
                    )
                )
                excluded_counts[REASON_DUPLICATE] += 1
                excluded_raw_sum_by_reason[REASON_DUPLICATE] += raw_numeric
                continue
            seen_order_ids.add(order_id)

            # 2. STATUS check
            if status != VALID_STATUS:
                excluded_orders.append(
                    ExcludedOrder(
                        row=row_num,
                        order_id=order_id,
                        reason=REASON_STATUS,
                        raw_amount=raw_numeric,
                    )
                )
                excluded_counts[REASON_STATUS] += 1
                excluded_raw_sum_by_reason[REASON_STATUS] += raw_numeric
                continue

            # 3. MISSING_AMOUNT check
            if amount_raw == "":
                excluded_orders.append(
                    ExcludedOrder(
                        row=row_num,
                        order_id=order_id,
                        reason=REASON_MISSING_AMOUNT,
                        raw_amount=0,
                    )
                )
                excluded_counts[REASON_MISSING_AMOUNT] += 1
                excluded_raw_sum_by_reason[REASON_MISSING_AMOUNT] += 0
                continue

            # 4. Strict integer & NEGATIVE_AMOUNT check (0 is valid)
            if parsed_amount is None:
                excluded_orders.append(
                    ExcludedOrder(
                        row=row_num,
                        order_id=order_id,
                        reason=REASON_INVALID_AMOUNT,
                        raw_amount=0,
                    )
                )
                excluded_counts[REASON_INVALID_AMOUNT] += 1
                excluded_raw_sum_by_reason[REASON_INVALID_AMOUNT] += 0
                continue

            if parsed_amount < 0:
                excluded_orders.append(
                    ExcludedOrder(
                        row=row_num,
                        order_id=order_id,
                        reason=REASON_NEGATIVE_AMOUNT,
                        raw_amount=parsed_amount,
                    )
                )
                excluded_counts[REASON_NEGATIVE_AMOUNT] += 1
                excluded_raw_sum_by_reason[REASON_NEGATIVE_AMOUNT] += parsed_amount
                continue

            # 5. CURRENCY check
            rate = SUPPORTED_CURRENCIES.get(currency)
            if rate is None:
                excluded_orders.append(
                    ExcludedOrder(
                        row=row_num,
                        order_id=order_id,
                        reason=REASON_CURRENCY,
                        raw_amount=parsed_amount,
                    )
                )
                excluded_counts[REASON_CURRENCY] += 1
                excluded_raw_sum_by_reason[REASON_CURRENCY] += parsed_amount
                continue

            # Valid order
            revenue_vnd = parsed_amount * rate
            fx_adjustment_vnd += revenue_vnd - parsed_amount

            clean_orders.append(
                CleanOrder(
                    order_id=order_id,
                    customer_id=customer_id,
                    revenue_vnd=revenue_vnd,
                )
            )
            revenue_by_customer[customer_id] = (
                revenue_by_customer.get(customer_id, 0) + revenue_vnd
            )

    sorted_revenue_by_customer = dict(sorted(revenue_by_customer.items()))
    total_revenue_vnd = sum(order.revenue_vnd for order in clean_orders)
    summary = {
        "valid_orders": len(clean_orders),
        "revenue_vnd": total_revenue_vnd,
        "revenue_by_customer": sorted_revenue_by_customer,
    }

    bridge_revenue_vnd = (
        raw_total_amount
        - sum(excluded_raw_sum_by_reason.values())
        + fx_adjustment_vnd
    )

    return ReconciliationResult(
        total_rows=total_rows,
        clean_orders=clean_orders,
        excluded_orders=excluded_orders,
        summary=summary,
        raw_total_amount=raw_total_amount,
        excluded_counts=dict(excluded_counts),
        excluded_raw_sum_by_reason=dict(excluded_raw_sum_by_reason),
        fx_adjustment_vnd=fx_adjustment_vnd,
        bridge_revenue_vnd=bridge_revenue_vnd,
    )


def write_outputs(result: ReconciliationResult, output_dir: Path) -> None:
    """Write clean.csv, excluded.csv, and summary.json to output_dir."""
    output_dir.mkdir(parents=True, exist_ok=True)

    clean_path = output_dir / "clean.csv"
    with clean_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(["order_id", "customer_id", "revenue_vnd"])
        for item in result.clean_orders:
            writer.writerow([item.order_id, item.customer_id, item.revenue_vnd])

    excluded_path = output_dir / "excluded.csv"
    with excluded_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(["row", "order_id", "reason"])
        for item in result.excluded_orders:
            writer.writerow([item.row, item.order_id, item.reason])

    summary_path = output_dir / "summary.json"
    with summary_path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(result.summary, indent=2, ensure_ascii=False) + "\n")


def format_reconciliation_report(result: ReconciliationResult) -> str:
    """Build a human-readable reconciliation summary table."""
    lines: list[str] = []
    lines.append("=== TASK 1: ORDERS RECONCILIATION REPORT ===")
    lines.append(
        f"Total CSV data rows : {result.total_rows} "
        f"(valid={result.summary['valid_orders']}, excluded={len(result.excluded_orders)})"
    )
    lines.append(f"Clean revenue (VND) : {result.summary['revenue_vnd']:,}")
    lines.append("")
    lines.append("Excluded breakdown:")
    reason_order = [
        REASON_STATUS,
        REASON_DUPLICATE,
        REASON_NEGATIVE_AMOUNT,
        REASON_MISSING_AMOUNT,
        REASON_INVALID_AMOUNT,
        REASON_CURRENCY,
    ]
    for reason in reason_order:
        count = result.excluded_counts.get(reason, 0)
        if count > 0:
            raw_sum = result.excluded_raw_sum_by_reason.get(reason, 0)
            lines.append(f"  - {reason:<16}: {count:>2} row(s), raw amount sum = {raw_sum:,}")

    lines.append("")
    lines.append("Reconciliation bridge (raw report.txt -> clean summary.json):")
    lines.append(f"  Raw sum of amount column     : {result.raw_total_amount:>12,}")
    for reason in reason_order:
        count = result.excluded_counts.get(reason, 0)
        if count > 0:
            raw_sum = result.excluded_raw_sum_by_reason.get(reason, 0)
            lines.append(f"  - Less {reason:<21} : {-raw_sum:>+12,}")
    lines.append(f"  + FX conversion adjustment   : {result.fx_adjustment_vnd:>+12,}")
    lines.append(f"  = Reconciled revenue (VND)   : {result.bridge_revenue_vnd:>12,}")
    lines.append(
        f"  Bridge matches summary.json  : {result.bridge_revenue_vnd == result.summary['revenue_vnd']}"
    )

    lines.append("")
    lines.append("Revenue by customer (VND):")
    for customer_id, revenue in result.summary["revenue_by_customer"].items():
        lines.append(f"  - {customer_id}: {revenue:>10,}")

    if result.summary["revenue_by_customer"]:
        top_customer, top_revenue = max(
            result.summary["revenue_by_customer"].items(),
            key=lambda kv: kv[1],
        )
        lines.append(f"Top customer by revenue: {top_customer} ({top_revenue:,} VND)")

    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(
        description="Clean and reconcile orders.csv into clean.csv, excluded.csv, and summary.json."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_INPUT_PATH,
        help="Path to input orders.csv (default: data/orders.csv)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Directory to write clean.csv, excluded.csv, and summary.json (default: project root)",
    )
    args = parser.parse_args(argv)

    result = reconcile_orders(args.input)
    write_outputs(result, args.output_dir)
    print(format_reconciliation_report(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
