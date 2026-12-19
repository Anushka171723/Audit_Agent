from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, File, Header, HTTPException, Query, UploadFile

from ..container import Container
from ..repository import serialize
from ..rules.audit import RULE_CATALOGUE
from ..extraction.doc_gate import NotAnInvoice
from ..services.audit_service import save_upload
from .deps import get_container
from .views import invoice_detail, invoice_summary

router = APIRouter(prefix="/api")

ALLOWED_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp", ".pdf"}
AUDIT_STATUSES = {"passed", "warning", "failed"}


def actor_name(x_reviewer: Optional[str], default: str = "reviewer") -> str:
    """Who performed an action. There is no authentication: this is a self-declared label taken
    from the X-Reviewer header / request body, recorded in the audit trail as-is."""
    return (x_reviewer or default).strip()[:80] or default


@router.get("/health")
def health(c: Container = Depends(get_container)):
    return {"status": "ok", "demo_mode": c.settings.demo_mode, "llm_enabled": c.settings.llm_enabled}


@router.get("/rules")
def rules():
    return [{"rule": rule, "description": text} for rule, text in RULE_CATALOGUE.items()]


async def read_validated_upload(file: UploadFile, c: Container) -> bytes:
    from pathlib import Path

    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise HTTPException(415, f"Unsupported file type '{suffix}'. Use one of: {', '.join(sorted(ALLOWED_SUFFIXES))}")
    data = await file.read()
    if not data:
        raise HTTPException(400, "Uploaded file is empty.")
    if len(data) > c.settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, f"File exceeds {c.settings.max_upload_mb} MB.")
    return data


def audit_upload(c: Container, filename: str, data: bytes, actor: str, batch_id: str | None = None) -> dict:
    path = save_upload(c.settings.upload_dir, filename, data)
    try:
        return c.audit.audit_file(path, filename, actor=actor, batch_id=batch_id)
    except NotAnInvoice as error:
        raise HTTPException(422, str(error)) from error
    except RuntimeError as error:  # e.g. PDF support missing
        raise HTTPException(422, str(error)) from error
    except Exception as error:
        if type(error).__name__ == "TesseractNotFoundError":
            raise HTTPException(503, "OCR engine unavailable: install Tesseract and make sure it is on PATH.") from error
        raise


@router.post("/invoices/audit")
async def audit_invoice_upload(file: UploadFile = File(...), x_reviewer: Optional[str] = Header(None),
                               c: Container = Depends(get_container)):
    data = await read_validated_upload(file, c)
    doc = audit_upload(c, file.filename or "upload", data, actor_name(x_reviewer, "uploader"))
    return invoice_detail(doc, c.repo)


@router.get("/invoices")
def list_invoices(status: Optional[str] = Query(None, description="passed | warning | failed"),
                  review_status: Optional[str] = None, q: Optional[str] = None,
                  vendor: Optional[str] = None, batch_id: Optional[str] = None,
                  skip: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200),
                  c: Container = Depends(get_container)):
    if status and status not in AUDIT_STATUSES:
        raise HTTPException(422, f"status must be one of {sorted(AUDIT_STATUSES)}")
    filters = dict(audit_status=status, review_status=review_status, batch_id=batch_id,
                   vendor_key_=vendor, query=q)
    items = c.repo.list_invoices(skip=skip, limit=limit, **filters)
    return {"items": [invoice_summary(d) for d in items], "total": c.repo.count_invoices(**filters),
            "counts": c.repo.status_counts()}


@router.get("/invoices/{invoice_id}")
def get_invoice(invoice_id: str, c: Container = Depends(get_container)):
    doc = c.repo.get_invoice(invoice_id)
    if not doc:
        raise HTTPException(404, "Invoice not found")
    return invoice_detail(doc, c.repo)


@router.get("/history")
def audit_history(skip: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200),
                  action: Optional[str] = None, c: Container = Depends(get_container)):
    events = c.repo.list_all_events(skip=skip, limit=limit, action=action)
    cache: dict[str, dict] = {}
    out = []
    for event in events:
        inv = cache.get(event["invoice_id"]) or c.repo.get_invoice(event["invoice_id"]) or {}
        cache[event["invoice_id"]] = inv
        row = serialize(event)
        row["invoice_no"] = inv.get("invoice_no", "")
        row["vendor"] = inv.get("vendor", "")
        out.append(row)
    return {"items": out, "total": c.repo.count_events(action)}
