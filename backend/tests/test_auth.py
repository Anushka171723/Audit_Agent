"""Accounts and sessions: every protected route needs a session, identity comes from the session only."""
import json
import logging
from datetime import datetime, timedelta, timezone

import jwt
from fastapi.testclient import TestClient

from audit_agent.auth import COOKIE_NAME, LOGIN_ERROR
from tests.conftest import TEST_USER, make_logged_in_client
from tests.factories import clean_invoice
from tests.test_api_basic import upload

SECRET_PASSWORD = TEST_USER["password"]


def register(c, **kw):
    body = {**TEST_USER, **kw}
    return c.post("/api/auth/register", json=body)


# ------------------------------------------------------------------ register
def test_register_creates_an_account_logs_in_and_never_returns_the_password(anon_client):
    r = register(anon_client)
    assert r.status_code == 201
    assert r.json() == {"id": r.json()["id"], "name": "priya", "email": "priya@example.test"}
    assert SECRET_PASSWORD not in r.text and "hash" not in r.text
    me = anon_client.get("/api/auth/me")
    assert me.status_code == 200 and me.json()["name"] == "priya"


def test_password_is_stored_only_as_an_argon2_hash(anon_client, container):
    register(anon_client)
    user = container.repo.get_user_by_email("priya@example.test")
    assert user["password_hash"].startswith("$argon2")
    assert SECRET_PASSWORD not in json.dumps(user, default=str)


def test_session_cookie_is_httponly_samesite_and_carries_no_name_or_password(anon_client):
    r = register(anon_client)
    cookie = r.headers["set-cookie"]
    assert COOKIE_NAME in cookie and "httponly" in cookie.lower() and "samesite=lax" in cookie.lower()
    token = anon_client.cookies.get(COOKIE_NAME)
    claims = jwt.decode(token, options={"verify_signature": False})
    assert set(claims) == {"sub", "sv", "iat", "exp"}


def test_duplicate_email_is_rejected_case_insensitively(anon_client, app):
    assert register(anon_client).status_code == 201
    other = TestClient(app)
    r = register(other, email="PRIYA@Example.Test", name="someone else")
    assert r.status_code == 409 and "already exists" in r.json()["detail"]


def test_registration_validates_input(anon_client):
    assert register(anon_client, password="short").status_code == 400
    assert register(anon_client, email="not-an-email").status_code == 400
    assert register(anon_client, name="   ").status_code == 400


# ------------------------------------------------------------------ login
def test_wrong_password_and_unknown_email_give_the_same_error(anon_client, app):
    register(anon_client)
    fresh = TestClient(app)
    wrong = fresh.post("/api/auth/login", json={"email": TEST_USER["email"], "password": "not the password"})
    unknown = fresh.post("/api/auth/login", json={"email": "nobody@example.test", "password": "not the password"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json() == {"detail": LOGIN_ERROR}
    assert COOKIE_NAME not in wrong.headers.get("set-cookie", "")


def test_login_with_the_right_password_starts_a_session(anon_client, app):
    register(anon_client)
    fresh = TestClient(app)
    assert fresh.get("/api/invoices").status_code == 401
    r = fresh.post("/api/auth/login", json={"email": " Priya@example.test ", "password": SECRET_PASSWORD})
    assert r.status_code == 200 and fresh.get("/api/invoices").status_code == 200


def test_passwords_never_reach_the_logs(anon_client, caplog):
    with caplog.at_level(logging.DEBUG):
        register(anon_client)
        anon_client.post("/api/auth/login", json={"email": TEST_USER["email"], "password": "wrong-pw-xyz"})
    assert SECRET_PASSWORD not in caplog.text and "wrong-pw-xyz" not in caplog.text


# ------------------------------------------------------------------ protection
def test_every_route_except_health_and_auth_answers_401_without_a_session(anon_client, app):
    import re
    paths = []
    for path, methods in app.openapi()["paths"].items():  # the schema lists every route, however it was mounted
        if path.startswith("/api/") and not path.startswith("/api/auth/") and path != "/api/health":
            for method in methods:
                paths.append((method.upper(), re.sub(r"\{[^}]+\}", "x", path)))
    assert len(paths) >= 15  # the guard would be meaningless if route discovery silently found nothing
    for method, path in paths:
        r = anon_client.request(method, path)
        assert r.status_code == 401, (method, path, r.status_code)


def test_health_is_public(anon_client):
    assert anon_client.get("/api/health").json()["status"] == "ok"


def test_me_requires_a_session(anon_client):
    assert anon_client.get("/api/auth/me").status_code == 401


def test_a_forged_or_expired_token_is_rejected(anon_client, container):
    register(anon_client)
    user = container.repo.get_user_by_email("priya@example.test")
    now = datetime.now(timezone.utc)
    forged = jwt.encode({"sub": user["_id"], "sv": 0, "exp": now + timedelta(hours=1)}, "some other secret", algorithm="HS256")
    expired = jwt.encode({"sub": user["_id"], "sv": 0, "exp": now - timedelta(minutes=1)}, container.auth._secret, algorithm="HS256")
    unsigned = jwt.encode({"sub": user["_id"], "sv": 0, "exp": now + timedelta(hours=1)}, None, algorithm="none")
    for token in (forged, expired, unsigned, "garbage"):
        anon_client.cookies.set(COOKIE_NAME, token)
        assert anon_client.get("/api/invoices").status_code == 401


# ------------------------------------------------------------------ logout
def test_logout_blocks_access_and_kills_the_old_token_everywhere(anon_client, app):
    register(anon_client)
    stolen = anon_client.cookies.get(COOKIE_NAME)
    assert anon_client.get("/api/invoices").status_code == 200
    assert anon_client.post("/api/auth/logout").status_code == 200
    assert anon_client.get("/api/invoices").status_code == 401
    replay = TestClient(app)  # someone who kept a copy of the cookie
    replay.cookies.set(COOKIE_NAME, stolen)
    assert replay.get("/api/invoices").status_code == 401
    # the account itself still works
    assert replay.post("/api/auth/login", json={"email": TEST_USER["email"], "password": SECRET_PASSWORD}).status_code == 200


def test_logout_when_not_logged_in_is_harmless(anon_client):
    assert anon_client.post("/api/auth/logout").status_code == 200


# ------------------------------------------------------------------ identity
def test_audit_trail_records_the_session_name_not_a_client_supplied_one(app):
    ann = make_logged_in_client(app, {"name": "Ann", "email": "ann@example.test", "password": SECRET_PASSWORD})
    inv = upload(ann, clean_invoice(invoice_no="ID-1", total=5.0)).json()  # a Warning: waits for review
    r = ann.post(f"/api/invoices/{inv['id']}/review", json={"action": "approve", "reviewer": "Mallory", "note": "checked"},
                 headers={"X-Reviewer": "Eve"})
    assert r.status_code == 200
    assert [e["actor"] for e in r.json()["events"]] == ["Ann", "Ann"]


def test_different_users_are_recorded_under_their_own_names_and_share_the_data(app):
    ann = make_logged_in_client(app, {"name": "Ann", "email": "ann@example.test", "password": SECRET_PASSWORD})
    bob = make_logged_in_client(app, {"name": "Bob", "email": "bob@example.test", "password": SECRET_PASSWORD})
    inv = upload(ann, clean_invoice(invoice_no="SH-1", total=5.0)).json()
    assert bob.get(f"/api/invoices/{inv['id']}").status_code == 200  # data is shared across users for now
    r = bob.post(f"/api/invoices/{inv['id']}/review", json={"action": "approve", "note": "checked"})
    assert [e["actor"] for e in r.json()["events"]] == ["Ann", "Bob"]


def test_batch_upload_is_attributed_to_the_session_user(client):
    files = [("files", ("a.png", json.dumps(clean_invoice(invoice_no="BA-1")).encode(), "image/png"))]
    b = client.post("/api/batches", files=files).json()
    assert b["actor"] == "priya"
