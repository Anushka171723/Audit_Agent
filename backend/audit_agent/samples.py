"""Built-in SAMPLE invoices for one-click demo mode.

Everything here is fictional, synthetic data. It is stored with is_sample=True and shown with a
SAMPLE badge in the UI. The invoices go through the real workflow (rules, duplicate detection,
vendor history, routing); only OCR/LLM extraction is skipped because the fields are given.
The order matters: earlier invoices build the vendor history later ones are judged against.
"""
from __future__ import annotations

from datetime import date, timedelta

GST_RATE = 0.18

MERIDIAN = ("Meridian Office Supplies Pvt Ltd", "27AAPFU0939F1ZV")
MERIDIAN_NEW_GSTIN = "29AAGCB7383J1Z4"
HARBOR = ("Harbor Logistics LLP", "07AAGFF2194N1Z1")
ZENITH = ("Zenith Software Services", "29AAGCB7383J1Z4")
ORION = ("Orion Industrial Fabricators", "")


def _invoice(no: str, vendor: tuple[str, str], when: str, amount: float, product: str, *,
             customer: str = "Sample Customer Co.", total: float | None = None, gstin: str | None = None,
             tax: float | None = None) -> dict:
    tax = round(amount * GST_RATE, 2) if tax is None else tax
    total = round(amount + tax, 2) if total is None else total
    return {
        "document_type": "gst_invoice", "invoice_no": no, "date": when, "vendor": vendor[0],
        "customer_name": customer, "gstin": vendor[1] if gstin is None else gstin,
        "category": "Purchase", "classification": "Purchase", "amount": amount, "discount": 0.0,
        "tax": tax, "total": total, "payment_method": "Bank Transfer", "ocr_quality": "good",
        "items": [{"product": product, "description": product, "hsn_sac": "9983", "quantity": 1,
                   "unit_price": amount, "tax": tax, "amount": amount}],
        "audit_flags": [],
    }


def _text(inv: dict) -> str:
    return (f"{inv['vendor']}\nTAX INVOICE (SAMPLE)\nInvoice No: {inv['invoice_no']}\nDate: {inv['date']}\n"
            f"Bill To: {inv['customer_name']}\nGSTIN: {inv['gstin']}\n{inv['items'][0]['product']}  "
            f"{inv['amount']:.2f}\nSubtotal {inv['amount']:.2f}\nGST 18% {inv['tax']:.2f}\nTotal {inv['total']:.2f}\n")


def sample_invoices() -> list[dict]:
    """[{filename, description, expected, raw_text, extracted}] in processing order."""
    future = (date.today() + timedelta(days=45)).isoformat()
    rows = [
        ("SMP-1001", _invoice("SMP-1001", MERIDIAN, "2025-03-04", 10500, "A4 paper reams, 40 boxes"),
         "Clean invoice; first from this vendor (builds history)", "Passed"),
        ("SMP-1002", _invoice("SMP-1002", MERIDIAN, "2025-04-09", 13400, "Ergonomic chairs x4"),
         "Clean invoice", "Passed"),
        ("SMP-1003", _invoice("SMP-1003", MERIDIAN, "2025-05-12", 9800, "Printer toner cartridges"),
         "Clean invoice", "Passed"),
        ("SMP-1004", _invoice("SMP-1004", MERIDIAN, "2025-06-03", 78000, "Conference room furniture set"),
         "Total is more than 3x this vendor's median -> amount anomaly", "Warning"),
        ("SMP-1005", _invoice("SMP-1005", MERIDIAN, "2025-06-20", 11200, "Whiteboards x6", gstin=MERIDIAN_NEW_GSTIN),
         "Known vendor suddenly shows a different GSTIN", "Warning"),
        ("SMP-2001", _invoice("SMP-2001", HARBOR, "2025-05-02", 40000, "Freight, Mumbai-Delhi, 12 pallets",
                              total=40000.0),
         "Total ignores GST: total mismatch", "Warning"),
        ("SMP-2002", _invoice("SMP-2002", HARBOR, future, 22000, "Cold-chain storage, 1 month",
                              gstin="07AAGFF2194N1Z2"),
         "Future date, plus a GSTIN with a wrong check digit (which also differs from this vendor's earlier GSTIN)", "Failed"),
        ("SMP-3001", _invoice("SMP-3001", ZENITH, "2025-07-01", 30000, "Annual software support"),
         "Clean invoice", "Passed"),
        ("SMP-3001-resubmitted", _invoice("SMP-3001", ZENITH, "2025-07-01", 30000, "Annual software support"),
         "Same invoice number submitted again -> duplicate", "Warning or Failed"),
        ("SMP-4001", _invoice("SMP-4001", ORION, "2025-07-15", 65000, "Custom steel fabrication"),
         "First invoice from an unknown vendor, above the first-time threshold, and no GSTIN", "Warning"),
    ]
    out = []
    for name, extracted, description, expected in rows:
        out.append({"filename": f"sample-{name}.pdf", "description": description, "expected": expected,
                    "raw_text": _text(extracted), "extracted": extracted})
    return out
