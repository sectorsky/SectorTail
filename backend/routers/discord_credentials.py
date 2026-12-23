# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Discord credential sets router managing global and server-scoped bot tokens and webhook URLs.
JA: グローバルおよびサーバー単位のDiscord Botトークン・Webhook URLを管理する認証情報セットルーター。
"""

from __future__ import annotations

import logging
from typing import Annotated, Any, Optional

from core.dependencies import CurrentUser, DbSession
from core.i18n_helper import _i18n_param
from core.security import require_permission, require_server_permission
from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request
from models import DiscordCredentialSet, MinecraftServer, User
from schemas import (
    DiscordCredentialSetCreate,
    DiscordCredentialSetInherit,
    DiscordCredentialSetUpdate,
    DiscordCredentialTestRequest,
)
from services import audit_service
from services import discord_credentials as svc
from services import permission_service as perms
from services.audit_service import AuditAction
from services.automation_engine.task_handler_discord import test_discord_credential
from services.discord_service import get_discord_service
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

router = APIRouter()


# ===========================================================================
# EN: Common helper functions
# JA: 共通ヘルパー関数
# ===========================================================================
async def _fetch_or_404(db: AsyncSession, credential_id: str) -> DiscordCredentialSet:
    """
    EN: Fetch credential set by ID or raise HTTP 404 if not found.
    JA: ID で資格情報セットを取得し、存在しない場合は HTTP 404 を送出する。
    """
    cred = await svc.get_credential(db, credential_id)
    if not cred:
        raise HTTPException(404, detail="credential_not_found")
    return cred


def _ensure_server_match(cred: DiscordCredentialSet, server_id: Optional[str]) -> None:
    """
    EN: Verify that credential scope and server ID match the target request context.
    JA: 資格情報のスコープおよびサーバー ID が要求対象のコンテキストと一致することを検証する。
    """
    if server_id is None:
        if cred.scope != "global":
            raise HTTPException(403, detail="credential_scope_mismatch")
    else:
        if cred.scope != "server" or cred.server_id != server_id:
            raise HTTPException(403, detail="credential_scope_mismatch")


async def _require_global_credential_read_access(db: AsyncSession, current_user: Any) -> None:
    if getattr(current_user, "role", "user") == "admin":
        return
    from services import permission_service as perms

    for key in (
        "menu.settings.read",
        "menu.settings.write",
        "admin.settings",
        "automation.read",
        "server.settings.read",
        "server.discord.manage",
        "server.automation.read",
        "server.automation.write",
    ):
        if await perms.user_has_permission(db, current_user, key):
            return
    raise HTTPException(403, detail="i18n:auth.no_access")


async def _require_server_credential_read_access(db: AsyncSession, current_user: Any, server_id: str) -> None:
    if getattr(current_user, "role", "user") == "admin":
        return
    from services import permission_service as perms

    allowed = await perms.allowed_server_ids(db, current_user)
    if not perms.server_scope_allows(allowed, server_id):
        raise HTTPException(403, detail="i18n:auth.no_access")
    for key in ("server.settings.read", "server.discord.manage", "server.automation.read", "server.automation.write"):
        if await perms.user_has_server_permission(db, current_user, key, server_id):
            return
    raise HTTPException(403, detail="i18n:auth.no_access")


async def _serialize_credentials_with_links(
    db: AsyncSession,
    creds: list[DiscordCredentialSet],
    current_user: Any,
) -> list[dict[str, Any]]:
    linked_map = await svc.get_linked_servers_map(db, [c.id for c in creds])
    visible_ids: Optional[set[str]] = None
    if getattr(current_user, "role", "user") != "admin":
        allowed = await perms.allowed_server_ids(db, current_user)
        if allowed is not None:
            visible_ids = set(allowed)
    return [
        svc.to_safe_dict(c, linked_servers=linked_map.get(c.id), visible_server_ids=visible_ids)
        for c in creds
    ]


async def _sync_linked_bots_after_credential_update(
    db: AsyncSession,
    cred: DiscordCredentialSet,
    *,
    request: Request,
    secret_changed: bool,
    default_channel_changed: bool,
) -> None:
    if cred.kind != "bot":
        return
    rows = (
        await db.execute(select(MinecraftServer).where(MinecraftServer.discord_bot_credential_id == cred.id))
    ).scalars().all()
    if not rows:
        return
    discord_svc = getattr(request.app.state, "discord", None) or get_discord_service()
    for srv in rows:
        bot_status = discord_svc.get_bot_status(srv.id, server_row=srv)
        is_active = bot_status.get("status") in ("running", "starting") or bool(bot_status.get("running"))
        eff_ch = (srv.discord_channel_id or "").strip() or (cred.default_channel_id or "").strip()
        if not cred.is_enabled:
            if is_active:
                await discord_svc.stop_bot(srv.id)
            continue
        if secret_changed and is_active:
            new_tok = svc.decrypt_secret(cred)
            if new_tok:
                await discord_svc.start_bot(
                    srv.id,
                    new_tok,
                    eff_ch,
                    chat_relay_enabled=bool(getattr(srv, "discord_chat_relay_enabled", True)),
                    allowed_role_ids=getattr(srv, "discord_allowed_role_ids", "") or "",
                    token_is_plain=True,
                )
            else:
                await discord_svc.stop_bot(srv.id)
        elif default_channel_changed and not (srv.discord_channel_id or "").strip():
            discord_svc.update_runtime_config(srv.id, channel_id=eff_ch)


# ===========================================================================
# EN: Global credential endpoints
# JA: グローバル資格情報エンドポイント
# ===========================================================================
@router.get("/credentials")
async def list_global_credentials(
    *,
    kind: Annotated[Optional[str], Query(pattern="^(webhook|bot)$")] = None,
    db: DbSession,
    current_user: CurrentUser,
) -> list[dict[str, Any]]:
    """
    EN: List all global Discord credentials with masked secrets.
    JA: 機密値をマスクしたグローバル Discord 資格情報セットの一覧を返す。
    """
    await _require_global_credential_read_access(db, current_user)
    creds = await svc.list_credentials(db, scope="global", kind=kind)
    return await _serialize_credentials_with_links(db, creds, current_user)


@router.post("/credentials")
async def create_global_credential(
    *,
    payload: DiscordCredentialSetCreate,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("menu.settings.write"))],
) -> dict[str, Any]:
    """
    EN: Create a new global Discord credential set with encrypted secret storage.
    JA: 機密値を暗号化保存して新しいグローバル Discord 資格情報セットを作成する。
    """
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
        raise HTTPException(400, detail=str(exc)) from None
    audit_service.record(
        db,
        AuditAction.DISCORD_CREDENTIAL_CREATE,
        actor=current_user,
        target=cred.name,
        detail={"id": cred.id, "kind": cred.kind, "scope": "global"},
    )
    await db.commit()
    return svc.to_safe_dict(cred)


@router.patch("/credentials/{credential_id}")
async def update_global_credential(
    *,
    credential_id: str,
    payload: DiscordCredentialSetUpdate,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("menu.settings.write"))],
) -> dict[str, Any]:
    """
    EN: Update an existing global Discord credential set.
    JA: 既存のグローバル Discord 資格情報セットを更新する。
    """
    cred = await _fetch_or_404(db, credential_id)
    _ensure_server_match(cred, None)
    secret_changed = bool(payload.secret_value and payload.secret_value.strip())
    default_ch_changed = payload.default_channel_id is not None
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
        raise HTTPException(400, detail=str(exc)) from None
    audit_service.record(
        db,
        AuditAction.DISCORD_CREDENTIAL_UPDATE,
        actor=current_user,
        target=cred.name,
        detail={"id": cred.id, "kind": cred.kind, "scope": cred.scope},
        server_id=cred.server_id,
    )
    await db.commit()
    await _sync_linked_bots_after_credential_update(
        db,
        cred,
        request=request,
        secret_changed=secret_changed,
        default_channel_changed=default_ch_changed,
    )
    serialized = await _serialize_credentials_with_links(db, [cred], current_user)
    return serialized[0]


@router.delete("/credentials/{credential_id}")
async def delete_global_credential(
    *,
    credential_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("menu.settings.write"))],
) -> dict[str, Any]:
    """
    EN: Delete a global Discord credential set by ID.
    JA: ID で指定されたグローバル Discord 資格情報セットを削除する。
    """
    cred = await _fetch_or_404(db, credential_id)
    _ensure_server_match(cred, None)
    linked = (await svc.get_linked_servers_map(db, [credential_id])).get(credential_id, [])
    if linked:
        names = ", ".join(item["display_name"] for item in linked[:5])
        if len(linked) > 5:
            names = f"{names} (+{len(linked) - 5})"
        raise HTTPException(
            409,
            detail=f"i18n:discord_cred.error.in_use_by_servers?count={len(linked)}&servers={_i18n_param(names)}",
        )
    cred_name = cred.name
    await svc.delete_credential(db, cred)
    audit_service.record(
        db,
        AuditAction.DISCORD_CREDENTIAL_DELETE,
        actor=current_user,
        target=cred_name,
        detail={"id": credential_id, "scope": "global"},
    )
    await db.commit()
    return {"deleted": True, "id": credential_id}


@router.post("/credentials/{credential_id}/inherit")
async def inherit_global_credential(
    *,
    credential_id: str,
    payload: DiscordCredentialSetInherit,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("menu.settings.write"))],
) -> dict[str, Any]:
    """
    EN: Create a new credential set cloned/inherited from an existing global credential.
    JA: 既存のグローバル資格情報を継承・複製して新しい資格情報セットを作成する。
    """
    src = await _fetch_or_404(db, credential_id)
    _ensure_server_match(src, None)
    if (payload.scope == "server" or payload.server_id) and getattr(current_user, "role", "user") != "admin":
        if not payload.server_id:
            raise HTTPException(400, detail="server_id is required for server scope")
        allowed = await perms.user_has_server_permission(db, current_user, "server.settings.write", payload.server_id)
        if not allowed:
            raise HTTPException(403, detail="i18n:api.servers.forbidden_scope?key=server.settings.write")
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
        raise HTTPException(400, detail=str(exc)) from None
    audit_service.record(
        db,
        AuditAction.DISCORD_CREDENTIAL_CREATE,
        actor=current_user,
        target=new_cred.name,
        detail={"id": new_cred.id, "inherited_from": credential_id, "scope": new_cred.scope},
        server_id=new_cred.server_id,
    )
    await db.commit()
    return svc.to_safe_dict(new_cred)


@router.post("/credentials/{credential_id}/test")
async def test_global_credential(
    *,
    credential_id: str,
    payload: Annotated[Optional[DiscordCredentialTestRequest], Body()] = None,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("menu.settings.write"))],
) -> dict[str, Any]:
    """
    EN: Execute a test message delivery using a global Discord credential set without exposing secrets.
    JA: 機密値を露出させずにグローバル Discord 資格情報セットのテスト送信を実行する。
    """
    cred = await _fetch_or_404(db, credential_id)
    _ensure_server_match(cred, None)
    if not cred.is_enabled:
        raise HTTPException(400, detail="i18n:discord_cred.error.disabled")
    ch_override = (payload.channel_id or "").strip() if payload and payload.channel_id else ""
    if cred.kind == "bot" and ch_override and not svc.SNOWFLAKE_RE.match(ch_override):
        raise HTTPException(400, detail="i18n:discord_cred.error.invalid_channel_id")
    result = await test_discord_credential(cred, channel_id_override=ch_override or None)
    audit_service.record(
        db,
        AuditAction.DISCORD_CREDENTIAL_TEST,
        actor=current_user,
        target=cred.name,
        detail={"id": cred.id, "kind": cred.kind, "scope": "global", "ok": bool(result.get("ok"))},
    )
    await db.commit()
    return result


# ===========================================================================
# EN: Server-scoped credential endpoints
# JA: サーバー単位の資格情報エンドポイント
# ===========================================================================
server_router = APIRouter()


@server_router.get("/{server_id}/discord/credentials")
async def list_server_credentials(
    *,
    server_id: str,
    kind: Annotated[Optional[str], Query(pattern="^(webhook|bot)$")] = None,
    db: DbSession,
    current_user: CurrentUser,
) -> list[dict[str, Any]]:
    """
    EN: List Discord credentials scoped to a specific server.
    JA: 特定サーバーにスコープされた Discord 資格情報セットの一覧を返す。
    """
    await _require_server_credential_read_access(db, current_user, server_id)
    creds = await svc.list_credentials(db, scope="server", server_id=server_id, kind=kind)
    return await _serialize_credentials_with_links(db, creds, current_user)


@server_router.post("/{server_id}/discord/credentials")
async def create_server_credential(
    *,
    server_id: str,
    payload: DiscordCredentialSetCreate,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.discord.manage"))],
) -> dict[str, Any]:
    """
    EN: Create a new Discord credential set scoped to a specific server.
    JA: 特定サーバーにスコープされた新しい Discord 資格情報セットを作成する。
    """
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
        raise HTTPException(400, detail=str(exc)) from None
    audit_service.record(
        db,
        AuditAction.DISCORD_CREDENTIAL_CREATE,
        actor=current_user,
        target=cred.name,
        detail={"id": cred.id, "kind": cred.kind, "scope": "server"},
        server_id=server_id,
    )
    await db.commit()
    return svc.to_safe_dict(cred)


@server_router.patch("/{server_id}/discord/credentials/{credential_id}")
async def update_server_credential(
    *,
    server_id: str,
    credential_id: str,
    payload: DiscordCredentialSetUpdate,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.discord.manage"))],
) -> dict[str, Any]:
    """
    EN: Update an existing server-scoped Discord credential set.
    JA: 既存のサーバー専用 Discord 資格情報セットを更新する。
    """
    cred = await _fetch_or_404(db, credential_id)
    _ensure_server_match(cred, server_id)
    secret_changed = bool(payload.secret_value and payload.secret_value.strip())
    default_ch_changed = payload.default_channel_id is not None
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
        raise HTTPException(400, detail=str(exc)) from None
    audit_service.record(
        db,
        AuditAction.DISCORD_CREDENTIAL_UPDATE,
        actor=current_user,
        target=cred.name,
        detail={"id": cred.id, "kind": cred.kind, "scope": cred.scope},
        server_id=server_id,
    )
    await db.commit()
    await _sync_linked_bots_after_credential_update(
        db,
        cred,
        request=request,
        secret_changed=secret_changed,
        default_channel_changed=default_ch_changed,
    )
    serialized = await _serialize_credentials_with_links(db, [cred], current_user)
    return serialized[0]


@server_router.delete("/{server_id}/discord/credentials/{credential_id}")
async def delete_server_credential(
    *,
    server_id: str,
    credential_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.discord.manage"))],
) -> dict[str, Any]:
    """
    EN: Delete a server-scoped Discord credential set by ID.
    JA: ID で指定されたサーバー専用 Discord 資格情報セットを削除する。
    """
    cred = await _fetch_or_404(db, credential_id)
    _ensure_server_match(cred, server_id)
    linked = (await svc.get_linked_servers_map(db, [credential_id])).get(credential_id, [])
    if linked:
        names = ", ".join(item["display_name"] for item in linked[:5])
        if len(linked) > 5:
            names = f"{names} (+{len(linked) - 5})"
        raise HTTPException(
            409,
            detail=f"i18n:discord_cred.error.in_use_by_servers?count={len(linked)}&servers={_i18n_param(names)}",
        )
    cred_name = cred.name
    await svc.delete_credential(db, cred)
    audit_service.record(
        db,
        AuditAction.DISCORD_CREDENTIAL_DELETE,
        actor=current_user,
        target=cred_name,
        detail={"id": credential_id, "scope": "server"},
        server_id=server_id,
    )
    await db.commit()
    return {"deleted": True, "id": credential_id}


@server_router.post("/{server_id}/discord/credentials/{credential_id}/inherit")
async def inherit_server_credential(
    *,
    server_id: str,
    credential_id: str,
    payload: DiscordCredentialSetInherit,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.discord.manage"))],
) -> dict[str, Any]:
    """
    EN: Inherit a credential set into a server scope from global or matching server origin.
    JA: グローバルまたは対象サーバーの資格情報セットを特定サーバー向けに継承・複製する。
    """
    src = await _fetch_or_404(db, credential_id)
    # EN: Prevent cross-server source disclosure and block inheriting into global scope.
    # JA: 他サーバーの資格情報参照を防ぎ、グローバルスコープへの昇格継承を禁止する。
    if src.scope == "server" and src.server_id != server_id:
        raise HTTPException(403, detail="credential_scope_mismatch")
    if payload.scope and payload.scope != "server":
        raise HTTPException(400, detail="scope_must_be_server")
    if payload.server_id and payload.server_id != server_id:
        raise HTTPException(400, detail="server_id_mismatch_with_path")
    try:
        new_cred = await svc.inherit_from(
            db,
            src,
            new_name=payload.new_name,
            new_secret_plain=payload.new_secret_value,
            description=payload.description,
            default_channel_id=payload.default_channel_id,
            scope="server",
            server_id=server_id,
            is_enabled=payload.is_enabled,
        )
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from None
    audit_service.record(
        db,
        AuditAction.DISCORD_CREDENTIAL_CREATE,
        actor=current_user,
        target=new_cred.name,
        detail={"id": new_cred.id, "inherited_from": credential_id, "scope": new_cred.scope},
        server_id=new_cred.server_id,
    )
    await db.commit()
    return svc.to_safe_dict(new_cred)


@server_router.post("/{server_id}/discord/credentials/{credential_id}/test")
async def test_server_credential(
    *,
    server_id: str,
    credential_id: str,
    payload: Annotated[Optional[DiscordCredentialTestRequest], Body()] = None,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.discord.manage"))],
) -> dict[str, Any]:
    """
    EN: Execute a test message delivery using a server-scoped Discord credential set without exposing secrets.
    JA: 機密値を露出させずにサーバー専用 Discord 資格情報セットのテスト送信を実行する。
    """
    cred = await _fetch_or_404(db, credential_id)
    _ensure_server_match(cred, server_id)
    if not cred.is_enabled:
        raise HTTPException(400, detail="i18n:discord_cred.error.disabled")
    ch_override = (payload.channel_id or "").strip() if payload and payload.channel_id else ""
    if cred.kind == "bot" and ch_override and not svc.SNOWFLAKE_RE.match(ch_override):
        raise HTTPException(400, detail="i18n:discord_cred.error.invalid_channel_id")
    result = await test_discord_credential(cred, channel_id_override=ch_override or None)
    audit_service.record(
        db,
        AuditAction.DISCORD_CREDENTIAL_TEST,
        actor=current_user,
        target=cred.name,
        detail={"id": cred.id, "kind": cred.kind, "scope": "server", "ok": bool(result.get("ok"))},
        server_id=server_id,
    )
    await db.commit()
    return result


# ===========================================================================
# EN: Task form candidate endpoints
# JA: タスクフォーム選択肢エンドポイント
# ===========================================================================
@router.get("/credentials/for-task")
async def list_for_task(
    *,
    server_id: Optional[str] = None,
    kind: Annotated[Optional[str], Query(pattern="^(webhook|bot)$")] = None,
    db: DbSession,
    current_user: CurrentUser,
) -> list[dict[str, Any]]:
    """
    EN: List candidates for task selection merging global and server-scoped credentials.
    JA: グローバルおよび対象サーバー専用の資格情報を統合したタスク設定用選択肢一覧を返す。
    """
    if server_id:
        await _require_server_credential_read_access(db, current_user, server_id)
    else:
        await _require_global_credential_read_access(db, current_user)
    creds = await svc.list_for_task_selection(db, server_id=server_id)
    if kind:
        creds = [c for c in creds if c.kind == kind]
    return await _serialize_credentials_with_links(db, creds, current_user)
