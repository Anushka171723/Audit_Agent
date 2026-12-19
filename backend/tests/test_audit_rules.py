"""Characterisation tests for the existing deterministic audit rules.

These pin down the behaviour of audit.py *before* any refactor.
"""
from datetime import date, timedelta

import pytest

from audit_agent.rules.audit import (
    HIGH_AMOUNT_LIMIT,
    TOTAL_TOLERANCE,
    audit_invoice,
    calculate_risk_score,
    status_from_score,
)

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
        "amount": 1000.0,
        "discount": 0.0,
        "tax": 180.0,
        "total": 1180.0,
        "ocr_quality": "good",
        "items": [{"product": "Widget", "quantity": 10, "unit_price": 100.0, "amount": 1000.0}],
        "audit_flags": [],
    }
    invoice.update(overrides)
    return invoice


def fields(result: dict) -> set[str]:
    return {issue["field"] for issue in result["issues"]}


def issue_for(result: dict, field: str) -> dict:
    return next(i for i in result["issues"] if i["field"] == field)


# ---------------------------------------------------------------- clean
def test_clean_invoice_passes_with_perfect_score():
    result = audit_invoice(clean_invoice())
    assert result["status"] == "passed"
    assert result["risk_score"] == 100
    assert result["issue_count"] == 0
    assert result["issues"] == []


# ---------------------------------------------------------------- GSTIN (format only today)
# NOTE: "29ABCDE1234F1Z5" used to be listed here as valid. It is well-formed but its check
# character is wrong (should be W), so since the checksum upgrade it is correctly rejected; see
# tests/test_gstin.py. Replaced with a GSTIN whose checksum is valid.
@pytest.mark.parametrize("gstin", [VALID_GSTIN, "29AAGCB7383J1Z4", "  27aapfu0939f1zv  "])
def test_well_formed_gstin_is_accepted(gstin):
    assert "gstin" not in fields(audit_invoice(clean_invoice(gstin=gstin)))


@pytest.mark.parametrize(
    "gstin",
    [
        "27AAPFU0939F1Z",      # too short
        "27AAPFU0939F1ZVV",    # too long
        "AAAAAAAAAAAAAAA",     # no digits where required
        "27AAPFU0939F1XV",     # 14th char must be Z
        "27AAPFU0939F0ZV",     # 13th char cannot be 0
        "27AAPF10939F1ZV",     # PAN letters section has a digit
    ],
)
def test_malformed_gstin_is_flagged_high(gstin):
    result = audit_invoice(clean_invoice(gstin=gstin))
    issue = issue_for(result, "gstin")
    assert issue["message"] == "GSTIN format is invalid"
    assert issue["severity"] == "high"
    assert result["status"] == "warning"  # 100 - 25 = 75


def test_missing_gstin_is_a_medium_issue():
    result = audit_invoice(clean_invoice(gstin=""))
    assert issue_for(result, "gstin")["severity"] == "medium"
    assert result["risk_score"] == 90
    assert result["status"] == "warning"  # any issue blocks "passed"


# ---------------------------------------------------------------- dates
def test_future_date_is_high_severity_and_critical():
    future = (date.today() + timedelta(days=5)).isoformat()
    result = audit_invoice(clean_invoice(date=future))
    issue = issue_for(result, "date")
    assert issue["message"] == "Future invoice date detected"
    assert issue["severity"] == "high"
    assert result["status"] == "warning"  # critical + score 75


def test_today_is_not_a_future_date():
    result = audit_invoice(clean_invoice(date=date.today().strftime("%d/%m/%Y")))
    assert "date" not in fields(result)


def test_past_date_formats_are_understood():
    for text in ["15/01/2024", "15-01-2024", "15 Jan 2024", "January 15, 2024"]:
        assert "date" not in fields(audit_invoice(clean_invoice(date=text)))


def test_unparseable_date_is_not_flagged_as_future():
    assert "date" not in fields(audit_invoice(clean_invoice(date="sometime soon")))


def test_missing_date_is_high_and_critical():
    result = audit_invoice(clean_invoice(date=""))
    assert issue_for(result, "date")["severity"] == "high"
    assert result["status"] == "warning"


# ---------------------------------------------------------------- reconciliation
def test_total_mismatch_is_flagged_high():
    result = audit_invoice(clean_invoice(total=1000.0))  # forgot the tax
    issue = issue_for(result, "total_mismatch")
    assert issue["severity"] == "high"
    assert "expected 1180.00" in issue["message"]
    assert "found 1000.00" in issue["message"]
    assert result["debugging_info"]["difference"] == 180.0


def test_total_within_tolerance_is_accepted():
    boundary = 1180.0 + TOTAL_TOLERANCE
    assert "total_mismatch" not in fields(audit_invoice(clean_invoice(total=boundary)))


def test_total_just_outside_tolerance_is_flagged():
    assert "total_mismatch" in fields(audit_invoice(clean_invoice(total=1180.0 + TOTAL_TOLERANCE + 0.01)))


def test_discount_is_applied_before_tax():
    # taxable = 1000 - 100 = 900 ; total = 900 + 162
    invoice = clean_invoice(discount=100.0, tax=162.0, total=1062.0)
    assert "total_mismatch" not in fields(audit_invoice(invoice))


def test_line_item_subtotal_must_match_amount():
    invoice = clean_invoice(
        items=[{"product": "Widget", "quantity": 5, "unit_price": 100.0, "amount": 500.0}]
    )
    result = audit_invoice(invoice)
    issue = issue_for(result, "items")
    assert issue["severity"] == "medium"
    assert "does not match stored amount" in issue["message"]


def test_non_positive_amounts_are_flagged():
    result = audit_invoice(clean_invoice(amount=0, total=0, tax=0, items=[]))
    by_message = {i["message"]: i["severity"] for i in result["issues"]}
    assert by_message["Amount should be greater than zero"] == "high"
    assert by_message["Total should be greater than zero"] == "high"
    # de-duplicated: the specific finding replaces the generic "amount is missing" for the same field
    assert "amount is missing" not in by_message and "total is missing" not in by_message


# ---------------------------------------------------------------- high value
def test_amount_at_limit_is_not_high_value():
    invoice = clean_invoice(amount=HIGH_AMOUNT_LIMIT, tax=0, total=HIGH_AMOUNT_LIMIT, items=[])
    assert "high_value" not in fields(audit_invoice(invoice))


def test_amount_above_limit_is_high_value_medium():
    amount = HIGH_AMOUNT_LIMIT + 1
    result = audit_invoice(clean_invoice(amount=amount, tax=0, total=amount, items=[]))
    assert issue_for(result, "high_value")["severity"] == "medium"
    assert result["status"] == "warning"


# ---------------------------------------------------------------- required fields / flags
def test_missing_invoice_number_and_vendor_are_high():
    result = audit_invoice(clean_invoice(invoice_no="", vendor=""))
    assert issue_for(result, "invoice_no")["severity"] == "high"
    assert issue_for(result, "vendor")["severity"] == "high"
    assert result["risk_score"] == 50
    assert result["status"] == "failed"


def test_poor_ocr_is_medium():
    result = audit_invoice(clean_invoice(ocr_quality="poor"))
    assert issue_for(result, "ocr_quality")["severity"] == "medium"


def test_duplicate_candidate_flag_becomes_critical_high_issue():
    result = audit_invoice(clean_invoice(audit_flags=["duplicate_candidate"]))
    issue = issue_for(result, "duplicate")
    assert issue["message"] == "Duplicate candidate detected"
    assert issue["severity"] == "high"
    assert result["status"] == "warning"


def test_duplicate_flag_with_other_problems_fails():
    result = audit_invoice(
        clean_invoice(audit_flags=["duplicate_candidate"], total=1000.0)  # 100 - 25 - 25 = 50
    )
    assert result["risk_score"] == 50
    assert result["status"] == "failed"


def test_unknown_flags_and_non_list_flags_are_ignored():
    assert audit_invoice(clean_invoice(audit_flags=["nonsense"]))["issue_count"] == 0
    assert audit_invoice(clean_invoice(audit_flags="duplicate_candidate"))["issue_count"] == 0


def test_issues_are_deduplicated_by_field_and_message():
    result = audit_invoice(clean_invoice(ocr_quality="poor", audit_flags=["poor_ocr"]))
    assert [i["field"] for i in result["issues"]].count("ocr_quality") == 1


# ---------------------------------------------------------------- risk score
def test_empty_issue_list_scores_100():
    assert calculate_risk_score([]) == 100


@pytest.mark.parametrize(
    "severities, expected",
    [
        (["low"], 95),
        (["medium"], 90),
        (["high"], 75),
        (["high", "high", "high"], 25),
        (["high"] * 4, 0),
        (["high"] * 5, 0),  # floor at zero
        (["bogus"], 95),    # unknown severity falls back to 5
    ],
)
def test_risk_score_penalties(severities, expected):
    assert calculate_risk_score([{"severity": s} for s in severities]) == expected


# ---------------------------------------------------------------- status boundaries
@pytest.mark.parametrize(
    "score, kwargs, expected",
    [
        (100, {}, "passed"),
        (90, {}, "passed"),
        (89, {}, "warning"),
        (70, {}, "warning"),
        (69, {}, "failed"),
        (0, {}, "failed"),
        (95, {"issue_count": 1}, "warning"),   # any issue blocks passed
        (90, {"issue_count": 1}, "warning"),
        (95, {"force_warning": True}, "warning"),
        (100, {"critical_issues": True}, "warning"),  # critical never passes
        (70, {"critical_issues": True}, "warning"),
        (69, {"critical_issues": True}, "failed"),
    ],
)
def test_status_from_score_boundaries(score, kwargs, expected):
    assert status_from_score(score, **kwargs) == expected
