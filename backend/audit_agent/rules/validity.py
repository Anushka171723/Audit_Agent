"""Is this file an invoice at all? Ported from the original app.py gatekeeping."""
from __future__ import annotations

_KEYWORDS = (
    "invoice", "bill", "receipt", "gstin", "tax", "subtotal", "total", "amount due",
    "grand total", "vendor", "supplier", "seller", "customer", "patient", "guest",
)


def has_invoice_keywords(raw_text: str) -> bool:
    text = (raw_text or "").lower()
    return any(keyword in text for keyword in _KEYWORDS)


def invoice_validation_errors(invoice_data: dict, raw_text: str) -> list[str]:
    errors: list[str] = []
    document_type = str(invoice_data.get("document_type") or "").strip().lower()
    invoice_no = str(invoice_data.get("invoice_no") or "").strip()
    date = str(invoice_data.get("date") or "").strip()
    vendor = str(invoice_data.get("vendor") or "").strip()

    try:
        total = float(invoice_data.get("total") or 0)
    except (TypeError, ValueError):
        total = 0

    if not (raw_text or "").strip():
        errors.append("No readable text was found in the uploaded file.")
    if document_type == "other" and not has_invoice_keywords(raw_text):
        errors.append("The uploaded file does not appear to be an invoice or bill.")
    if not vendor:
        errors.append("Vendor or supplier name could not be detected.")
    if not invoice_no and not date:
        errors.append("Invoice number or invoice date could not be detected.")
    if total <= 0:
        errors.append("Invoice total could not be detected.")
    return errors
