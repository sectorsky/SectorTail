"""[今回改修] セキュリティ関連イベントの監査記録サービス。

[今回改修 (通知センター方針変更)]
  権限・認証・再認証・セッション等のセキュリティ関連イベントは、
  通知センター (type="security") へは表示せず、監査ログへの記録のみで
  要件を満たすものとする。
  対象: 権限変更通知 / 高危険操作通知 / ログイン連続失敗 / MFA 失敗 /
        再認証失敗 / 期限付き権限の失効前通知 / 権限失効通知 /
        セッション失効通知 など、サーバー関連ではない security 系イベント。
  サーバー関連の通知 (起動 / 停止 / 再起動 / 強制停止 / 削除 / 新規構築等) は
  従来通り通知センターへ表示する (services/server_notification_service.py 参照)。

互換性:
  既存の呼び出し元 (routers/users.py / routers/auth.py 等) が使う
  関数名・引数は維持し、内部の保存先のみを Notification → AuditLog に
  切り替える。監査アクション名は "security.<event>" 形式で、
  監査画面では i18n キー audit.actions.security_<event> に対応する。

トランザクション方針 (従来通り):
  呼び出し元の DB トランザクションに影響しないよう、
  AsyncSessionLocal で独立セッションを開いて記録する。
  失敗しても本体処理 (権限変更など) を失敗させないよう、例外はログのみ。
"""
from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from database import AsyncSessionLocal
from services import audit_service

logger = logging.getLogger(__name__)

# 監査ログへ記録するセキュリティイベント名 (旧: 通知イベント名)。
EVENT_PERMISSION_CHANGED = "security.permission_changed"    # 権限変更 (旧: 対象ユーザー宛通知)
EVENT_HIGH_RISK = "security.high_risk_operation"            # 高危険操作 (旧: 管理者宛通知)
EVENT_GRANT_EXPIRING = "security.grant_expiring"            # 期限付き権限の失効前
EVENT_GRANT_EXPIRED = "security.grant_expired"              # 権限失効
EVENT_SESSIONS_REVOKED = "security.sessions_revoked"        # セッション失効


async def record_security_event(
    event: str,
    *,
    target: str = "",
    detail: Optional[Dict[str, Any]] = None,
) -> None:
    """[今回改修] セキュリティイベントを監査ログに 1 件記録する (通知は行わない)。

    失敗しても本体処理 (権限変更など) を失敗させないよう、例外はログのみ。
    """
    try:
        async with AsyncSessionLocal() as session:
            audit_service.record(
                session, event,
                actor=None,  # 実行者は detail.actor に記録する (system 起因と区別)
                target=target,
                detail=detail or {},
            )
            await session.commit()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to record security audit event (%s): %s", event, exc)


async def notify_permission_changed(
    user_id: str,
    *,
    actor: str,
    change: str,
    detail: str = "",
) -> None:
    """[今回改修] 権限変更イベント → 監査ログのみ (旧: 対象ユーザー宛通知)。"""
    await record_security_event(
        EVENT_PERMISSION_CHANGED,
        target=user_id,
        detail={"actor": actor, "change": change, "detail": detail},
    )


async def notify_high_risk_operation(
    *,
    actor: str,
    action: str,
    target: str = "",
) -> None:
    """[今回改修] 高危険操作イベント → 監査ログのみ (旧: 管理者宛通知)。"""
    await record_security_event(
        EVENT_HIGH_RISK,
        target=target,
        detail={"actor": actor, "action": action},
    )


async def notify_grant_expiring(
    user_id: str,
    *,
    permission_key: str,
    expires_at: str,
    server_name: str = "",
) -> None:
    """[今回改修] 期限付き権限の失効前イベント → 監査ログのみ (旧: 対象ユーザー宛通知)。"""
    await record_security_event(
        EVENT_GRANT_EXPIRING,
        target=user_id,
        detail={"key": permission_key, "expires_at": expires_at, "server": server_name},
    )


async def notify_grant_expired(
    user_id: str,
    *,
    permission_key: str,
    server_name: str = "",
) -> None:
    """[今回改修] 権限失効イベント → 監査ログのみ (旧: 対象ユーザー宛通知)。"""
    await record_security_event(
        EVENT_GRANT_EXPIRED,
        target=user_id,
        detail={"key": permission_key, "server": server_name},
    )


async def notify_sessions_revoked(user_id: str, *, reason: str = "") -> None:
    """[今回改修] セッション失効イベント → 監査ログのみ (旧: 対象ユーザー宛通知)。"""
    await record_security_event(
        EVENT_SESSIONS_REVOKED,
        target=user_id,
        detail={"reason": reason},
    )
