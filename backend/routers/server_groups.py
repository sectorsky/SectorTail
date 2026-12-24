# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: API for server groups shared by every user.
JA: 全ユーザーに共通のサーバーグループを扱う API。
"""

from __future__ import annotations

from typing import Annotated, Any, Optional

from core.dependencies import CurrentUser, DbSession
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from services import server_group_service as groups

router = APIRouter()


class ServerGroupIn(BaseModel):
    """
    EN: Name, servers in starting order, and how long to wait for each of them to accept connections.
    JA: 名前、起動する順のサーバー、および各サーバーが接続を受け付けるまで待つ時間の上限。
    """

    model_config = ConfigDict(extra="forbid")

    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
    server_ids: list[str] = Field(min_length=1, max_length=groups.MAX_MEMBERS)
    ready_timeout_seconds: int = Field(default=600, ge=30, le=3600)
    revision: Optional[int] = None


class ServerGroupOut(BaseModel):
    """
    EN: Group as far as the user may see it.
    JA: 利用者が見てよい範囲のグループの情報。
    """

    id: str
    name: str
    revision: int
    ready_timeout_seconds: int
    server_ids: list[str]
    has_hidden_servers: bool
    can_edit: bool


async def _describe(db: DbSession, user: Any, group_id: str) -> dict[str, Any]:
    group = await groups.get_group(db, group_id)
    described = await groups.describe_group(db, user, group, (await groups.group_members(db, [group_id]))[group_id])
    if described is None:
        raise HTTPException(404, detail="i18n:api.server_groups.not_found")
    return described


@router.get("", response_model=list[ServerGroupOut])
async def list_server_groups(db: DbSession, current_user: CurrentUser):
    """
    EN: Groups with at least one server the user can see.
    JA: 利用者が見られるサーバーを 1 台以上含むグループの一覧。
    """
    return await groups.list_groups(db, current_user)


@router.post("", response_model=ServerGroupOut, status_code=201)
async def create_server_group(payload: ServerGroupIn, request: Request, db: DbSession, current_user: CurrentUser):
    """
    EN: Create a group; servers taken from another group leave it.
    JA: グループを作成する。ほかのグループから選んだサーバーは、そのグループから外れる。
    """
    group = await groups.save_group(
        db, current_user, group_id=None, request=request, **payload.model_dump(exclude={"revision"})
    )
    return await _describe(db, current_user, group.id)


@router.put("/{group_id}", response_model=ServerGroupOut)
async def update_server_group(
    group_id: str, payload: ServerGroupIn, request: Request, db: DbSession, current_user: CurrentUser
):
    """
    EN: Replace the name, servers, and order. A revision that is no longer current answers 409.
    JA: 名前・サーバー・順番を置き換える。revision が最新でない場合は 409 を返す。
    """
    await groups.save_group(db, current_user, group_id=group_id, request=request, **payload.model_dump())
    return await _describe(db, current_user, group_id)


@router.delete("/{group_id}", status_code=204)
async def delete_server_group(group_id: str, request: Request, db: DbSession, current_user: CurrentUser):
    """
    EN: Delete the group and keep its servers.
    JA: グループを削除する。属していたサーバーは残る。
    """
    await groups.delete_group(db, current_user, group_id, request)
    return Response(status_code=204)
