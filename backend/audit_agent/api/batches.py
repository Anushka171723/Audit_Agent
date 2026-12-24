from __future__ import annotations

import threading
from typing import Optional

from fastapi import APIRouter, Depends, File, Header, HTTPException, Query, Response, UploadFile

from ..container import Container
from ..repository import serialize
from ..samples import sample_invoices
from ..services.audit_service import save_upload
from ..services.report_service import exceptions_csv
from .deps import get_container
from .invoices import actor_name, read_validated_upload
from .views import invoice_summary

router = APIRouter(prefix="/api")

MAX_BATCH_FILES = 50


def _batch_view(c: Container, batch: dict, with_invoices: bool = True) -> dict:
    out = serialize(batch)
    if with_invoices:
        out["invoices"] = [invoice_summary(d) for d in c.repo.list_invoices(batch_id=batch["_id"], limit=500)]
    return out


@router.post("/batches")
async def create_batch(files: list[UploadFile] = File(...), name: Optional[str] = None,
                       x_reviewer: Optional[str] = Header(None), c: Container = Depends(get_container)):
    if not files:
        raise HTTPException(400, "No files uploaded.")
    if len(files) > MAX_BATCH_FILES:
        raise HTTPException(413, f"A batch can hold at most {MAX_BATCH_FILES} files.")
    actor = actor_name(x_reviewer, "uploader")

    jobs, rejected = [], []
    for f in files:
        try:
            data = await read_validated_upload(f, c)
        except HTTPException as error:
            rejected.append((f.filename or "upload", str(error.detail)))
            continue
        path = save_upload(c.settings.upload_dir, f.filename or "upload", data)
        jobs.append((f.filename or "upload",
                     lambda batch_id, path=path, filename=f.filename or "upload":
                     c.audit.audit_file(path, filename, actor=actor, batch_id=batch_id)))
    for filename, reason in rejected:  # surface validation failures as error rows
        def fail(batch_id, reason=reason):
            raise ValueError(reason)
        jobs.append((filename, fail))
    batch = c.batches.run(jobs, name=name or f"Batch of {len(files)} file(s)", actor=actor)
    return _batch_view(c, batch)


@router.get("/batches")
def list_batches(c: Container = Depends(get_container)):
    return {"items": [_batch_view(c, b, with_invoices=False) for b in c.repo.list_batches()]}


@router.get("/batches/{batch_id}")
def get_batch(batch_id: str, c: Container = Depends(get_container)):
    batch = c.repo.get_batch(batch_id)
    if not batch:
        raise HTTPException(404, "Batch not found")
    return _batch_view(c, batch)


def _csv_response(text: str, filename: str) -> Response:
    return Response(text, media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.get("/batches/{batch_id}/report.csv")
def batch_report(batch_id: str, c: Container = Depends(get_container)):
    batch = c.repo.get_batch(batch_id)
    if not batch:
        raise HTTPException(404, "Batch not found")
    invoices = list(reversed(c.repo.list_invoices(batch_id=batch_id, limit=1000)))
    errors = [{"filename": i["filename"], "error": i["error"]} for i in batch.get("items", []) if i.get("error")]
    return _csv_response(exceptions_csv(invoices, errors), f"exception-report-{batch_id[:8]}.csv")


@router.get("/reports/exceptions.csv")
def exceptions_report(unresolved_only: bool = Query(False), c: Container = Depends(get_container)):
    """Every Warning/Failed invoice in the system. unresolved_only keeps those still awaiting a reviewer."""
    invoices = list(reversed(c.repo.list_invoices(limit=1000)))
    if unresolved_only:
        invoices = [d for d in invoices if d.get("review_status") in ("awaiting_review", "correction_requested")]
    return _csv_response(exceptions_csv(invoices), "exception-report.csv")


# ---------------------------------------------------------------- sample mode
@router.get("/samples")
def describe_samples(c: Container = Depends(get_container)):
    loaded = c.repo.count_invoices(is_sample=True)
    return {"loaded": loaded > 0, "loaded_count": loaded,
            "items": [{"filename": s["filename"], "description": s["description"], "expected": s["expected"]}
                      for s in sample_invoices()],
            "note": "Fictional, synthetic invoices. Extraction (OCR/LLM) is skipped; every rule, "
                    "duplicate/vendor check and routing step runs for real."}


_SAMPLES_LOCK = threading.Lock()


@router.post("/samples/load")
def load_samples(c: Container = Depends(get_container)):
    """Run the built-in sample invoices through the real workflow. Idempotent, and safe against a
    double click or two tabs: the "already loaded?" check and the load happen under one lock, so a
    second request waits and then reports "already loaded" instead of loading a second copy."""
    with _SAMPLES_LOCK:
        return _load_samples_once(c)


def _load_samples_once(c: Container) -> dict:
    if c.repo.count_invoices(is_sample=True):
        batch = next((b for b in c.repo.list_batches() if b.get("is_sample")), None)
        return {"already_loaded": True, "batch": _batch_view(c, batch) if batch else None}
    jobs = [(s["filename"], lambda batch_id, s=s: c.audit.audit_prefilled(
        raw_text=s["raw_text"], extracted=s["extracted"], filename=s["filename"], actor="sample-loader",
        batch_id=batch_id, is_sample=True)) for s in sample_invoices()]
    batch = c.batches.run(jobs, name="Sample invoices (synthetic)", actor="sample-loader", is_sample=True)
    return {"already_loaded": False, "batch": _batch_view(c, batch)}


@router.get("/evaluation")
def evaluation():
    """Re-run the fixed evaluation set (synthetic seeded defects) and return the measured results."""
    from ..evaluation.runner import run_evaluation
    return run_evaluation()
