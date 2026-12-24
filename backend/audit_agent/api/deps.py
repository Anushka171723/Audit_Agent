from fastapi import Depends, HTTPException, Request

from ..auth import COOKIE_NAME
from ..container import Container


def get_container(request: Request) -> Container:
    return request.app.state.container


def require_user(request: Request, c: Container = Depends(get_container)) -> dict:
    """The logged-in user, from the session cookie only. 401 when there is no valid session."""
    user = c.auth.user_from_token(request.cookies.get(COOKIE_NAME))
    if user is None:
        raise HTTPException(401, "Please log in to continue.")
    return user
