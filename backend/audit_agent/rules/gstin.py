"""GSTIN validation: structure + the mod-36 checksum digit.

A GSTIN is 15 characters: 2-digit state code, 10-character PAN, 1 entity number, the letter 'Z',
and a final check character. The check character is computed from the first 14 characters with
the algorithm below (documented by GSTN); a typo in any of the first 14 characters changes it.
"""
from __future__ import annotations

import re

GSTIN_PATTERN = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
_CHARSET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def check_character(first14: str) -> str:
    """Compute the 15th (check) character for the first 14 characters of a GSTIN."""
    total = 0
    for index, char in enumerate(first14):
        product = _CHARSET.index(char) * (1 if index % 2 == 0 else 2)
        total += product // 36 + product % 36
    return _CHARSET[(36 - total % 36) % 36]


def validate_gstin(gstin: str) -> str:
    """Return 'ok', 'format' (structure wrong) or 'checksum' (structure fine, check digit wrong)."""
    value = (gstin or "").strip().upper()
    if not GSTIN_PATTERN.match(value):
        return "format"
    return "ok" if check_character(value[:14]) == value[14] else "checksum"
