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
