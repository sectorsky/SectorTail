"""[今回追加] サーバー関連通知サービス (通知センター表示)。

セキュリティ関連通知は監査ログのみに移行した (security_notification_service.py)
一方、サーバー関連の通知は従来通り通知センターへ表示する。

通知対象 (type="server" で記録):
  ・サーバー起動 / 停止 / 再起動 / 強制停止 / 削除
  ・サーバーの新規構築 (作成)
  ※ バックアップ / リストア / ファイルアップロード等は既存実装で
    既に通知センターへ通知されている (routers/backup.py / routers/files.py)。

表現は既存のバックアップ通知と同じ "i18n:<key>?params" 形式で保存し、
フロントエンド (NotificationCenter.translateNotifText) が表示言語に翻訳する。

トランザクション方針:
  呼び出し元の DB トランザクションに影響しないよう、
  AsyncSessionLocal で独立セッションを開いて記録する。
  失敗しても本体処理 (起動 / 停止など) を失敗させないよう、例外はログのみ。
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
    """i18n: 形式の通知テキストを組み立てる (値は URL エンコード)。"""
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
    """サーバーライフサイクル通知を 1 件作成する (即時完了ステータス)。

    失敗しても本体処理 (起動 / 停止など) を失敗させないよう、例外はログのみ。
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
