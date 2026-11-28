# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Server notification dispatch service publishing Minecraft server lifecycle notifications.
JA: Minecraft サーバーのライフサイクル通知を発行するサーバー通知配信サービス。
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional
from urllib.parse import urlencode

from database import AsyncSessionLocal

from services.notification_service import NotificationService

logger = logging.getLogger(__name__)

NOTIFICATION_TYPE_SERVER = "server"

# サーバーライフサイクル通知イベント名
# (i18n キー notifications.server.<event>.title / .message に対応)
EVENT_SERVER_CREATE = "server_create"  # 新規構築
EVENT_SERVER_START = "server_start"  # 起動
EVENT_SERVER_STOP = "server_stop"  # 停止
EVENT_SERVER_RESTART = "server_restart"  # 再起動
EVENT_SERVER_FORCE_KILL = "server_force_kill"  # 強制停止
EVENT_SERVER_DELETE = "server_delete"  # 削除


def _build_i18n_text(key: str, params: Optional[Dict[str, Any]] = None) -> str:
    """
    EN: Format notification message using parameterized i18n URL-encoded string syntax.
    JA: パラメータ付き i18n URL エンコード文字列形式で通知メッセージを構築する。
    """
    if not params:
        return f"i18n:{key}"
    clean = {k: str(v) for k, v in params.items() if v is not None}
    if not clean:
        return f"i18n:{key}"
    return f"i18n:{key}?{urlencode(clean)}"


async def notify_server_event(
    event: str,
    *,
    server_id: Optional[str] = None,
    server_name: str = "",
    actor: str = "",
) -> None:
    """
    EN: Record server lifecycle notification with completed status without blocking core operations.
    JA: サーバーライフサイクル通知を即時完了ステータスで記録する（本体処理の失敗は防止）。
    """
    try:
        async with AsyncSessionLocal() as session:
            notif = await NotificationService.create(
                session,
                type=NOTIFICATION_TYPE_SERVER,
                title=_build_i18n_text(f"notifications.server.{event}.title"),
                message=_build_i18n_text(
                    f"notifications.server.{event}.message",
                    {"server": server_name, "actor": actor},
                ),
                detail="{}",
                server_id=server_id,
            )
            await NotificationService.update(
                session,
                notif.id,
                status="success",
                progress=100,
            )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to create server notification (%s): %s", event, exc)
