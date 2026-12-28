# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Background daemon service monitoring expiring and expired user permission grants.
JA: ユーザーの期限付き個別権限の失効前通知および失効処理を監視するバックグラウンド常駐サービス。
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone

from core.config import settings
from database import AsyncSessionLocal
from models import (
    GroupMember,
    GroupPermissionGrant,
    MinecraftServer,
    Permission,
    UserPermissionGrant,
)
from sqlalchemy import select

from services import audit_service
from services import security_notification_service as secnotify

logger = logging.getLogger(__name__)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt):
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


async def _server_name(db, server_id) -> str:
    if not server_id:
        return ""
    return (
        await db.execute(select(MinecraftServer.name).where(MinecraftServer.id == server_id))
    ).scalar_one_or_none() or ""


async def process_expiring_grants() -> None:
    """
    EN: Execute single evaluation cycle sending pre-expiry warnings and recording expirations.
    JA: 失効前予告通知の送信および失効処理・監査記録の1サイクルを実行する。
    """
    now = _utcnow()
    notify_before = now + timedelta(minutes=settings.GRANT_EXPIRY_NOTIFY_MINUTES)

    async with AsyncSessionLocal() as db:
        # ── ユーザー個別権限 ──────────────────────────────────
        rows = (
            await db.execute(
                select(UserPermissionGrant, Permission.key)
                .join(Permission, Permission.id == UserPermissionGrant.permission_id)
                .where(
                    UserPermissionGrant.expires_at.isnot(None),
                    UserPermissionGrant.is_expired.is_(False),
                )
            )
        ).all()
        for grant, key in rows:
            expires = _as_utc(grant.expires_at)
            if expires is None:
                continue
            notified = _as_utc(getattr(grant, "notified_expiry_at", None))
            server_name = await _server_name(db, grant.server_id)

            if expires <= now:
                # EN: Soft-expire grant so historical auditability and UI history remain intact.
                # JA: 監査履歴および管理 UI 上の失効履歴を保持するため、削除ではなく論理失効させる。
                grant.is_expired = True
                grant.expired_at = now
                audit_service.record(
                    db,
                    audit_service.AuditAction.GRANT_EXPIRE,
                    actor=None,
                    target=f"user:{grant.user_id}:{key}",
                    detail={
                        "kind": "user",
                        "permission_key": key,
                        "server_id": grant.server_id or "",
                    },
                )
                await secnotify.notify_grant_expired(
                    grant.user_id,
                    permission_key=key,
                    server_name=server_name,
                )
            elif expires <= notify_before and notified is None:
                await secnotify.notify_grant_expiring(
                    grant.user_id,
                    permission_key=key,
                    expires_at=expires.isoformat(),
                    server_name=server_name,
                )
                grant.notified_expiry_at = now

        # ── グループ個別権限 ──────────────────────────────────
        grows = (
            await db.execute(
                select(GroupPermissionGrant, Permission.key)
                .join(Permission, Permission.id == GroupPermissionGrant.permission_id)
                .where(
                    GroupPermissionGrant.expires_at.isnot(None),
                    GroupPermissionGrant.is_expired.is_(False),
                )
            )
        ).all()
        for grant, key in grows:
            expires = _as_utc(grant.expires_at)
            if expires is None:
                continue
            notified = _as_utc(getattr(grant, "notified_expiry_at", None))
            server_name = await _server_name(db, grant.server_id)
            member_ids = [
                r[0]
                for r in (
                    await db.execute(select(GroupMember.user_id).where(GroupMember.group_id == grant.group_id))
                ).all()
            ]
            if expires <= now:
                grant.is_expired = True
                grant.expired_at = now
                audit_service.record(
                    db,
                    audit_service.AuditAction.GRANT_EXPIRE,
                    actor=None,
                    target=f"group:{grant.group_id}:{key}",
                    detail={
                        "kind": "group",
                        "permission_key": key,
                        "server_id": grant.server_id or "",
                    },
                )
                for uid in member_ids:
                    await secnotify.notify_grant_expired(
                        uid,
                        permission_key=key,
                        server_name=server_name,
                    )
            elif expires <= notify_before and notified is None:
                for uid in member_ids:
                    await secnotify.notify_grant_expiring(
                        uid,
                        permission_key=key,
                        expires_at=expires.isoformat(),
                        server_name=server_name,
                    )
                grant.notified_expiry_at = now

        await db.commit()


async def grant_expiry_loop() -> None:
    """
    EN: Background daemon loop periodically checking and processing expiring permission grants.
    JA: 期限付き権限の失効状態を定期的に検査・処理するバックグラウンド常駐ループ。
    """
    logger.info("Grant expiry watcher started (interval=%ss)", settings.GRANT_EXPIRY_CHECK_INTERVAL_SECONDS)
    while True:
        try:
            await process_expiring_grants()
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.warning("Grant expiry cycle failed: %s", exc)
        await asyncio.sleep(max(10, int(settings.GRANT_EXPIRY_CHECK_INTERVAL_SECONDS)))
