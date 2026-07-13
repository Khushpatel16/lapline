"""User-owned saved race dashboards and analysis workspaces."""
from __future__ import annotations

import json
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from .. import db
from ..auth import AuthContext, require_auth, require_csrf
from ..models.account import WorkspacePayload, WorkspaceResponse

router = APIRouter(prefix="/api/workspaces", tags=["workspaces"])


def _validate_payload(payload: WorkspacePayload) -> dict:
    raw = payload.model_dump()
    if len(json.dumps(raw["state"])) > 24_000:
        raise HTTPException(status_code=413, detail="Workspace state is too large.")
    return raw


@router.get("", response_model=list[WorkspaceResponse])
def list_saved(
    auth: Annotated[AuthContext, Depends(require_auth)]
) -> list[WorkspaceResponse]:
    return [WorkspaceResponse.model_validate(item) for item in db.list_workspaces(auth.user["id"])]


@router.post("", response_model=WorkspaceResponse, status_code=201)
def create_saved(
    payload: WorkspacePayload,
    auth: Annotated[AuthContext, Depends(require_csrf)],
) -> WorkspaceResponse:
    try:
        item = db.create_workspace(auth.user["id"], _validate_payload(payload))
    except ValueError as exc:
        if str(exc) == "workspace_limit":
            raise HTTPException(
                status_code=409,
                detail="You can save up to 60 workspaces. Remove one to continue.",
            ) from exc
        raise
    return WorkspaceResponse.model_validate(item)


@router.put("/{workspace_id}", response_model=WorkspaceResponse)
def update_saved(
    workspace_id: int,
    payload: WorkspacePayload,
    auth: Annotated[AuthContext, Depends(require_csrf)],
) -> WorkspaceResponse:
    item = db.update_workspace(
        auth.user["id"], workspace_id, _validate_payload(payload)
    )
    if not item:
        raise HTTPException(status_code=404, detail="Saved workspace not found.")
    return WorkspaceResponse.model_validate(item)


@router.delete("/{workspace_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_saved(
    workspace_id: int,
    auth: Annotated[AuthContext, Depends(require_csrf)],
) -> None:
    if not db.delete_workspace(auth.user["id"], workspace_id):
        raise HTTPException(status_code=404, detail="Saved workspace not found.")
