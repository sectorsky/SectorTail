# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Security event audit dispatching service recording authentication and authorization changes.
JA: 認証および権限変更イベントを監査ログへ記録するセキュリティイベント監査サービス。
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from database import AsyncSessionLocal

from services import audit_service

logger = logging.getLogger(__name__)

# 監査ログへ記録するセキュリティイベント名 (旧: 通知イベント名)。
EVENT_PERMISSION_CHANGED = "security.permission_changed"  # 権限変更 (旧: 対象ユーザー宛通知)
EVENT_HIGH_RISK = "security.high_risk_operation"  # 高危険操作 (旧: 管理者宛通知)
EVENT_GRANT_EXPIRING = "security.grant_expiring"  # 期限付き権限の失効前
EVENT_GRANT_EXPIRED = "security.grant_expired"  # 権限失効
EVENT_SESSIONS_REVOKED = "security.sessions_revoked"  # セッション失効
EVENT_MFA_RECOVERY_USED = "security.mfa_recovery_used"  # MFA リカバリコード消費


async def record_security_event(
    event: str,
    *,
    target: str = "",
    detail: Optional[Dict[str, Any]] = None,
) -> None:
    """
    EN: Record single security event to audit logs with isolated exception handling.
    JA: 例外を隔離してセキュリティイベントを監査ログへ1件記録する。
    """
    try:
        async with AsyncSessionLocal() as session:
            audit_service.record(
                session,
                event,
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
    """
    EN: Record permission configuration change event to audit logs.
    JA: 権限設定の変更イベントを監査ログへ記録する。
    """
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
    """
    EN: Record execution of high-risk administrative operation to audit logs.
    JA: 高危険な管理者操作の実行イベントを監査ログへ記録する。
    """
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
    """
    EN: Record imminent grant expiration warning event to audit logs.
    JA: 期限付き権限の失効予告イベントを監査ログへ記録する。
    """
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
    """
    EN: Record grant expiration event to audit logs.
    JA: 期限付き権限の失効イベントを監査ログへ記録する。
    """
    await record_security_event(
        EVENT_GRANT_EXPIRED,
        target=user_id,
        detail={"key": permission_key, "server": server_name},
    )


async def notify_sessions_revoked(user_id: str, *, reason: str = "") -> None:
    """
    EN: Record bulk session revocation event to audit logs.
    JA: セッション一括失効イベントを監査ログへ記録する。
    """
    await record_security_event(
        EVENT_SESSIONS_REVOKED,
        target=user_id,
        detail={"reason": reason},
    )


async def notify_mfa_recovery_used(user_id: str, *, remaining: int, channel: str = "web") -> None:
    """
    EN: Record MFA recovery code consumption and notify notification center about remaining count.
    JA: MFA リカバリコード消費イベントを記録し、残数を通知センターへ配信する。
    """
    await record_security_event(
        EVENT_MFA_RECOVERY_USED,
        target=user_id,
        detail={"remaining": remaining, "channel": channel},
    )
    try:
        import json as _json

        from services.notification_service import NotificationService

        async with AsyncSessionLocal() as session:
            await NotificationService.create(
                session,
                type="security",
                title="i18n:notification.mfa_recovery_used.title",
                message=f"i18n:notification.mfa_recovery_used.message?remaining={remaining}",
                detail=_json.dumps({"remaining": remaining, "channel": channel}),
                user_id=user_id,
                status="failed" if remaining <= 2 else "success",
                progress=100,
            )
    except Exception as exc:  # noqa: BLE001
        logger.debug("Optional notification push for recovery code use skipped: %s", exc)
