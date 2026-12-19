"""One problem, one finding: overlapping rules must not double-count or double-deduct."""
from audit_agent.rules.audit import ISSUE_PENALTIES, audit_invoice, dedupe_issues
from tests.factories import clean_invoice, future_date


def rules(result):
    return [(i["rule"], i["field"]) for i in result["issues"]]


def test_missing_gstin_gives_exactly_one_gstin_finding():
    r = audit_invoice(clean_invoice(gstin="", audit_flags=["missing_gstin"]))
    assert [i for i in r["issues"] if i["field"] == "gstin"] == [
        {"field": "gstin", "message": "GSTIN is missing", "severity": "medium", "rule": "GSTIN_MISSING"}]
    assert r["risk_score"] == 100 - ISSUE_PENALTIES["medium"]


def test_missing_gstin_without_extraction_flag_is_still_one_finding():
    r = audit_invoice(clean_invoice(gstin=""))
    assert rules(r) == [("GSTIN_MISSING", "gstin")]


def test_missing_total_does_not_also_say_not_positive_twice():
    r = audit_invoice(clean_invoice(total=0))
    assert [x for x in rules(r) if x[1] == "total"] == [("TOTAL_NOT_POSITIVE", "total")]


def test_missing_amount_gives_one_amount_finding():
    r = audit_invoice(clean_invoice(amount=0))
    assert [x for x in rules(r) if x[1] == "amount"] == [("AMOUNT_NOT_POSITIVE", "amount")]


def test_future_date_flag_and_date_check_give_one_finding():
    r = audit_invoice(clean_invoice(date=future_date(), audit_flags=["future_date"]))
    assert rules(r).count(("FUTURE_DATE", "date")) == 1


def test_poor_ocr_flag_and_quality_field_give_one_finding():
    r = audit_invoice(clean_invoice(ocr_quality="poor", audit_flags=["poor_ocr"]))
    assert rules(r).count(("POOR_OCR", "ocr_quality")) == 1


def test_duplicate_flag_and_context_finding_give_one_finding_and_keep_the_detailed_one():
    extra = [{"field": "invoice_no", "message": "Duplicate of INV-9 (same number)", "severity": "high",
              "rule": "DUPLICATE_INVOICE"}]
    r = audit_invoice(clean_invoice(audit_flags=["duplicate_candidate"]), extra_issues=extra)
    dups = [i for i in r["issues"] if i["rule"] == "DUPLICATE_INVOICE"]
    assert len(dups) == 1 and dups[0]["message"].startswith("Duplicate of INV-9")


def test_a_missing_field_with_no_specific_rule_still_reports():
    r = audit_invoice(clean_invoice(customer_name=""))
    assert ("MISSING_REQUIRED_FIELD", "customer_name") in rules(r)


def test_distinct_problems_are_all_kept_and_each_deducted_once():
    r = audit_invoice(clean_invoice(gstin="", customer_name="", audit_flags=["missing_gstin"]))
    assert len(r["issues"]) == 2 and r["risk_score"] == 100 - 2 * ISSUE_PENALTIES["medium"]


def test_dedupe_is_idempotent():
    r = audit_invoice(clean_invoice(gstin="", audit_flags=["missing_gstin"]))
    assert dedupe_issues(r["issues"]) == r["issues"]
