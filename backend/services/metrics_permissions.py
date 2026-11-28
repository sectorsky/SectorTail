# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Telemetry access permission validation helpers checking view, export, and compare scopes.
JA: 閲覧、エクスポート、および比較権限を検証するテレメトリアクセス権限バリデーションヘルパー。
"""

from __future__ import annotations

from typing import List

from sqlalchemy.ext.asyncio import AsyncSession

from services import permission_service as perms


async def filter_metrics_readable(
    db: AsyncSession,
    user,
    server_ids: List[str],
) -> List[str]:
    """
    EN: Return only server IDs for which the specified user has metrics viewing permission.
    JA: 指定されたサーバーIDのうち、指定ユーザーにメトリクス閲覧権限があるもののみをフィルタリングして返す。
    """
    if getattr(user, "role", "user") == "admin":
        return list(server_ids)
    allowed = await perms.allowed_server_ids(db, user)
    out: List[str] = []
    for sid in server_ids:
        if not perms.server_scope_allows(allowed, sid):
            continue
        if await perms.user_has_server_permission(db, user, "server.metrics.read", sid):
            out.append(sid)
    return out


async def filter_metrics_comparable(
    db: AsyncSession,
    user,
    server_ids: List[str],
) -> tuple[List[str], int]:
    """
    EN: Filter server IDs requiring both metrics read and compare permissions, returning permitted IDs and compare grant count.
    JA: メトリクス閲覧・比較の両権限を持つサーバーIDを抽出し、許可IDリストと比較権限保有件数を返す。
    """
    if getattr(user, "role", "user") == "admin":
        ids = list(server_ids)
        return ids, len(ids)
    allowed = await perms.allowed_server_ids(db, user)
    out: List[str] = []
    compare_granted = 0
    for sid in server_ids:
        if not perms.server_scope_allows(allowed, sid):
            continue
        has_compare = await perms.user_has_server_permission(db, user, "server.metrics.compare", sid)
        if has_compare:
            compare_granted += 1
        else:
            continue
        if await perms.user_has_server_permission(db, user, "server.metrics.read", sid):
            out.append(sid)
    return out, compare_granted
