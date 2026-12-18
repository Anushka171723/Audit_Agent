"""Shared builders for tests (no fixtures magic)."""
from datetime import date, timedelta

VALID_GSTIN = "27AAPFU0939F1ZV"


def clean_invoice(**overrides) -> dict:
    invoice = {
        "invoice_no": "INV-001",
        "date": "2024-01-15",
        "vendor": "Acme Supplies Pvt Ltd",
        "customer_name": "Beta Traders",
        "gstin": VALID_GSTIN,
        "classification": "Purchase",
        "document_type": "gst_invoice",
        "category": "Purchase",
        "amount": 1000.0,
        "discount": 0.0,
        "tax": 180.0,
        "total": 1180.0,
        "payment_method": "Bank Transfer",
        "ocr_quality": "good",
        "items": [{"product": "Widget", "quantity": 10, "unit_price": 100.0, "amount": 1000.0}],
        "audit_flags": [],
    }
    invoice.update(overrides)
    return invoice


def raw_text_for(inv: dict) -> str:
    """Synthetic OCR text that mentions every extracted value (so evidence checks can ground them)."""
    return (
        f"{inv.get('vendor')}\nTAX INVOICE\nInvoice No: {inv.get('invoice_no')}\nDate: {inv.get('date')}\n"
        f"Bill To: {inv.get('customer_name')}\nGSTIN: {inv.get('gstin')}\n"
        f"Subtotal {inv.get('amount')}\nGST {inv.get('tax')}\nTotal {inv.get('total')}\n"
    )


def future_date(days: int = 10) -> str:
    return (date.today() + timedelta(days=days)).isoformat()
