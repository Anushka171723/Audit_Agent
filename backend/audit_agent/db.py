"""Database handle. MongoDB when MONGODB_URI is set, otherwise an in-memory demo store."""
from __future__ import annotations

import logging

from .config import Settings

log = logging.getLogger("audit_agent.db")


class DatabaseUnavailable(RuntimeError):
    """MongoDB is configured but cannot be reached. The message never contains the connection string."""


def connect(settings: Settings):
    if settings.mongodb_uri:
        from pymongo import MongoClient

        # Fail fast with a plain message. Driver errors can echo the host or credentials, so only the error type is kept,
        # and the DatabaseUnavailable is raised outside the except block so the original error is not attached to it.
        failure = None
        try:
            client = MongoClient(settings.mongodb_uri, serverSelectionTimeoutMS=5000)
            client.admin.command("ping")
        except Exception as exc:  # noqa: BLE001 - any driver failure means "cannot use this database"
            failure = type(exc).__name__
        if failure:
            raise DatabaseUnavailable(
                f"Cannot connect to MongoDB ({failure}). Check MONGODB_URI in backend/.env "
                "(copy it again from Atlas: Connect > Drivers), the Atlas network access list, and your internet connection. "
                "Leave MONGODB_URI empty to run on the in-memory demo store."
            )
        log.info("Connected to MongoDB database %r.", settings.mongodb_db)
        return client[settings.mongodb_db]

    import mongomock

    log.warning("MONGODB_URI is not set: running on an in-memory demo store; data is lost on restart.")
    return mongomock.MongoClient()[settings.mongodb_db]
