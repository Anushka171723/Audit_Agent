"""Pipeline steps as small functions over a state dict.

Each node takes (state, deps) and returns a *partial* state update, which is exactly the contract
LangGraph nodes use (see workflow/graph.py). The nodes hold no business rules themselves; they call
the deterministic rule modules and the extraction layer.
"""
from __future__ import annotations

import copy
import logging
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Optional, TypedDict

from ..config import Settings
from ..extraction.currency import normalise_currency, DEFAULT_CURRENCY
from ..extraction.evidence import field_evidence
from ..extraction.llm import Extractor
from ..repository import Repository, vendor_key
from ..rules.audit import audit_invoice
from ..rules.duplicates import find_duplicate
from ..rules.validity import invoice_validation_errors
from ..rules.vendor import evaluate_vendor_rules
from .review_state import AUTO_PASSED, AWAITING_REVIEW

log = logging.getLogger("audit_agent.extraction")


def _safe(error: Exception) -> str:
    """Error text for logs and the audit record, with anything key-like redacted."""
    return re.sub(r"gsk_[A-Za-z0-9]+|(?i:bearer)\s+\S+", "<redacted>", f"{type(error).__name__}: {error}")[:300]


EXTRACTED_FIELDS = (
    "document_type", "invoice_no", "date", "vendor", "customer_name", "gstin", "category",
    "classification", "amount", "discount", "tax", "total", "payment_method", "currency", "ocr_quality", "items",
)


class AuditState(TypedDict, total=False):
    # inputs
    file_path: str
    filename: str
    raw_text: str
    extracted: dict
    exclude_id: str
    before_seq: int
    # extraction bookkeeping
    extraction_method: str
    extraction_attempts: int
    extraction_errors: list
    extraction_exhausted: bool
    evidence: dict
    # context & results
    carried_flags: list
    validation_errors: list
    duplicate: Optional[dict]
    vendor_issues: list
    audit: dict
    audit_status: str
    review_status: str
    gate: dict
    # reissue linking (first audit only) and vendor-history widening (corrections)
    check_reissue: bool
    reissue_of: Optional[dict]
    history_vendor_keys: list


@dataclass
class Deps:
    repo: Repository
    settings: Settings
    extractor: Optional[Extractor] = None
    ocr: Callable[[str], str] = field(default=lambda path: "")
    rule_parser: Callable[[str], dict] = field(default=lambda text: {})


# --------------------------------------------------------------------------- document-type gate
def gate_node(state: AuditState, deps: Deps) -> dict:
    """Reject text that does not look like an invoice, before extraction and rules. Pre-extracted
    inputs (samples, evaluation items, tests) bypass it: they are invoices by construction."""
    if state.get("extracted"):
        return {}
    from ..extraction.doc_gate import check_document
    return {"gate": check_document(state.get("raw_text")).as_dict()}


def route_after_gate(state: AuditState) -> str:
    gate = state.get("gate")
    return "stop" if gate and not gate["is_invoice"] else "extract"


# --------------------------------------------------------------------------- extraction
def ocr_node(state: AuditState, deps: Deps) -> dict:
    if state.get("raw_text") or state.get("extracted"):
        return {}
    return {"raw_text": deps.ocr(state["file_path"])}


def extract_node(state: AuditState, deps: Deps) -> dict:
    """One extraction attempt. The graph loops here while the LLM keeps returning malformed output."""
    if state.get("extracted"):
        return {"extraction_method": state.get("extraction_method", "prefilled"),
                "extraction_attempts": state.get("extraction_attempts", 0)}

    attempts = state.get("extraction_attempts", 0)
    errors = list(state.get("extraction_errors", []))
    raw_text = state.get("raw_text", "")

    if deps.extractor is None:  # no LLM configured -> deterministic rule parser
        return {"extracted": deps.rule_parser(raw_text), "extraction_method": "rule_parser",
                "extraction_attempts": attempts}

    attempts += 1
    try:
        extracted = deps.extractor(raw_text, attempts, errors[-1] if errors else None)
    except Exception as error:  # malformed output, rate limit, network: all retryable
        errors.append(f"attempt {attempts}: {_safe(error)}")
        log.warning("LLM extraction attempt %d failed: %s", attempts, _safe(error))
        return {"extraction_attempts": attempts, "extraction_errors": errors,
                "extraction_exhausted": attempts >= deps.settings.max_extraction_attempts}
    return {"extracted": extracted, "extraction_method": "llm", "extraction_attempts": attempts,
            "extraction_errors": errors}


def route_after_extract(state: AuditState) -> str:
    if state.get("extracted"):
        return "prepare"
    return "fallback" if state.get("extraction_exhausted") else "extract"


def fallback_node(state: AuditState, deps: Deps) -> dict:
    """LLM kept failing: fall back to the deterministic rule parser (and say so)."""
    return {"extracted": deps.rule_parser(state.get("raw_text", "")),
            "extraction_method": "rule_parser_fallback"}


# --------------------------------------------------------------------------- context + checks
def recompute_flags(invoice: dict, carried: list[str]) -> list[str]:
    """Derived extraction flags are recomputed from the *current* values so that manual
    corrections do not leave stale flags behind (e.g. a fixed date still marked future_date)."""
    from ..extraction.parser import _audit_flags

    flags = list(_audit_flags(invoice))
    for flag in carried:
        if flag not in flags:
            flags.append(flag)
    return flags


def prepare_node(state: AuditState, deps: Deps) -> dict:
    extracted = copy.deepcopy(state["extracted"])
    raw_text = state.get("raw_text", "")
    exclude_id = state.get("exclude_id")

    carried = state.get("carried_flags")
    if carried is None:
        carried = [f for f in extracted.get("audit_flags", []) if f == "duplicate_candidate"]
    extracted["currency"] = normalise_currency(extracted.get("currency")) or DEFAULT_CURRENCY
    extracted["audit_flags"] = recompute_flags(extracted, carried)

    # Validity gate (ported from the original app: is this even an invoice?)
    validation_errors = [] if state.get("extraction_method") == "manual_correction" \
        else invoice_validation_errors(extracted, raw_text)

    # A vendor's reissue of a correction-requested invoice replaces it: the old one is neither a duplicate of
    # the new one nor part of the vendor's baseline.
    target = deps.repo.find_reissue_target(extracted) if state.get("check_reissue") else None
    reissue_of = ({"invoice_id": target["_id"], "invoice_no": target.get("invoice_no", "")} if target else None)
    replaced = target["_id"] if target else None

    # Duplicate detection against stored invoices (pure rule, candidates from the repository)
    candidates = [c for c in deps.repo.duplicate_candidates(extracted, exclude_id, state.get("before_seq"))
                  if c["_id"] != replaced]
    duplicate = find_duplicate(extracted, candidates)
    if duplicate and "duplicate_candidate" not in extracted["audit_flags"]:
        extracted["audit_flags"].append("duplicate_candidate")

    vendor_issues = _vendor_issues(extracted, deps, exclude_id, state.get("before_seq"),
                                   extra_keys=state.get("history_vendor_keys") or (), skip_id=replaced)
    evidence = state.get("evidence") or field_evidence(extracted, raw_text)

    return {
        "extracted": extracted,
        "carried_flags": carried,
        "validation_errors": validation_errors,
        "duplicate": ({"invoice_id": str(duplicate["invoice"]["_id"]),
                       "invoice_no": duplicate["invoice"].get("invoice_no", ""),
                       "reason": duplicate["reason"], "detail": duplicate["detail"]}
                      if duplicate else None),
        "vendor_issues": vendor_issues,
        "evidence": evidence,
        "reissue_of": reissue_of,
    }


def _vendor_issues(extracted: dict, deps: Deps, exclude_id: Optional[str], before_seq: Optional[int],
                   extra_keys=(), skip_id: Optional[str] = None) -> list[dict]:
    """Vendor rules against the vendor's history. A correction also sees the history of the vendor name the
    invoice was first read with, so editing the vendor name cannot be used to slip past "GSTIN changed"."""
    seen: set = set()
    history: list[dict] = []
    for key in dict.fromkeys(k for k in (vendor_key(extracted.get("vendor")), *extra_keys) if k):
        for past in deps.repo.vendor_history(key, exclude_id, before_seq):
            if past["_id"] != skip_id and past["_id"] not in seen:
                seen.add(past["_id"])
                history.append(past)
    history.sort(key=lambda h: h.get("ingest_seq", 0))
    return evaluate_vendor_rules(extracted, history)


def checks_node(state: AuditState, deps: Deps) -> dict:
    """Deterministic rules + risk score. No LLM involved."""
    extra = list(state.get("vendor_issues", []))
    duplicate = state.get("duplicate")
    errors = state.get("validation_errors", [])
    if errors:
        extra.append({"field": "document", "severity": "high", "rule": "INVALID_DOCUMENT",
                      "message": "Not a valid invoice: " + " ".join(errors)})
    audit = audit_invoice(state["extracted"], extra_issues=extra)
    if duplicate:
        for issue in audit["issues"]:
            if issue.get("rule") == "DUPLICATE_INVOICE":
                issue["message"] = f"Duplicate candidate detected: {duplicate['detail']}"
    return {"audit": audit}


def route_node(state: AuditState, deps: Deps) -> dict:
    """Route to Passed / Warning / Failed. Passed invoices are final; others wait for a reviewer."""
    audit = state["audit"]
    status = audit["status"]
    if state.get("validation_errors"):
        status = "failed"  # a non-invoice can never pass
    review = AUTO_PASSED if status == "passed" else AWAITING_REVIEW
    return {"audit_status": status, "review_status": review}


def result_fields(state: AuditState) -> dict:
    """The audit-result part of an invoice document."""
    audit = state["audit"]
    return {
        "audit_status": state["audit_status"],
        "review_status": state["review_status"],
        "risk_score": audit["risk_score"],
        "issue_count": audit["issue_count"],
        "issues": audit["issues"],
        "debugging_info": audit["debugging_info"],
        "audit_flags": state["extracted"].get("audit_flags", []),
        "duplicate_of": state.get("duplicate"),
        "validation_errors": state.get("validation_errors", []),
    }
