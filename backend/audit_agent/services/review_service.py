"""Reviewer actions on audited invoices. Decisions and corrections run through the LangGraph
review workflow; this service persists the result and appends the audit-trail event."""
from __future__ import annotations

import copy

from ..repository import Repository
from ..rules.audit import fired_rules
from ..workflow.graph import ReviewState, build_review_graph
from ..workflow.nodes import EXTRACTED_FIELDS, Deps, result_fields
from ..repository import vendor_key
from ..workflow.review_state import CORRECTION_REASON_LABEL, TransitionError

EVENT_NAME = {"approve": "approved", "reject": "rejected", "request_correction": "correction_requested"}


class ReviewService:
    def __init__(self, repo: Repository, deps: Deps):
        self.repo = repo
        self.graph = build_review_graph(deps)

    def act(self, invoice_id: str, action: str, *, reviewer: str, note: str = "",
            updates: dict | None = None, reason: str = "", confirmed: bool = False) -> dict:
        doc = self.repo.get_invoice(invoice_id)
        if doc is None:
            raise LookupError("Invoice not found")

        state: ReviewState = {
            "action": action, "reviewer": reviewer, "note": (note or "").strip(),
            "updates": updates or {}, "reason": reason or "", "confirmed": bool(confirmed),
            "history_vendor_keys": [vendor_key((doc.get("original_extracted") or {}).get("vendor"))],
            "current_review_status": doc["review_status"], "current_audit_status": doc["audit_status"],
            "extracted": {k: copy.deepcopy(doc.get(k)) for k in EXTRACTED_FIELDS} | {"audit_flags": []},
            "raw_text": doc.get("raw_text", ""), "carried_flags": doc.get("carried_flags", []),
            "exclude_id": invoice_id, "before_seq": doc.get("ingest_seq"),
            "extraction_method": doc.get("extraction", {}).get("method"),
        }
        result = self.graph.invoke(state)  # raises TransitionError for illegal / invalid requests

        previous_review, previous_audit = doc["review_status"], doc["audit_status"]
        if action == "correct":
            return self._apply_correction(doc, result, reviewer, state["note"], previous_review, previous_audit)

        self.repo.update_invoice(invoice_id, {"review_status": result["review_status"]})
        self.repo.add_event(
            invoice_id=invoice_id, actor=reviewer, action=EVENT_NAME[action],
            previous_status=previous_review, new_status=result["review_status"], note=state["note"],
            details={"audit_status": previous_audit, "risk_score": doc["risk_score"],
                     # approving over audit findings is an override: the reason is the note above
                     **({"override": True, "override_reason": state["note"]}
                        if action == "approve" and previous_audit != "passed" else {})},
        )
        return self.repo.get_invoice(invoice_id)

    def _apply_correction(self, doc: dict, result: dict, reviewer: str, note: str,
                          previous_review: str, previous_audit: str) -> dict:
        extracted = result["extracted"]
        changed = result["changed_fields"]
        evidence = dict(result.get("evidence") or {})
        for field in changed:
            if field in evidence:
                evidence[field] = {**evidence[field], "grounding": "manual"}
        extraction = dict(doc.get("extraction", {}))
        extraction["field_evidence"] = evidence

        updates = {k: extracted.get(k) for k in EXTRACTED_FIELDS}
        updates.update(result_fields(result))
        updates.update({"extraction": extraction, "corrections_count": doc.get("corrections_count", 0) + 1})
        self.repo.update_invoice(doc["_id"], updates)
        self.repo.add_event(
            invoice_id=doc["_id"], actor=reviewer, action="fields_corrected",
            previous_status=previous_review, new_status=result["review_status"], note=note,
            details={
                "changed_fields": changed,
                "audit_status_before": previous_audit, "audit_status_after": result["audit_status"],
                "risk_score_before": doc["risk_score"], "risk_score_after": result["audit"]["risk_score"],
                "rules_fired": fired_rules(result["audit"]["issues"]),
                "checks_rerun": True,
                "reason": CORRECTION_REASON_LABEL,
                "confirmed_against_original": True,
                "reviewer": reviewer,
            },
        )
        return self.repo.get_invoice(doc["_id"])
