from __future__ import annotations

from typing import Callable

from ..repository import Repository
from .audit_service import AuditService


class BatchService:
    def __init__(self, repo: Repository, audit: AuditService):
        self.repo = repo
        self.audit = audit

    def run(self, jobs: list[tuple[str, Callable[[str], dict]]], *, name: str, actor: str,
            is_sample: bool = False) -> dict:
        """Process each job in order (order matters: later files see earlier ones as history).
        `jobs` = [(filename, fn(batch_id) -> invoice doc)]. A failing file is recorded, not fatal."""
        batch = self.repo.insert_batch({"name": name, "actor": actor, "is_sample": is_sample, "items": [], "counts": {}})
        items, counts = [], {"passed": 0, "warning": 0, "failed": 0, "error": 0}
        for filename, job in jobs:
            try:
                doc = job(batch["_id"])
                items.append({"filename": filename, "invoice_id": doc["_id"], "audit_status": doc["audit_status"], "error": None})
                counts[doc["audit_status"]] += 1
            except Exception as error:  # noqa: BLE001 - one bad file must not sink the batch
                message = str(error) or type(error).__name__
                if type(error).__name__ == "TesseractNotFoundError":
                    message = "OCR engine unavailable: install Tesseract and make sure it is on PATH."
                rejected = type(error).__name__ == "NotAnInvoice"
                items.append({"filename": filename, "invoice_id": None, "audit_status": None, "error": message,
                              "rejected": rejected})
                counts["rejected" if rejected else "error"] = counts.get("rejected" if rejected else "error", 0) + 1
        self.repo.batches.update_one({"_id": batch["_id"]}, {"$set": {"items": items, "counts": counts}})
        return self.repo.get_batch(batch["_id"])
