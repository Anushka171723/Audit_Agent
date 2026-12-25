from __future__ import annotations

from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from ..container import Container
from ..workflow.review_state import TransitionError
from .deps import get_container, require_user
from .views import invoice_detail, invoice_summary

router = APIRouter(prefix="/api")


class ReviewRequest(BaseModel):
    action: Literal["approve", "reject", "request_correction"]
    note: str = Field("", max_length=2000)


class CorrectionRequest(BaseModel):
    updates: dict
    note: str = Field("", max_length=2000)
    reason: str = Field("", max_length=100)        # must be "extraction_misread"
    confirmed: bool = False                        # "I checked this against the original invoice document"


def _run(c: Container, invoice_id: str, action: str, reviewer: str, note: str, updates: dict | None = None,
         reason: str = "", confirmed: bool = False):
    try:
        doc = c.review.act(invoice_id, action, reviewer=reviewer, note=note, updates=updates,
                           reason=reason, confirmed=confirmed)
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
    except TransitionError as error:
        raise HTTPException(error.status, str(error)) from error
    return invoice_detail(doc, c.repo)


@router.get("/review-queue")
def review_queue(skip: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200),
                 c: Container = Depends(get_container)):
    """Invoices waiting on a reviewer: Warning/Failed audits that have not been decided yet."""
    filters = {"review_status": "awaiting_review"}   # correction-requested invoices wait for the vendor, not for a reviewer
    items = c.repo.list_invoices(skip=skip, limit=limit, **filters)
    return {"items": [invoice_summary(d) for d in items], "total": c.repo.count_invoices(**filters)}


@router.post("/invoices/{invoice_id}/review")
def review_invoice(invoice_id: str, body: ReviewRequest, user: dict = Depends(require_user),
                   c: Container = Depends(get_container)):
    return _run(c, invoice_id, body.action, user["name"], body.note)


@router.post("/invoices/{invoice_id}/corrections")
def correct_invoice(invoice_id: str, body: CorrectionRequest, user: dict = Depends(require_user),
                    c: Container = Depends(get_container)):
    return _run(c, invoice_id, "correct", user["name"], body.note, body.updates, body.reason, body.confirmed)
