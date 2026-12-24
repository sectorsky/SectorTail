# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Aggregated dashboard overview service computing permission-scoped widget payloads on demand.
JA: 権限と表示中ウィジェット指定に基づきダッシュボード概要データを一括構築する集約サービス。
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any, Optional, Sequence

from fastapi import Request
from models import MinecraftServer, ServerMetric, User
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from services import permission_service as perms
from services.app_settings_helper import get_app_setting, get_app_setting_int
from services.dashboard_guide_service import (
    build_away_digest_widget,
    build_next_steps_widget,
    resolve_away_since,
)
from services.dashboard_layout_service import VALID_WIDGET_IDS, get_user_dashboard_layout
from services.dashboard_ops_builders import build_activity_timeline_widget, build_services_host_widget
from services.dashboard_storage_service import get_storage_breakdown
from services.dashboard_triage_service import build_triage_widget, live_server_status
from services.dashboard_widget_builders import (
    as_utc,
    build_backup_schedule_widget,
    build_online_players_widget,
)
from services.host_telemetry_buffer import get_host_history, get_latest_host_snapshot
from services.server_group_service import group_labels
from services.server_order_service import server_order_clauses


async def _load_latest_metrics_by_server(
    db: AsyncSession,
    server_ids: Sequence[str],
) -> dict[str, ServerMetric]:
    """
    EN: Fetch the most recent ServerMetric row for each specified server ID.
    JA: 指定された各サーバー ID ごとの最新 ServerMetric レコードをマップ形式で取得する。
    """
    if not server_ids:
        return {}
    rows = (
        await db.execute(
            select(ServerMetric)
            .where(ServerMetric.server_id.in_(server_ids))
            .order_by(ServerMetric.sampled_at.desc())
            .limit(max(len(server_ids) * 4, 20))
        )
    ).scalars().all()
    latest: dict[str, ServerMetric] = {}
    for row in rows:
        if row.server_id not in latest:
            latest[row.server_id] = row
    return latest


async def _build_live_servers_widget(
    db: AsyncSession,
    current_user: User,
    servers: Sequence[MinecraftServer],
    latest_metrics: dict[str, ServerMetric],
    *,
    is_admin: bool,
) -> list[dict[str, Any]]:
    """
    EN: Build live server rows ordered by sort_order with telemetry snapshots and inline power permissions.
    JA: sort_order 順の稼働サーバー一覧・最新メトリクス・インライン操作権限フラグを構築する。
    """
    interval = max(1, await get_app_setting_int("metrics_interval_seconds", 10, db=db))
    cpu_th = await get_app_setting_int("metrics_threshold_cpu_percent", 90, db=db)
    mem_th = await get_app_setting_int("metrics_threshold_memory_mb", 0, db=db)
    tps_th = int(await get_app_setting("metrics_threshold_tps", db=db) or 18)
    mspt_th = int(await get_app_setting("metrics_threshold_mspt", db=db) or 50)
    stale_after = max(3 * interval, 60)
    now = datetime.now(timezone.utc)

    group_names = await group_labels(db, servers)
    rows: list[dict[str, Any]] = []
    for srv in servers:
        status, ghost = live_server_status(srv)
        latest = latest_metrics.get(srv.id)
        alerts: list[str] = []
        data_missing = False
        if latest is None:
            data_missing = True
        else:
            last_dt = as_utc(latest.sampled_at)
            if last_dt is not None and (now - last_dt).total_seconds() > stale_after:
                data_missing = True
            elif latest.collection_status != "ok":
                data_missing = True
            if latest.cpu_percent is not None and latest.cpu_percent >= cpu_th:
                alerts.append("cpu")
            if mem_th > 0 and latest.memory_mb is not None and latest.memory_mb >= mem_th:
                alerts.append("memory")
            if latest.tps is not None and latest.tps < tps_th:
                alerts.append("tps")
            if latest.mspt is not None and latest.mspt > mspt_th:
                alerts.append("mspt")

        can_start = is_admin or await perms.user_has_server_permission(
            db, current_user, "server.lifecycle.start", srv.id
        )
        can_stop = is_admin or await perms.user_has_server_permission(
            db, current_user, "server.lifecycle.stop", srv.id
        )
        can_restart = is_admin or await perms.user_has_server_permission(
            db, current_user, "server.lifecycle.restart", srv.id
        )
        can_console = is_admin or await perms.user_has_server_permission(
            db, current_user, "server.console.read", srv.id
        )
        has_custom_icon = bool(
            not ghost and srv.directory and os.path.isfile(os.path.join(srv.directory, "server-icon.png"))
        )

        rows.append(
            {
                "id": srv.id,
                "name": srv.name,
                "display_name": srv.display_name or srv.name,
                "server_type": srv.server_type,
                "status": status,
                "port": int(srv.port or 0),
                "ghost": ghost,
                "maintenance_mode": bool(getattr(srv, "maintenance_mode", False)),
                "has_custom_icon": has_custom_icon,
                "group_id": srv.group_id,
                "group_name": group_names.get(srv.group_id or "", ""),
                "group_position": srv.group_position,
                "cpu_percent": latest.cpu_percent if latest is not None else None,
                "memory_mb": latest.memory_mb if latest is not None else None,
                "player_count": latest.player_count if latest is not None else None,
                "player_max": latest.player_max if latest is not None else None,
                "tps": latest.tps if latest is not None else None,
                "mspt": latest.mspt if latest is not None else None,
                "threshold_alerts": alerts,
                "data_missing": data_missing,
                "can_start": can_start,
                "can_stop": can_stop,
                "can_restart": can_restart,
                "can_console": can_console,
            }
        )
    return rows


def _build_port_map_widget(servers: Sequence[MinecraftServer]) -> list[dict[str, Any]]:
    """
    EN: List assigned primary, secondary, and RCON ports with duplicate-port conflict markers.
    JA: 許可サーバー群のメイン/サブ/RCON ポートと同一ポート重複警告フラグを一覧構築する。
    """
    port_counts: dict[int, int] = {}
    entries: list[dict[str, Any]] = []
    for srv in servers:
        status, ghost = live_server_status(srv)
        main_port = int(srv.port) if srv.port else None
        sec_port = int(srv.port_secondary) if srv.port_secondary else None
        rcon_enabled = bool(getattr(srv, "rcon_enabled", False))
        rcon_port = int(srv.rcon_port) if (rcon_enabled and getattr(srv, "rcon_port", None)) else None
        for port_num in (main_port, sec_port, rcon_port):
            if port_num is not None:
                port_counts[port_num] = port_counts.get(port_num, 0) + 1
        entries.append(
            {
                "server_id": srv.id,
                "name": srv.name,
                "display_name": srv.display_name or srv.name,
                "server_type": srv.server_type,
                "status": status,
                "ghost": ghost,
                "port": main_port,
                "port_secondary": sec_port,
                "rcon_enabled": rcon_enabled,
                "rcon_port": rcon_port,
            }
        )

    for entry in entries:
        dups = [
            port_num
            for port_num in (entry["port"], entry["port_secondary"], entry["rcon_port"])
            if port_num is not None and port_counts.get(port_num, 0) > 1
        ]
        entry["duplicate_ports"] = dups
    return entries


async def build_dashboard_overview(
    db: AsyncSession,
    current_user: User,
    request: Request,
    requested_widgets: Optional[set[str]] = None,
    digest_since: Optional[datetime] = None,
) -> dict[str, Any]:
    """
    EN: Construct aggregated dashboard widget payloads strictly for requested, authorized widgets.
    JA: 指定された表示中ウィジェットかつ保有権限の範囲に限定してダッシュボード集約データを構築する。
    """
    if requested_widgets is not None:
        active_widgets = {w for w in requested_widgets if w in VALID_WIDGET_IDS}
    else:
        layout = get_user_dashboard_layout(current_user)
        active_widgets = {item["id"] for item in layout if item.get("enabled")}

    is_admin = getattr(current_user, "role", "user") == "admin"
    allowed_ids = await perms.allowed_server_ids(db, current_user)
    all_servers = (await db.execute(select(MinecraftServer).order_by(*server_order_clauses()))).scalars().all()
    scoped_servers = [s for s in all_servers if perms.server_scope_allows(allowed_ids, s.id)]

    latest_metrics: dict[str, ServerMetric] = {}
    if active_widgets & {"kpi_host", "live_servers"}:
        latest_metrics = await _load_latest_metrics_by_server(db, [s.id for s in scoped_servers])

    host_snapshot: Optional[dict[str, Any]] = None
    if active_widgets & {"kpi_host", "services_host"}:
        host_snapshot = await get_latest_host_snapshot()

    overview: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "requested_widgets": sorted(active_widgets),
    }

    if "triage" in active_widgets:
        overview["triage"] = await build_triage_widget(
            db, current_user, scoped_servers, allowed_ids, is_admin=is_admin
        )

    if "kpi_host" in active_widgets:
        running_servers = sum(1 for srv in scoped_servers if live_server_status(srv)[0] == "running")
        online_players_total = 0
        for srv in scoped_servers:
            if live_server_status(srv)[0] != "running":
                continue
            metric = latest_metrics.get(srv.id)
            if metric is not None and metric.player_count is not None:
                online_players_total += int(metric.player_count)
        overview["kpi_host"] = {
            "running_servers": running_servers,
            "total_servers": len(scoped_servers),
            "online_players_total": online_players_total,
            "host": host_snapshot,
            "history": get_host_history(limit=60),
        }

    if "live_servers" in active_widgets:
        overview["live_servers"] = await _build_live_servers_widget(
            db, current_user, scoped_servers, latest_metrics, is_admin=is_admin
        )

    if "away_digest" in active_widgets:
        overview["away_digest"] = await build_away_digest_widget(
            db,
            current_user,
            scoped_servers,
            resolve_away_since(digest_since, datetime.now(timezone.utc)),
            is_admin=is_admin,
        )

    if "next_steps" in active_widgets:
        overview["next_steps"] = await build_next_steps_widget(db, current_user, scoped_servers, is_admin=is_admin)

    if "online_players" in active_widgets:
        overview["online_players"] = await build_online_players_widget(
            db, current_user, scoped_servers, is_admin=is_admin
        )

    if "backup_schedule" in active_widgets:
        overview["backup_schedule"] = await build_backup_schedule_widget(
            db, current_user, scoped_servers, allowed_ids, is_admin=is_admin
        )

    if "activity_timeline" in active_widgets:
        overview["activity_timeline"] = await build_activity_timeline_widget(
            db, current_user, allowed_ids, is_admin=is_admin
        )

    if "storage_breakdown" in active_widgets:
        overview["storage_breakdown"] = await get_storage_breakdown(scoped_servers, is_admin=is_admin)

    if "services_host" in active_widgets:
        overview["services_host"] = await build_services_host_widget(
            db, current_user, request, scoped_servers, host_snapshot or {}, is_admin=is_admin
        )

    if "port_map" in active_widgets:
        overview["port_map"] = _build_port_map_widget(scoped_servers)

    return overview
