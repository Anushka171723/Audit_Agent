import json

import pytest

from audit_agent.repository import Repository, compute_event_hash
from audit_agent.workflow.review_state import TransitionError, check_transition
from tests.factories import clean_invoice, future_date, raw_text_for
from tests.test_api_basic import upload


def bad_invoice(**kw):
    return clean_invoice(total=500.0, **kw)  # TOTAL_MISMATCH -> warning


def review(client, inv_id, action, note="", **kw):
    return client.post(f"/api/invoices/{inv_id}/review", json={"action": action, "note": note, **kw})


def correct(client, inv_id, updates, note="OCR misread; matches the original", **kw):
    """A field correction the way the form sends it: the one allowed reason plus the confirmation."""
    body = {"updates": updates, "note": note, "reason": "extraction_misread", "confirmed": True, **kw}
    return client.post(f"/api/invoices/{inv_id}/corrections", json=body)


# ------------------------------------------------------------------ queue
def test_review_queue_holds_only_unreviewed_warning_and_failed(client):
    upload(client, clean_invoice(invoice_no="OK"))
    w = upload(client, bad_invoice(invoice_no="W")).json()
    q = client.get("/api/review-queue").json()
    assert [i["invoice_no"] for i in q["items"]] == ["W"] and q["total"] == 1
    assert w["review_status"] == "awaiting_review"


def test_approve_moves_out_of_queue_and_records_event(client):
    inv = upload(client, bad_invoice()).json()
    r = review(client, inv["id"], "approve", "Verified with PO #55", reviewer="priya")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["review_status"] == "approved"
    assert body["audit_status"] == "warning"  # the audit verdict itself is not rewritten
    ev = body["events"][-1]
    assert (ev["action"], ev["actor"], ev["previous_status"], ev["new_status"], ev["note"]) == \
           ("approved", "priya", "awaiting_review", "approved", "Verified with PO #55")
    assert ev["timestamp"]
    assert client.get("/api/review-queue").json()["total"] == 0


def test_reject_and_request_correction_require_a_note(client):
    inv = upload(client, bad_invoice()).json()
    assert review(client, inv["id"], "reject").status_code == 422
    assert review(client, inv["id"], "request_correction", "   ").status_code == 422
    r = review(client, inv["id"], "request_correction", "Total looks wrong, please re-check")
    assert r.json()["review_status"] == "correction_requested"
    # it now waits for the vendor: out of the review queue, but still in the invoice list with that status
    assert client.get("/api/review-queue").json()["total"] == 0
    assert client.get(f"/api/invoices/{inv['id']}").json()["review_status"] == "correction_requested"
    assert any(i["id"] == inv["id"] and i["review_status"] == "correction_requested"
               for i in client.get("/api/invoices").json()["items"])


def test_approving_a_failed_invoice_needs_a_note(client):
    inv = upload(client, bad_invoice(date=future_date(), gstin="BAD")).json()
    assert inv["audit_status"] == "failed"
    assert review(client, inv["id"], "approve").status_code == 422
    assert review(client, inv["id"], "approve", "override: confirmed by vendor call").status_code == 200


def test_illegal_transitions_are_409(client):
    passed = upload(client, clean_invoice(invoice_no="P")).json()
    assert review(client, passed["id"], "approve").status_code == 409  # nothing to review
    inv = upload(client, bad_invoice(invoice_no="Q")).json()
    review(client, inv["id"], "reject", "bogus invoice")
    assert review(client, inv["id"], "approve", "changed my mind").status_code == 409  # terminal
    assert review(client, "missing", "approve").status_code == 404


def test_unknown_action_rejected_by_schema(client):
    inv = upload(client, bad_invoice()).json()
    assert review(client, inv["id"], "delete").status_code == 422


def test_reviewer_is_the_session_user_and_client_sent_names_are_ignored(client):
    # Before accounts existed the name came from the X-Reviewer header / body. Now only the session counts.
    inv = upload(client, bad_invoice()).json()
    r = client.post(f"/api/invoices/{inv['id']}/review",
                    json={"action": "approve", "reviewer": "mallory", "note": "checked against the PO"},
                    headers={"X-Reviewer": "sam"})
    assert r.status_code == 200
    assert r.json()["events"][-1]["actor"] == "priya"


# ------------------------------------------------------------------ audit trail
def test_timeline_is_ordered_and_chain_verifies(client):
    inv = upload(client, bad_invoice()).json()
    review(client, inv["id"], "request_correction", "fix the total")
    correct(client, inv["id"], {"total": 1180}, "fixed")
    detail = client.get(f"/api/invoices/{inv['id']}").json()
    assert [e["action"] for e in detail["events"]] == ["audited", "correction_requested", "fields_corrected"]
    assert [e["seq"] for e in detail["events"]] == [1, 2, 3]
    assert detail["event_chain"] == {"valid": True, "broken_at_seq": None}


def test_tampering_with_stored_history_is_detected(container, client):
    inv = upload(client, bad_invoice()).json()
    review(client, inv["id"], "approve", "ok")
    repo: Repository = container.repo
    assert repo.verify_event_chain(inv["id"])["valid"]
    repo.events.update_one({"invoice_id": inv["id"], "seq": 1}, {"$set": {"actor": "mallory"}})
    assert repo.verify_event_chain(inv["id"]) == {"valid": False, "broken_at_seq": 1}


def test_repository_exposes_no_way_to_change_or_delete_events():
    public = {n for n in dir(Repository) if not n.startswith("_")}
    assert not {n for n in public if "event" in n and any(v in n for v in ("update", "delete", "remove", "edit"))}


def test_history_endpoint_shows_review_actions(client):
    inv = upload(client, bad_invoice()).json()
    review(client, inv["id"], "approve", "ok", reviewer="priya")
    actions = [(e["action"], e["actor"]) for e in client.get("/api/history").json()["items"]]
    assert ("approved", "priya") in actions and ("audited", "priya") in actions
    only = client.get("/api/history?action=approved").json()
    assert only["total"] == 1


# ------------------------------------------------------------------ corrections
def test_correction_reruns_checks_and_records_before_after(client):
    inv = upload(client, bad_invoice()).json()
    assert "TOTAL_MISMATCH" in inv["rules_fired"]
    r = correct(client, inv["id"], {"total": "1180"}, "OCR dropped a digit", reviewer="priya")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["total"] == 1180.0
    assert body["audit_status"] == "passed" and body["review_status"] == "auto_passed"
    assert "TOTAL_MISMATCH" not in body["rules_fired"]
    assert body["corrections_count"] == 1
    ev = body["events"][-1]
    assert ev["action"] == "fields_corrected" and ev["actor"] == "priya"
    d = ev["details"]
    assert d["changed_fields"]["total"] == {"from": 500.0, "to": 1180.0}
    assert (d["audit_status_before"], d["audit_status_after"]) == ("warning", "passed")
    assert d["checks_rerun"] is True and body["extraction"]["field_evidence"]["total"]["grounding"] == "manual"
    # the original extraction is preserved
    assert body["original_extracted"]["total"] == 500.0


def test_correction_can_still_leave_problems_and_stays_in_queue(client):
    inv = upload(client, bad_invoice()).json()
    body = correct(client, inv["id"], {"gstin": "NOT-A-GSTIN"}).json()
    assert body["audit_status"] in {"warning", "failed"} and body["review_status"] == "awaiting_review"
    assert {"TOTAL_MISMATCH", "GSTIN_FORMAT_INVALID"} <= set(body["rules_fired"])


def test_correction_clears_stale_derived_flags(client):
    inv = upload(client, bad_invoice(date=future_date(), gstin="")).json()
    assert {"FUTURE_DATE", "GSTIN_MISSING"} <= set(inv["rules_fired"])
    body = correct(client, inv["id"], {"date": "2024-01-15", "gstin": "27AAPFU0939F1ZV", "total": 1180}).json()
    assert body["audit_status"] == "passed", body["issues"]


@pytest.mark.parametrize("updates, status", [
    ({}, 422), ({"vendor_secret": "x"}, 422), ({"total": "abc"}, 422), ({"items": "nope"}, 422),
    ({"total": 500}, 422),  # identical to current value
])
def test_invalid_corrections_are_rejected(client, updates, status):
    inv = upload(client, bad_invoice()).json()
    assert correct(client, inv["id"], updates).status_code == status


def test_cannot_correct_terminal_invoice(client):
    inv = upload(client, bad_invoice()).json()
    review(client, inv["id"], "reject", "junk")
    assert correct(client, inv["id"], {"total": 1180}).status_code == 409


def test_correction_does_not_flag_the_invoice_as_its_own_duplicate(client):
    inv = upload(client, bad_invoice()).json()
    body = correct(client, inv["id"], {"total": 1180}).json()
    assert "DUPLICATE_INVOICE" not in body["rules_fired"]


def test_rejected_invoice_is_not_a_duplicate_target(client):
    first = upload(client, bad_invoice()).json()
    review(client, first["id"], "reject", "wrong document")
    again = upload(client, clean_invoice()).json()
    assert "DUPLICATE_INVOICE" not in again["rules_fired"]


def test_state_machine_direct():
    with pytest.raises(TransitionError):
        check_transition("approved", "approve", audit_status="warning", note="x")
    check_transition("correction_requested", "correct", audit_status="warning", note="OCR misread",
                     reason="extraction_misread", confirmed=True)


# ------------------------------------------------------------------ re-check context (regression)
def _distinct(no, product, **kw):
    return clean_invoice(invoice_no=no, items=[{"product": product, "quantity": 1, "unit_price": 1000.0, "amount": 1000.0}], **kw)


def test_recheck_ignores_invoices_audited_after_this_one_for_vendor_history(client):
    """Found in the browser walk-through: correcting an earlier invoice was judged against a LATER
    invoice with a different GSTIN and wrongly raised VENDOR_GSTIN_CHANGED."""
    first = upload(client, _distinct("A-1", "alpha", total=1.0)).json()              # TOTAL_MISMATCH only
    assert "VENDOR_GSTIN_CHANGED" not in first["rules_fired"]
    later = upload(client, _distinct("A-2", "beta", gstin="29AAGCB7383J1Z4")).json()  # later, other GSTIN
    assert "VENDOR_GSTIN_CHANGED" in later["rules_fired"]                             # correct for the later one
    fixed = correct(client, first["id"], {"total": 1180.0}).json()
    assert "VENDOR_GSTIN_CHANGED" not in fixed["rules_fired"]
    assert fixed["audit_status"] == "passed"


def test_recheck_does_not_flag_the_original_as_a_duplicate_of_its_later_copy(client):
    original = upload(client, _distinct("D-1", "same", total=1.0)).json()
    copy = upload(client, _distinct("D-1", "same")).json()
    assert "DUPLICATE_INVOICE" in copy["rules_fired"]
    fixed = correct(client, original["id"], {"total": 1180.0}).json()
    assert "DUPLICATE_INVOICE" not in fixed["rules_fired"]


def test_invoices_are_listed_newest_first_even_within_the_same_second(client):
    for n in range(4):
        upload(client, _distinct(f"N-{n}", f"item{n}"))
    assert [i["invoice_no"] for i in client.get("/api/invoices").json()["items"]] == ["N-3", "N-2", "N-1", "N-0"]
