from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import batches, chat, invoices, review, vendors
from .container import Container, build_container


def create_app(container: Container | None = None) -> FastAPI:
    container = container or build_container()
    app = FastAPI(title="AI Invoice Audit Agent", version="2.0.0")
    app.state.container = container
    app.add_middleware(
        CORSMiddleware, allow_origins=list(container.settings.cors_origins),
        allow_methods=["*"], allow_headers=["*"],
    )
    app.include_router(invoices.router)
    app.include_router(review.router)
    app.include_router(vendors.router)
    app.include_router(batches.router)
    app.include_router(chat.router)
    return app


def app_factory() -> FastAPI:  # uvicorn audit_agent.main:app_factory --factory
    return create_app()
