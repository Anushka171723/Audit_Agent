"""Create the demo reviewer account and load the sample invoices, once, on request.

Run by hand, never automatically:

    DEMO_EMAIL=... DEMO_PASSWORD=... MONGODB_URI=... python -m audit_agent.seed_demo

There is no default password: both DEMO_EMAIL and DEMO_PASSWORD must be set in the environment (DEMO_NAME is
optional). An existing account is left exactly as it is, and the samples are loaded only if they are not already.
Nothing secret is printed.
"""
from __future__ import annotations

import os
import sys

from .auth import AuthError
from .config import load_settings
from .container import Container, build_container

DEFAULT_NAME = "Demo Reviewer"


def seed(container: Container, *, email: str, password: str, name: str = DEFAULT_NAME) -> dict:
    """Returns {"user": "created"|"exists", "samples": "loaded"|"already loaded"}."""
    from .api.batches import _SAMPLES_LOCK, _load_samples_once

    try:
        container.auth.register(name, email, password)
        user = "created"
    except AuthError as error:
        if error.status != 409:  # 409 = the email is already registered; anything else (e.g. weak password) is real
            raise
        user = "exists"
    with _SAMPLES_LOCK:
        result = _load_samples_once(container)
    return {"user": user, "samples": "already loaded" if result["already_loaded"] else "loaded"}


def main() -> int:
    email = (os.getenv("DEMO_EMAIL") or "").strip()
    password = os.getenv("DEMO_PASSWORD") or ""
    if not email or not password:
        print("Set DEMO_EMAIL and DEMO_PASSWORD in the environment first. There is no default password.", file=sys.stderr)
        return 2
    settings = load_settings()
    if settings.demo_mode:
        print("Set MONGODB_URI first: without it the data would only live in this process and vanish.", file=sys.stderr)
        return 2
    try:
        outcome = seed(build_container(settings), email=email, password=password,
                       name=(os.getenv("DEMO_NAME") or "").strip() or DEFAULT_NAME)
    except AuthError as error:
        print(f"Could not create the demo account: {error}", file=sys.stderr)
        return 1
    print(f"Demo account: {outcome['user']}. Sample invoices: {outcome['samples']}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
