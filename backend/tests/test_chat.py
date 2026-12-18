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
