# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Service managing persistent Minecraft server ordering and permission-scoped card reordering.
JA: Minecraft サーバーの永続的な並び順定義と、権限・スコープに整合した並べ替え更新を管理するサービス。
"""

from __future__ import annotations

from typing import Optional, Sequence

from fastapi import HTTPException, Request
from models import MinecraftServer, User
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from services import audit_service
from services import permission_service as perms


def server_order_clauses() -> tuple:
    """
    EN: Return SQLAlchemy ORDER BY clauses defining the canonical server display order.
    JA: サーバー一覧の標準表示順を定義する SQLAlchemy ORDER BY 句のタプルを返す。
    """
    return (
        MinecraftServer.sort_order.asc(),
        MinecraftServer.created_at.asc(),
        MinecraftServer.name.asc(),
        MinecraftServer.id.asc(),
    )


async def next_server_sort_order(db: AsyncSession) -> int:
    """
    EN: Compute the next ascending sort_order index so newly created servers append to the end.
    JA: 新規作成サーバーが末尾に追加されるよう、次の昇順 sort_order 値を算出する。
    """
    result = await db.execute(select(func.max(MinecraftServer.sort_order)))
    max_val = result.scalar_one_or_none()
    return 0 if max_val is None else int(max_val) + 1


async def reorder_servers(
    db: AsyncSession,
    current_user: User,
    server_ids: Sequence[str],
    *,
    request: Optional[Request] = None,
) -> list[str]:
    """
    EN: Persist a new relative server ordering while keeping hidden or uneditable server slots intact.
    JA: 不可視または編集権限のないサーバーの位置を保持したまま、対象サーバーの相対的な並び順を永続化する。
    """
    clean_ids: list[str] = []
    seen: set[str] = set()
    for raw_id in server_ids:
        sid = str(raw_id or "").strip()
        if not sid or sid in seen:
            raise HTTPException(400, detail="i18n:api.servers.reorder_invalid")
        seen.add(sid)
        clean_ids.append(sid)

    if not clean_ids:
        raise HTTPException(400, detail="i18n:api.servers.reorder_invalid")

    all_servers = list((await db.execute(select(MinecraftServer).order_by(*server_order_clauses()))).scalars().all())
    by_id = {srv.id: srv for srv in all_servers}
    is_admin = getattr(current_user, "role", "user") == "admin"

    if not is_admin:
        # EN: Validate scope before existence to prevent server ID enumeration by scoped users.
        # JA: 存在判定より先にスコープを検証し、スコープ制限ユーザーによる ID 推測を防ぐ。
        allowed = await perms.allowed_server_ids(db, current_user)
        for sid in clean_ids:
            if not perms.server_scope_allows(allowed, sid):
                raise HTTPException(403, detail="i18n:auth.forbidden")
            if sid not in by_id:
                raise HTTPException(404, detail="i18n:api.servers.not_found")
            if not await perms.user_has_server_permission(db, current_user, "server.update", sid):
                raise HTTPException(403, detail="i18n:auth.forbidden")
    else:
        for sid in clean_ids:
            if sid not in by_id:
                raise HTTPException(404, detail="i18n:api.servers.not_found")

    # EN: Permute only slots occupied by submitted IDs so non-visible or read-only servers stay in place.
    # JA: 送信 ID が現在占めているスロットのみを置換し、非表示または閲覧専用サーバーの位置を不変に保つ。
    target_set = set(clean_ids)
    target_slots = [idx for idx, srv in enumerate(all_servers) if srv.id in target_set]
    updated_servers = list(all_servers)
    for slot_idx, sid in zip(target_slots, clean_ids, strict=True):
        updated_servers[slot_idx] = by_id[sid]

    for new_order, srv in enumerate(updated_servers):
        srv.sort_order = new_order

    audit_service.record(
        db,
        audit_service.AuditAction.SERVER_REORDER,
        actor=current_user,
        target="servers",
        detail={"server_ids": clean_ids},
        request=request,
    )
    await db.commit()
    return [srv.id for srv in updated_servers if srv.id in target_set]
