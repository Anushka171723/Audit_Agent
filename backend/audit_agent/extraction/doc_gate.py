"""Document-type gate: does this text look like an invoice at all?

Deterministic signal count, no LLM. It runs after OCR / text-layer extraction and before any audit
rule, so a non-invoice (a problem list, a CV, a poem) is rejected instead of being audited into a
meaningless "Failed, score 0" record.

An invoice is *rejected* only when it has almost none of the usual signals. A real invoice with
missing fields has enough of them to pass, and the audit rules then explain the gaps.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

GSTIN_RE = re.compile(r"\b\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]\b")

# name -> (pattern, strong, plain-language description of what is missing)
SIGNALS: dict[str, tuple[re.Pattern, bool, str]] = {
    "invoice_word": (re.compile(r"\b(tax\s+invoice|invoice|bill\s+of\s+supply|proforma|receipt|bill)\b", re.I), True,
                     'the word "invoice" or "bill"'),
    "invoice_number": (re.compile(r"\b(invoice|inv|bill)\s*(no\.?|number|num|#)|\binv[-\s]?\d", re.I), True,
                       "an invoice number"),
    "gstin": (GSTIN_RE, True, "a GSTIN"),
    "seller": (re.compile(r"\b(seller|vendor|supplier|sold\s+by|bill\s+from|billed\s+by|m/s|pvt\.?\s*ltd|"
                          r"private\s+limited|llp)\b", re.I), False, "a seller / vendor"),
    "buyer": (re.compile(r"\b(bill\s+to|billed\s+to|ship\s+to|buyer|customer|consignee)\b", re.I), False,
              "a customer / bill-to party"),
    "total": (re.compile(r"\b(grand\s+total|total\s+amount|amount\s+(due|payable)|net\s+(payable|amount)|"
                         r"balance\s+due|sub\s*-?\s*total|total)\b", re.I), False, "a total or amount due"),
    "tax": (re.compile(r"\b(gst|cgst|sgst|igst|vat|hsn|sac)\b|\btax\b", re.I), False, "tax / GST"),
    "date": (re.compile(r"\b(invoice\s+date|bill\s+date|date\s+of\s+issue|due\s+date|dated|date)\b", re.I), False,
             "a date"),
    "currency": (re.compile(r"(₹|\brs\.?\s*\d|\binr\b|\busd\b|\$\s*\d)", re.I), False, "a currency amount"),
}

MIN_SIGNALS = 3          # distinct signals needed on their own...
MIN_WITH_STRONG = 2      # ...or this many when at least one is a strong invoice marker
MIN_TEXT_CHARS = 20


@dataclass
class GateResult:
    is_invoice: bool
    found: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    message: str = ""

    def as_dict(self) -> dict:
        return {"is_invoice": self.is_invoice, "found": self.found, "missing": self.missing, "message": self.message}


def check_document(text: str | None) -> GateResult:
    text = text or ""
    if len(text.strip()) < MIN_TEXT_CHARS:
        return GateResult(False, [], [d for _, _, d in SIGNALS.values()],
                          "This doesn't look like an invoice: no readable text was found in the file. "
                          "If it is a scan, check that it is sharp and upright.")
    found, missing, strong = [], [], 0
    for name, (pattern, is_strong, description) in SIGNALS.items():
        if pattern.search(text):
            found.append(name)
            strong += is_strong
        else:
            missing.append(description)
    enough = len(found) >= MIN_SIGNALS or (strong >= 1 and len(found) >= MIN_WITH_STRONG)
    if enough:
        return GateResult(True, found, missing)
    shown = ", ".join(missing[:5])
    return GateResult(False, found, missing,
                      f"This doesn't look like an invoice. It is missing things an invoice normally has, "
                      f"such as {shown}. Upload an invoice or bill.")


class NotAnInvoice(ValueError):
    """Raised at upload when the gate rejects the document. Nothing is saved."""

    def __init__(self, result: GateResult):
        super().__init__(result.message)
        self.result = result
