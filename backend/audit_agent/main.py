from __future__ import annotations

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import auth, batches, chat, invoices, review, vendors
from .api.deps import require_user
from .container import Container, build_container


def create_app(container: Container | None = None) -> FastAPI:
    container = container or build_container()
    app = FastAPI(title="AI Invoice Audit Agent", version="2.0.0")
    app.state.container = container
    app.add_middleware(
        CORSMiddleware, allow_origins=list(container.settings.cors_origins),
        allow_methods=["*"], allow_headers=["*"], allow_credentials=True,
    )
    app.include_router(auth.router)  # health + register/login/logout/me: the only public routes
    protected = [Depends(require_user)]  # every other route needs a valid session
    for module in (invoices, review, vendors, batches, chat):
        app.include_router(module.router, dependencies=protected)
    return app


def app_factory() -> FastAPI:  # uvicorn audit_agent.main:app_factory --factory
    return create_app()
