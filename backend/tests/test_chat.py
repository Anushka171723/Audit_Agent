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
    from tests.conftest import make_logged_in_client
    c = make_logged_in_client(create_app(container))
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


NO_DATA = "I don't have that in your invoice data."


def _seed(client):
    upload(client, clean_invoice(invoice_no="K-1", vendor="Alpha Traders"))
    upload(client, clean_invoice(invoice_no="K-2", vendor="Beta Supplies", total=5.0))


def test_unknown_person_question_gets_the_plain_no_data_answer_and_no_table(client):
    _seed(client)
    body = ask(client, "Who is Ramesh?").json()
    assert body["answer"].startswith(NO_DATA) and "|" not in body["answer"] and "K-1" not in body["answer"]
    assert body["llm_used"] is False


def test_unknown_vendor_question_gets_the_plain_no_data_answer(client):
    _seed(client)
    for q in ("Show invoices from Ramesh Traders", "invoices by Ramesh", "What did we buy for Ramesh?"):
        a = ask(client, q).json()["answer"]
        assert a.startswith(NO_DATA) and "|" not in a, q


def test_unknown_invoice_number_gets_the_plain_no_data_answer(client):
    _seed(client)
    assert ask(client, "show invoice number ZZZ-999").json()["answer"].startswith(NO_DATA)


def test_gibberish_question_gets_the_plain_no_data_answer(client):
    _seed(client)
    for q in ("asdf qwerty zxcv", "???", "blah blah 12345"):
        a = ask(client, q).json()["answer"]
        assert a.startswith(NO_DATA) and "|" not in a, q


def test_known_intents_still_work(client):
    _seed(client)
    listing = ask(client, "show all invoices").json()["answer"]
    assert "K-1" in listing and "K-2" in listing
    assert "K-1" in ask(client, "invoices from Alpha Traders").json()["answer"]
    for q in ("show failed invoices", "show warning invoices", "show passed invoices"):
        assert not ask(client, q).json()["answer"].startswith(NO_DATA), q
    assert "K-1" in ask(client, "show passed invoices").json()["answer"]
    assert "Who is" not in ask(client, "tell me all about Ramesh").json()["answer"] and \
        ask(client, "tell me all about Ramesh").json()["answer"].startswith(NO_DATA)
    assert "Alpha Traders" in ask(client, "How many invoices per vendor?").json()["answer"]
    assert "Total" in ask(client, "what is the total amount").json()["answer"]
