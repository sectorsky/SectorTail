# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: User-defined server tags CRUD router.
JA: サーバー単位のユーザー定義タグCRUDルーター。

Provides endpoints for manually adding, editing, listing, and deleting tags per server.
User-defined tags are persisted in the ServerTag table and used by automation targeting.
"""

from __future__ import annotations

import logging
import re
from typing import Annotated, List
from urllib.parse import quote

from core.dependencies import CurrentUser, DbSession
from core.security import require_server_permission
from fastapi import APIRouter, Depends, HTTPException, Request
from models import MinecraftServer, ServerTag, User
from schemas import ServerTagCreate, ServerTagOut, ServerTagUpdate
from services import audit_service
from services import permission_service as perms
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()
logger = logging.getLogger(__name__)

# EN: Allowed characters for tag names (alphanumerics, Japanese, hyphens, underscores, dots).
# JA: タグ名に許容する文字種（英数字、日本語、ハイフン、アンダースコア、ドット）。
_TAG_NAME_PATTERN = re.compile(r"^[\w\u3040-\u30ff\u4e00-\u9fff\-\.]+$", re.UNICODE)


def _normalize_tag_name(raw: str) -> str:
    """
    EN: Strip surrounding whitespace and clamp length to 64 characters.
    JA: 前後の空白を除去し、長さを64文字にクリップする。
    """
    return (raw or "").strip()[:64]


def _validate_tag_name(name: str) -> None:
    """
    EN: Validate tag name against emptiness and allowed character patterns.
    JA: タグ名が空でないことおよび許可された文字種パターンに合致することを検証する。
    """
    if not name:
        raise HTTPException(400, detail="i18n:server_tags.error_empty")
    if not _TAG_NAME_PATTERN.match(name):
        raise HTTPException(400, detail="i18n:server_tags.error_invalid_chars")


async def _get_server_or_404(db: AsyncSession, server_id: str) -> MinecraftServer:
    """
    EN: Fetch Minecraft server entity by ID or raise HTTP 404.
    JA: サーバーIDでサーバー実体を取得し、存在しない場合はHTTP 404を送出する。
    """
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    srv = result.scalar_one_or_none()
    if not srv:
        raise HTTPException(404, detail="i18n:api.servers.not_found")
    return srv


async def _log_audit(db: AsyncSession, user, action: str, target: str, detail: str = "", ip: str = "") -> None:
    """
    EN: Record administrative audit log entry for tag operations.
    JA: タグ操作に関する管理監査ログエントリを記録する。
    """
    audit_service.record(
        db,
        action,
        actor=user,
        target=target,
        detail=detail,
        ip_address=ip or "",
    )


# ─── Global User Tag Aggregation ──────────────────────────────────
@router.get("/tags", response_model=List[str])
async def list_all_user_tags(
    *,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: List distinct manual tags assigned across servers visible to the caller.
    JA: 呼び出し元ユーザーが閲覧可能なサーバーに付与された手動タグ名一覧を重複排除して返す。
    """
    allowed = await perms.allowed_server_ids(db, current_user)
    result = await db.execute(select(ServerTag.server_id, ServerTag.name))
    names = sorted(
        {
            name
            for srv_id, name in result.all()
            if name and (allowed is None or perms.server_scope_allows(allowed, srv_id))
        }
    )
    return names


# ─── Server Tag Operations ─────────────────────────────────────────
@router.get("/{server_id}/tags", response_model=List[ServerTagOut])
async def list_server_tags(
    *,
    server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.settings.read"))],
):
    """
    EN: List all manual tags assigned to a specific server.
    JA: 指定サーバーに紐付く手動タグ一覧を取得する。
    """
    await _get_server_or_404(db, server_id)
    result = await db.execute(
        select(ServerTag).where(ServerTag.server_id == server_id).order_by(ServerTag.created_at.asc())
    )
    return result.scalars().all()


@router.post("/{server_id}/tags", response_model=ServerTagOut)
async def create_server_tag(
    *,
    server_id: str,
    payload: ServerTagCreate,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.settings.write"))],
):
    """
    EN: Create a new manual tag for a server.
    JA: サーバーに新しい手動タグを作成・紐付けする。
    """
    server = await _get_server_or_404(db, server_id)
    name = _normalize_tag_name(payload.name)
    _validate_tag_name(name)

    # EN: Check for duplicates within the target server (case-sensitive).
    # JA: 対象サーバー内でのタグ名重複をチェックする（大文字小文字を区別）。
    dup = await db.execute(select(ServerTag).where(ServerTag.server_id == server_id, ServerTag.name == name))
    if dup.scalar_one_or_none():
        raise HTTPException(409, detail=f"i18n:server_tags.error_duplicate_named?name={quote(name, safe='')}")

    tag = ServerTag(server_id=server_id, name=name, kind="user")
    db.add(tag)
    try:
        await _log_audit(
            db,
            current_user,
            "server_tag_create",
            server.name,
            detail=f"tag={name}",
            ip=request.client.host if request.client else "",
        )
        await db.commit()
        await db.refresh(tag)
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, detail=f"i18n:server_tags.error_duplicate_named?name={quote(name, safe='')}") from None
    return tag


@router.patch("/{server_id}/tags/{tag_id}", response_model=ServerTagOut)
async def update_server_tag(
    *,
    server_id: str,
    tag_id: str,
    payload: ServerTagUpdate,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.settings.write"))],
):
    """
    EN: Update the name of an existing server tag.
    JA: 既存のサーバータグの名前を更新する。
    """
    server = await _get_server_or_404(db, server_id)
    result = await db.execute(select(ServerTag).where(ServerTag.id == tag_id, ServerTag.server_id == server_id))
    tag = result.scalar_one_or_none()
    if not tag:
        raise HTTPException(404, detail="i18n:server_tags.error_not_found")

    new_name = _normalize_tag_name(payload.name)
    _validate_tag_name(new_name)
    if new_name == tag.name:
        return tag

    # EN: Prevent duplicate tag names on the same server.
    # JA: 同一サーバー内でのタグ名衝突を防止する。
    dup = await db.execute(
        select(ServerTag).where(
            ServerTag.server_id == server_id,
            ServerTag.name == new_name,
            ServerTag.id != tag_id,
        )
    )
    if dup.scalar_one_or_none():
        raise HTTPException(409, detail=f"i18n:server_tags.error_duplicate_named?name={quote(new_name, safe='')}")

    old_name = tag.name
    tag.name = new_name
    try:
        await _log_audit(
            db,
            current_user,
            "server_tag_update",
            server.name,
            detail=f"{old_name} -> {new_name}",
            ip=request.client.host if request.client else "",
        )
        await db.commit()
        await db.refresh(tag)
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, detail=f"i18n:server_tags.error_duplicate_named?name={quote(new_name, safe='')}") from None
    return tag


@router.delete("/{server_id}/tags/{tag_id}")
async def delete_server_tag(
    *,
    server_id: str,
    tag_id: str,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.settings.write"))],
):
    """
    EN: Delete a server tag.
    JA: サーバータグを削除する。
    """
    server = await _get_server_or_404(db, server_id)
    result = await db.execute(select(ServerTag).where(ServerTag.id == tag_id, ServerTag.server_id == server_id))
    tag = result.scalar_one_or_none()
    if not tag:
        raise HTTPException(404, detail="i18n:server_tags.error_not_found")
    name = tag.name
    await db.delete(tag)
    await _log_audit(
        db,
        current_user,
        "server_tag_delete",
        server.name,
        detail=f"tag={name}",
        ip=request.client.host if request.client else "",
    )
    await db.commit()
    return {"message": "i18n:server_tags.toast_deleted", "name": name}
