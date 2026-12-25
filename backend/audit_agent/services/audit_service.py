"""Audit orchestration. API route handlers call this; they contain no business logic."""
from __future__ import annotations

import copy
from pathlib import Path
from typing import Optional

from ..config import Settings
from ..extraction.llm import Extractor
from ..repository import Repository
from ..rules.audit import fired_rules
from ..workflow.graph import build_audit_graph
from ..workflow.nodes import EXTRACTED_FIELDS, AuditState, Deps, result_fields


def _default_ocr(path: str) -> str:
    from ..extraction.ocr import extract_text_from_file
    return extract_text_from_file(path)


def _default_rule_parser(text: str) -> dict:
    from ..extraction.parser import parse_invoice_text_with_rules
    return parse_invoice_text_with_rules(text)


class AuditService:
    def __init__(self, repo: Repository, settings: Settings, *, extractor: Optional[Extractor] = None,
                 ocr=None, rule_parser=None):
        self.repo = repo
        self.settings = settings
        self.deps = Deps(repo=repo, settings=settings, extractor=extractor,
                         ocr=ocr or _default_ocr, rule_parser=rule_parser or _default_rule_parser)
        self.graph = build_audit_graph(self.deps)

    # ------------------------------------------------------------------ public API
    def audit_file(self, file_path: str, filename: str, *, actor: str = "system",
                   batch_id: str | None = None) -> dict:
        state = self._run({"file_path": file_path, "filename": filename})
        return self._persist(state, filename=filename, actor=actor, batch_id=batch_id,
                             is_sample=False, source_path=file_path)

    def audit_text(self, raw_text: str, filename: str, *, actor: str = "system", batch_id: str | None = None) -> dict:
        """Audit OCR text that is already available: skips OCR, runs extraction + everything after."""
        state = self._run({"filename": filename, "raw_text": raw_text})
        return self._persist(state, filename=filename, actor=actor, batch_id=batch_id, is_sample=False)

    def audit_prefilled(self, *, raw_text: str, extracted: dict, filename: str, actor: str = "system",
                        batch_id: str | None = None, is_sample: bool = False) -> dict:
        """Audit already-extracted fields (sample mode, evaluation set, tests). OCR and LLM are
        skipped; every deterministic step still runs."""
        state = self._run({"filename": filename, "raw_text": raw_text, "extracted": copy.deepcopy(extracted),
                           "extraction_method": "prefilled"})
        return self._persist(state, filename=filename, actor=actor, batch_id=batch_id, is_sample=is_sample)

    # ------------------------------------------------------------------ pipeline
    def _run(self, state: AuditState) -> AuditState:
        """Run the LangGraph audit workflow: OCR -> extraction (retry) -> checks -> score -> route."""
        result = self.graph.invoke({**state, "check_reissue": True})
        gate = result.get("gate")
        if gate and not gate["is_invoice"]:  # rejected: nothing is persisted, queued or counted
            from ..extraction.doc_gate import GateResult, NotAnInvoice
            raise NotAnInvoice(GateResult(**gate))
        return result

    # ------------------------------------------------------------------ persistence
    def _persist(self, state: AuditState, *, filename: str, actor: str, batch_id: str | None,
                 is_sample: bool, source_path: str | None = None) -> dict:
        extracted = state["extracted"]
        doc = {k: extracted.get(k) for k in EXTRACTED_FIELDS}
        doc.update(result_fields(state))
        doc.update({
            "source_filename": filename,
            "source_path": source_path,
            "batch_id": batch_id,
            "is_sample": is_sample,
            "raw_text": state.get("raw_text", ""),
            "extraction": {
                "method": state.get("extraction_method"),
                "attempts": state.get("extraction_attempts", 0),
                "errors": state.get("extraction_errors", []),
                "field_evidence": state.get("evidence", {}),
            },
            "carried_flags": state.get("carried_flags", []),
            "original_extracted": {k: copy.deepcopy(extracted.get(k)) for k in EXTRACTED_FIELDS},
            "corrections_count": 0,
        })
        reissue = state.get("reissue_of")
        doc["reissue_of"] = reissue["invoice_id"] if reissue else None
        doc = self.repo.insert_invoice(doc)
        self.repo.add_event(
            invoice_id=doc["_id"], actor=actor, action="audited", previous_status=None,
            new_status=doc["review_status"], note="",
            details={"audit_status": doc["audit_status"], "risk_score": doc["risk_score"],
                     "rules_fired": fired_rules(doc["issues"]),
                     "extraction_method": state.get("extraction_method"),
                     "duplicate_of": (doc.get("duplicate_of") or {}).get("invoice_id")},
        )
        if reissue:  # after "audited", so each trail reads in the order things happened
            self._link_reissue(doc, reissue, actor)
        return doc


    def _link_reissue(self, new: dict, old: dict, actor: str) -> None:
        """The vendor reissued a correction-requested invoice: the old one is superseded, the new one stands on its
        own (it was audited fresh). Both audit trails say so."""
        old_id = old["invoice_id"]
        before = self.repo.get_invoice(old_id)
        self.repo.update_invoice(old_id, {"review_status": "superseded", "superseded_by": new["_id"]})
        self.repo.add_event(
            invoice_id=old_id, actor=actor, action="superseded", previous_status=before["review_status"],
            new_status="superseded", note=f"Replaced by the vendor's reissue ({new.get('invoice_no') or new['_id']})",
            details={"superseded_by": new["_id"], "superseded_by_invoice_no": new.get("invoice_no", "")},
        )
        self.repo.add_event(
            invoice_id=new["_id"], actor=actor, action="reissue_linked", previous_status=new["review_status"],
            new_status=new["review_status"], note=f"Reissue of {old.get('invoice_no') or old_id}",
            details={"reissue_of": old_id, "reissue_of_invoice_no": old.get("invoice_no", "")},
        )


def save_upload(upload_dir: Path, filename: str, data: bytes) -> str:
    """Store an uploaded file under a collision-proof name and return its path."""
    import uuid
    upload_dir.mkdir(parents=True, exist_ok=True)
    safe = "".join(c for c in Path(filename).name if c.isalnum() or c in "._-") or "upload"
    path = upload_dir / f"{uuid.uuid4().hex[:12]}_{safe}"
    path.write_bytes(data)
    return str(path)
