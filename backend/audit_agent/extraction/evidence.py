"""Per-field extraction evidence.

Neither Tesseract-via-pytesseract-image_to_string nor the Groq chat API gives a per-field
probability, so we do NOT invent "confidence percentages". Instead we report something we can
verify deterministically: is the extracted value actually present in the OCR text?

  found      the value (normalised) appears in the OCR text
  not_found  a value was extracted but cannot be located in the OCR text (possible hallucination
             or heavy normalisation) -> worth a human look
  missing    nothing was extracted for this field
"""
from __future__ import annotations

import re

from .parser import _parse_invoice_date

TEXT_FIELDS = ("invoice_no", "date", "vendor", "customer_name", "gstin")
NUMERIC_FIELDS = ("amount", "tax", "total")


def _squash(text: str) -> str:
    return re.sub(r"[\s\-_/.,:#]+", "", str(text)).lower()


def _number_variants(value: float) -> set[str]:
    """Spellings of a number as it might appear in OCR text, with thousands commas removed."""
    return {f"{value:.2f}", f"{value:.0f}", f"{value:g}"}


_DATE_FORMATS = ("%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%Y-%m-%d", "%Y/%m/%d", "%d/%m/%y", "%d-%m-%y",
                 "%d %b %Y", "%d %B %Y", "%b %d, %Y", "%B %d, %Y", "%d-%b-%Y", "%d-%b-%y")


def _date_grounded(value: str, raw_text: str) -> bool:
    parsed = _parse_invoice_date(value)
    if parsed is None:
        return _squash(value) in _squash(raw_text)
    squashed = _squash(raw_text)
    return any(_squash(parsed.strftime(fmt)) in squashed for fmt in _DATE_FORMATS)


def field_evidence(extracted: dict, raw_text: str) -> dict:
    haystack = _squash(raw_text or "")
    raw_numbers = (raw_text or "").replace(",", "")
    evidence: dict[str, dict] = {}

    for field in TEXT_FIELDS:
        value = str(extracted.get(field) or "").strip()
        if not value:
            status = "missing"
        elif field == "date":
            status = "found" if _date_grounded(value, raw_text or "") else "not_found"
        else:
            status = "found" if _squash(value) and _squash(value) in haystack else "not_found"
        evidence[field] = {"value": value, "grounding": status}

    for field in NUMERIC_FIELDS:
        try:
            value = float(extracted.get(field) or 0)
        except (TypeError, ValueError):
            value = 0.0
        if value <= 0:
            status = "missing"
        else:
            status = "found" if any(v in raw_numbers for v in _number_variants(value)) else "not_found"
        evidence[field] = {"value": value, "grounding": status}
    return evidence
