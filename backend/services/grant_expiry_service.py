"""[今回追加] 期限付き権限 (permission grant) の自動失効 / 失効前通知サービス。

UserPermissionGrant / GroupPermissionGrant の expires_at を定期チェックし:

  1. 失効前通知: expires_at が設定値 (GRANT_EXPIRY_NOTIFY_MINUTES) 以内に
     迫った grant の持ち主へ通知センター経由で通知する (grant 1 件につき 1 回)。
     グループ grant の場合はメンバー全員に通知する。
  2. 自動失効: expires_at を過ぎた grant は、権限評価側
     (permission_service._is_grant_active) が既に除外するため権限は自動的に失効する。
     本サービスはその横切り処理として「権限失効通知」を送り、
     監査ログに grant.expire (system 記録: user_id=NULL) を残す。

実装上の注意:
  - 失効判定そのものは permission_service 側の既存ロジックに一元化済みのため、
    本サービスが停止していても権限は期限切れ通りに失効する (fail-safe)。
  - 通知の二重送信防止は UserPermissionGrant.notified_expiry_at /
    GroupPermissionGrant.notified_expiry_at で行う。
  - asyncio タスクとして main.py の lifespan から起動する。
    Windows / Ubuntu / Termux 共通 (asyncio のみ使用)。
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
    """失効前通知 + 失効通知 + 監査記録を 1 サイクル実行する。"""
    now = _utcnow()
    notify_before = now + timedelta(minutes=settings.GRANT_EXPIRY_NOTIFY_MINUTES)

    async with AsyncSessionLocal() as db:
        # ── ユーザー個別権限 ──────────────────────────────────
        rows = (
            await db.execute(
                select(UserPermissionGrant, Permission.key)
                .join(Permission, Permission.id == UserPermissionGrant.permission_id)
                .where(UserPermissionGrant.expires_at.isnot(None))
            )
        ).all()
        for grant, key in rows:
            expires = _as_utc(grant.expires_at)
            if expires is None:
                continue
            notified = _as_utc(getattr(grant, "notified_expiry_at", None))
            server_name = await _server_name(db, grant.server_id)

            if expires <= now:
                # ── 自動失効 (権限評価は permission_service 側で既に除外済み) ──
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
                # 失効処理済みの grant は通知不要 (レコードは監査上残す)
                await db.delete(grant)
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
                .where(GroupPermissionGrant.expires_at.isnot(None))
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
                await db.delete(grant)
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
    """期限付き権限チェックの常駐ループ (lifespan からキャンセル可能タスクとして起動)。"""
    interval = max(10, int(settings.GRANT_EXPIRY_CHECK_INTERVAL_SECONDS))
    logger.info("Grant expiry watcher started (interval=%ss)", interval)
    while True:
        try:
            await process_expiring_grants()
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.warning("Grant expiry cycle failed: %s", exc)
        await asyncio.sleep(interval)
