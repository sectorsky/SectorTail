"""[第3回追加: 改修3] サーバー指標の権限付き比較フィルタ。

複数サーバー比較 API で、ユーザーのサーバースコープと
server.metrics.read 権限の双方を満たすサーバーのみへ絞り込む。
権限のないサーバーのメトリクスをレスポンスに混ぜないための二重防御。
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
    """指定 server_ids のうち、メトリクス閲覧が許可されたものだけを返す。

    評価:
      1. admin は全許可 (既存挙動維持)。
      2. allowed_server_ids (ロール×サーバースコープ) で範囲外を除外。
      3. 非 admin は server.metrics.read をサーバーごとに評価。
    順序は入力順を保持する。権限の無い ID は静かに除外する
    (存在自体を漏らさないため 403 ではなくフィルタ)。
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
