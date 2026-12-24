import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

import json

import mongomock
import pytest
from fastapi.testclient import TestClient

from audit_agent.config import Settings
from audit_agent.container import build_container
from audit_agent.main import create_app


@pytest.fixture()
def settings(tmp_path) -> Settings:
    return Settings(groq_api_key="", groq_model="test-model", mongodb_uri="", mongodb_db="test",
                    upload_dir=tmp_path / "uploads", cors_origins=("http://localhost:5173",),
                    max_upload_mb=1, max_extraction_attempts=3)


@pytest.fixture()
def db():
    return mongomock.MongoClient()["test"]


def json_ocr(path: str) -> str:
    """Fake OCR: the 'image' file simply contains the text to return."""
    return Path(path).read_text(encoding="utf-8")


def json_rule_parser(text: str) -> dict:
    """Fake rule parser: the OCR text is a JSON document holding the extracted fields."""
    return json.loads(text)


@pytest.fixture()
def container(settings, db):
    c = build_container(settings, db=db, ocr=json_ocr)
    c.audit.deps.rule_parser = json_rule_parser
    return c


TEST_USER = {"name": "priya", "email": "priya@example.test", "password": "correct horse battery"}


def make_logged_in_client(app, user=TEST_USER) -> TestClient:
    """A client holding a real session cookie (registered through the API, like a browser would)."""
    c = TestClient(app)
    r = c.post("/api/auth/register", json=user)
    assert r.status_code == 201, r.text
    return c


@pytest.fixture()
def app(container):
    return create_app(container)


@pytest.fixture()
def anon_client(app):
    """No session: every protected route must answer 401."""
    return TestClient(app)


@pytest.fixture()
def client(app):
    """Logged in as TEST_USER ("priya"); the audit trail records this name for everything it does."""
    return make_logged_in_client(app)
