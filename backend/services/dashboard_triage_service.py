# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Triage widget builder aggregating active incidents, pending approvals, crashed servers, and update notices.
JA: 未解決インシデント、承認待ちスケジュール、異常停止サーバー、更新通知を集約するトリアージビルダー。
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from typing import Any, Optional, Sequence

from models import (
    AlertIncident,
    AlertIncidentEntry,
    AlertRule,
    AutomationConfirmation,
    AutomationProfile,
    MinecraftServer,
    Notification,
    NotificationRead,
    ServerGroup,
    User,
)
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from services import permission_service as perms
from services.automation_engine.task_normalize import parse_tasks_field
from services.automation_scope import holds_on_all, member_ids_of
from services.crash_guard_service import STATE_OPEN
from services.dashboard_widget_builders import as_utc, is_notification_visible, to_utc_iso
from services.minecraft import MinecraftManager
from services.update_service import get_cached_update_summary


def live_server_status(srv: MinecraftServer) -> tuple[str, bool]:
    """
    EN: Resolve effective live process state and ghost directory flag for a managed server.
    JA: 対象サーバーの実プロセス稼働状態およびディレクトリ欠損（ゴースト）フラグを解決する。
    """
    ghost = not bool(srv.directory and os.path.isdir(srv.directory))
    if ghost:
        return "lost", True
    proc = MinecraftManager.get(srv.id)
    return (proc.status if proc is not None else (srv.status or "stopped")), False


async def _collect_open_alerts(
    db: AsyncSession,
    current_user: User,
    srv_name_map: dict[str, str],
    allowed_ids: Optional[set[str]],
    *,
    is_admin: bool,
) -> list[dict[str, Any]]:
    if not (is_admin or await perms.user_has_permission(db, current_user, "menu.alerts.read")):
        return []

    inc_rows = (
        await db.execute(
            select(AlertIncident)
            .where(AlertIncident.status.in_(["open", "acknowledged"]))
            .order_by(AlertIncident.fired_at.desc())
            .limit(20)
        )
    ).scalars().all()
    if not inc_rows:
        return []

    rule_ids = {inc.rule_id for inc in inc_rows if inc.rule_id}
    rules_map: dict[str, AlertRule] = {}
    if rule_ids:
        rule_rows = (await db.execute(select(AlertRule).where(AlertRule.id.in_(rule_ids)))).scalars().all()
        rules_map = {r.id: r for r in rule_rows}

    inc_ids = [inc.id for inc in inc_rows]
    action_entries = (
        await db.execute(
            select(AlertIncidentEntry)
            .where(AlertIncidentEntry.incident_id.in_(inc_ids))
            .where(AlertIncidentEntry.entry_type == "action")
        )
    ).scalars().all()
    proposal_inc_ids = {e.incident_id for e in action_entries if "proposal_action" in (e.detail or "")}

    items: list[dict[str, Any]] = []
    for inc in inc_rows:
        if inc.server_id is not None and not perms.server_scope_allows(allowed_ids, inc.server_id):
            continue
        if inc.server_id is None and not is_admin and allowed_ids is not None:
            continue
        rule = rules_map.get(inc.rule_id or "")
        items.append(
            {
                "id": inc.id,
                "server_id": inc.server_id,
                "server_name": srv_name_map.get(inc.server_id or "", ""),
                "metric": inc.metric or "",
                "severity": inc.severity or "warning",
                "status": inc.status,
                "rule_name": rule.name if rule is not None else "",
                "has_proposal": inc.id in proposal_inc_ids,
                "fired_at": to_utc_iso(inc.fired_at),
            }
        )
        if len(items) >= 10:
            break
    return items


async def _collect_pending_confirmations(
    db: AsyncSession,
    current_user: User,
    srv_name_map: dict[str, str],
    allowed_ids: Optional[set[str]],
    now: datetime,
    *,
    is_admin: bool,
) -> list[dict[str, Any]]:
    conf_rows = (
        await db.execute(
            select(AutomationConfirmation)
            .where(AutomationConfirmation.status == "pending")
            .order_by(AutomationConfirmation.requested_at.desc())
            .limit(20)
        )
    ).scalars().all()
    if not conf_rows:
        return []

    can_sched_menu = is_admin or await perms.user_has_permission(db, current_user, "menu.automation.read")
    prof_ids = {c.profile_id for c in conf_rows}
    prof_rows = (
        await db.execute(select(AutomationProfile).where(AutomationProfile.id.in_(prof_ids)))
    ).scalars().all()
    prof_map = {p.id: p for p in prof_rows}
    group_ids = {p.group_id for p in prof_rows if p.group_id}
    groups = {g.id: g for g in (await db.execute(select(ServerGroup).where(ServerGroup.id.in_(group_ids)))).scalars()} if group_ids else {}

    items: list[dict[str, Any]] = []
    for conf in conf_rows:
        exp = as_utc(conf.expires_at)
        if exp is not None and exp <= now:
            continue
        prof = prof_map.get(conf.profile_id)
        scope_srv = conf.server_id or (prof.server_id if prof is not None else None)
        group = groups.get(prof.group_id or "") if prof is not None else None
        if prof is not None and prof.group_id:
            members = await member_ids_of(db, prof.group_id)
            can_read = await holds_on_all(db, current_user, members, ("server.automation.read",))
            can_decide = await holds_on_all(
                db, current_user, members, ("server.automation.write", "server.automation.execute")
            )
        elif scope_srv is None:
            if not can_sched_menu:
                continue
            can_read, can_decide = True, is_admin
        else:
            if not perms.server_scope_allows(allowed_ids, scope_srv):
                continue
            can_read = is_admin or await perms.user_has_server_permission(
                db, current_user, "server.automation.read", scope_srv
            )
            has_exec = is_admin or await perms.user_has_server_permission(
                db, current_user, "server.automation.execute", scope_srv
            )
            tasks_list = parse_tasks_field(prof.tasks if prof is not None else "[]", scope_srv)
            has_script = any(task.get("task_type") == "script" for task in tasks_list)
            can_decide = bool(has_exec and (is_admin or not has_script))
        if not can_read and not can_decide:
            continue
        items.append(
            {
                "id": conf.id,
                "profile_id": conf.profile_id,
                "profile_name": prof.name if prof is not None else "",
                "server_id": scope_srv,
                "server_name": srv_name_map.get(scope_srv or "", ""),
                "group_id": group.id if group is not None else None,
                "group_name": group.name if group is not None else "",
                "requested_at": to_utc_iso(conf.requested_at),
                "expires_at": to_utc_iso(conf.expires_at),
                "can_decide": can_decide,
            }
        )
    return items


async def build_triage_widget(
    db: AsyncSession,
    current_user: User,
    servers: Sequence[MinecraftServer],
    allowed_ids: Optional[set[str]],
    *,
    is_admin: bool,
) -> dict[str, Any]:
    """
    EN: Aggregate actionable issues across alerts, confirmations, servers, notifications, and system updates.
    JA: アラート・承認待ち・サーバー障害・失敗通知・システム更新通知を運用トリアージ向けに集約する。
    """
    now = datetime.now(timezone.utc)
    srv_name_map = {s.id: (s.display_name or s.name) for s in servers}

    open_alerts = await _collect_open_alerts(db, current_user, srv_name_map, allowed_ids, is_admin=is_admin)
    pending_confirmations = await _collect_pending_confirmations(
        db, current_user, srv_name_map, allowed_ids, now, is_admin=is_admin
    )

    problem_servers: list[dict[str, Any]] = []
    for srv in servers:
        status, ghost = live_server_status(srv)
        if ghost or status in ("crashed", "lost"):
            problem_servers.append(
                {
                    "id": srv.id,
                    "name": srv.name,
                    "display_name": srv.display_name or srv.name,
                    "status": status,
                    "ghost": ghost,
                    "crash_guard_open": srv.crash_guard_state == STATE_OPEN,
                }
            )

    failed_notifications: list[dict[str, Any]] = []
    if is_admin or await perms.user_has_permission(db, current_user, "menu.notifications.read"):
        cutoff = now - timedelta(hours=24)
        read_subq = select(NotificationRead.notification_id).where(NotificationRead.user_id == current_user.id)
        raw_failed = (
            await db.execute(
                select(Notification)
                .where(Notification.status == "failed")
                .where(Notification.type != "security")
                .where(~Notification.id.in_(read_subq))
                .order_by(desc(Notification.created_at))
                .limit(50)
            )
        ).scalars().all()
        for notif in raw_failed:
            ndt = as_utc(notif.created_at)
            if ndt is not None and ndt < cutoff:
                continue
            try:
                detail_obj = json.loads(notif.detail or "{}")
            except (TypeError, ValueError):
                detail_obj = {}
            if isinstance(detail_obj, dict) and detail_obj.get("superseded_by_retry") is True:
                continue
            if not is_notification_visible(notif, current_user, allowed_ids, is_admin):
                continue
            failed_notifications.append(
                {
                    "id": notif.id,
                    "title": notif.title,
                    "message": notif.message,
                    "server_id": notif.server_id,
                    "created_at": to_utc_iso(notif.created_at),
                }
            )
            if len(failed_notifications) >= 5:
                break

    system_update: Optional[dict[str, Any]] = None
    if is_admin:
        cached_upd = get_cached_update_summary()
        if cached_upd and cached_upd.get("has_update"):
            system_update = cached_upd

    issue_count = (
        len(open_alerts)
        + len(pending_confirmations)
        + len(problem_servers)
        + len(failed_notifications)
        + (1 if system_update else 0)
    )
    return {
        "issue_count": issue_count,
        "open_alerts": open_alerts,
        "pending_confirmations": pending_confirmations,
        "problem_servers": problem_servers,
        "failed_notifications": failed_notifications,
        "system_update": system_update,
    }
