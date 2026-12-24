from __future__ import annotations

from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from .api import auth, batches, chat, invoices, review, vendors
from .api.deps import require_user
from .config import ConfigError, check_production_env
from .container import Container, build_container


def _database_reachable(container: Container) -> bool:
    try:
        container.repo.db.command("ping")
        return True
    except Exception:  # noqa: BLE001 - any failure means "not reachable"; the error text is never returned
        return False


def _serve_frontend(app: FastAPI, dist: Path) -> None:
    """Serve the built React app from this process so the login cookie stays same-origin. Registered
    last, so every API route (matched first) keeps priority; unknown paths fall back to index.html."""
    root = dist.resolve()
    index = root / "index.html"

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path == "api" or path.startswith("api/"):
            raise HTTPException(404, "Not found")  # an unknown API URL is a 404, never the HTML page
        target = (root / path).resolve()
        if path and target.is_file() and root in target.parents:  # a real build file; never outside dist
            return FileResponse(target)
        if path.startswith("assets/"):
            raise HTTPException(404, "Not found")  # a missing script or style must not be answered with the page
        return FileResponse(index, headers={"Cache-Control": "no-cache"})


def create_app(container: Container | None = None) -> FastAPI:
    container = container or build_container()
    app = FastAPI(title="AI Invoice Audit Agent", version="2.0.0")
    app.state.container = container
    app.add_middleware(
        CORSMiddleware, allow_origins=list(container.settings.cors_origins),
        allow_methods=["*"], allow_headers=["*"], allow_credentials=True,
    )
    app.include_router(auth.router)  # health + register/login/logout/me: the only public routes

    @app.get("/health")
    def health():
        """Public liveness check for the host (Render): no secrets, only whether the database answers."""
        from .extraction.ocr import ocr_available
        up = _database_reachable(container)
        return {"status": "ok" if up else "degraded", "database": "yes" if up else "no",
                "ocr": "yes" if ocr_available() else "no"}

    protected = [Depends(require_user)]  # every other route needs a valid session
    for module in (invoices, review, vendors, batches, chat):
        app.include_router(module.router, dependencies=protected)
    if container.settings.frontend_dist:
        _serve_frontend(app, container.settings.frontend_dist)  # last: the API routes above win
    return app


def app_factory() -> FastAPI:  # uvicorn audit_agent.main:app_factory --factory
    try:
        check_production_env()
    except ConfigError as error:
        raise SystemExit(str(error)) from None  # one plain line, no traceback, no values
    return create_app()
