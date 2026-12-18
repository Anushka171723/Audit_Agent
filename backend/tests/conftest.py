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


@pytest.fixture()
def client(container):
    return TestClient(create_app(container))
