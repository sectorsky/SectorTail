# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Operational timeline and host/service status widget builders for the dashboard overview service.
JA: ダッシュボード概要サービス向けのアクティビティ履歴および連携サービス・ホスト情報ビルダー。
"""

from __future__ import annotations

from typing import Any, Optional, Sequence

from fastapi import Request
from models import AuditLog, Notification, User
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from services import permission_service as perms
from services.dashboard_widget_builders import is_notification_visible, to_utc_iso
from services.discord_service import get_discord_service
from services.java_manager import list_installed_javas


async def build_activity_timeline_widget(
    db: AsyncSession,
    current_user: User,
    allowed_ids: Optional[set[str]],
    *,
    is_admin: bool,
) -> dict[str, Any]:
    """
    EN: Return recent notifications and permission-gated audit events for the dashboard timeline widget.
    JA: 権限フィルタ済みの直近通知および監査ログ履歴をアクティビティタイムライン用に返却する。
    """
    can_view_notif = is_admin or await perms.user_has_permission(db, current_user, "menu.notifications.read")
    notifications_out: list[dict[str, Any]] = []
    if can_view_notif:
        raw_notifs = (
            await db.execute(
                select(Notification)
                .where(Notification.type != "security")
                .order_by(desc(Notification.created_at))
                .limit(40)
            )
        ).scalars().all()
        for notif in raw_notifs:
            if not is_notification_visible(notif, current_user, allowed_ids, is_admin):
                continue
            notifications_out.append(
                {
                    "id": notif.id,
                    "type": notif.type,
                    "status": notif.status,
                    "title": notif.title,
                    "message": notif.message,
                    "detail": notif.detail,
                    "server_id": notif.server_id,
                    "progress": int(notif.progress or 0),
                    "created_at": to_utc_iso(notif.created_at),
                }
            )
            if len(notifications_out) >= 8:
                break

    can_view_audit = is_admin or await perms.user_has_permission(db, current_user, "menu.audit.read")
    audit_out: list[dict[str, Any]] = []
    if can_view_audit:
        audit_rows = (
            await db.execute(
                select(AuditLog, User.username)
                .outerjoin(User, User.id == AuditLog.user_id)
                .order_by(AuditLog.timestamp.desc())
                .limit(8)
            )
        ).all()
        for log, actor_name in audit_rows:
            audit_out.append(
                {
                    "id": log.id,
                    "action": log.action,
                    "target": log.target or "",
                    "actor_name": actor_name or "system",
                    "server_id": log.server_id,
                    "timestamp": to_utc_iso(log.timestamp),
                }
            )

    return {
        "can_view_notifications": bool(can_view_notif),
        "can_view_audit": bool(can_view_audit),
        "notifications": notifications_out,
        "audit_logs": audit_out,
    }


async def build_services_host_widget(
    db: AsyncSession,
    current_user: User,
    request: Request,
    servers: Sequence[Any],
    host_snapshot: dict[str, Any],
    *,
    is_admin: bool,
) -> dict[str, Any]:
    """
    EN: Aggregate Discord bot counts, admin-only SFTP/Java runtime posture, and host metadata.
    JA: Discord Bot 稼働数・管理者向け内蔵 SFTP / Java 導入状況・ホスト環境情報を集約する。
    """
    from models import DiscordCredentialSet
    from sqlalchemy import select

    cred_ids = [
        str(cid)
        for srv in servers
        if (cid := getattr(srv, "discord_bot_credential_id", None))
    ]
    creds_by_id: dict[str, DiscordCredentialSet] = {}
    if cred_ids:
        cred_rows = (
            await db.execute(select(DiscordCredentialSet).where(DiscordCredentialSet.id.in_(cred_ids)))
        ).scalars().all()
        creds_by_id = {str(c.id): c for c in cred_rows}

    discord_svc = getattr(request.app.state, "discord", None) or get_discord_service()
    discord_configured = 0
    discord_running = 0
    for srv in servers:
        if not is_admin and not await perms.user_has_server_permission(db, current_user, "server.settings.read", srv.id):
            continue
        direct_token = bool(getattr(srv, "discord_bot_token", "") or "")
        linked_cid = str(getattr(srv, "discord_bot_credential_id", "") or "")
        linked_cred = creds_by_id.get(linked_cid) if linked_cid else None
        linked_valid = bool(
            linked_cred is not None
            and linked_cred.kind == "bot"
            and linked_cred.is_enabled
            and linked_cred.secret_value
        )
        has_token = direct_token or linked_valid
        bot_status = discord_svc.get_bot_status(srv.id, server_row=srv)
        if has_token or bot_status.get("running"):
            discord_configured += 1
        if bot_status.get("running"):
            discord_running += 1

    sftp_info: Optional[dict[str, Any]] = None
    java_count: Optional[int] = None
    if is_admin:
        sftp_svc = getattr(request.app.state, "sftp", None)
        if sftp_svc is not None and hasattr(sftp_svc, "status"):
            raw_sftp = sftp_svc.status()
            sftp_info = {
                "enabled": bool(raw_sftp.get("enabled", True)),
                "running": bool(raw_sftp.get("running", False)),
                "port": int(raw_sftp.get("port") or 0),
            }
        else:
            sftp_info = {"enabled": False, "running": False, "port": None}
        java_count = len(await list_installed_javas())

    return {
        "discord_running": discord_running,
        "discord_configured": discord_configured,
        "sftp": sftp_info,
        "java_count": java_count,
        "host_os": host_snapshot.get("os", ""),
        "is_termux": bool(host_snapshot.get("is_termux", False)),
        "uptime_seconds": host_snapshot.get("uptime_seconds"),
        "cpu_quota_mode": host_snapshot.get("cpu_quota_mode", ""),
    }
