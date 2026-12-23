# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: REST API router exposing Discord dynamic placeholder metadata, built-in presets,
    and global/server-scoped custom Discord message template CRUD operations.
JA: Discord 動的プレースホルダー定義、組み込みプリセット、およびグローバル／サーバー別
    カスタムメッセージテンプレートの CRUD API ルーター。
"""

from __future__ import annotations

import json
from typing import Annotated, Any, Optional

from core.dependencies import CurrentUser, DbSession
from core.security import require_permission
from fastapi import APIRouter, Depends, HTTPException, Query
from models import DiscordMessageTemplate, MinecraftServer, User
from schemas import (
    DiscordCustomTemplateCreate,
    DiscordCustomTemplateUpdate,
    DiscordMessageTemplatePayload,
    DiscordPlaceholderDefOut,
    DiscordTemplateOut,
)
from services import audit_service
from services import permission_service as perms
from services.audit_service import AuditAction
from services.discord_placeholder_service import list_placeholder_catalog
from services.discord_template_catalog import list_builtin_templates
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()
server_router = APIRouter()


def _serialize_custom_template(row: DiscordMessageTemplate) -> DiscordTemplateOut:
    try:
        raw_tpl = json.loads(row.template_json or "{}")
        if not isinstance(raw_tpl, dict):
            raw_tpl = {}
    except (json.JSONDecodeError, TypeError):
        raw_tpl = {}
    tpl_payload = DiscordMessageTemplatePayload(**raw_tpl)
    return DiscordTemplateOut(
        id=row.id,
        name=row.name,
        category=row.category,
        scope=row.scope,
        server_id=row.server_id,
        description=row.description or "",
        is_builtin=False,
        label_key="",
        description_key="",
        template=tpl_payload,
        created_at=row.created_at.isoformat() if row.created_at else None,
        updated_at=row.updated_at.isoformat() if row.updated_at else None,
    )


async def _require_server_template_read(db: AsyncSession, current_user: Any, server_id: str) -> None:
    if getattr(current_user, "role", "user") == "admin":
        return
    allowed = await perms.allowed_server_ids(db, current_user)
    if not perms.server_scope_allows(allowed, server_id):
        raise HTTPException(403, detail="i18n:auth.no_access")
    for key in (
        "server.read",
        "server.settings.read",
        "server.discord.manage",
        "server.automation.read",
        "server.automation.write",
    ):
        if await perms.user_has_server_permission(db, current_user, key, server_id):
            return
    raise HTTPException(403, detail="i18n:auth.no_access")


async def _require_server_template_write(db: AsyncSession, current_user: Any, server_id: str) -> None:
    if getattr(current_user, "role", "user") == "admin":
        return
    allowed = await perms.allowed_server_ids(db, current_user)
    if not perms.server_scope_allows(allowed, server_id):
        raise HTTPException(403, detail="i18n:auth.no_access")
    for key in ("server.discord.manage", "server.settings.write"):
        if await perms.user_has_server_permission(db, current_user, key, server_id):
            return
    raise HTTPException(403, detail="i18n:auth.no_access")


async def _require_global_template_read(db: AsyncSession, current_user: Any) -> None:
    if getattr(current_user, "role", "user") == "admin":
        return
    for key in (
        "menu.settings.read",
        "menu.settings.write",
        "admin.settings",
        "automation.read",
        "server.read",
        "server.settings.read",
        "server.discord.manage",
        "server.automation.read",
        "server.automation.write",
    ):
        if await perms.user_has_permission(db, current_user, key):
            return
    raise HTTPException(403, detail="i18n:auth.no_access")


async def _fetch_template_or_404(db: AsyncSession, template_id: str) -> DiscordMessageTemplate:
    row = (
        await db.execute(select(DiscordMessageTemplate).where(DiscordMessageTemplate.id == template_id))
    ).scalar_one_or_none()
    if not row:
        raise HTTPException(404, detail="i18n:discord_tpl.error.not_found")
    return row


def _ensure_scope_match(row: DiscordMessageTemplate, server_id: Optional[str]) -> None:
    if server_id is None:
        if row.scope != "global":
            raise HTTPException(403, detail="i18n:discord_tpl.error.scope_mismatch")
    elif row.scope != "server" or row.server_id != server_id:
        raise HTTPException(403, detail="i18n:discord_tpl.error.scope_mismatch")


async def _list_merged_templates(
    db: AsyncSession,
    *,
    category: Optional[str] = None,
    server_id: Optional[str] = None,
    include_builtin: bool = True,
) -> list[DiscordTemplateOut]:
    out: list[DiscordTemplateOut] = []
    if include_builtin:
        out.extend(DiscordTemplateOut(**item) for item in list_builtin_templates(category=category))

    cat = (category or "").strip().lower()
    stmt = select(DiscordMessageTemplate).order_by(DiscordMessageTemplate.name.asc())
    if server_id:
        stmt = stmt.where(
            (DiscordMessageTemplate.scope == "global")
            | ((DiscordMessageTemplate.scope == "server") & (DiscordMessageTemplate.server_id == server_id))
        )
    else:
        stmt = stmt.where(DiscordMessageTemplate.scope == "global")
    if cat:
        stmt = stmt.where(DiscordMessageTemplate.category == cat)

    rows = (await db.execute(stmt)).scalars().all()
    out.extend(_serialize_custom_template(r) for r in rows)
    return out


async def _create_custom_template(
    db: AsyncSession,
    current_user: Any,
    payload: DiscordCustomTemplateCreate,
    *,
    scope: str,
    server_id: Optional[str],
) -> DiscordTemplateOut:
    clean_name = payload.name.strip()
    if not clean_name:
        raise HTTPException(400, detail="i18n:discord_tpl.error.name_required")
    if scope == "server" and server_id:
        srv = (
            await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
        ).scalar_one_or_none()
        if not srv:
            raise HTTPException(404, detail="i18n:api.servers.not_found")

    dup_stmt = select(DiscordMessageTemplate).where(
        DiscordMessageTemplate.scope == scope,
        DiscordMessageTemplate.name == clean_name,
    )
    if scope == "server":
        dup_stmt = dup_stmt.where(DiscordMessageTemplate.server_id == server_id)
    else:
        dup_stmt = dup_stmt.where(DiscordMessageTemplate.server_id.is_(None))
    if (await db.execute(dup_stmt)).scalar_one_or_none() is not None:
        raise HTTPException(409, detail="i18n:discord_tpl.error.duplicate_name")

    row = DiscordMessageTemplate(
        name=clean_name,
        category=payload.category,
        scope=scope,
        server_id=server_id if scope == "server" else None,
        description=(payload.description or "").strip(),
        template_json=json.dumps(payload.template.model_dump(), ensure_ascii=False),
    )
    db.add(row)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, detail="i18n:discord_tpl.error.duplicate_name") from None

    audit_service.record(
        db,
        AuditAction.DISCORD_TEMPLATE_CREATE,
        actor=current_user,
        target=row.name,
        detail={"id": row.id, "scope": scope, "category": row.category, "server_id": row.server_id},
    )
    await db.commit()
    await db.refresh(row)
    return _serialize_custom_template(row)


async def _update_custom_template(
    db: AsyncSession,
    current_user: Any,
    row: DiscordMessageTemplate,
    payload: DiscordCustomTemplateUpdate,
) -> DiscordTemplateOut:
    if payload.name is not None:
        clean_name = payload.name.strip()
        if not clean_name:
            raise HTTPException(400, detail="i18n:discord_tpl.error.name_required")
        if clean_name != row.name:
            dup_stmt = select(DiscordMessageTemplate).where(
                DiscordMessageTemplate.scope == row.scope,
                DiscordMessageTemplate.name == clean_name,
                DiscordMessageTemplate.id != row.id,
            )
            if row.scope == "server":
                dup_stmt = dup_stmt.where(DiscordMessageTemplate.server_id == row.server_id)
            else:
                dup_stmt = dup_stmt.where(DiscordMessageTemplate.server_id.is_(None))
            if (await db.execute(dup_stmt)).scalar_one_or_none() is not None:
                raise HTTPException(409, detail="i18n:discord_tpl.error.duplicate_name")
        row.name = clean_name
    if payload.category is not None:
        row.category = payload.category
    if payload.description is not None:
        row.description = payload.description.strip()
    if payload.template is not None:
        row.template_json = json.dumps(payload.template.model_dump(), ensure_ascii=False)

    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, detail="i18n:discord_tpl.error.duplicate_name") from None

    audit_service.record(
        db,
        AuditAction.DISCORD_TEMPLATE_UPDATE,
        actor=current_user,
        target=row.name,
        detail={"id": row.id, "scope": row.scope, "category": row.category, "server_id": row.server_id},
    )
    await db.commit()
    await db.refresh(row)
    return _serialize_custom_template(row)


async def _delete_custom_template(
    db: AsyncSession,
    current_user: Any,
    row: DiscordMessageTemplate,
) -> dict[str, str]:
    target_name = row.name
    detail = {"id": row.id, "scope": row.scope, "category": row.category, "server_id": row.server_id}
    await db.delete(row)
    audit_service.record(
        db,
        AuditAction.DISCORD_TEMPLATE_DELETE,
        actor=current_user,
        target=target_name,
        detail=detail,
    )
    await db.commit()
    return {"status": "deleted", "id": detail["id"]}


# ===========================================================================
# EN: Placeholder metadata and global template endpoints
# JA: プレースホルダー定義およびグローバルテンプレート API
# ===========================================================================
@router.get("/placeholders", response_model=list[DiscordPlaceholderDefOut])
async def get_discord_placeholders(current_user: CurrentUser) -> list[DiscordPlaceholderDefOut]:
    """
    EN: Return catalog metadata for all dynamic Discord template placeholders.
    JA: 利用可能なすべての Discord 動的プレースホルダー定義一覧を返す。
    """
    _ = current_user
    return [DiscordPlaceholderDefOut(**item) for item in list_placeholder_catalog()]


@router.get("/templates", response_model=list[DiscordTemplateOut])
async def list_global_templates(
    *,
    category: Annotated[Optional[str], Query()] = None,
    server_id: Annotated[Optional[str], Query()] = None,
    include_builtin: Annotated[bool, Query()] = True,
    db: DbSession,
    current_user: CurrentUser,
) -> list[DiscordTemplateOut]:
    """
    EN: List built-in presets, global custom templates, and optionally server-scoped templates.
    JA: 組み込みプリセット、グローバルカスタム、および任意指定されたサーバー別テンプレート一覧を返す。
    """
    if server_id:
        await _require_server_template_read(db, current_user, server_id)
    else:
        await _require_global_template_read(db, current_user)
    return await _list_merged_templates(
        db, category=category, server_id=server_id, include_builtin=include_builtin
    )


@router.post("/templates", response_model=DiscordTemplateOut)
async def create_global_template(
    *,
    payload: DiscordCustomTemplateCreate,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("menu.settings.write"))],
) -> DiscordTemplateOut:
    """
    EN: Create a global reusable Discord message template.
    JA: グローバルで再利用可能な Discord カスタムメッセージテンプレートを作成する。
    """
    if payload.scope != "global":
        raise HTTPException(400, detail="i18n:discord_tpl.error.scope_mismatch")
    return await _create_custom_template(db, current_user, payload, scope="global", server_id=None)


@router.put("/templates/{template_id}", response_model=DiscordTemplateOut)
async def update_global_template(
    *,
    template_id: str,
    payload: DiscordCustomTemplateUpdate,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("menu.settings.write"))],
) -> DiscordTemplateOut:
    """
    EN: Update an existing global custom Discord message template.
    JA: 既存のグローバルカスタム Discord メッセージテンプレートを更新する。
    """
    row = await _fetch_template_or_404(db, template_id)
    _ensure_scope_match(row, None)
    return await _update_custom_template(db, current_user, row, payload)


@router.delete("/templates/{template_id}")
async def delete_global_template(
    *,
    template_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("menu.settings.write"))],
) -> dict[str, str]:
    """
    EN: Delete a global custom Discord message template.
    JA: グローバルカスタム Discord メッセージテンプレートを削除する。
    """
    row = await _fetch_template_or_404(db, template_id)
    _ensure_scope_match(row, None)
    return await _delete_custom_template(db, current_user, row)


# ===========================================================================
# EN: Server-scoped template endpoints
# JA: サーバー単位テンプレート API
# ===========================================================================
@server_router.get("/{server_id}/discord/templates", response_model=list[DiscordTemplateOut])
async def list_server_templates(
    *,
    server_id: str,
    category: Annotated[Optional[str], Query()] = None,
    include_builtin: Annotated[bool, Query()] = True,
    db: DbSession,
    current_user: CurrentUser,
) -> list[DiscordTemplateOut]:
    """
    EN: List built-in, global, and server-scoped Discord templates accessible for a server.
    JA: 指定サーバーで利用可能な組み込み・グローバル・サーバー個別 Discord テンプレート一覧を返す。
    """
    await _require_server_template_read(db, current_user, server_id)
    return await _list_merged_templates(
        db, category=category, server_id=server_id, include_builtin=include_builtin
    )


@server_router.post("/{server_id}/discord/templates", response_model=DiscordTemplateOut)
async def create_server_template(
    *,
    server_id: str,
    payload: DiscordCustomTemplateCreate,
    db: DbSession,
    current_user: CurrentUser,
) -> DiscordTemplateOut:
    """
    EN: Create a server-scoped custom Discord message template.
    JA: 指定サーバー専用のカスタム Discord メッセージテンプレートを作成する。
    """
    await _require_server_template_write(db, current_user, server_id)
    if payload.scope != "server" or (payload.server_id and payload.server_id != server_id):
        raise HTTPException(400, detail="i18n:discord_tpl.error.scope_mismatch")
    return await _create_custom_template(db, current_user, payload, scope="server", server_id=server_id)


@server_router.put("/{server_id}/discord/templates/{template_id}", response_model=DiscordTemplateOut)
async def update_server_template(
    *,
    server_id: str,
    template_id: str,
    payload: DiscordCustomTemplateUpdate,
    db: DbSession,
    current_user: CurrentUser,
) -> DiscordTemplateOut:
    """
    EN: Update a server-scoped custom Discord message template.
    JA: 指定サーバー専用のカスタム Discord メッセージテンプレートを更新する。
    """
    await _require_server_template_write(db, current_user, server_id)
    row = await _fetch_template_or_404(db, template_id)
    _ensure_scope_match(row, server_id)
    return await _update_custom_template(db, current_user, row, payload)


@server_router.delete("/{server_id}/discord/templates/{template_id}")
async def delete_server_template(
    *,
    server_id: str,
    template_id: str,
    db: DbSession,
    current_user: CurrentUser,
) -> dict[str, str]:
    """
    EN: Delete a server-scoped custom Discord message template.
    JA: 指定サーバー専用のカスタム Discord メッセージテンプレートを削除する。
    """
    await _require_server_template_write(db, current_user, server_id)
    row = await _fetch_template_or_404(db, template_id)
    _ensure_scope_match(row, server_id)
    return await _delete_custom_template(db, current_user, row)
