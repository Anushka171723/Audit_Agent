"""Wires settings, database and services together. One container per app instance."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .auth import AuthService
from .config import Settings, load_settings
from .db import connect
from .extraction.llm import Extractor, make_groq_extractor
from .repository import Repository
from .services.audit_service import AuditService
from .services.batch_service import BatchService
from .services.chat_service import ChatService
from .services.review_service import ReviewService


@dataclass
class Container:
    settings: Settings
    repo: Repository
    audit: AuditService
    review: ReviewService
    batches: BatchService
    chat: ChatService
    auth: AuthService


def build_container(settings: Settings | None = None, db=None, extractor: Optional[Extractor] = None,
                    ocr=None) -> Container:
    settings = settings or load_settings()
    repo = Repository(db if db is not None else connect(settings))
    if extractor is None and settings.llm_enabled:
        extractor = make_groq_extractor(settings.groq_api_key, settings.groq_model)
    audit = AuditService(repo, settings, extractor=extractor, ocr=ocr)
    return Container(settings=settings, repo=repo, audit=audit, review=ReviewService(repo, audit.deps),
                     batches=BatchService(repo, audit), chat=ChatService(repo, settings), auth=AuthService(repo, settings))
