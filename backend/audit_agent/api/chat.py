from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..container import Container
from .deps import get_container

router = APIRouter(prefix="/api")


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000)
    invoice_id: Optional[str] = None


@router.post("/chat")
def chat(body: ChatRequest, c: Container = Depends(get_container)):
    try:
        return c.chat.answer(body.question, body.invoice_id)
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
