"""Public endpoints: health and the account/session routes. Everything else needs a session."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from ..auth import COOKIE_NAME, AuthError
from ..container import Container
from .deps import get_container, require_user

router = APIRouter(prefix="/api")


class RegisterRequest(BaseModel):
    name: str = Field(..., max_length=200)
    email: str = Field(..., max_length=320)
    password: str = Field(..., max_length=1000)


class LoginRequest(BaseModel):
    email: str = Field(..., max_length=320)
    password: str = Field(..., max_length=1000)


def _set_cookie(c: Container, response: Response, user: dict) -> None:
    response.set_cookie(COOKIE_NAME, c.auth.issue_token(user), max_age=c.settings.session_hours * 3600,
                        httponly=True, samesite="lax", secure=c.settings.cookie_secure, path="/")


@router.get("/health")
def health(c: Container = Depends(get_container)):
    from ..extraction.ocr import ocr_available
    return {"status": "ok", "demo_mode": c.settings.demo_mode, "llm_enabled": c.settings.llm_enabled,
            "ocr_available": ocr_available()}


@router.post("/auth/register", status_code=201)
def register(body: RegisterRequest, response: Response, c: Container = Depends(get_container)):
    try:
        user = c.auth.register(body.name, body.email, body.password)
    except AuthError as error:
        raise HTTPException(error.status, str(error)) from error
    _set_cookie(c, response, user)
    return c.auth.public(user)


@router.post("/auth/login")
def login(body: LoginRequest, response: Response, c: Container = Depends(get_container)):
    try:
        user = c.auth.authenticate(body.email, body.password)
    except AuthError as error:
        raise HTTPException(error.status, str(error)) from error
    _set_cookie(c, response, user)
    return c.auth.public(user)


@router.post("/auth/logout")
def logout(request: Request, response: Response, c: Container = Depends(get_container)):
    """Ends the session everywhere (not only this browser) and clears the cookie. Safe to call when logged out."""
    user = c.auth.user_from_token(request.cookies.get(COOKIE_NAME))
    if user:
        c.auth.end_sessions(user)
    response.delete_cookie(COOKIE_NAME, path="/", httponly=True, samesite="lax", secure=c.settings.cookie_secure)
    return {"ok": True}


@router.get("/auth/me")
def me(user: dict = Depends(require_user), c: Container = Depends(get_container)):
    return c.auth.public(user)
