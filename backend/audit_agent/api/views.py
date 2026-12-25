"""Shaping stored documents into API responses (no business rules here)."""
from __future__ import annotations

from ..repository import Repository, serialize
from ..rules.audit import fired_rules

_LIST_HIDDEN = {"raw_text", "source_path", "original_extracted", "debugging_info", "carried_flags"}


def invoice_summary(doc: dict) -> dict:
    out = serialize(doc)
    for key in _LIST_HIDDEN:
        out.pop(key, None)
    out["rules_fired"] = fired_rules(doc.get("issues", []))
    return out


def invoice_detail(doc: dict, repo: Repository) -> dict:
    out = serialize(doc)
    out.pop("source_path", None)
    out.pop("carried_flags", None)
    out["rules_fired"] = fired_rules(doc.get("issues", []))
    for field, link in (("reissue_of", "reissue_of_invoice"), ("superseded_by", "superseded_by_invoice")):
        other = repo.get_invoice(doc[field]) if doc.get(field) else None
        out[link] = ({"id": other["_id"], "invoice_no": other.get("invoice_no", ""),
                      "review_status": other.get("review_status", "")} if other else None)
    out["events"] = [serialize(e) for e in repo.list_events(doc["_id"])]
    out["event_chain"] = repo.verify_event_chain(doc["_id"])
    return out
