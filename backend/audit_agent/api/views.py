"""Shaping stored documents into API responses (no business rules here)."""
from __future__ import annotations

from ..repository import Repository, serialize

_LIST_HIDDEN = {"raw_text", "source_path", "original_extracted", "debugging_info", "carried_flags"}


def invoice_summary(doc: dict) -> dict:
    out = serialize(doc)
    for key in _LIST_HIDDEN:
        out.pop(key, None)
    out["rules_fired"] = sorted({i.get("rule", "") for i in doc.get("issues", [])})
    return out


def invoice_detail(doc: dict, repo: Repository) -> dict:
    out = serialize(doc)
    out.pop("source_path", None)
    out.pop("carried_flags", None)
    out["rules_fired"] = sorted({i.get("rule", "") for i in doc.get("issues", [])})
    out["events"] = [serialize(e) for e in repo.list_events(doc["_id"])]
    out["event_chain"] = repo.verify_event_chain(doc["_id"])
    return out
