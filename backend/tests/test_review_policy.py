"""How a finance team really works: a correction fixes a *reading* error only, a wrong document is reissued by the
vendor, and approving over audit findings is an override that needs a written reason."""
import pytest

from audit_agent.workflow.review_state import CORRECTION_REASON, TransitionError, check_transition
from tests.factories import VALID_GSTIN, clean_invoice
from tests.test_api_basic import upload
from tests.test_review import correct, review

OTHER_GSTIN = "29AAGCB7383J1Z4"      # well-formed, different from VALID_GSTIN
UNKNOWN_GSTIN = "07AAGFF2194N1Z1"    # a third one the vendor has never used


def distinct(no, product, **kw):
    """An invoice whose line items differ, so only the intended rule can fire."""
    return clean_invoice(invoice_no=no, items=[{"product": product, "quantity": 1, "unit_price": 1000.0, "amount": 1000.0}], **kw)


def bad(no="B-1", **kw):
    return distinct(no, "widget", total=500.0, **kw)      # TOTAL_MISMATCH -> Warning


def detail(client, inv_id):
    return client.get(f"/api/invoices/{inv_id}").json()


# ------------------------------------------------------------------ 1. a correction is a reading fix only
def test_correction_without_the_confirmation_is_rejected_and_changes_nothing(client):
    inv = upload(client, bad()).json()
    r = correct(client, inv["id"], {"total": 1180}, confirmed=False)
    assert r.status_code == 422 and "original invoice document" in r.json()["detail"]
    after = detail(client, inv["id"])
    assert after["total"] == 500.0 and after["corrections_count"] == 0
    assert [e["action"] for e in after["events"]] == ["audited"]


def test_the_confirmation_must_be_the_boolean_true(client):
    inv = upload(client, bad()).json()
    r = client.post(f"/api/invoices/{inv['id']}/corrections",
                    json={"updates": {"total": 1180}, "note": "x", "reason": CORRECTION_REASON})   # tick left out
    assert r.status_code == 422


@pytest.mark.parametrize("reason", ["", "vendor_error", "wrong_gstin", "  "])
def test_only_the_misread_reason_is_accepted(client, reason):
    inv = upload(client, bad()).json()
    r = correct(client, inv["id"], {"total": 1180}, reason=reason)
    assert r.status_code == 422 and "reissued by the vendor" in r.json()["detail"]
    assert detail(client, inv["id"])["total"] == 500.0


def test_a_correction_needs_a_note(client):
    inv = upload(client, bad()).json()
    assert correct(client, inv["id"], {"total": 1180}, note="   ").status_code == 422


def test_audit_trail_keeps_reason_confirmation_old_and_new_values_and_the_reviewer(client):
    inv = upload(client, bad()).json()
    body = correct(client, inv["id"], {"total": 1180}, "OCR read 1180 as 500").json()
    ev = body["events"][-1]
    assert ev["action"] == "fields_corrected" and ev["actor"] == "priya" and ev["note"] == "OCR read 1180 as 500"
    d = ev["details"]
    assert d["reason"] == "OCR/extraction misread — matches original document"
    assert d["confirmed_against_original"] is True and d["reviewer"] == "priya"
    assert d["changed_fields"]["total"] == {"from": 500.0, "to": 1180.0}


# ------------------------------------------------------------------ 1b. GSTIN history cannot be edited away
def _vendor_with_history_then_changed_gstin(client):
    upload(client, distinct("H-1", "alpha"))                                       # vendor's known GSTIN: VALID_GSTIN
    return upload(client, distinct("H-2", "beta", gstin=OTHER_GSTIN, date="2024-02-20")).json()       # now presents another one


def test_a_changed_gstin_is_flagged_in_the_first_place(client):
    assert "VENDOR_GSTIN_CHANGED" in _vendor_with_history_then_changed_gstin(client)["rules_fired"]


def test_correcting_the_gstin_to_an_unknown_one_still_flags_vendor_gstin_changed(client):
    inv = _vendor_with_history_then_changed_gstin(client)
    body = correct(client, inv["id"], {"gstin": UNKNOWN_GSTIN}).json()
    assert "VENDOR_GSTIN_CHANGED" in body["rules_fired"]
    assert body["review_status"] == "awaiting_review"                               # still needs a human


def test_correcting_the_gstin_to_one_in_the_vendors_history_clears_the_finding(client):
    inv = _vendor_with_history_then_changed_gstin(client)
    body = correct(client, inv["id"], {"gstin": VALID_GSTIN}).json()
    assert "VENDOR_GSTIN_CHANGED" not in body["rules_fired"] and body["audit_status"] == "passed"


def test_renaming_the_vendor_does_not_dodge_the_gstin_check(client):
    inv = _vendor_with_history_then_changed_gstin(client)
    body = correct(client, inv["id"], {"vendor": "A Brand New Vendor Ltd", "gstin": UNKNOWN_GSTIN}).json()
    assert "VENDOR_GSTIN_CHANGED" in body["rules_fired"]


# ------------------------------------------------------------------ 2a. request correction = ask the vendor
def test_request_correction_leaves_the_queue_but_stays_visible_with_its_status(client):
    inv = upload(client, bad()).json()
    assert review(client, inv["id"], "request_correction", "").status_code == 422        # note required
    r = review(client, inv["id"], "request_correction", "Total on the document is wrong: reissue with 1,180")
    assert r.status_code == 200 and r.json()["review_status"] == "correction_requested"
    assert r.json()["events"][-1]["note"].startswith("Total on the document is wrong")
    assert client.get("/api/review-queue").json()["total"] == 0
    listed = {i["id"]: i for i in client.get("/api/invoices").json()["items"]}
    assert listed[inv["id"]]["review_status"] == "correction_requested"
    assert any(e["action"] == "correction_requested" for e in client.get("/api/history").json()["items"])


def test_a_correction_requested_invoice_cannot_be_approved_only_rejected_or_reissued(client):
    inv = upload(client, bad()).json()
    review(client, inv["id"], "request_correction", "reissue please")
    assert review(client, inv["id"], "approve", "just let it through").status_code == 409
    assert review(client, inv["id"], "reject", "vendor never replied").json()["review_status"] == "rejected"


# ------------------------------------------------------------------ 2b. the vendor's reissue
def _correction_requested(client, no="R-1", **kw):
    inv = upload(client, bad(no, **kw)).json()
    review(client, inv["id"], "request_correction", "Total is wrong, please reissue")
    return inv


def test_a_reissue_is_linked_audited_fresh_and_the_old_one_is_superseded(client):
    old = _correction_requested(client)
    new = upload(client, distinct("R-1", "widget", total=1180.0)).json()                  # corrected document, same number
    assert new["audit_status"] == "passed" and new["id"] != old["id"]                     # audited fresh, on its own merits
    assert new["reissue_of"] == old["id"]
    assert new["reissue_of_invoice"] == {"id": old["id"], "invoice_no": "R-1", "review_status": "superseded"}
    old_after = detail(client, old["id"])
    assert old_after["review_status"] == "superseded" and old_after["superseded_by"] == new["id"]
    assert old_after["superseded_by_invoice"]["id"] == new["id"]
    # the audit trail says so on both
    assert [e["action"] for e in old_after["events"]] == ["audited", "correction_requested", "superseded"]
    assert old_after["events"][-1]["details"]["superseded_by"] == new["id"]
    new_events = detail(client, new["id"])["events"]
    assert [e["action"] for e in new_events] == ["audited", "reissue_linked"]
    assert new_events[-1]["details"]["reissue_of"] == old["id"] and "R-1" in new_events[-1]["note"]
    assert old_after["event_chain"]["valid"] and detail(client, new["id"])["event_chain"]["valid"]


def test_a_legitimate_reissue_is_not_flagged_as_a_duplicate(client):
    _correction_requested(client)
    new = upload(client, distinct("R-1", "widget", total=1180.0)).json()
    assert "DUPLICATE_INVOICE" not in new["rules_fired"] and new["duplicate_of"] is None


def test_even_a_reissue_that_changes_the_number_details_is_not_a_duplicate_of_the_old_copy(client):
    _correction_requested(client)
    new = upload(client, distinct("r-1 ", "widget", total=1180.0, date="2024-02-01")).json()   # number differs only in case/space
    assert new["reissue_of"] and "DUPLICATE_INVOICE" not in new["rules_fired"]


def test_the_same_document_uploaded_again_without_a_correction_request_is_still_a_duplicate(client):
    upload(client, bad("R-1"))                                    # waiting for review, NOT correction-requested
    again = upload(client, distinct("R-1", "widget", total=1180.0)).json()
    assert "DUPLICATE_INVOICE" in again["rules_fired"] and again["reissue_of"] is None


def test_same_number_from_a_different_vendor_is_not_a_reissue(client):
    old = _correction_requested(client)
    other = upload(client, distinct("R-1", "widget", total=1180.0, vendor="Someone Else Ltd")).json()
    assert other["reissue_of"] is None
    assert detail(client, old["id"])["review_status"] == "correction_requested"


def test_a_third_copy_is_still_caught_after_the_reissue(client):
    _correction_requested(client)
    upload(client, distinct("R-1", "widget", total=1180.0))
    third = upload(client, distinct("R-1", "widget", total=1180.0)).json()
    assert "DUPLICATE_INVOICE" in third["rules_fired"]            # a plain duplicate of the live reissue


def test_a_second_reissue_chain_works(client):
    first = _correction_requested(client)
    second = upload(client, distinct("R-1", "widget", total=900.0)).json()             # vendor reissued, still wrong
    assert second["reissue_of"] == first["id"]
    review(client, second["id"], "request_correction", "still wrong")
    third = upload(client, distinct("R-1", "widget", total=1180.0)).json()
    assert third["reissue_of"] == second["id"] and "DUPLICATE_INVOICE" not in third["rules_fired"]
    assert detail(client, second["id"])["review_status"] == "superseded"
    assert detail(client, first["id"])["review_status"] == "superseded"


def test_superseded_invoices_are_not_counted_in_the_vendor_spend(client):
    _correction_requested(client)                                  # 500 wrong
    upload(client, distinct("R-1", "widget", total=1180.0))
    vendor = client.get("/api/vendors").json()["items"][0]
    assert vendor["invoice_count"] == 1 and vendor["total_spend"] == 1180.0


# ------------------------------------------------------------------ 3. approve anyway = override with a reason
@pytest.mark.parametrize("make", [lambda: bad("W-1"), lambda: bad("F-1", date="2999-01-01", gstin="BAD")])
def test_approving_a_warning_or_failed_invoice_without_a_reason_is_rejected(client, make):
    inv = upload(client, make()).json()
    assert inv["audit_status"] in ("warning", "failed")
    for note in ("", "   "):
        r = review(client, inv["id"], "approve", note)
        assert r.status_code == 422 and "written reason" in r.json()["detail"]
    assert detail(client, inv["id"])["review_status"] == "awaiting_review"


def test_the_override_reason_is_recorded_in_the_audit_trail(client):
    inv = upload(client, bad("W-2")).json()
    body = review(client, inv["id"], "approve", "Vendor confirmed by phone; credit note follows").json()
    ev = body["events"][-1]
    assert body["review_status"] == "approved" and body["audit_status"] == "warning"      # the verdict is not rewritten
    assert ev["note"] == "Vendor confirmed by phone; credit note follows" and ev["actor"] == "priya"
    assert ev["details"]["override"] is True and ev["details"]["override_reason"] == ev["note"]


def test_a_passed_invoice_needs_no_review_and_no_reason(client):
    inv = upload(client, clean_invoice(invoice_no="OK-1")).json()
    assert inv["review_status"] == "auto_passed" and inv["audit_status"] == "passed"
    assert client.get("/api/review-queue").json()["total"] == 0                            # nothing to approve


# ------------------------------------------------------------------ state machine, directly
def test_state_machine_rules():
    with pytest.raises(TransitionError) as e:
        check_transition("awaiting_review", "approve", audit_status="warning", note=" ")
    assert e.value.status == 422
    check_transition("awaiting_review", "approve", audit_status="warning", note="checked")
    with pytest.raises(TransitionError):
        check_transition("awaiting_review", "correct", audit_status="warning", note="x", reason=CORRECTION_REASON)
    with pytest.raises(TransitionError):
        check_transition("superseded", "reject", audit_status="warning", note="x")
    with pytest.raises(TransitionError):
        check_transition("correction_requested", "approve", audit_status="warning", note="x")
