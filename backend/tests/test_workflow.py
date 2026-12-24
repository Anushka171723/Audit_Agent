import json

import pytest

from audit_agent.extraction.llm import MalformedLLMOutput, parse_llm_reply
from audit_agent.repository import Repository
from audit_agent.services.audit_service import AuditService
from audit_agent.workflow.graph import build_audit_graph
from tests.factories import clean_invoice, future_date, raw_text_for


class ScriptedExtractor:
    """Returns/raises the scripted outcomes in order and records what it was asked."""

    def __init__(self, *outcomes):
        self.outcomes = list(outcomes)
        self.calls = []

    def __call__(self, raw_text, attempt, previous_error):
        self.calls.append((attempt, previous_error))
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def make_service(db, settings, extractor=None, ocr_text="TAX INVOICE\nInvoice No: T-1\nGSTIN and GST: see items\nTotal 100"):
    svc = AuditService(Repository(db), settings, extractor=extractor, ocr=lambda p: ocr_text,
                       rule_parser=lambda t: clean_invoice(invoice_no="RULE-PARSER"))
    return svc


def run(svc, **state):
    state.setdefault("file_path", "ignored.png")
    state.setdefault("filename", "ignored.png")
    return svc.audit_file(state["file_path"], state["filename"])


def test_llm_success_first_try(db, settings):
    ex = ScriptedExtractor(clean_invoice())
    doc = run(make_service(db, settings, ex))
    assert doc["extraction"]["method"] == "llm" and doc["extraction"]["attempts"] == 1
    assert ex.calls == [(1, None)]


def test_malformed_llm_output_is_retried_with_the_error_fed_back(db, settings):
    ex = ScriptedExtractor(MalformedLLMOutput("reply is not valid JSON: x"), clean_invoice())
    doc = run(make_service(db, settings, ex))
    assert doc["extraction"]["method"] == "llm"
    assert doc["extraction"]["attempts"] == 2
    assert ex.calls[1][1] is not None and "not valid JSON" in ex.calls[1][1]
    assert len(doc["extraction"]["errors"]) == 1


def test_retries_are_bounded_then_falls_back_to_rule_parser(db, settings):
    bad = MalformedLLMOutput("garbage")
    ex = ScriptedExtractor(bad, bad, bad, clean_invoice(invoice_no="NEVER-USED"))
    doc = run(make_service(db, settings, ex))
    assert len(ex.calls) == settings.max_extraction_attempts == 3
    assert doc["extraction"]["method"] == "rule_parser_fallback"
    assert doc["invoice_no"] == "RULE-PARSER"
    assert len(doc["extraction"]["errors"]) == 3


def test_failed_llm_attempts_are_logged_and_keys_are_redacted(db, settings, caplog):
    """A Groq failure (e.g. a retired model returning 404) must not be silent, and must not leak a key."""
    fake_key = "gsk" + "_" + "FAKEFAKEFAKE123"  # built at run time: not a real key, and no key-shaped literal
    boom = RuntimeError(f"Error code: 404 - model_not_found; Authorization: Bearer {fake_key}")
    ex = ScriptedExtractor(boom, boom, boom)
    with caplog.at_level("WARNING", logger="audit_agent.extraction"):
        doc = run(make_service(db, settings, ex))
    assert doc["extraction"]["method"] == "rule_parser_fallback"
    logged = " ".join(r.getMessage() for r in caplog.records)
    assert logged.count("LLM extraction attempt") == 3 and "model_not_found" in logged
    assert fake_key not in logged and fake_key not in str(doc["extraction"]["errors"])


def test_groq_model_comes_from_one_place(monkeypatch):
    from audit_agent.config import DEFAULT_GROQ_MODEL, groq_model
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    assert groq_model() == DEFAULT_GROQ_MODEL != "llama-3.3-70b-versatile"
    monkeypatch.setenv("GROQ_MODEL", "some/other-model")
    assert groq_model() == "some/other-model"


def test_non_malformed_errors_are_retried_too(db, settings):
    ex = ScriptedExtractor(RuntimeError("rate limited"), clean_invoice())
    assert run(make_service(db, settings, ex))["extraction"]["attempts"] == 2


def test_no_llm_uses_rule_parser_directly(db, settings):
    doc = run(make_service(db, settings, None))
    assert doc["extraction"]["method"] == "rule_parser" and doc["invoice_no"] == "RULE-PARSER"


@pytest.mark.parametrize("reply, ok", [
    ('{"invoice_no": "A1", "vendor": "V", "total": 10}', True),
    ('```json\n{"invoice_no": "A1", "vendor": "V"}\n```', True),
    ("Sure! Here is the invoice", False),
    ("[1, 2, 3]", False),
    ('{"unrelated": 1}', False),
    ("", False),
])
def test_parse_llm_reply(reply, ok):
    if ok:
        assert parse_llm_reply(reply, "text")["invoice_no"] == "A1"
    else:
        with pytest.raises(MalformedLLMOutput):
            parse_llm_reply(reply, "text")


# ------------------------------------------------------------------ routing
def test_routes_to_passed_warning_failed(db, settings):
    svc = make_service(db, settings)
    def inv(no, product, **kw):  # distinct line items so the duplicate rule does not (rightly) fire
        return clean_invoice(invoice_no=no, items=[{"product": product, "quantity": 10, "unit_price": 100.0, "amount": 1000.0}], **kw)

    passed = svc.audit_prefilled(raw_text="t", extracted=inv("P", "Widget"), filename="p")
    warning = svc.audit_prefilled(raw_text="t", extracted=inv("W", "Gadget", total=1.0), filename="w")
    failed = svc.audit_prefilled(raw_text="t", extracted=inv("F", "Gizmo", total=1.0, date=future_date(), gstin="BAD"), filename="f")
    assert (passed["audit_status"], passed["review_status"]) == ("passed", "auto_passed")
    assert (warning["audit_status"], warning["review_status"]) == ("warning", "awaiting_review")
    assert (failed["audit_status"], failed["review_status"]) == ("failed", "awaiting_review")


def test_graph_has_the_documented_nodes(db, settings):
    svc = make_service(db, settings)
    names = set(build_audit_graph(svc.deps).get_graph().nodes)
    assert {"ocr", "extract", "fallback", "prepare", "checks", "score", "passed", "warning", "failed"} <= names


def test_llm_output_cannot_override_a_deterministic_failure(db, settings):
    # the "LLM" insists everything is fine and even supplies a clean-looking flag list
    lying = clean_invoice(total=5.0, audit_flags=[])
    doc = run(make_service(db, settings, ScriptedExtractor(lying)))
    assert "TOTAL_MISMATCH" in {i["rule"] for i in doc["issues"]}
    assert doc["audit_status"] != "passed"


# ------------------------------------------------------------------ evidence
def test_field_evidence_reports_grounding_not_fake_probabilities(db, settings):
    inv = clean_invoice()
    svc = make_service(db, settings)
    doc = svc.audit_prefilled(raw_text=raw_text_for(inv), extracted=inv, filename="x")
    ev = doc["extraction"]["field_evidence"]
    assert ev["invoice_no"]["grounding"] == "found"
    assert ev["vendor"]["grounding"] == "found"
    assert all(set(v) == {"value", "grounding"} for v in ev.values())  # no numeric confidence anywhere

    hallucinated = svc.audit_prefilled(raw_text="completely unrelated text", extracted=inv, filename="y")
    assert hallucinated["extraction"]["field_evidence"]["invoice_no"]["grounding"] == "not_found"
