"""Settings: empty values (as shipped in .env.example) must fall back to defaults, not become "" or crash."""
from audit_agent.config import BACKEND_DIR, load_settings

OPTIONAL = ("UPLOAD_DIR", "MAX_UPLOAD_MB", "MAX_EXTRACTION_ATTEMPTS", "MONGODB_DB", "CORS_ORIGINS", "GROQ_MODEL")


def test_empty_optional_values_use_defaults(monkeypatch):
    for name in OPTIONAL:
        monkeypatch.setenv(name, "")
    s = load_settings()
    assert s.upload_dir == BACKEND_DIR / "data" / "uploads"  # not the current directory
    assert s.max_upload_mb == 10 and s.max_extraction_attempts == 3
    assert s.mongodb_db == "audit_agent" and s.groq_model and "localhost:5173" in ",".join(s.cors_origins)


def test_empty_secrets_mean_demo_mode_and_no_llm(monkeypatch):
    monkeypatch.setenv("MONGODB_URI", "")
    monkeypatch.setenv("GROQ_API_KEY", "   ")
    s = load_settings()
    assert s.demo_mode and not s.llm_enabled


def test_explicit_values_are_respected(monkeypatch, tmp_path):
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path))
    monkeypatch.setenv("MAX_UPLOAD_MB", "25")
    s = load_settings()
    assert s.upload_dir == tmp_path and s.max_upload_mb == 25
