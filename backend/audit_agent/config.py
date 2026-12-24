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
    # Built React app to serve from this same process (production). None = API only (local dev uses Vite).
    frontend_dist: Path | None = None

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


class ConfigError(RuntimeError):
    """A required production setting is missing. The message names the settings, never their values."""


# Settings a production deployment must provide itself. GROQ_API_KEY is on the list so the deployed app
# reads invoices with the LLM; COOKIE_SECURE must be stated explicitly rather than left to a default.
PRODUCTION_REQUIRED = ("MONGODB_URI", "GROQ_API_KEY", "JWT_SECRET", "COOKIE_SECURE")
MIN_JWT_SECRET_LENGTH = 32


def is_production(environ=None) -> bool:
    """True on Render (which sets RENDER) or when APP_ENV=production."""
    environ = os.environ if environ is None else environ
    return (environ.get("APP_ENV") or "").strip().lower() == "production" or bool((environ.get("RENDER") or "").strip())


def check_production_env(environ=None) -> None:
    """Fail fast, in plain words, when a production deployment is missing settings. Names only, never values."""
    environ = os.environ if environ is None else environ
    if not is_production(environ):
        return
    missing = [n for n in PRODUCTION_REQUIRED if not (environ.get(n) or "").strip()]
    problems = []
    if missing:
        problems.append("missing required environment variable(s): " + ", ".join(missing))
    secret = (environ.get("JWT_SECRET") or "").strip()
    if secret and len(secret) < MIN_JWT_SECRET_LENGTH:
        problems.append(f"JWT_SECRET is too short (use at least {MIN_JWT_SECRET_LENGTH} random characters)")
    if problems:
        raise ConfigError("Cannot start in production: " + "; ".join(problems) + ". Set them in the Render dashboard "
                          "(see DEPLOY.md); nothing was printed from their values.")


def _find_frontend_dist() -> Path | None:
    """FRONTEND_DIST if set, else ../frontend/dist next to the backend, when it holds a built index.html."""
    configured = _env("FRONTEND_DIST")
    candidate = Path(configured) if configured else BACKEND_DIR.parent / "frontend" / "dist"
    return candidate if (candidate / "index.html").is_file() else None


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
        frontend_dist=_find_frontend_dist(),
    )
