import json

from tests.factories import VALID_GSTIN, clean_invoice, future_date, raw_text_for


def upload(client, inv: dict, name="inv.png"):
    # the fake OCR returns the file content verbatim; the fake rule parser reads it as JSON
    return client.post("/api/invoices/audit", files={"file": (name, json.dumps(inv).encode(), "image/png")})


def test_health(client):
    body = client.get("/api/health").json()
    assert body["status"] == "ok" and body["llm_enabled"] is False


def test_clean_invoice_is_passed_and_final(client):
    r = upload(client, clean_invoice())
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["audit_status"] == "passed"
    assert body["review_status"] == "auto_passed"
    assert body["risk_score"] == 100 and body["issues"] == []
    assert body["extraction"]["method"] == "rule_parser"
    assert [e["action"] for e in body["events"]] == ["audited"]


def test_every_issue_names_its_rule(client):
    body = upload(client, clean_invoice(total=999.0, gstin="BADGSTIN", date=future_date())).json()
    assert body["audit_status"] != "passed"
    assert all(i["rule"] and i["rule"] != "UNSPECIFIED" for i in body["issues"])
    assert {"TOTAL_MISMATCH", "GSTIN_FORMAT_INVALID", "FUTURE_DATE"} <= set(body["rules_fired"])


def test_second_upload_of_same_invoice_is_flagged_duplicate(client):
    first = upload(client, clean_invoice()).json()
    second = upload(client, clean_invoice()).json()
    assert first["audit_status"] == "passed"
    assert "DUPLICATE_INVOICE" in second["rules_fired"]
    assert second["duplicate_of"]["invoice_id"] == first["id"]
    assert second["review_status"] == "awaiting_review"


def test_list_filters_by_status_and_search(client):
    upload(client, clean_invoice(invoice_no="A-1"))
    upload(client, clean_invoice(invoice_no="B-2", total=5.0, vendor="Other Co"))
    allr = client.get("/api/invoices").json()
    assert allr["total"] == 2 and allr["counts"]["passed"] == 1
    assert [i["invoice_no"] for i in client.get("/api/invoices?status=passed").json()["items"]] == ["A-1"]
    assert [i["invoice_no"] for i in client.get("/api/invoices?q=other").json()["items"]] == ["B-2"]
    assert client.get("/api/invoices?status=bogus").status_code == 422
    assert "raw_text" not in allr["items"][0]


def test_detail_and_404(client):
    inv_id = upload(client, clean_invoice()).json()["id"]
    detail = client.get(f"/api/invoices/{inv_id}").json()
    assert detail["vendor"] == "Acme Supplies Pvt Ltd" and detail["event_chain"]["valid"] is True
    assert client.get("/api/invoices/nope").status_code == 404


def test_history_lists_audit_events(client):
    upload(client, clean_invoice())
    hist = client.get("/api/history").json()
    assert hist["total"] == 1 and hist["items"][0]["action"] == "audited"
    assert hist["items"][0]["invoice_no"] == "INV-001"


def test_rejects_unsupported_empty_and_oversized_uploads(client):
    assert client.post("/api/invoices/audit", files={"file": ("x.exe", b"abc")}).status_code == 415
    assert client.post("/api/invoices/audit", files={"file": ("x.png", b"")}).status_code == 400
    assert client.post("/api/invoices/audit", files={"file": ("x.png", b"a" * (1024 * 1024 + 1))}).status_code == 413


def test_non_invoice_document_is_rejected_at_upload_not_audited(client):
    # Behaviour changed deliberately: the document-type gate rejects it before any audit rule runs.
    r = upload(client, {"document_type": "other", "vendor": "", "invoice_no": "", "total": 0})
    assert r.status_code == 422 and "doesn't look like an invoice" in r.json()["detail"]
    assert client.get("/api/invoices").json()["total"] == 0


def test_rule_catalogue_endpoint(client):
    rules = {r["rule"] for r in client.get("/api/rules").json()}
    assert {"TOTAL_MISMATCH", "DUPLICATE_INVOICE", "FUTURE_DATE"} <= rules
