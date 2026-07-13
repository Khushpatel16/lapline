"""Account registration, login, logout, and profile management."""
from __future__ import annotations

import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from .. import db
from ..auth import AuthContext, require_auth, require_csrf
from ..config import get_settings
from ..models.account import (
    AuthResponse,
    LoginRequest,
    ProfileUpdate,
    RegisterRequest,
    UserResponse,
)
from ..rate_limit import enforce_rate_limit
from ..security import (
    hash_password,
    new_csrf_token,
    new_session_token,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["accounts"])
_DUMMY_PASSWORD_HASH = hash_password("not-the-right-password-000")


def _public_user(user: dict) -> UserResponse:
    return UserResponse(
        id=user["id"],
        email=user["email"],
        display_name=user["display_name"],
        role=user["role"],
        favorite_driver=user.get("favorite_driver"),
        disabled=bool(user.get("disabled")),
        created_at=user["created_at"],
        last_login_at=user.get("last_login_at"),
    )


def _client_hint(request: Request) -> str | None:
    if not request.client:
        return None
    # This is intentionally only a coarse abuse/audit hint, not durable PII.
    parts = request.client.host.split(".")
    if len(parts) == 4:
        return ".".join((*parts[:2], "x", "x"))
    return request.client.host[:48]


def _set_session_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        max_age=settings.session_ttl_hours * 3600,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,  # type: ignore[arg-type]
        domain=settings.cookie_domain,
        path="/",
    )


def _issue_session(
    request: Request, response: Response, user: dict
) -> AuthResponse:
    token = new_session_token()
    csrf = new_csrf_token()
    session = db.create_auth_session(
        int(user["id"]),
        token=token,
        csrf_token=csrf,
        user_agent=request.headers.get("user-agent"),
        ip_hint=_client_hint(request),
    )
    _set_session_cookie(response, token)
    refreshed = db.get_user_by_id(int(user["id"])) or user
    return AuthResponse(
        user=_public_user(refreshed),
        csrf_token=csrf,
        expires_at=session["expires_at"],
    )


@router.post("/register", response_model=AuthResponse, status_code=201)
def register(
    payload: RegisterRequest, request: Request, response: Response
) -> AuthResponse:
    enforce_rate_limit(
        request, bucket="auth-register", limit=8, window_seconds=15 * 60
    )
    try:
        user = db.create_user(
            payload.email, payload.display_name, hash_password(payload.password)
        )
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=409, detail="An account with this email already exists."
        ) from exc
    return _issue_session(request, response, user)


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, request: Request, response: Response) -> AuthResponse:
    enforce_rate_limit(
        request, bucket="auth-login", limit=12, window_seconds=5 * 60
    )
    email = payload.email.strip().lower()
    user = db.get_user_by_email(email)
    password_ok = verify_password(
        payload.password,
        str(user.get("password_hash")) if user else _DUMMY_PASSWORD_HASH,
    )
    if (
        not user
        or bool(user.get("disabled"))
        or not password_ok
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email or password is incorrect.",
        )
    return _issue_session(request, response, user)


@router.get("/me", response_model=AuthResponse)
def me(auth: Annotated[AuthContext, Depends(require_auth)]) -> AuthResponse:
    return AuthResponse(user=_public_user(auth.user), csrf_token=auth.csrf_token)


@router.patch("/me", response_model=UserResponse)
def update_me(
    payload: ProfileUpdate,
    auth: Annotated[AuthContext, Depends(require_csrf)],
) -> UserResponse:
    user = db.update_user_profile(
        int(auth.user["id"]),
        display_name=payload.display_name,
        favorite_driver=payload.favorite_driver,
    )
    return _public_user(user)


@router.post("/logout", status_code=204)
def logout(
    response: Response,
    auth: Annotated[AuthContext, Depends(require_csrf)],
) -> None:
    db.delete_auth_session(auth.raw_token)
    settings = get_settings()
    response.delete_cookie(
        settings.session_cookie_name,
        domain=settings.cookie_domain,
        path="/",
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,  # type: ignore[arg-type]
    )
