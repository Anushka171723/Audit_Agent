import json

from tests.conftest import json_ocr
from tests.factories import clean_invoice
from tests.test_api_basic import upload


def ask(client, question, **kw):
    return client.post("/api/chat", json={"question": question, **kw})


def test_database_questions_work_without_an_llm(client):
    upload(client, clean_invoice(invoice_no="C-1"))
    upload(client, clean_invoice(invoice_no="C-2", total=5.0, vendor="Other Co"))
    r = ask(client, "show all invoices")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["llm_used"] is False and "C-1" in body["answer"] and "C-2" in body["answer"]


def test_questions_about_a_selected_invoice(client):
    inv = upload(client, clean_invoice(invoice_no="C-9", total=5.0)).json()
    r = ask(client, "why was this invoice flagged?", invoice_id=inv["id"])
    assert r.status_code == 200 and r.json()["answer"].strip()


def test_current_invoice_question_without_selection_explains(client):
    assert "Select an invoice" in ask(client, "why was this invoice flagged?").json()["answer"]


def test_unknown_invoice_and_empty_question(client):
    assert ask(client, "hi", invoice_id="nope").status_code == 404
    assert ask(client, "").status_code == 422


def test_invoices_per_vendor_question_gets_a_vendor_breakdown(client):
    upload(client, clean_invoice(invoice_no="V-1", vendor="Alpha Traders", total=100.0))
    upload(client, clean_invoice(invoice_no="V-2", vendor="Alpha Traders", total=200.0, items=[{"product": "Other", "description": "Other", "hsn_sac": "1", "quantity": 1, "unit_price": 200.0, "tax": 0, "amount": 200.0}]))
    upload(client, clean_invoice(invoice_no="V-3", vendor="Beta Supplies", total=50.0, items=[{"product": "Third", "description": "Third", "hsn_sac": "2", "quantity": 1, "unit_price": 50.0, "tax": 0, "amount": 50.0}]))
    text = ask(client, "How many invoices per vendor?").json()["answer"]
    assert "Invoices per vendor" in text
    assert "| Alpha Traders | 2 |" in text and "| Beta Supplies | 1 |" in text


def test_llm_used_is_only_true_when_the_llm_answered(db, settings, monkeypatch):
    """A configured key must not make deterministic answers look AI-written."""
    import dataclasses

    from fastapi.testclient import TestClient

    from audit_agent.container import build_container
    from audit_agent.main import create_app
    from audit_agent.legacy import chat as legacy_chat

    keyed = dataclasses.replace(settings, groq_api_key="test-key")
    # a stub extractor stands in for Groq so this test never touches the network
    stub = lambda raw, attempt, previous: json.loads(raw)  # noqa: E731
    container = build_container(keyed, db=db, extractor=stub, ocr=json_ocr)
    c = TestClient(create_app(container))
    inv = upload(c, clean_invoice(invoice_no="L-1")).json()

    assert c.post("/api/chat", json={"question": "show all invoices"}).json()["llm_used"] is False
    assert c.post("/api/chat", json={"question": "what is the total amount"}).json()["llm_used"] is False

    monkeypatch.setattr(legacy_chat, "_answer_current_invoice_llm", lambda q, d, r: "LLM text")
    r = c.post("/api/chat", json={"question": "why was this invoice flagged?", "invoice_id": inv["id"]}).json()
    assert r["llm_used"] is True and r["answer"] == "LLM text"

    def broken(q, d, r):
        raise RuntimeError("model not found")

    monkeypatch.setattr(legacy_chat, "_answer_current_invoice_llm", broken)
    r = c.post("/api/chat", json={"question": "why was this invoice flagged?", "invoice_id": inv["id"]}).json()
    assert r["llm_used"] is False and r["answer"].strip()
