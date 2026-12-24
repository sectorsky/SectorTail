# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Home widgets for people who only look in now and then: what happened while they were away, and what to do next.
JA: たまに様子を見に来る人のためのホームのウィジェット。留守のあいだの出来事と、次にするとよいことをまとめる。
"""

from __future__ import annotations

import time
from datetime import datetime, timedelta
from typing import Any, Optional, Sequence

from models import AutomationProfile, Backup, MinecraftServer, Notification, ServerCrashRecord, ServerMetric, User
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from services import permission_service as perms
from services.automation_engine.play_time import played_minutes
from services.automation_engine.task_normalize import parse_tasks_field
from services.dashboard_widget_builders import BACKUP_SUCCEEDED, as_utc, to_utc_iso
from services.server_capabilities import get_server_capabilities

DEFAULT_AWAY = timedelta(hours=24)
MAX_AWAY = timedelta(days=7)
MAX_STEPS = 6
_BACKUP_TASK = "backup_run_profile"

# EN: Home refreshes every few seconds, while these totals read thousands of samples and change slowly.
# JA: ホームは数秒ごとに更新されるが、この集計は多くの記録を読むうえ変化が緩やかなため、短時間は使い回す。
_PLAY_CACHE_SECONDS = 60
_play_cache: dict[tuple[str, str], tuple[float, float, int]] = {}


def resolve_away_since(raw: Optional[datetime], now: datetime) -> datetime:
    """
    EN: Start of the period to report: the requested moment, limited to the past seven days.
    JA: 集計を始める時刻。指定された時刻を使い、過去 7 日以内に制限する。
    """
    since = as_utc(raw) if raw is not None else now - DEFAULT_AWAY
    return min(max(since, now - MAX_AWAY), now)


async def _play_summary(db: AsyncSession, server_id: str, since: datetime) -> tuple[float, int]:
    key = (server_id, since.isoformat())
    now = time.monotonic()
    cached = _play_cache.get(key)
    if cached is not None and now - cached[0] < _PLAY_CACHE_SECONDS:
        return cached[1], cached[2]
    minutes = await played_minutes(db, server_id, since)
    peak = await db.scalar(
        select(func.max(ServerMetric.player_count)).where(
            ServerMetric.server_id == server_id, ServerMetric.sampled_at >= since
        )
    )
    for stale in [item for item, entry in _play_cache.items() if now - entry[0] >= _PLAY_CACHE_SECONDS]:
        del _play_cache[stale]
    _play_cache[key] = (now, minutes, int(peak or 0))
    return minutes, int(peak or 0)


async def _count_since(db: AsyncSession, model: Any, column: Any, server_id: str, since: datetime, *extra: Any) -> int:
    query = select(func.count()).select_from(model).where(model.server_id == server_id, column >= since, *extra)
    return int(await db.scalar(query) or 0)


async def build_away_digest_widget(
    db: AsyncSession,
    current_user: User,
    servers: Sequence[MinecraftServer],
    since: datetime,
    *,
    is_admin: bool,
) -> dict[str, Any]:
    """
    EN: Per server, how much it was played, whether it crashed, and whether it was saved. A figure the user may not
        read is null, which is different from zero.
    JA: サーバーごとに、どれだけ遊ばれたか、エラーで止まったか、保存されたかをまとめる。閲覧権限のない項目は
        0 と区別して null を返す。
    """

    async def allowed(permission: str, server_id: str) -> bool:
        return is_admin or await perms.user_has_server_permission(db, current_user, permission, server_id)

    rows: list[dict[str, Any]] = []
    for server in servers:
        row: dict[str, Any] = {
            "server_id": server.id,
            "display_name": server.display_name or server.name,
            "played_minutes": None,
            "peak_players": None,
            "crashes": None,
            "backups": None,
            "failed_backups": None,
        }
        tracks_players = get_server_capabilities(server.server_type).supports_player_tracking
        if tracks_players and await allowed("server.lifecycle.read", server.id):
            row["played_minutes"], row["peak_players"] = await _play_summary(db, server.id, since)
        if await allowed("server.console.read", server.id):
            row["crashes"] = await _count_since(
                db, ServerCrashRecord, ServerCrashRecord.occurred_at, server.id, since
            )
        if await allowed("server.backup.read", server.id):
            row["backups"] = await _count_since(
                db, Backup, Backup.created_at, server.id, since, Backup.status == BACKUP_SUCCEEDED
            )
            # EN: A backup that fails early leaves no backup row, but always a notification.
            # JA: 早い段階で失敗したバックアップは記録の行を残さないが、通知は必ず残る。
            row["failed_backups"] = await _count_since(
                db,
                Notification,
                Notification.created_at,
                server.id,
                since,
                Notification.type == "backup",
                Notification.status == "failed",
            )
        rows.append(row)
    return {"since": to_utc_iso(since), "servers": rows}


async def _servers_with_auto_backup(db: AsyncSession) -> set[str]:
    profiles = (
        await db.execute(select(AutomationProfile).where(AutomationProfile.is_enabled.is_(True)))
    ).scalars().all()
    covered: set[str] = set()
    for profile in profiles:
        for task in parse_tasks_field(profile.tasks, profile.server_id):
            if task.get("task_type") != _BACKUP_TASK or not task.get("enabled", True):
                continue
            target = profile.server_id or task.get("server_id") or (task.get("params") or {}).get("server_id")
            if target:
                covered.add(str(target))
    return covered


async def build_next_steps_widget(
    db: AsyncSession,
    current_user: User,
    servers: Sequence[MinecraftServer],
    *,
    is_admin: bool,
) -> list[dict[str, Any]]:
    """
    EN: Suggestions the user is able to act on, most basic first: create a server, start it, back it up, invite friends.
    JA: ユーザーが実行できる提案を、基本的なものから順に返す（作成、初めての起動、自動バックアップ、友達の招待）。
    """

    async def allowed(permission: str, server_id: str) -> bool:
        return is_admin or await perms.user_has_server_permission(db, current_user, permission, server_id)

    def step(kind: str, server: Optional[MinecraftServer] = None) -> dict[str, Any]:
        name = (server.display_name or server.name) if server else ""
        return {"kind": kind, "server_id": server.id if server else None, "server_name": name}

    if not servers:
        can_create = is_admin or await perms.user_has_permission(db, current_user, "server.create")
        return [step("create_server")] if can_create else []

    covered = await _servers_with_auto_backup(db)
    starts: list[dict[str, Any]] = []
    backups: list[dict[str, Any]] = []
    invites: list[dict[str, Any]] = []
    for server in servers:
        if server.last_started_at is None:
            if server.status == "stopped" and await allowed("server.lifecycle.start", server.id):
                starts.append(step("start_server", server))
        elif (
            is_admin
            and not server.upnp_enabled
            and get_server_capabilities(server.server_type).is_listening
        ):
            invites.append(step("invite_friends", server))
        if (
            server.id not in covered
            and await allowed("server.backup.create", server.id)
            and await allowed("server.automation.write", server.id)
        ):
            backups.append(step("auto_backup", server))
    return [*starts, *backups, *invites[:1]][:MAX_STEPS]

