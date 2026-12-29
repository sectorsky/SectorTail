# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Player presence, backup health, and schedule builders shared by the dashboard overview service.
JA: ダッシュボード概要サービスが利用するプレイヤー在席・バックアップ健全性・次回スケジュールビルダー。
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Optional, Sequence

from core.logging import get_logger
from models import AutomationProfile, Backup, Notification, ServerGroup, User
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from services import permission_service as perms
from services.automation_engine.cron_utils import next_runs_for_schedule
from services.automation_engine.loader import load_definition
from services.automation_engine.models import ScheduleTrigger
from services.automation_engine.tz_utils import get_app_timezone
from services.automation_scope import readable_group_ids
from services.minecraft import MinecraftManager
from services.notification_service import covers_group

logger = get_logger(__name__)

# EN: Threshold age in days beyond which a server backup is flagged as stale.
# JA: 最終バックアップからこの日数を超過した場合に要警告（古いバックアップ）として扱う閾値。
BACKUP_STALE_DAYS = 7

# EN: Status that backup_runtime stores for a finished backup.
# JA: backup_runtime が、完了したバックアップに記録する状態。
BACKUP_SUCCEEDED = "done"


def as_utc(dt: Optional[datetime]) -> Optional[datetime]:
    """
    EN: Ensure naive SQLite datetimes are interpreted as timezone-aware UTC datetimes.
    JA: SQLite 由来のタイムゾーンなし日時を UTC タイムゾーン付き日時へ正規化する。
    """
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def to_utc_iso(dt: Optional[datetime]) -> Optional[str]:
    """
    EN: Convert an optional datetime object into a UTC ISO-8601 string.
    JA: 日時オブジェクトを UTC の ISO-8601 形式文字列へ変換する。
    """
    normalized = as_utc(dt)
    return normalized.isoformat() if normalized is not None else None


def is_notification_visible(
    notif: Notification,
    current_user: User,
    allowed_ids: Optional[set[str]],
    is_admin: bool,
) -> bool:
    """
    EN: Check whether a notification record falls inside the caller's user and server scope.
    JA: 通知レコードが呼び出し元ユーザーの個人宛またはアクセス許可サーバー範囲内にあるか判定する。
    """
    if is_admin:
        return True
    if notif.user_id == current_user.id:
        return True
    if notif.server_id is not None:
        return perms.server_scope_allows(allowed_ids, notif.server_id)
    return notif.user_id is None and (allowed_ids is None or covers_group(notif, allowed_ids))


def _names_from_log_buffer(proc: Any) -> list[str]:
    """
    EN: Parse active player names from a server process log ring buffer as fallback.
    JA: ライブ照会コマンドが応答しない場合のフォールバックとしてプロセスログから在席プレイヤー名を抽出する。
    """
    players: set[str] = set()
    for line in getattr(proc, "log_buffer", []) or ():
        if "joined the game" in line:
            parts = line.split()
            for idx, token in enumerate(parts):
                if token == "joined" and idx > 0:
                    players.add(parts[idx - 1])
        elif "left the game" in line:
            parts = line.split()
            for idx, token in enumerate(parts):
                if token == "left" and idx > 0:
                    players.discard(parts[idx - 1])
        elif "Player connected:" in line:
            match = re.search(r"Player connected:\s*([^,]+)", line)
            if match:
                players.add(match.group(1).strip())
        elif "Player Spawned:" in line:
            match = re.search(r"Player Spawned:\s*(.+?)\s+xuid:", line)
            if match:
                players.add(match.group(1).strip())
        elif "Player disconnected:" in line:
            match = re.search(r"Player disconnected:\s*([^,]+)", line)
            if match:
                players.discard(match.group(1).strip())
    return sorted(players)


async def build_online_players_widget(
    db: AsyncSession,
    current_user: User,
    servers: Sequence[Any],
    *,
    is_admin: bool,
) -> dict[str, Any]:
    """
    EN: Gather currently online players across running servers authorized for server.player.read.
    JA: プレイヤー閲覧権限を持つ稼働中サーバー横断のオンラインプレイヤー一覧を取得する。
    """
    rows: list[dict[str, Any]] = []
    total_players = 0

    from services.automation_engine.state_tracker import AutomationStateTracker
    from services.metrics_service import get_cached_player_snapshot
    from services.server_capabilities import get_server_capabilities

    for srv in servers:
        if not get_server_capabilities(getattr(srv, "server_type", "vanilla")).supports_player_tracking:
            continue
        if not is_admin and not await perms.user_has_server_permission(db, current_user, "server.player.read", srv.id):
            continue
        proc = MinecraftManager.get(srv.id)
        if not proc or proc.status != "running":
            continue

        snap = get_cached_player_snapshot(srv.id)
        if snap is not None:
            players = list(snap.get("names") or [])
            source = str(snap.get("source") or "cache")
        else:
            tracked = sorted(AutomationStateTracker.instance().get_tracked_online_players(srv.id))
            if tracked:
                players = tracked
                source = "log_tracker"
            else:
                players = _names_from_log_buffer(proc)
                source = "log_buffer"

        total_players += len(players)
        rows.append(
            {
                "server_id": srv.id,
                "name": srv.name,
                "display_name": srv.display_name or srv.name,
                "players": players,
                "count": len(players),
                "source": source,
            }
        )

    return {"total_players": total_players, "servers": rows}


async def build_backup_schedule_widget(
    db: AsyncSession,
    current_user: User,
    servers: Sequence[Any],
    allowed_ids: Optional[set[str]],
    *,
    is_admin: bool,
) -> dict[str, Any]:
    """
    EN: Summarize per-server latest backup health and upcoming scheduled profile executions.
    JA: サーバー単位の最終バックアップ健全性と直近実行予定のスケジュール一覧を集計する。
    """
    now = datetime.now(timezone.utc)
    backup_servers = [
        srv
        for srv in servers
        if is_admin or await perms.user_has_server_permission(db, current_user, "server.backup.read", srv.id)
    ]

    latest_by_server: dict[str, Backup] = {}
    if backup_servers:
        sids = [s.id for s in backup_servers]
        bk_rows = (
            await db.execute(
                select(Backup)
                .where(Backup.server_id.in_(sids), Backup.status != "running")
                .order_by(Backup.created_at.desc())
            )
        ).scalars().all()
        for bk in bk_rows:
            if bk.server_id not in latest_by_server:
                latest_by_server[bk.server_id] = bk

    backup_health: list[dict[str, Any]] = []
    for srv in backup_servers:
        latest = latest_by_server.get(srv.id)
        latest_dt = as_utc(latest.created_at) if latest is not None else None
        age_days = ((now - latest_dt).total_seconds() / 86400.0) if latest_dt is not None else None
        is_stale = (
            latest is None
            or latest.status != BACKUP_SUCCEEDED
            or (age_days is not None and age_days > BACKUP_STALE_DAYS)
        )
        backup_health.append(
            {
                "server_id": srv.id,
                "name": srv.name,
                "display_name": srv.display_name or srv.name,
                "last_backup_at": to_utc_iso(latest.created_at) if latest is not None else None,
                "last_status": latest.status if latest is not None else "none",
                "size_bytes": int(latest.size_bytes or 0) if latest is not None else 0,
                "is_encrypted": bool(getattr(latest, "is_encrypted", False)) if latest is not None else False,
                "stale": bool(is_stale),
            }
        )

    can_global_sched = is_admin or await perms.user_has_permission(db, current_user, "menu.automation.read")
    srv_name_map = {s.id: (s.display_name or s.name) for s in servers}
    profiles = (await db.execute(select(AutomationProfile).where(AutomationProfile.is_enabled.is_(True)))).scalars().all()

    readable_groups = await readable_group_ids(db, current_user)
    group_names = dict((await db.execute(select(ServerGroup.id, ServerGroup.name))).all())

    app_tz = await get_app_timezone(db)
    upcoming_schedules: list[dict[str, Any]] = []
    for prof in profiles:
        if prof.group_id is not None:
            if prof.group_id not in readable_groups:
                continue
        elif prof.server_id is None:
            if not can_global_sched:
                continue
        else:
            if not perms.server_scope_allows(allowed_ids, prof.server_id):
                continue
            if not is_admin and not await perms.user_has_server_permission(
                db, current_user, "server.automation.read", prof.server_id
            ):
                continue

        try:
            definition = load_definition(prof)
        except ValueError:
            continue
        if not isinstance(definition.trigger, ScheduleTrigger):
            continue
        schedule = {
            **definition.trigger.to_dict(),
            "timezone": definition.trigger.timezone.strip() or app_tz,
            "start_at": definition.execution.start_at,
            "end_at": definition.execution.end_at,
        }
        runs = next_runs_for_schedule(schedule, count=1)
        if not runs:
            continue
        upcoming_schedules.append(
            {
                "profile_id": prof.id,
                "name": prof.name,
                "server_id": prof.server_id,
                "server_name": srv_name_map.get(prof.server_id or "", ""),
                "group_id": prof.group_id,
                "group_name": group_names.get(prof.group_id or "", ""),
                "next_run_at": runs[0],
            }
        )

    upcoming_schedules.sort(key=lambda item: item["next_run_at"])
    return {
        "backup_health": backup_health,
        "upcoming_schedules": upcoming_schedules[:6],
    }
