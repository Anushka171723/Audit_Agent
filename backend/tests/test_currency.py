"""Currency: detected from the document, shown with its own symbol, never summed across currencies, and
the Indian GST rules are skipped (as a note, not a finding) for foreign-currency invoices."""
from audit_agent.extraction.currency import detect_currency, normalise_currency, resolve_currency
from audit_agent.extraction.parser import parse_invoice_text_with_rules
from audit_agent.rules.audit import audit_invoice
from audit_agent.rules.vendor import evaluate_vendor_rules, vendor_profile
from tests.factories import clean_invoice
from tests.test_api_basic import upload

RECEIPT = """Anthropic, PBC
Receipt
Invoice number ABCD-1234
Date paid March 3, 2025
Bill to Ravi Kumar
Claude Pro 1 $11.80
Subtotal $11.80
Total $11.80
Amount paid $11.80
"""


def usd_invoice(**kw):
    base = dict(invoice_no="US-1", vendor="Anthropic, PBC", customer_name="Ravi Kumar", gstin="", currency="USD",
                amount=11.8, tax=0.0, total=11.8, payment_method="Card",
                items=[{"product": "Claude Pro", "quantity": 1, "unit_price": 11.8, "amount": 11.8}])
    base.update(kw)
    return clean_invoice(**base)


# ------------------------------------------------------------------ detection
def test_receipt_with_dollar_amounts_is_detected_as_usd():
    assert parse_invoice_text_with_rules(RECEIPT)["currency"] == "USD"


def test_rupee_signs_are_detected_as_inr():
    assert detect_currency("Total ₹1,180.00") == "INR"
    assert detect_currency("Total Rs. 1180") == "INR"
    assert detect_currency("Amount INR 1180") == "INR"


def test_euro_and_pound_are_detected():
    assert detect_currency("Total €45.00") == "EUR"
    assert detect_currency("Total EUR 45.00") == "EUR"
    assert detect_currency("Total £45.00") == "GBP"


def test_unclear_text_defaults_to_inr():
    assert detect_currency("Total 1180") is None
    assert resolve_currency("", "Total 1180") == "INR"
    assert parse_invoice_text_with_rules("Acme Pvt Ltd\nInvoice No: 5\nTotal 500")["currency"] == "INR"


def test_mixed_signals_without_a_clear_winner_default_to_inr():
    assert detect_currency("Total ₹100 ($1.20)") is None
    assert resolve_currency("", "Total ₹100 ($1.20)") == "INR"


def test_text_evidence_beats_the_extractors_guess():
    assert resolve_currency("INR", "Total $11.80") == "USD"
    assert resolve_currency("usd", "Total 11.80") == "USD"      # the extractor's field only breaks ties
    assert normalise_currency("€") == "EUR" and normalise_currency("nonsense") is None


# ------------------------------------------------------------------ GST rules
def test_gst_checks_are_skipped_for_usd_and_noted_as_information():
    result = audit_invoice(usd_invoice(audit_flags=["missing_gstin"]))
    rules = {i["rule"]: i for i in result["issues"]}
    assert {"GSTIN_MISSING", "GSTIN_FORMAT_INVALID", "GSTIN_CHECKSUM_INVALID"}.isdisjoint(rules)
    note = rules["FOREIGN_CURRENCY"]
    assert note["severity"] == "info" and "GST checks skipped" in note["message"]
    # information is not a finding: no points lost, nothing counted, and the invoice can still Pass
    assert result["issue_count"] == 0 and result["risk_score"] == 100 and result["status"] == "passed"


def test_a_bad_gstin_on_a_usd_invoice_is_not_flagged():
    rules = {i["rule"] for i in audit_invoice(usd_invoice(gstin="NOT-A-GSTIN"))["issues"]}
    assert "GSTIN_FORMAT_INVALID" not in rules


def test_other_rules_still_apply_to_foreign_invoices():
    result = audit_invoice(usd_invoice(total=99.0))
    assert any(i["rule"] == "TOTAL_MISMATCH" for i in result["issues"])
    assert result["status"] != "passed"


def test_the_rupee_high_value_limit_does_not_apply_to_dollars():
    big = usd_invoice(amount=150000.0, total=150000.0, items=[{"product": "x", "quantity": 1, "unit_price": 150000.0, "amount": 150000.0}])
    assert all(i["rule"] != "HIGH_VALUE" for i in audit_invoice(big)["issues"])
    inr = clean_invoice(amount=150000.0, tax=0.0, total=150000.0, items=[{"product": "x", "quantity": 1, "unit_price": 150000.0, "amount": 150000.0}])
    assert any(i["rule"] == "HIGH_VALUE" for i in audit_invoice(inr)["issues"])


def test_inr_behaviour_is_unchanged():
    bad = audit_invoice(clean_invoice(gstin="27AAPFU0939F1ZA"))
    assert any(i["rule"] == "GSTIN_CHECKSUM_INVALID" for i in bad["issues"])
    assert not any(i["rule"] == "FOREIGN_CURRENCY" for i in bad["issues"])
    missing = audit_invoice(clean_invoice(gstin="", audit_flags=["missing_gstin"]))
    assert any(i["rule"] == "GSTIN_MISSING" for i in missing["issues"])
    explicit = audit_invoice(clean_invoice(currency="INR", gstin="", audit_flags=["missing_gstin"]))
    assert any(i["rule"] == "GSTIN_MISSING" for i in explicit["issues"])
    assert audit_invoice(clean_invoice())["status"] == "passed"


# ------------------------------------------------------------------ vendor rules and profile
def test_vendor_rules_ignore_history_in_another_currency():
    history = [{"total": 1000, "currency": "INR", "gstin": ""}] * 3
    assert evaluate_vendor_rules({"vendor": "V", "total": 11.8, "currency": "USD"}, history) == []
    assert any(i["rule"] == "VENDOR_AMOUNT_ANOMALY"
               for i in evaluate_vendor_rules({"vendor": "V", "total": 5000, "currency": "INR"}, history))


def test_first_time_threshold_is_a_rupee_amount():
    assert evaluate_vendor_rules({"vendor": "V", "total": 60000, "currency": "USD"}, []) == []
    assert evaluate_vendor_rules({"vendor": "V", "total": 60000}, [])[0]["rule"] == "VENDOR_FIRST_TIME_HIGH_VALUE"


def test_vendor_profile_never_adds_currencies_together():
    invs = [{"total": 1000, "audit_status": "passed"}, {"total": 500, "currency": "INR", "audit_status": "passed"},
            {"total": 11.8, "currency": "USD", "audit_status": "passed"}]
    p = vendor_profile("V", invs)
    assert p["currency"] == "INR" and p["total_spend"] == 1500.0
    assert p["other_currencies"] == [{"currency": "USD", "invoice_count": 1, "total": 11.8}]


def test_vendor_with_only_foreign_invoices_reports_its_own_currency():
    p = vendor_profile("Anthropic", [{"total": 11.8, "currency": "USD"}, {"total": 20.0, "currency": "USD"}])
    assert p["currency"] == "USD" and p["total_spend"] == 31.8 and p["other_currencies"] == []


# ------------------------------------------------------------------ API, end to end
def test_usd_invoice_is_stored_and_returned_with_its_currency(client):
    r = upload(client, usd_invoice()).json()
    assert r["currency"] == "USD" and r["audit_status"] == "passed"
    assert r["rules_fired"] == []                       # the information note is not a "rule fired"
    detail = client.get(f"/api/invoices/{r['id']}").json()
    assert detail["currency"] == "USD"
    assert any(i["rule"] == "FOREIGN_CURRENCY" and i["severity"] == "info" for i in detail["issues"])


def test_invoices_without_a_currency_are_stored_as_inr(client):
    assert upload(client, clean_invoice(invoice_no="OLD-1")).json()["currency"] == "INR"


def test_uploaded_receipt_text_is_audited_as_usd(client, container):
    container.audit.deps.rule_parser = parse_invoice_text_with_rules
    r = client.post("/api/invoices/audit", files={"file": ("receipt.png", RECEIPT.encode(), "image/png")})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["currency"] == "USD" and body["total"] == 11.8
    assert not any(i["rule"].startswith("GSTIN") for i in body["issues"])


def test_vendor_endpoint_keeps_dollars_out_of_rupee_totals(client):
    upload(client, clean_invoice(invoice_no="R-1", vendor="Acme Supplies Pvt Ltd"))
    upload(client, usd_invoice(invoice_no="U-1"))
    vendors = {v["vendor"]: v for v in client.get("/api/vendors").json()["items"]}
    assert vendors["Acme Supplies Pvt Ltd"]["currency"] == "INR" and vendors["Acme Supplies Pvt Ltd"]["total_spend"] == 1180.0
    assert vendors["Anthropic, PBC"]["currency"] == "USD" and vendors["Anthropic, PBC"]["total_spend"] == 11.8


def test_chat_shows_dollar_signs_and_excludes_them_from_rupee_totals(client):
    upload(client, clean_invoice(invoice_no="R-1"))
    upload(client, usd_invoice(invoice_no="U-1"))
    listing = client.post("/api/chat", json={"question": "show all invoices"}).json()["answer"]
    assert "$11.80" in listing and "₹1,180" in listing
    total = client.post("/api/chat", json={"question": "what is the total revenue"}).json()["answer"]
    assert "₹1,180" in total and "₹1,191" not in total and "$11.80" in total and "never summed" in total
    top = client.post("/api/chat", json={"question": "top vendor"}).json()["answer"]
    assert "Anthropic" not in top.split("*Not added")[0]


def test_chat_only_foreign_invoices_has_no_rupee_total(client):
    upload(client, usd_invoice(invoice_no="U-1"))
    answer = client.post("/api/chat", json={"question": "what is the total revenue"}).json()["answer"]
    assert "foreign currency" in answer and "$11.80" in answer


def test_chat_amount_filters_are_rupees_only(client):
    upload(client, clean_invoice(invoice_no="R-1", amount=100000.0, tax=0.0, total=100000.0,
                                 items=[{"product": "x", "quantity": 1, "unit_price": 100000.0, "amount": 100000.0}]))
    upload(client, usd_invoice(invoice_no="U-1", amount=150000.0, total=150000.0,
                               items=[{"product": "x", "quantity": 1, "unit_price": 150000.0, "amount": 150000.0}]))
    answer = client.post("/api/chat", json={"question": "invoices above 50000"}).json()["answer"]
    assert "R-1" in answer and "U-1" not in answer
