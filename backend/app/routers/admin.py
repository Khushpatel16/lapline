"""Minimal operational console APIs for the application owner."""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from .. import db
from ..auth import AuthContext, require_admin, require_admin_csrf
from ..models.account import AdminOverview, AdminUser, AdminUserUpdate

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/overview", response_model=AdminOverview)
def overview(
    _: Annotated[AuthContext, Depends(require_admin)]
) -> AdminOverview:
    return AdminOverview.model_validate(db.admin_overview())


@router.get("/users", response_model=list[AdminUser])
def users(
    _: Annotated[AuthContext, Depends(require_admin)],
    limit: int = Query(100, ge=1, le=250),
) -> list[AdminUser]:
    return [AdminUser.model_validate(item) for item in db.admin_list_users(limit)]


@router.patch("/users/{user_id}", response_model=AdminUser)
def update_user(
    user_id: int,
    payload: AdminUserUpdate,
    auth: Annotated[AuthContext, Depends(require_admin_csrf)],
) -> AdminUser:
    if user_id == auth.user["id"] and (
        payload.disabled is True or payload.role == "user"
    ):
        raise HTTPException(
            status_code=409,
            detail="You cannot disable or demote your current admin session.",
        )
    user = db.admin_update_user(
        user_id, role=payload.role, disabled=payload.disabled
    )
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    # The aggregate fields are populated by the list query.
    enriched = next(
        (item for item in db.admin_list_users(250) if item["id"] == user_id), user
    )
    return AdminUser.model_validate(enriched)
