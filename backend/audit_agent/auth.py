"""Accounts and sessions.

* Passwords are stored only as Argon2id hashes. A plain password is never stored, logged or returned.
* A session is a signed JWT (HS256) in an httpOnly, SameSite=Lax cookie. The token carries only the user id,
  an expiry and a per-user session version; the user's name is always read from the database.
* Logging out bumps the user's session version, so every token issued before that stops working
  (not just the cookie in this browser).
* Login failures are deliberately identical for "no such email" and "wrong password", and the unknown-email
  path still spends the same hashing time.
"""
from __future__ import annotations

import logging
import re
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from pymongo.errors import DuplicateKeyError

from .config import Settings
from .repository import Repository

log = logging.getLogger("audit_agent.auth")

COOKIE_NAME = "audit_session"
ALGORITHM = "HS256"
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD = 8
MAX_PASSWORD = 128
LOGIN_ERROR = "Incorrect email or password."


class AuthError(ValueError):
    """A problem the person can fix; the message is safe to show them."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


class AuthService:
    def __init__(self, repo: Repository, settings: Settings):
        self.repo = repo
        self.settings = settings
        self._hasher = PasswordHasher()
        self._dummy_hash = self._hasher.hash(secrets.token_urlsafe(16))  # for constant-ish unknown-email timing
        self._secret = settings.jwt_secret
        if not self._secret:
            self._secret = secrets.token_urlsafe(48)
            log.warning("JWT_SECRET is not set: using a random secret for this process. "
                        "Sessions will end when the API restarts. Set JWT_SECRET in backend/.env to keep them.")

    # ------------------------------------------------------------ accounts
    def register(self, name: str, email: str, password: str) -> dict:
        name = (name or "").strip()
        email = (email or "").strip().lower()
        if not name or len(name) > 80:
            raise AuthError("Enter your name (up to 80 characters).")
        if not EMAIL_RE.match(email) or len(email) > 254:
            raise AuthError("Enter a valid email address.")
        if len(password or "") < MIN_PASSWORD:
            raise AuthError(f"Use a password of at least {MIN_PASSWORD} characters.")
        if len(password) > MAX_PASSWORD:
            raise AuthError(f"Use a password of at most {MAX_PASSWORD} characters.")
        if self.repo.get_user_by_email(email):
            raise AuthError("An account with this email already exists. Try logging in.", 409)
        try:
            return self.repo.insert_user({"name": name, "email": email, "password_hash": self._hasher.hash(password),
                                          "session_version": 0})
        except DuplicateKeyError as error:  # two registrations at once
            raise AuthError("An account with this email already exists. Try logging in.", 409) from error

    def authenticate(self, email: str, password: str) -> dict:
        user = self.repo.get_user_by_email((email or "").strip().lower())
        stored = user["password_hash"] if user else self._dummy_hash
        try:
            ok = self._hasher.verify(stored, password or "")
        except (VerificationError, InvalidHashError):
            ok = False
        if not user or not ok:
            raise AuthError(LOGIN_ERROR, 401)
        if self._hasher.check_needs_rehash(stored):
            self.repo.users.update_one({"_id": user["_id"]}, {"$set": {"password_hash": self._hasher.hash(password)}})
        return user

    # ------------------------------------------------------------ sessions
    def issue_token(self, user: dict) -> str:
        now = datetime.now(timezone.utc)
        claims = {"sub": user["_id"], "sv": user.get("session_version", 0), "iat": now,
                  "exp": now + timedelta(hours=self.settings.session_hours)}
        return jwt.encode(claims, self._secret, algorithm=ALGORITHM)

    def user_from_token(self, token: str | None) -> dict | None:
        if not token:
            return None
        try:
            claims = jwt.decode(token, self._secret, algorithms=[ALGORITHM], options={"require": ["exp", "sub"]})
        except jwt.PyJWTError:
            return None
        user = self.repo.get_user(claims["sub"])
        if not user or claims.get("sv", 0) != user.get("session_version", 0):
            return None
        return user

    def end_sessions(self, user: dict) -> None:
        self.repo.bump_session_version(user["_id"])

    @staticmethod
    def public(user: dict) -> dict:
        return {"id": user["_id"], "name": user["name"], "email": user["email"]}
