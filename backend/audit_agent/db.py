"""Database handle. MongoDB when MONGODB_URI is set, otherwise an in-memory demo store."""
from __future__ import annotations

import logging

from .config import Settings

log = logging.getLogger("audit_agent.db")


def connect(settings: Settings):
    if settings.mongodb_uri:
        from pymongo import MongoClient

        client = MongoClient(settings.mongodb_uri, serverSelectionTimeoutMS=5000)
        return client[settings.mongodb_db]

    import mongomock

    log.warning("MONGODB_URI is not set: running on an in-memory demo store; data is lost on restart.")
    return mongomock.MongoClient()[settings.mongodb_db]
