"""Duplicate detection as a pure function.

Ported from the original database.find_duplicate_invoice: the same three strategies, in the same
order, with the same matching semantics. Storage access is separated out: the caller supplies the
candidate documents, so the rule is testable without a database.
"""
from __future__ import annotations

import re
from typing import Iterable, Optional


def _to_float(value: object) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def item_fingerprint(items: object) -> str:
    """Order- and case-insensitive fingerprint of line items: sorted 'product|qty|unit_price'."""
    if not items or not isinstance(items, list):
        return ""
    parts = []
    for item in items:
        if not isinstance(item, dict):
            continue
        product = re.sub(r"\s+", " ", str(item.get("product") or item.get("description") or "").strip().lower())
        qty = round(_to_float(item.get("quantity")), 2)
        price = round(_to_float(item.get("unit_price")), 2)
        if product:
            parts.append(f"{product}|{qty}|{price}")
    return ";;".join(sorted(parts))


def _ci_equal(a: object, b: object) -> bool:
    return str(a or "").strip().lower() == str(b or "").strip().lower()


def find_duplicate(record: dict, candidates: Iterable[dict]) -> Optional[dict]:
    """Return {'invoice': <matching doc>, 'reason': <rule detail>} or None.

    Strategies, first match wins:
      1. same invoice number
      2. same vendor + date + amount + total (all four present)
      3. same vendor + customer + line-item fingerprint (catches changed number/date/totals)
    """
    candidates = list(candidates)
    invoice_no = str(record.get("invoice_no") or "").strip()
    if invoice_no:
        for cand in candidates:
            if cand.get("invoice_no") == invoice_no:
                return {"invoice": cand, "reason": "invoice_no", "detail": f"Invoice number {invoice_no} already exists"}

    vendor = str(record.get("vendor") or "").strip()
    date = str(record.get("date") or "").strip()
    amount = _to_float(record.get("amount"))
    total = _to_float(record.get("total"))
    if vendor and date and amount > 0 and total > 0:
        for cand in candidates:
            if (
                cand.get("vendor") == vendor
                and cand.get("date") == date
                and cand.get("amount") == amount
                and cand.get("total") == total
            ):
                return {
                    "invoice": cand,
                    "reason": "vendor_date_amount_total",
                    "detail": f"Same vendor, date, amount and total as invoice {cand.get('invoice_no') or cand.get('_id')}",
                }

    customer = str(record.get("customer_name") or "").strip()
    fingerprint = item_fingerprint(record.get("items"))
    if vendor and fingerprint:
        for cand in candidates:
            if not _ci_equal(cand.get("vendor"), vendor):
                continue
            if customer and not _ci_equal(cand.get("customer_name"), customer):
                continue
            cand_fp = item_fingerprint(cand.get("items"))
            if cand_fp and cand_fp == fingerprint:
                return {
                    "invoice": cand,
                    "reason": "content_fingerprint",
                    "detail": (
                        "Same vendor, customer and line items as invoice "
                        f"{cand.get('invoice_no') or cand.get('_id')} (changed number/date/totals)"
                    ),
                }
    return None
