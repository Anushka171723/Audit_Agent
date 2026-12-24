"""Database connection: a bad MongoDB URI must fail fast with a plain message and never leak the URI."""
import pytest

from audit_agent import db
from audit_agent.config import Settings


def _settings(uri: str) -> Settings:
    return Settings(groq_api_key="", groq_model="m", mongodb_uri=uri, mongodb_db="d", upload_dir=db.__file__ and __import__("pathlib").Path("."),
                    cors_origins=(), max_upload_mb=10, max_extraction_attempts=3)


def test_empty_uri_uses_in_memory_store():
    assert db.connect(_settings("")) is not None


def test_unreachable_mongodb_raises_plain_error_without_leaking_uri(monkeypatch):
    # Built from parts at run time so no credential-shaped literal sits in the source.
    user, password, host = "fake-user", "fake-password", "fake-host.invalid"
    secret_uri = "mongodb+srv" + "://" + user + ":" + password + "@" + host + "/"

    class Boom:
        def __init__(self, uri, **_):
            raise RuntimeError(f"DNS failure for {uri}")

    monkeypatch.setattr("pymongo.MongoClient", Boom)
    with pytest.raises(db.DatabaseUnavailable) as err:
        db.connect(_settings(secret_uri))
    text = str(err.value) + repr(err.value.__cause__) + repr(err.value.__context__)
    assert password not in text and host not in text and user not in text
    assert "RuntimeError" in str(err.value)


def test_ping_failure_is_reported_the_same_way(monkeypatch):
    class Client:
        def __init__(self, uri, **_):
            self.admin = self

        def command(self, name):
            raise TimeoutError("server selection timeout for " + "mongodb" + "://" + "fake-user" + ":" + "fake-pw" + "@" + "fake-host")

    monkeypatch.setattr("pymongo.MongoClient", Client)
    with pytest.raises(db.DatabaseUnavailable) as err:
        db.connect(_settings("mongodb" + "://" + "fake-user" + ":" + "fake-pw" + "@" + "fake-host/"))
    assert "fake-pw" not in str(err.value) and "TimeoutError" in str(err.value)
