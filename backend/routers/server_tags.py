"""
サーバー単位のユーザー定義タグ CRUD API。

[今回追加]
  ・サーバーごとに手動でタグを追加 / 編集 / 削除できるエンドポイントを提供する。
  ・既存の自動タグ生成 (server_type / status をタグとして扱う層) は壊さない。
    本 API のタグは ServerTag テーブルに永続化される「ユーザー定義タグ」で、
    スケジューラの include_tags / exclude_tags 候補に追加される。

エンドポイント:
  GET    /api/servers/{server_id}/tags
  POST   /api/servers/{server_id}/tags
  PATCH  /api/servers/{server_id}/tags/{tag_id}
  DELETE /api/servers/{server_id}/tags/{tag_id}
  GET    /api/servers/tags                 — 全サーバーの手動タグ集約 (一覧/ユニーク)
"""
from __future__ import annotations

import re
import logging
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from core.security import get_current_user, require_admin
from database import get_db
from models import AuditLog, MinecraftServer, ServerTag
from schemas import ServerTagCreate, ServerTagOut, ServerTagUpdate

router = APIRouter()
logger = logging.getLogger(__name__)

# 許容するタグ名のパターン (英数字 / 日本語 / ハイフン / アンダースコア / ドット)。
# スケジューラ側でも問題なく扱える文字種に絞る。
_TAG_NAME_PATTERN = re.compile(r"^[\w\u3040-\u30ff\u4e00-\u9fff\-\.]+$", re.UNICODE)


def _normalize_tag_name(raw: str) -> str:
    """前後の空白を除去し、長さを 64 にクリップする。"""
    return (raw or "").strip()[:64]


def _validate_tag_name(name: str) -> None:
    if not name:
        raise HTTPException(400, detail="タグ名は空にできません")
    if not _TAG_NAME_PATTERN.match(name):
        raise HTTPException(
            400,
            detail="タグ名に使用できない文字が含まれています (英数字 / 日本語 / -_. のみ)",
        )


async def _get_server_or_404(db: AsyncSession, server_id: str) -> MinecraftServer:
    result = await db.execute(
        select(MinecraftServer).where(MinecraftServer.id == server_id)
    )
    srv = result.scalar_one_or_none()
    if not srv:
        raise HTTPException(404, detail="サーバーが見つかりません")
    return srv


async def _log_audit(
    db: AsyncSession, user, action: str, target: str, detail: str = "", ip: str = ""
) -> None:
    db.add(
        AuditLog(
            user_id=user.id,
            action=action,
            target=target,
            detail=detail,
            ip_address=ip,
        )
    )


# ─── 全サーバーのタグ候補集約 ─────────────────────────────────
# サーバー単位ではなくグローバル管理者用スケジューラから利用する想定。
@router.get("/tags", response_model=List[str])
async def list_all_user_tags(
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """全サーバーに付与された手動タグの名前一覧を重複排除して返す。"""
    result = await db.execute(select(ServerTag.name))
    names = sorted({row[0] for row in result.all() if row[0]})
    return names


# ─── サーバー単位 ─────────────────────────────────────────────
@router.get("/{server_id}/tags", response_model=List[ServerTagOut])
async def list_server_tags(
    server_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    await _get_server_or_404(db, server_id)
    result = await db.execute(
        select(ServerTag)
        .where(ServerTag.server_id == server_id)
        .order_by(ServerTag.created_at.asc())
    )
    return result.scalars().all()


@router.post("/{server_id}/tags", response_model=ServerTagOut)
async def create_server_tag(
    server_id: str,
    payload: ServerTagCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    server = await _get_server_or_404(db, server_id)
    name = _normalize_tag_name(payload.name)
    _validate_tag_name(name)

    # 既存タグとの重複チェック (大文字小文字は区別する。スケジューラの一致比較に合わせる)
    dup = await db.execute(
        select(ServerTag).where(
            ServerTag.server_id == server_id, ServerTag.name == name
        )
    )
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
        raise HTTPException(409, detail=f"タグ '{name}' は既に存在します")
    return tag


@router.patch("/{server_id}/tags/{tag_id}", response_model=ServerTagOut)
async def update_server_tag(
    server_id: str,
    tag_id: str,
    payload: ServerTagUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    server = await _get_server_or_404(db, server_id)
    result = await db.execute(
        select(ServerTag).where(
            ServerTag.id == tag_id, ServerTag.server_id == server_id
        )
    )
    tag = result.scalar_one_or_none()
    if not tag:
        raise HTTPException(404, detail="タグが見つかりません")

    new_name = _normalize_tag_name(payload.name)
    _validate_tag_name(new_name)
    if new_name == tag.name:
        return tag

    # 同名衝突チェック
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
        raise HTTPException(409, detail=f"タグ '{new_name}' は既に存在します")
    return tag


@router.delete("/{server_id}/tags/{tag_id}")
async def delete_server_tag(
    server_id: str,
    tag_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    server = await _get_server_or_404(db, server_id)
    result = await db.execute(
        select(ServerTag).where(
            ServerTag.id == tag_id, ServerTag.server_id == server_id
        )
    )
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
