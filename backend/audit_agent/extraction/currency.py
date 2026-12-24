"""Invoice currency: detected from the document text by plain pattern counting, never by the LLM.

INR is the default whenever the text is unclear, so every invoice stored before currencies existed
(and every sample) keeps meaning rupees. A foreign currency is chosen only when its signals clearly
outnumber the rupee signals.
"""
from __future__ import annotations

import re

DEFAULT_CURRENCY = "INR"
SUPPORTED = ("INR", "USD", "EUR", "GBP")
SYMBOLS = {"INR": "₹", "USD": "$", "EUR": "€", "GBP": "£"}

_SIGNALS = {
    "INR": re.compile(r"₹|\brs\.?(?=\s*\d)|\binr\b|\brupees?\b", re.I),
    "USD": re.compile(r"(?<![A-Za-z])(?:US|U\.S\.)?\$\s?\d|\busd\b|\bus\s?dollars?\b", re.I),
    "EUR": re.compile(r"€|\beur\b|\beuros?\b", re.I),
    "GBP": re.compile(r"£|\bgbp\b|\bpounds?\s+sterling\b", re.I),
}


def normalise_currency(value: object) -> str | None:
    """A supported ISO code for a symbol or code the extractor returned, else None."""
    text = str(value or "").strip().upper()
    if not text:
        return None
    for code, symbol in SYMBOLS.items():
        if text in (code, symbol):
            return code
    return {"RS": "INR", "RS.": "INR", "US$": "USD", "DOLLAR": "USD", "DOLLARS": "USD", "EURO": "EUR"}.get(text)


def detect_currency(text: object) -> str | None:
    """The currency the text clearly uses, or None when it is unclear (the caller then defaults to INR)."""
    text = str(text or "")
    counts = {code: len(rx.findall(text)) for code, rx in _SIGNALS.items()}
    best = max(counts, key=counts.__getitem__)
    if counts[best] == 0:
        return None
    others = [n for code, n in counts.items() if code != best]
    return best if counts[best] > max(others) else None


def resolve_currency(extracted_value: object, raw_text: object) -> str:
    """Text evidence wins; the extractor's own field is the tie-break; INR otherwise."""
    return detect_currency(raw_text) or normalise_currency(extracted_value) or DEFAULT_CURRENCY


def currency_of(doc: dict) -> str:
    """Currency of a stored invoice; documents saved before this field existed are rupees."""
    return normalise_currency(doc.get("currency")) or DEFAULT_CURRENCY


def is_foreign(doc: dict) -> bool:
    return currency_of(doc) != DEFAULT_CURRENCY
