"""Shared validation and integer-exact pricing engine for Task 2 (v1) and Task 3 (v2).

Uses only the Python Standard Library.
"""

from __future__ import annotations

import io
import json
import sys
from pathlib import Path
from typing import Any

MIN_AMOUNT = 0
MAX_AMOUNT = 1_000_000_000

DISCOUNT_THRESHOLD = 420_000  # Strictly greater than 420,000 VND
DISCOUNT_RATE_PERCENT = 9
MAX_AUTOMATIC_DISCOUNT = 70_000

FREE_SHIPPING_THRESHOLD = 930_000  # Greater than or equal to 930,000 VND
INVALID_INPUT_ERROR = "INVALID_INPUT"


def is_strict_int(value: Any, min_val: int, max_val: int) -> bool:
    """Return True iff value is an exact int (excluding bool) within [min_val, max_val].

    In Python, bool is a subclass of int (isinstance(True, int) is True),
    so bool values must be explicitly excluded.
    """
    return (
        isinstance(value, int)
        and not isinstance(value, bool)
        and min_val <= value <= max_val
    )


def _error_result(item_id: Any) -> dict[str, Any]:
    return {"id": item_id, "error": INVALID_INPUT_ERROR}


def calculate_pricing(
    *,
    subtotal: int,
    shipping: int,
    discount_base: int,
) -> dict[str, int]:
    """Compute discounts, final shipping, and total using exact integer arithmetic.

    Rules (VND):
      - automatic_discount: if discount_base > 420,000, floor(discount_base * 9 / 100)
        capped at 70,000; otherwise 0. Never applied to shipping.
      - voucher_discount: always 0.
      - output_shipping: 0 if subtotal >= 930,000 (evaluated on full pre-discount subtotal),
        otherwise input shipping.
      - total = subtotal - automatic_discount - voucher_discount + output_shipping.
    """
    if discount_base > DISCOUNT_THRESHOLD:
        raw_discount = (discount_base * DISCOUNT_RATE_PERCENT) // 100
        automatic_discount = min(raw_discount, MAX_AUTOMATIC_DISCOUNT)
    else:
        automatic_discount = 0

    voucher_discount = 0
    output_shipping = 0 if subtotal >= FREE_SHIPPING_THRESHOLD else shipping
    total = subtotal - automatic_discount - voucher_discount + output_shipping

    return {
        "automatic_discount": automatic_discount,
        "voucher_discount": voucher_discount,
        "shipping": output_shipping,
        "total": total,
    }


def process_order(item: Any, *, require_eligible: bool = False) -> dict[str, Any]:
    """Validate and price a single order entry without raising on malformed items.

    Extra fields are ignored. Invalid items return only {"id": ..., "error": "INVALID_INPUT"}.
    """
    if not isinstance(item, dict):
        return _error_result(None)

    item_id = item.get("id")
    if "id" not in item or item_id is None:
        return _error_result(None)

    if "subtotal" not in item or "shipping" not in item:
        return _error_result(item_id)

    subtotal = item["subtotal"]
    shipping = item["shipping"]

    if not is_strict_int(subtotal, MIN_AMOUNT, MAX_AMOUNT):
        return _error_result(item_id)
    if not is_strict_int(shipping, MIN_AMOUNT, MAX_AMOUNT):
        return _error_result(item_id)

    if require_eligible:
        if "eligible" not in item:
            return _error_result(item_id)
        eligible = item["eligible"]
        if not is_strict_int(eligible, MIN_AMOUNT, subtotal):
            return _error_result(item_id)
        discount_base = eligible
    else:
        discount_base = subtotal

    pricing = calculate_pricing(
        subtotal=subtotal,
        shipping=shipping,
        discount_base=discount_base,
    )
    return {"id": item_id, **pricing}


def process_batch(
    items: Any,
    *,
    require_eligible: bool = False,
) -> list[dict[str, Any]]:
    """Process a JSON array of orders, preserving order and isolating per-item errors."""
    if not isinstance(items, list):
        raise TypeError("Input JSON must be a list of order objects.")
    return [process_order(item, require_eligible=require_eligible) for item in items]


def read_json_input(file_path: str | None) -> Any:
    """Read UTF-8 (with optional BOM) JSON from file_path if given, else from sys.stdin."""
    if file_path is not None:
        raw_text = Path(file_path).read_text(encoding="utf-8-sig")
    elif hasattr(sys.stdin, "buffer"):
        raw_text = sys.stdin.buffer.read().decode("utf-8-sig")
    else:
        raw_text = sys.stdin.read().lstrip("\ufeff")
    return json.loads(raw_text)


def run_cli(argv: list[str], *, require_eligible: bool = False) -> int:
    """Shared CLI entrypoint for v1 and v2 pricing scripts."""
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")

    file_path = argv[1] if len(argv) > 1 else None
    payload = read_json_input(file_path)
    results = process_batch(payload, require_eligible=require_eligible)
    print(json.dumps(results, indent=2, ensure_ascii=False))
    return 0
