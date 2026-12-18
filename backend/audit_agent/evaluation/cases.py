"""The fixed evaluation set.

Every case is a synthetic invoice with a *known seeded defect* (or none). The set is fixed in
source control: it must not be edited to make results look better; add cases instead.

groups
  seeded       defects the deterministic rules are designed to catch
  clean        valid invoices that must pass with zero issues (false-positive check)
  text         synthetic OCR text run through the real rule parser, then the rules (covers extraction)
  adversarial  defects the current rules are NOT designed to catch; kept so the score stays honest
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field

VALID_GSTIN = "27AAPFU0939F1ZV"
OTHER_GSTIN = "29AAGCB7383J1Z4"


def base(**o) -> dict:
    inv = {
        "document_type": "gst_invoice", "invoice_no": "INV-1001", "date": "2024-03-10",
        "vendor": "Acme Supplies Pvt Ltd", "customer_name": "Beta Traders", "gstin": VALID_GSTIN,
        "category": "Purchase", "classification": "Purchase", "amount": 1000.0, "discount": 0.0,
        "tax": 180.0, "total": 1180.0, "payment_method": "Bank Transfer", "ocr_quality": "good",
        "items": [{"product": "Steel bolts", "quantity": 100, "unit_price": 10.0, "amount": 1000.0}],
        "audit_flags": [],
    }
    inv.update(o)
    return inv


def other(no: str, total: float = 1000.0, **o) -> dict:
    """A distinct, internally consistent invoice from the same vendor (used as history)."""
    return base(invoice_no=no, amount=total, tax=0.0, total=total, date="2024-02-01",
                items=[{"product": f"history item {no}", "quantity": 1, "unit_price": total, "amount": total}], **o)


def render_text(inv: dict) -> str:
    """Synthetic OCR text for already-extracted fields (so the validity gate sees a real document)."""
    return (f"{inv.get('vendor', '')}\nTAX INVOICE\nInvoice No: {inv.get('invoice_no', '')}\n"
            f"Date: {inv.get('date', '')}\nBill To: {inv.get('customer_name', '')}\nGSTIN: {inv.get('gstin', '')}\n"
            f"Subtotal {inv.get('amount', '')}\nGST {inv.get('tax', '')}\nTotal {inv.get('total', '')}\n")


@dataclass
class Case:
    id: str
    group: str
    defect: str                      # human label of the seeded defect ('none' for clean)
    expected_rules: tuple[str, ...]  # rules that must fire (empty for clean)
    extracted: dict | None = None
    text: str | None = None
    setup: list = field(default_factory=list)   # invoices (dicts) or OCR texts audited first
    note: str = ""


def _text(no="INV-2024-0042", date="15/01/2024", gstin=VALID_GSTIN, total="1180.00", vendor="ACME SUPPLIES PVT LTD") -> str:
    lines = [vendor, f"GSTIN: {gstin}" if gstin else "", "TAX INVOICE", f"Invoice No: {no}" if no else "",
             f"Date: {date}", "Bill To: Beta Traders", "", "Description        Qty   Rate     Amount",
             "Steel Bolts         100  10.00   1000.00", "", "Subtotal: 1000.00", "GST 18%: 180.00",
             f"Total: {total}", "Payment Method: Bank Transfer"]
    return "\n".join(l for l in lines if l is not None)


def build_cases(today_iso: str, future_iso: str) -> list[Case]:
    c: list[Case] = []
    S = "seeded"

    # ---- duplicates
    c.append(Case("dup-same-number", S, "duplicate", ("DUPLICATE_INVOICE",), base(), setup=[base()]))
    c.append(Case("dup-same-vendor-date-amount", S, "duplicate", ("DUPLICATE_INVOICE",),
                  base(invoice_no="INV-1002", items=[{"product": "different line", "quantity": 1, "unit_price": 1000.0, "amount": 1000.0}]),
                  setup=[base()], note="new number, same vendor+date+amount+total"))
    c.append(Case("dup-content-fingerprint", S, "duplicate", ("DUPLICATE_INVOICE",),
                  base(invoice_no="INV-9999", date="2024-04-20", tax=190.0, total=1190.0),
                  setup=[base()], note="number, date and totals changed; same vendor, customer and items"))
    # ---- total mismatch
    c.append(Case("total-forgot-tax", S, "total mismatch", ("TOTAL_MISMATCH",), base(total=1000.0)))
    c.append(Case("total-inflated", S, "total mismatch", ("TOTAL_MISMATCH",), base(total=1680.0)))
    c.append(Case("total-ignores-discount", S, "total mismatch", ("TOTAL_MISMATCH",),
                  base(discount=100.0, tax=162.0, total=1180.0)))
    c.append(Case("items-subtotal-differs", S, "line items vs amount", ("LINE_ITEMS_SUBTOTAL_MISMATCH",),
                  base(items=[{"product": "Steel bolts", "quantity": 50, "unit_price": 10.0, "amount": 500.0}])))
    # ---- GSTIN
    c.append(Case("gstin-too-short", S, "invalid GSTIN (format)", ("GSTIN_FORMAT_INVALID",), base(gstin="27AAPFU0939F1Z")))
    c.append(Case("gstin-letters-in-digit-slots", S, "invalid GSTIN (format)", ("GSTIN_FORMAT_INVALID",), base(gstin="AAAPFU0939F1ZVV")))
    c.append(Case("gstin-transposed-digits", S, "invalid GSTIN (checksum)", ("GSTIN_CHECKSUM_INVALID",), base(gstin="27AAPFU9039F1ZV")))
    c.append(Case("gstin-placeholder", S, "invalid GSTIN (checksum)", ("GSTIN_CHECKSUM_INVALID",), base(gstin="29ABCDE1234F1Z5")))
    # ---- future dates
    c.append(Case("future-date-next-month", S, "future date", ("FUTURE_DATE",), base(date=future_iso)))
    c.append(Case("future-date-2099", S, "future date", ("FUTURE_DATE",), base(date="2099-01-01")))
    # ---- missing fields
    c.append(Case("missing-invoice-no", S, "missing field", ("MISSING_REQUIRED_FIELD",), base(invoice_no="")))
    c.append(Case("missing-vendor", S, "missing field", ("MISSING_REQUIRED_FIELD",), base(vendor="")))
    c.append(Case("missing-date", S, "missing field", ("MISSING_REQUIRED_FIELD",), base(date="")))
    c.append(Case("missing-total", S, "missing field", ("TOTAL_NOT_POSITIVE",), base(total=0.0)))
    c.append(Case("missing-gstin", S, "missing field", ("GSTIN_MISSING",), base(gstin="")))
    c.append(Case("missing-customer", S, "missing field", ("MISSING_REQUIRED_FIELD",), base(customer_name="")))
    # ---- other rules
    c.append(Case("high-value", S, "high value", ("HIGH_VALUE",),
                  base(amount=150000.0, tax=27000.0, total=177000.0,
                       items=[{"product": "Steel bolts", "quantity": 1, "unit_price": 150000.0, "amount": 150000.0}]),
                  setup=[other("H1", 150000.0), other("H2", 150000.0), other("H3", 150000.0)],
                  note="history of similar large invoices so only the high-value rule is in play"))
    c.append(Case("poor-ocr", S, "poor OCR", ("POOR_OCR",), base(ocr_quality="poor")))
    # ---- vendor intelligence
    hist = [other("V1", 1000.0), other("V2", 1100.0), other("V3", 900.0)]
    c.append(Case("vendor-amount-spike", S, "vendor amount anomaly", ("VENDOR_AMOUNT_ANOMALY",),
                  base(invoice_no="V-SPIKE", amount=9000.0, tax=0.0, total=9000.0,
                       items=[{"product": "spike item", "quantity": 1, "unit_price": 9000.0, "amount": 9000.0}]), setup=hist))
    c.append(Case("vendor-gstin-changed", S, "vendor GSTIN changed", ("VENDOR_GSTIN_CHANGED",),
                  base(invoice_no="V-GST", gstin=OTHER_GSTIN, amount=1000.0, tax=0.0, total=1000.0,
                       items=[{"product": "gst item", "quantity": 1, "unit_price": 1000.0, "amount": 1000.0}]), setup=hist))
    c.append(Case("first-time-vendor-large", S, "first-time vendor, high value", ("VENDOR_FIRST_TIME_HIGH_VALUE",),
                  base(vendor="Brand New Traders", amount=60000.0, tax=0.0, total=60000.0,
                       items=[{"product": "big item", "quantity": 1, "unit_price": 60000.0, "amount": 60000.0}])))

    # ---- clean invoices
    K = "clean"
    c.append(Case("clean-plain", K, "none", (), base()))
    c.append(Case("clean-with-discount", K, "none", (), base(discount=100.0, tax=162.0, total=1062.0)))
    c.append(Case("clean-multi-line", K, "none", (),
                  base(amount=1500.0, tax=270.0, total=1770.0, items=[
                      {"product": "Bolts", "quantity": 100, "unit_price": 10.0, "amount": 1000.0},
                      {"product": "Nuts", "quantity": 100, "unit_price": 5.0, "amount": 500.0}])))
    c.append(Case("clean-small", K, "none", (), base(amount=50.0, tax=9.0, total=59.0,
                  items=[{"product": "Washer", "quantity": 10, "unit_price": 5.0, "amount": 50.0}])))
    c.append(Case("clean-other-vendor", K, "none", (), base(vendor="Gamma Industrial Corp", gstin="29AAGCB7383J1Z4")))
    c.append(Case("clean-slash-date", K, "none", (), base(date="10/03/2024")))
    c.append(Case("clean-at-high-value-limit", K, "none", (),
                  base(amount=100000.0, tax=0.0, total=100000.0,
                       items=[{"product": "Machine", "quantity": 1, "unit_price": 100000.0, "amount": 100000.0}]),
                  setup=[other("L1", 100000.0), other("L2", 100000.0), other("L3", 100000.0)]))
    c.append(Case("clean-within-rounding-tolerance", K, "none", (), base(total=1180.5)))
    c.append(Case("clean-normal-for-known-vendor", K, "none", (),
                  base(invoice_no="V-OK", amount=1050.0, tax=0.0, total=1050.0,
                       items=[{"product": "normal item", "quantity": 1, "unit_price": 1050.0, "amount": 1050.0}]), setup=hist))

    # ---- text group: synthetic OCR text -> real rule parser -> rules
    T = "text"
    c.append(Case("text-clean", "clean", "none", (), text=_text(), note="OCR text -> rule parser -> rules"))
    c.append(Case("text-total-mismatch", T, "total mismatch", ("TOTAL_MISMATCH",), text=_text(total="1000.00")))
    c.append(Case("text-future-date", T, "future date", ("FUTURE_DATE",),
                  text=_text(date=future_iso[8:10] + "/" + future_iso[5:7] + "/" + future_iso[:4])))
    c.append(Case("text-bad-gstin-checksum", T, "invalid GSTIN (checksum)", ("GSTIN_CHECKSUM_INVALID",), text=_text(gstin="27AAPFU0939F1ZW")))
    c.append(Case("text-missing-invoice-no", T, "missing field", ("MISSING_REQUIRED_FIELD",), text=_text(no="")))
    c.append(Case("text-duplicate", T, "duplicate", ("DUPLICATE_INVOICE",), text=_text(), setup=[_text()]))

    # ---- adversarial: NOT expected to be caught by the current rules
    A = "adversarial"
    c.append(Case("adv-duplicate-vendor-respelled", A, "duplicate (vendor name respelled)", ("DUPLICATE_INVOICE",),
                  base(invoice_no="INV-5555", date="2024-05-05", vendor="Acme Suppliez Pvt Ltd", amount=1000.0, tax=180.0, total=1180.0),
                  setup=[base()], note="exact/normalised vendor matching cannot link a respelled vendor"))
    c.append(Case("adv-wrong-gst-rate-consistent", A, "wrong GST rate (internally consistent)", ("TOTAL_MISMATCH",),
                  base(tax=280.0, total=1280.0), note="no rule checks the GST rate against HSN/SAC; arithmetic is consistent"))
    c.append(Case("adv-fake-gstin-valid-checksum", A, "fabricated GSTIN with a valid checksum", ("GSTIN_CHECKSUM_INVALID",),
                  base(gstin="07AAGFF2194N1Z1", vendor="Phantom Traders"), note="needs a live GST-registry lookup"))
    return c
