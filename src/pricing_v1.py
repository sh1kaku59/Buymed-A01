"""Task 2 (v1): Order pricing CLI reading a JSON array from file path or stdin."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.pricing_core import process_batch, process_order, run_cli


def calculate_order_v1(item: Any) -> dict[str, Any]:
    """Validate and calculate pricing for a single v1 order."""
    return process_order(item, require_eligible=False)


def process_orders_v1(items: Any) -> list[dict[str, Any]]:
    """Validate and calculate pricing for a batch of v1 orders."""
    return process_batch(items, require_eligible=False)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv if argv is None else argv
    return run_cli(args, require_eligible=False)


if __name__ == "__main__":
    raise SystemExit(main())
