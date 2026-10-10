"""
Discord 資格情報セット API (第3回追加)。

エンドポイント:
  全体設定 (scope="global"):
    GET    /api/discord/credentials                       — 一覧
    POST   /api/discord/credentials                       — 新規
    PATCH  /api/discord/credentials/{credential_id}       — 更新 (機密値は任意)
    DELETE /api/discord/credentials/{credential_id}       — 削除
    POST   /api/discord/credentials/{credential_id}/inherit — 継承作成

  サーバー単位 (scope="server"):
    GET    /api/servers/{server_id}/discord/credentials
    POST   /api/servers/{server_id}/discord/credentials
    PATCH  /api/servers/{server_id}/discord/credentials/{credential_id}
    DELETE /api/servers/{server_id}/discord/credentials/{credential_id}
    POST   /api/servers/{server_id}/discord/credentials/{credential_id}/inherit

  タスクフォーム選択肢用:
    GET    /api/discord/credentials/for-task
                ?server_id=xxx&kind=webhook|bot
           → 全体設定 + サーバー専用 (server_id 指定時) のマージ一覧。
              UI が "全体設定由来 / サーバー専用" を識別できるよう scope を保持。

セキュリティ:
  - レスポンスは常に safe_dict (has_secret フラグのみ) — 平文機密値は返さない
  - 削除 / 更新 / 継承は require_admin (管理者) が必要
  - 一覧 / for-task は閲覧専用なので get_current_user 程度に留める
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from core.security import get_current_user, require_admin
from database import get_db
from models import DiscordCredentialSet
from schemas import (
    DiscordCredentialSetCreate,
    DiscordCredentialSetInherit,
    DiscordCredentialSetUpdate,
)
from services import discord_credentials as svc

logger = logging.getLogger(__name__)

router = APIRouter()


# ===========================================================================
# 共通ハンドラ
# ===========================================================================
async def _fetch_or_404(db: AsyncSession, credential_id: str) -> DiscordCredentialSet:
    cred = await svc.get_credential(db, credential_id)
    if not cred:
        raise HTTPException(404, detail="credential_not_found")
    return cred


def _ensure_server_match(cred: DiscordCredentialSet, server_id: Optional[str]) -> None:
    """サーバー単位 API に対し、credential が同一サーバー所属かチェック。"""
    if server_id is None:
        if cred.scope != "global":
            raise HTTPException(403, detail="credential_scope_mismatch")
    else:
        if cred.scope != "server" or cred.server_id != server_id:
            raise HTTPException(403, detail="credential_scope_mismatch")


# ===========================================================================
# 全体設定
# ===========================================================================
@router.get("/credentials")
async def list_global_credentials(
    kind: Optional[str] = Query(default=None, pattern=r"^(webhook|bot)$"),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
) -> list[dict[str, Any]]:
    creds = await svc.list_credentials(db, scope="global", kind=kind)
    return [svc.to_safe_dict(c) for c in creds]


@router.post("/credentials")
async def create_global_credential(
    payload: DiscordCredentialSetCreate,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
) -> dict[str, Any]:
    if payload.scope != "global":
        raise HTTPException(400, detail="scope_must_be_global")
    try:
        cred = await svc.create_credential(
            db,
            name=payload.name,
            kind=payload.kind,
            scope="global",
            secret_plain=payload.secret_value,
            default_channel_id=payload.default_channel_id,
            description=payload.description,
            is_enabled=payload.is_enabled,
            server_id=None,
        )
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc))
    return svc.to_safe_dict(cred)


@router.patch("/credentials/{credential_id}")
async def update_global_credential(
    credential_id: str,
    payload: DiscordCredentialSetUpdate,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
) -> dict[str, Any]:
    cred = await _fetch_or_404(db, credential_id)
    _ensure_server_match(cred, None)
    try:
        cred = await svc.update_credential(
            db,
            cred,
            name=payload.name,
            description=payload.description,
            default_channel_id=payload.default_channel_id,
            is_enabled=payload.is_enabled,
            secret_plain=payload.secret_value,
        )
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc))
    return svc.to_safe_dict(cred)


@router.delete("/credentials/{credential_id}")
async def delete_global_credential(
    credential_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
) -> dict[str, Any]:
    cred = await _fetch_or_404(db, credential_id)
    _ensure_server_match(cred, None)
    await svc.delete_credential(db, cred)
    return {"deleted": True, "id": credential_id}


@router.post("/credentials/{credential_id}/inherit")
async def inherit_global_credential(
    credential_id: str,
    payload: DiscordCredentialSetInherit,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
) -> dict[str, Any]:
    src = await _fetch_or_404(db, credential_id)
    try:
        new_cred = await svc.inherit_from(
            db,
            src,
            new_name=payload.new_name,
            new_secret_plain=payload.new_secret_value,
            description=payload.description,
            default_channel_id=payload.default_channel_id,
            scope=payload.scope,
            server_id=payload.server_id,
            is_enabled=payload.is_enabled,
        )
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc))
    return svc.to_safe_dict(new_cred)


# ===========================================================================
# サーバー単位
# ===========================================================================
server_router = APIRouter()


@server_router.get("/{server_id}/discord/credentials")
async def list_server_credentials(
    server_id: str,
    kind: Optional[str] = Query(default=None, pattern=r"^(webhook|bot)$"),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
) -> list[dict[str, Any]]:
    creds = await svc.list_credentials(db, scope="server", server_id=server_id, kind=kind)
    return [svc.to_safe_dict(c) for c in creds]


@server_router.post("/{server_id}/discord/credentials")
async def create_server_credential(
    server_id: str,
    payload: DiscordCredentialSetCreate,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
) -> dict[str, Any]:
    if payload.scope != "server":
        raise HTTPException(400, detail="scope_must_be_server")
    try:
        cred = await svc.create_credential(
            db,
            name=payload.name,
            kind=payload.kind,
            scope="server",
            secret_plain=payload.secret_value,
            default_channel_id=payload.default_channel_id,
            description=payload.description,
            is_enabled=payload.is_enabled,
            server_id=server_id,
        )
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc))
    return svc.to_safe_dict(cred)


@server_router.patch("/{server_id}/discord/credentials/{credential_id}")
async def update_server_credential(
    server_id: str,
    credential_id: str,
    payload: DiscordCredentialSetUpdate,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
) -> dict[str, Any]:
    cred = await _fetch_or_404(db, credential_id)
    _ensure_server_match(cred, server_id)
    try:
        cred = await svc.update_credential(
            db,
            cred,
            name=payload.name,
            description=payload.description,
            default_channel_id=payload.default_channel_id,
            is_enabled=payload.is_enabled,
            secret_plain=payload.secret_value,
        )
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc))
    return svc.to_safe_dict(cred)


@server_router.delete("/{server_id}/discord/credentials/{credential_id}")
async def delete_server_credential(
    server_id: str,
    credential_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
) -> dict[str, Any]:
    cred = await _fetch_or_404(db, credential_id)
    _ensure_server_match(cred, server_id)
    await svc.delete_credential(db, cred)
    return {"deleted": True, "id": credential_id}


@server_router.post("/{server_id}/discord/credentials/{credential_id}/inherit")
async def inherit_server_credential(
    server_id: str,
    credential_id: str,
    payload: DiscordCredentialSetInherit,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
) -> dict[str, Any]:
    src = await _fetch_or_404(db, credential_id)
    # 継承元は global / server どちらでも OK (= 全体設定セットをサーバー専用に
    # 引き継ぐ運用を許可するための仕様)
    try:
        # scope と server_id を新セット側で強制 (このエンドポイントは server scope 用)
        new_scope = payload.scope or "server"
        new_server_id = payload.server_id or server_id
        if new_scope == "server" and new_server_id != server_id:
            raise HTTPException(400, detail="server_id_mismatch_with_path")
        new_cred = await svc.inherit_from(
            db,
            src,
            new_name=payload.new_name,
            new_secret_plain=payload.new_secret_value,
            description=payload.description,
            default_channel_id=payload.default_channel_id,
            scope=new_scope,
            server_id=new_server_id if new_scope == "server" else None,
            is_enabled=payload.is_enabled,
        )
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc))
    return svc.to_safe_dict(new_cred)


# ===========================================================================
# タスクフォーム選択肢
# ===========================================================================
@router.get("/credentials/for-task")
async def list_for_task(
    server_id: Optional[str] = None,
    kind: Optional[str] = Query(default=None, pattern=r"^(webhook|bot)$"),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
) -> list[dict[str, Any]]:
    creds = await svc.list_for_task_selection(db, server_id=server_id)
    if kind:
        creds = [c for c in creds if c.kind == kind]
    return [svc.to_safe_dict(c) for c in creds]
