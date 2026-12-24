"""Runtime configuration. Every secret comes from environment variables (see .env.example)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BACKEND_DIR = Path(__file__).resolve().parent.parent

# Groq retires models over time (llama-3.3-70b-versatile now returns 404 model_not_found), so the model is
# configurable with GROQ_MODEL. This is the default when it is not set.
DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"


def groq_model() -> str:
    """The Groq model name, read when needed so every LLM call (extraction, chat) uses the same one."""
    return os.getenv("GROQ_MODEL") or DEFAULT_GROQ_MODEL


@dataclass(frozen=True)
class Settings:
    groq_api_key: str
    groq_model: str
    mongodb_uri: str
    mongodb_db: str
    upload_dir: Path
    cors_origins: tuple[str, ...]
    max_upload_mb: int
    max_extraction_attempts: int
    # Session cookie signing. Empty = a random per-process secret (sessions end when the API restarts).
    jwt_secret: str = ""
    session_hours: int = 12
    cookie_secure: bool = False  # set COOKIE_SECURE=true when served over HTTPS

    @property
    def demo_mode(self) -> bool:
        """No MongoDB configured -> the API runs on an in-memory store (data is lost on restart)."""
        return not self.mongodb_uri

    @property
    def llm_enabled(self) -> bool:
        return bool(self.groq_api_key)


def _env(name: str, default: str = "") -> str:
    """An environment value, or the default when it is unset *or empty*. (.env.example ships empty
    placeholders such as UPLOAD_DIR=, and os.getenv would return "" for those instead of the default.)"""
    return (os.getenv(name) or "").strip() or default


def load_settings() -> Settings:
    origins = _env("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    return Settings(
        groq_api_key=_env("GROQ_API_KEY"),
        groq_model=groq_model(),
        mongodb_uri=_env("MONGODB_URI"),
        mongodb_db=_env("MONGODB_DB", "audit_agent"),
        upload_dir=Path(_env("UPLOAD_DIR", str(BACKEND_DIR / "data" / "uploads"))),
        cors_origins=tuple(o.strip() for o in origins.split(",") if o.strip()),
        max_upload_mb=int(_env("MAX_UPLOAD_MB", "10")),
        max_extraction_attempts=int(_env("MAX_EXTRACTION_ATTEMPTS", "3")),
        jwt_secret=_env("JWT_SECRET"),
        session_hours=int(_env("SESSION_HOURS", "12")),
        cookie_secure=_env("COOKIE_SECURE", "false").lower() in {"1", "true", "yes"},
    )
