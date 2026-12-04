"""Task 3 (v2): Order pricing CLI with eligible discount base (file path or stdin)."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.pricing_core import process_batch, process_order, run_cli


def calculate_order_v2(item: Any) -> dict[str, Any]:
    """Validate and calculate pricing for a single v2 order (requires eligible)."""
    return process_order(item, require_eligible=True)


def process_orders_v2(items: Any) -> list[dict[str, Any]]:
    """Validate and calculate pricing for a batch of v2 orders (requires eligible)."""
    return process_batch(items, require_eligible=True)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv if argv is None else argv
    return run_cli(args, require_eligible=True)


if __name__ == "__main__":
    raise SystemExit(main())
