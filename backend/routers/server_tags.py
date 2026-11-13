"""
EN: User-defined server tags CRUD router.
JA: サーバー単位のユーザー定義タグCRUDルーター。

Provides endpoints for manually adding, editing, listing, and deleting tags per server.
User-defined tags are persisted in the ServerTag table and used by scheduler targeting.
"""

from __future__ import annotations

import logging
import re
from typing import List

from core.dependencies import AdminUser, CurrentUser, DbSession
from fastapi import APIRouter, HTTPException, Request
from models import AuditLog, MinecraftServer, ServerTag
from schemas import ServerTagCreate, ServerTagOut, ServerTagUpdate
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
        raise HTTPException(400, detail="タグ名は空にできません")
    if not _TAG_NAME_PATTERN.match(name):
        raise HTTPException(
            400,
            detail="タグ名に使用できない文字が含まれています (英数字 / 日本語 / -_. のみ)",
        )


async def _get_server_or_404(db: AsyncSession, server_id: str) -> MinecraftServer:
    """
    EN: Fetch Minecraft server entity by ID or raise HTTP 404.
    JA: サーバーIDでサーバー実体を取得し、存在しない場合はHTTP 404を送出する。
    """
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    srv = result.scalar_one_or_none()
    if not srv:
        raise HTTPException(404, detail="サーバーが見つかりません")
    return srv


async def _log_audit(db: AsyncSession, user, action: str, target: str, detail: str = "", ip: str = "") -> None:
    """
    EN: Record administrative audit log entry for tag operations.
    JA: タグ操作に関する管理監査ログエントリを記録する。
    """
    db.add(
        AuditLog(
            user_id=user.id,
            action=action,
            target=target,
            detail=detail,
            ip_address=ip,
        )
    )


# ─── Global User Tag Aggregation ──────────────────────────────────
@router.get("/tags", response_model=List[str])
async def list_all_user_tags(
    *,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: List all distinct manual tags assigned across all servers.
    JA: 全サーバーに付与された手動タグの名前一覧を重複排除して返す。
    """
    result = await db.execute(select(ServerTag.name))
    names = sorted({row[0] for row in result.all() if row[0]})
    return names


# ─── Server Tag Operations ─────────────────────────────────────────
@router.get("/{server_id}/tags", response_model=List[ServerTagOut])
async def list_server_tags(
    *,
    server_id: str,
    db: DbSession,
    current_user: CurrentUser,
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
    current_user: AdminUser,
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
        raise HTTPException(409, detail=f"タグ '{name}' は既に存在します")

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
        raise HTTPException(409, detail=f"タグ '{name}' は既に存在します") from None
    return tag


@router.patch("/{server_id}/tags/{tag_id}", response_model=ServerTagOut)
async def update_server_tag(
    *,
    server_id: str,
    tag_id: str,
    payload: ServerTagUpdate,
    request: Request,
    db: DbSession,
    current_user: AdminUser,
):
    """
    EN: Update the name of an existing server tag.
    JA: 既存のサーバータグの名前を更新する。
    """
    server = await _get_server_or_404(db, server_id)
    result = await db.execute(select(ServerTag).where(ServerTag.id == tag_id, ServerTag.server_id == server_id))
    tag = result.scalar_one_or_none()
    if not tag:
        raise HTTPException(404, detail="タグが見つかりません")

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
        raise HTTPException(409, detail=f"タグ '{new_name}' は既に存在します")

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
        raise HTTPException(409, detail=f"タグ '{new_name}' は既に存在します") from None
    return tag


@router.delete("/{server_id}/tags/{tag_id}")
async def delete_server_tag(
    *,
    server_id: str,
    tag_id: str,
    request: Request,
    db: DbSession,
    current_user: AdminUser,
):
    """
    EN: Delete a server tag.
    JA: サーバータグを削除する。
    """
    server = await _get_server_or_404(db, server_id)
    result = await db.execute(select(ServerTag).where(ServerTag.id == tag_id, ServerTag.server_id == server_id))
    tag = result.scalar_one_or_none()
    if not tag:
        raise HTTPException(404, detail="タグが見つかりません")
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
    return {"message": "削除しました", "name": name}
