"""Account, saved workspace, and admin API models."""
from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class RegisterRequest(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=10, max_length=128)
    display_name: str = Field(min_length=2, max_length=60)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not _EMAIL.fullmatch(value):
            raise ValueError("Enter a valid email address")
        return value

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        if not re.search(r"[A-Za-z]", value) or not re.search(r"\d", value):
            raise ValueError("Password must contain a letter and a number")
        return value

    @field_validator("display_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        return " ".join(value.split())


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class UserResponse(BaseModel):
    id: int
    email: str
    display_name: str
    role: Literal["user", "admin"]
    favorite_driver: str | None = None
    disabled: bool = False
    created_at: str
    last_login_at: str | None = None


class AuthResponse(BaseModel):
    user: UserResponse
    csrf_token: str
    expires_at: str | None = None


class ProfileUpdate(BaseModel):
    display_name: str = Field(min_length=2, max_length=60)
    favorite_driver: str | None = Field(None, max_length=12)

    @field_validator("display_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        return " ".join(value.split())

    @field_validator("favorite_driver")
    @classmethod
    def clean_driver(cls, value: str | None) -> str | None:
        return value.strip().upper() if value and value.strip() else None


class WorkspacePayload(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    route: str = Field(pattern=r"^/[A-Za-z0-9/_-]*$", max_length=160)
    year: int | None = Field(None, ge=2018, le=2100)
    event: str | None = Field(None, max_length=120)
    session_code: str | None = Field(None, max_length=12)
    state: dict[str, Any] = Field(default_factory=dict)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        return " ".join(value.split())


class WorkspaceResponse(WorkspacePayload):
    id: int
    created_at: str
    updated_at: str


class AdminOverview(BaseModel):
    users: int
    admins: int
    active_sessions: int
    saved_workspaces: int
    new_users_7d: int


class AdminUser(UserResponse):
    saved_workspaces: int = 0
    active_sessions: int = 0


class AdminUserUpdate(BaseModel):
    role: Literal["user", "admin"] | None = None
    disabled: bool | None = None
