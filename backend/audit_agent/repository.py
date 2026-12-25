"""MongoDB access. The only module that talks to collections directly.

Audit events are append-only at the application level: this class exposes `add_event` and read
methods but no update/delete for events, and every event carries a SHA-256 hash chained to the
previous event of the same invoice so tampering with stored history is detectable
(`verify_event_chain`). This is tamper-*evidence*, not database-enforced immutability.
"""
from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

INVOICES = "invoices"
EVENTS = "audit_events"
USERS = "users"
BATCHES = "batches"

_HASHED_FIELDS = ("event_id", "invoice_id", "timestamp", "actor", "action",
                  "previous_status", "new_status", "note", "details")


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def vendor_key(vendor: object) -> str:
    return re.sub(r"\s+", " ", str(vendor or "").strip().lower())


def _iso(value: Any) -> Any:
    return value.isoformat() + "Z" if isinstance(value, datetime) else value


def serialize(doc: Optional[dict]) -> Optional[dict]:
    """Mongo document -> JSON-friendly dict (`_id` -> `id`, datetimes -> ISO strings)."""
    if doc is None:
        return None
    out: dict = {}
    for key, value in doc.items():
        if key == "_id":
            out["id"] = str(value)
        elif isinstance(value, datetime):
            out[key] = _iso(value)
        elif isinstance(value, dict):
            out[key] = serialize(value)
        elif isinstance(value, list):
            out[key] = [serialize(v) if isinstance(v, dict) else _iso(v) for v in value]
        else:
            out[key] = value
    return out


def _canonical(payload: dict) -> str:
    return json.dumps(payload, sort_keys=True, default=_iso, separators=(",", ":"), ensure_ascii=False)


def compute_event_hash(event: dict, prev_hash: str) -> str:
    material = {k: event.get(k) for k in _HASHED_FIELDS}
    return hashlib.sha256((prev_hash + _canonical(material)).encode("utf-8")).hexdigest()


class Repository:
    def __init__(self, db):
        self.db = db
        self.invoices = db[INVOICES]
        self.events = db[EVENTS]
        self.batches = db[BATCHES]
        self.users = db[USERS]
        self.users.create_index("email", unique=True)

    # ------------------------------------------------------------ invoices
    def insert_invoice(self, doc: dict) -> dict:
        doc = dict(doc)
        doc.setdefault("_id", uuid.uuid4().hex)
        now = utcnow()
        doc.setdefault("created_at", now)
        doc["updated_at"] = now
        doc["vendor_key"] = vendor_key(doc.get("vendor"))
        # Monotonic ingest order. created_at only has one-second resolution and ties inside a batch,
        # so "was this invoice audited before that one?" is decided by ingest_seq.
        last = self.invoices.find_one({}, sort=[("ingest_seq", -1)])
        doc["ingest_seq"] = (last.get("ingest_seq", 0) + 1) if last else 1
        self.invoices.insert_one(doc)
        return doc

    def get_invoice(self, invoice_id: str) -> Optional[dict]:
        return self.invoices.find_one({"_id": invoice_id})

    def update_invoice(self, invoice_id: str, updates: dict) -> None:
        updates = dict(updates)
        updates["updated_at"] = utcnow()
        if "vendor" in updates:
            updates["vendor_key"] = vendor_key(updates["vendor"])
        self.invoices.update_one({"_id": invoice_id}, {"$set": updates})

    def list_invoices(self, *, audit_status: str | None = None, review_status: str | None = None,
                      batch_id: str | None = None, vendor_key_: str | None = None,
                      is_sample: bool | None = None, query: str | None = None,
                      skip: int = 0, limit: int = 100) -> list[dict]:
        return list(self._find(audit_status, review_status, batch_id, vendor_key_, is_sample, query)
                    .sort("ingest_seq", -1).skip(skip).limit(limit))

    def count_invoices(self, **filters) -> int:
        return self.invoices.count_documents(self._query(**{
            "audit_status": filters.get("audit_status"), "review_status": filters.get("review_status"),
            "batch_id": filters.get("batch_id"), "vendor_key_": filters.get("vendor_key_"),
            "is_sample": filters.get("is_sample"), "query": filters.get("query")}))

    def _query(self, audit_status=None, review_status=None, batch_id=None, vendor_key_=None,
               is_sample=None, query=None) -> dict:
        q: dict = {}
        if audit_status:
            q["audit_status"] = audit_status
        if review_status:
            values = [v for v in review_status.split(",") if v]
            q["review_status"] = values[0] if len(values) == 1 else {"$in": values}
        if batch_id:
            q["batch_id"] = batch_id
        if vendor_key_:
            q["vendor_key"] = vendor_key_
        if is_sample is not None:
            q["is_sample"] = is_sample
        if query:
            pattern = {"$regex": re.escape(query), "$options": "i"}
            q["$or"] = [{"invoice_no": pattern}, {"vendor": pattern}, {"customer_name": pattern}]
        return q

    def _find(self, *args):
        return self.invoices.find(self._query(*args))

    def status_counts(self) -> dict:
        counts = {"passed": 0, "warning": 0, "failed": 0}
        for status in counts:
            counts[status] = self.invoices.count_documents({"audit_status": status})
        counts["awaiting_review"] = self.invoices.count_documents({"review_status": "awaiting_review"})
        counts["total"] = self.invoices.count_documents({})
        return counts

    def duplicate_candidates(self, record: dict, exclude_id: str | None = None,
                             before_seq: int | None = None) -> list[dict]:
        """Stored invoices that could be duplicates of `record` (same number or same vendor).
        Rejected invoices are not considered duplicate targets. `before_seq` limits the search to
        invoices ingested earlier (used when re-checking an already stored invoice)."""
        clauses: list[dict] = []
        invoice_no = str(record.get("invoice_no") or "").strip()
        if invoice_no:
            clauses.append({"invoice_no": invoice_no})
        key = vendor_key(record.get("vendor"))
        if key:
            clauses.append({"vendor_key": key})
        if not clauses:
            return []
        query: dict = {"$or": clauses, "review_status": {"$nin": ["rejected", "superseded"]}}
        if exclude_id:
            query["_id"] = {"$ne": exclude_id}
        if before_seq is not None:
            query["ingest_seq"] = {"$lt": before_seq}
        return list(self.invoices.find(query).sort("ingest_seq", 1))

    def vendor_history(self, key: str, exclude_id: str | None = None,
                       before_seq: int | None = None) -> list[dict]:
        """Prior, non-rejected invoices of a vendor (the baseline for anomaly rules), oldest first."""
        if not key:
            return []
        query: dict = {"vendor_key": key, "review_status": {"$nin": ["rejected", "superseded"]}}
        if exclude_id:
            query["_id"] = {"$ne": exclude_id}
        if before_seq is not None:
            query["ingest_seq"] = {"$lt": before_seq}
        return list(self.invoices.find(query).sort("ingest_seq", 1))

    def find_reissue_target(self, record: dict) -> dict | None:
        """The correction-requested invoice (same vendor, same invoice number) that `record` reissues, if any.
        If several wait, the most recent one is replaced."""
        key = vendor_key(record.get("vendor"))
        number = str(record.get("invoice_no") or "").strip().lower()
        if not key or not number:
            return None
        waiting = self.invoices.find({"vendor_key": key, "review_status": "correction_requested"}).sort("ingest_seq", -1)
        return next((d for d in waiting if str(d.get("invoice_no") or "").strip().lower() == number), None)

    def all_vendor_keys(self) -> list[str]:
        return sorted(k for k in self.invoices.distinct("vendor_key") if k)

    # ------------------------------------------------------------ users
    def insert_user(self, doc: dict) -> dict:
        doc = dict(doc)
        doc.setdefault("_id", uuid.uuid4().hex)
        doc.setdefault("created_at", datetime.now(timezone.utc))
        self.users.insert_one(doc)  # DuplicateKeyError on a second account with the same email
        return doc

    def get_user_by_email(self, email: str) -> dict | None:
        return self.users.find_one({"email": email})

    def get_user(self, user_id: str) -> dict | None:
        return self.users.find_one({"_id": user_id})

    def bump_session_version(self, user_id: str) -> None:
        self.users.update_one({"_id": user_id}, {"$inc": {"session_version": 1}})

    # ------------------------------------------------------------ events
    def add_event(self, *, invoice_id: str, actor: str, action: str, previous_status: str | None,
                  new_status: str | None, note: str = "", details: dict | None = None) -> dict:
        last = self.events.find_one({"invoice_id": invoice_id}, sort=[("seq", -1)])
        prev_hash = last["hash"] if last else ""
        event = {
            "_id": uuid.uuid4().hex,
            "event_id": None,
            "invoice_id": invoice_id,
            "seq": (last["seq"] + 1) if last else 1,
            "timestamp": utcnow(),
            "actor": actor,
            "action": action,
            "previous_status": previous_status,
            "new_status": new_status,
            "note": note or "",
            "details": details or {},
            "prev_hash": prev_hash,
        }
        event["event_id"] = event["_id"]
        event["hash"] = compute_event_hash(event, prev_hash)
        self.events.insert_one(event)
        return event

    def list_events(self, invoice_id: str) -> list[dict]:
        return list(self.events.find({"invoice_id": invoice_id}).sort("seq", 1))

    def list_all_events(self, *, skip: int = 0, limit: int = 100, action: str | None = None) -> list[dict]:
        query = {"action": action} if action else {}
        return list(self.events.find(query).sort("timestamp", -1).skip(skip).limit(limit))

    def count_events(self, action: str | None = None) -> int:
        return self.events.count_documents({"action": action} if action else {})

    def verify_event_chain(self, invoice_id: str) -> dict:
        prev_hash = ""
        for expected_seq, event in enumerate(self.list_events(invoice_id), start=1):
            if event.get("seq") != expected_seq or event.get("prev_hash") != prev_hash:
                return {"valid": False, "broken_at_seq": expected_seq}
            if compute_event_hash(event, prev_hash) != event.get("hash"):
                return {"valid": False, "broken_at_seq": expected_seq}
            prev_hash = event["hash"]
        return {"valid": True, "broken_at_seq": None}

    # ------------------------------------------------------------ batches
    def insert_batch(self, doc: dict) -> dict:
        doc = dict(doc)
        doc.setdefault("_id", uuid.uuid4().hex)
        doc.setdefault("created_at", utcnow())
        self.batches.insert_one(doc)
        return doc

    def get_batch(self, batch_id: str) -> Optional[dict]:
        return self.batches.find_one({"_id": batch_id})

    def list_batches(self, limit: int = 50) -> list[dict]:
        return list(self.batches.find().sort("created_at", -1).limit(limit))
