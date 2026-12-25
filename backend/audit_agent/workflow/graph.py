"""LangGraph workflows.

audit graph   START -> ocr -> extract <-(retry on malformed LLM output)-> ... -> prepare -> checks
              -> score -> {passed | warning | failed}  -> END
              'warning' and 'failed' park the invoice in the review queue (awaiting_review): that is
              the human-approval workflow state. The invoice document in MongoDB is the durable
              record of that state; a reviewer's action resumes it through the review graph.

review graph  START -> guard -> {approve | reject | request_correction | correct}
              'correct' applies the field edits and re-runs prepare -> checks -> score -> route.
"""
from __future__ import annotations

import copy
from functools import partial
from typing import Any, Optional

from langgraph.graph import END, START, StateGraph

from . import nodes
from .nodes import AuditState, Deps
from .review_state import (
    APPROVED, AUTO_PASSED, AWAITING_REVIEW, CORRECTION_REQUESTED, DECISION_TARGET, REJECTED,
    TransitionError, check_transition,
)

NUMERIC_FIELDS = {"amount", "discount", "tax", "total"}
TEXT_FIELDS = {"document_type", "invoice_no", "date", "vendor", "customer_name", "gstin", "category",
               "classification", "payment_method", "ocr_quality"}
CORRECTABLE_FIELDS = NUMERIC_FIELDS | TEXT_FIELDS | {"items"}


class ReviewState(AuditState, total=False):
    action: str
    reviewer: str
    note: str
    updates: dict
    reason: str
    confirmed: bool
    current_review_status: str
    current_audit_status: str
    changed_fields: dict


# --------------------------------------------------------------------------- shared routing
def _status_nodes(builder: StateGraph, deps: Deps) -> None:
    """score -> one of three routing nodes (Passed / Warning / Failed)."""
    builder.add_node("score", partial(nodes.route_node, deps=deps))
    builder.add_node("passed", lambda s: {"review_status": AUTO_PASSED})
    builder.add_node("warning", lambda s: {"review_status": AWAITING_REVIEW})
    builder.add_node("failed", lambda s: {"review_status": AWAITING_REVIEW})
    builder.add_conditional_edges("score", lambda s: s["audit_status"],
                                  {"passed": "passed", "warning": "warning", "failed": "failed"})
    for name in ("passed", "warning", "failed"):
        builder.add_edge(name, END)


def build_audit_graph(deps: Deps):
    b = StateGraph(AuditState)
    b.add_node("ocr", partial(nodes.ocr_node, deps=deps))
    b.add_node("gate", partial(nodes.gate_node, deps=deps))
    b.add_node("extract", partial(nodes.extract_node, deps=deps))
    b.add_node("fallback", partial(nodes.fallback_node, deps=deps))
    b.add_node("prepare", partial(nodes.prepare_node, deps=deps))
    b.add_node("checks", partial(nodes.checks_node, deps=deps))
    _status_nodes(b, deps)

    b.add_edge(START, "ocr")
    b.add_edge("ocr", "gate")
    b.add_conditional_edges("gate", nodes.route_after_gate, {"extract": "extract", "stop": END})
    b.add_conditional_edges("extract", nodes.route_after_extract,
                            {"extract": "extract", "fallback": "fallback", "prepare": "prepare"})
    b.add_edge("fallback", "prepare")
    b.add_edge("prepare", "checks")
    b.add_edge("checks", "score")
    return b.compile()


# --------------------------------------------------------------------------- review graph
def coerce_updates(updates: dict) -> dict:
    clean: dict[str, Any] = {}
    for key, value in updates.items():
        if key not in CORRECTABLE_FIELDS:
            raise TransitionError(f"Field '{key}' cannot be corrected. Allowed: {sorted(CORRECTABLE_FIELDS)}", 422)
        if key in NUMERIC_FIELDS:
            try:
                clean[key] = float(value) if value not in (None, "") else 0.0
            except (TypeError, ValueError) as error:
                raise TransitionError(f"Field '{key}' must be a number.", 422) from error
        elif key == "items":
            if not isinstance(value, list) or not all(isinstance(i, dict) for i in value):
                raise TransitionError("Field 'items' must be a list of objects.", 422)
            clean[key] = value
        else:
            clean[key] = str(value or "").strip()
    return clean


def build_review_graph(deps: Deps):
    def guard(state: ReviewState) -> dict:
        check_transition(state["current_review_status"], state["action"],
                         audit_status=state["current_audit_status"], note=state.get("note", ""),
                         reason=state.get("reason", ""), confirmed=bool(state.get("confirmed")))
        return {}

    def decide(state: ReviewState) -> dict:
        return {"review_status": DECISION_TARGET[state["action"]], "audit_status": state["current_audit_status"]}

    def apply_corrections(state: ReviewState) -> dict:
        updates = coerce_updates(state.get("updates") or {})
        if not updates:
            raise TransitionError("No field changes were provided.", 422)
        extracted = copy.deepcopy(state["extracted"])
        changed = {k: {"from": extracted.get(k), "to": v} for k, v in updates.items() if extracted.get(k) != v}
        if not changed:
            raise TransitionError("The submitted values are identical to the current ones.", 422)
        extracted.update(updates)
        return {"extracted": extracted, "changed_fields": changed, "extraction_method": "manual_correction",
                "evidence": None, "exclude_id": state["exclude_id"],
                "before_seq": state["before_seq"]}

    b = StateGraph(ReviewState)
    b.add_node("guard", guard)
    for name in ("approve", "reject", "request_correction"):
        b.add_node(name, decide)
    b.add_node("correct", apply_corrections)
    b.add_node("prepare", partial(nodes.prepare_node, deps=deps))
    b.add_node("checks", partial(nodes.checks_node, deps=deps))
    _status_nodes(b, deps)

    b.add_edge(START, "guard")
    b.add_conditional_edges("guard", lambda s: s["action"],
                            {a: a for a in ("approve", "reject", "request_correction", "correct")})
    for name in ("approve", "reject", "request_correction"):
        b.add_edge(name, END)
    b.add_edge("correct", "prepare")
    b.add_edge("prepare", "checks")
    b.add_edge("checks", "score")
    return b.compile()
