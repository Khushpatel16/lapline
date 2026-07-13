"""FastAPI authentication dependencies shared by protected routers."""
from __future__ import annotations

import hmac
from dataclasses import dataclass
from typing import Annotated, Any

from fastapi import Depends, HTTPException, Request, status

from . import db
from .config import get_settings


@dataclass(frozen=True)
class AuthContext:
    user: dict[str, Any]
    session_id: int
    csrf_token: str
    raw_token: str
    via_cookie: bool


def _extract_token(request: Request) -> tuple[str | None, bool]:
    settings = get_settings()
    cookie_token = request.cookies.get(settings.session_cookie_name)
    if cookie_token:
        return cookie_token, True
    authorization = request.headers.get("authorization", "")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() == "bearer" and token:
        return token.strip(), False
    return None, False


def optional_auth(request: Request) -> AuthContext | None:
    token, via_cookie = _extract_token(request)
    if not token:
        return None
    row = db.get_auth_session(token)
    if not row or row.get("disabled"):
        return None
    user = {
        key: row[key]
        for key in (
            "id",
            "email",
            "display_name",
            "role",
            "favorite_driver",
            "disabled",
            "created_at",
            "last_login_at",
        )
    }
    user["disabled"] = bool(user["disabled"])
    return AuthContext(
        user=user,
        session_id=int(row["session_id"]),
        csrf_token=str(row["csrf_token"]),
        raw_token=token,
        via_cookie=via_cookie,
    )


def require_auth(request: Request) -> AuthContext:
    auth = optional_auth(request)
    if auth is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sign in to continue.",
            headers={"WWW-Authenticate": "Session"},
        )
    return auth


def require_csrf(
    request: Request, auth: Annotated[AuthContext, Depends(require_auth)]
) -> AuthContext:
    # Authorization headers are not ambient browser credentials, so CSRF does
    # not apply. Cookie-authenticated writes require a double-submit header.
    if not auth.via_cookie:
        return auth
    supplied = request.headers.get("x-csrf-token", "")
    if not supplied or not hmac.compare_digest(supplied, auth.csrf_token):
        raise HTTPException(status_code=403, detail="Invalid CSRF token.")
    return auth


def require_admin(
    auth: Annotated[AuthContext, Depends(require_auth)]
) -> AuthContext:
    if auth.user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Admin access required.")
    return auth


def require_admin_csrf(
    request: Request, auth: Annotated[AuthContext, Depends(require_admin)]
) -> AuthContext:
    if not auth.via_cookie:
        return auth
    supplied = request.headers.get("x-csrf-token", "")
    if not supplied or not hmac.compare_digest(supplied, auth.csrf_token):
        raise HTTPException(status_code=403, detail="Invalid CSRF token.")
    return auth
