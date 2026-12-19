"""Document-type gate: non-invoices are rejected at upload and leave no trace."""
import json

import pytest

from audit_agent.extraction.doc_gate import check_document
from audit_agent.evaluation.cases import build_cases
from tests.factories import VALID_GSTIN, clean_invoice

LEETCODE = """LeetCode Problem List
# Title Acceptance Difficulty
1 Two Sum 54.2% Easy
2 Add Two Numbers 45.1% Medium
3 Longest Substring Without Repeating Characters 36.0% Medium
4 Median of Two Sorted Arrays 41.3% Hard
5 Longest Palindromic Substring 34.1% Medium
Solved: 120 / 3200   Streak: 14 days
"""

REAL_INVOICE = f"""TAX INVOICE
Sunrise Traders Pvt Ltd   GSTIN: {VALID_GSTIN}
Invoice No: INV-2041        Date: 12/03/2025
Bill To: Acme Corp
Item   HSN   Qty   Rate   Amount
Widget 8471  2     500    1000
Subtotal 1000   CGST 9% 90   SGST 9% 90   Grand Total 1180
"""


@pytest.mark.parametrize("text", [LEETCODE, "", "   ", "Dear Sir, I am writing to apply for the post of engineer.",
                                  "Recipe: mix flour and water. Bake for 20 minutes at 180 degrees."])
def test_non_invoice_text_is_rejected(text):
    r = check_document(text)
    assert not r.is_invoice
    assert r.message.startswith("This doesn't look like an invoice")


def test_rejection_names_what_is_missing():
    r = check_document(LEETCODE)
    assert "invoice number" in r.message or "GSTIN" in r.message


def test_real_invoice_passes_the_gate():
    assert check_document(REAL_INVOICE).is_invoice


def test_borderline_invoice_with_missing_fields_passes_the_gate():
    # No GSTIN, no number, no tax, no date: just an "Invoice" with a total.
    assert check_document("Invoice\nAcme Supplies\nTotal: Rs. 5400").is_invoice
    # A receipt without the word invoice, but with total + tax + date.
    assert check_document("Cafe Mocha receipt\nDate: 01/02/2025\nGST 5%  Total 210.00").is_invoice


def test_every_evaluation_text_case_passes_the_gate():
    texts = [c for c in build_cases('2025-01-01', '2025-06-01') if c.text is not None]
    assert texts
    for case in texts:
        assert check_document(case.text).is_invoice, case.id


def _post(client, text, name="x.png"):
    return client.post("/api/invoices/audit", files={"file": (name, text.encode(), "image/png")})


def test_upload_rejects_non_invoice_and_creates_nothing(client):
    r = _post(client, LEETCODE)
    assert r.status_code == 422
    assert r.json()["detail"].startswith("This doesn't look like an invoice")
    assert client.get("/api/invoices").json()["total"] == 0
    assert client.get("/api/review-queue").json()["items"] == []
    assert client.get("/api/history").json()["total"] == 0
    assert client.get("/api/invoices").json()["items"] == []


def test_upload_still_audits_a_real_invoice(client):
    r = _post(client, json.dumps(clean_invoice()))
    assert r.status_code == 200 and r.json()["audit_status"] == "passed"


def test_partial_invoice_is_audited_and_findings_explain_gaps(client):
    r = _post(client, json.dumps({"document_type": "invoice", "vendor": "Acme", "total": 5400}))
    assert r.status_code == 200
    assert r.json()["issues"]  # missing fields are reported by the rules, not by the gate


def test_batch_reports_non_invoice_per_file_and_processes_the_rest(client):
    files = [("files", ("a.png", json.dumps(clean_invoice()).encode(), "image/png")),
             ("files", ("leet.png", LEETCODE.encode(), "image/png"))]
    b = client.post("/api/batches", files=files).json()
    assert b["counts"]["passed"] == 1 and b["counts"]["rejected"] == 1 and b["counts"]["error"] == 0
    bad = next(i for i in b["items"] if i["filename"] == "leet.png")
    assert bad["rejected"] is True and "doesn't look like an invoice" in bad["error"]
    assert client.get("/api/invoices").json()["total"] == 1
