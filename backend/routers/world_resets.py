# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Router for world reset targets, reservations, upcoming automated resets, and their history.
JA: ワールドリセットの対象一覧、予約、次回の自動リセット予定、および履歴を扱うルーター。
"""

from __future__ import annotations

import asyncio
import json
from typing import Annotated, Any

from core.dependencies import DbSession
from core.logging import get_logger
from core.security import require_server_permission
from fastapi import APIRouter, Depends, HTTPException
from models import AutomationProfile, MinecraftServer, User, WorldResetJob
from schemas_world_resets import (
    WorldResetJobOut,
    WorldResetOverviewOut,
    WorldResetPlannedOut,
    WorldResetTargetOut,
    WorldResetTargetsOut,
)
from services import permission_service as perms
from services.automation_engine.cron_utils import next_runs_for_schedule
from services.automation_engine.loader import load_definition
from services.automation_engine.models import ScheduleTrigger
from services.automation_engine.task_normalize import parse_tasks_field
from services.automation_engine.tz_utils import get_app_timezone
from services.world_reset import service
from services.world_reset.errors import WorldResetError
from services.world_reset.layout import detect_layout, supports_worlds
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = get_logger("app.world_reset")
router = APIRouter()

ReadUser = Annotated[User, Depends(require_server_permission("server.settings.read"))]
WriteUser = Annotated[User, Depends(require_server_permission("server.settings.write"))]


async def _get_server(db: AsyncSession, server_id: str) -> MinecraftServer:
    server = await db.get(MinecraftServer, server_id)
    if server is None:
        raise HTTPException(404, detail="i18n:api.servers.not_found")
    return server


@router.get("/{server_id}/world/reset-targets", response_model=WorldResetTargetsOut)
async def list_reset_targets(*, server_id: str, db: DbSession, current_user: ReadUser) -> WorldResetTargetsOut:
    """
    EN: List the dimensions and additional worlds an automated reset can select.
    JA: 自動リセットで選択できる次元と追加ワールドの一覧を返す。
    """
    server = await _get_server(db, server_id)
    if not supports_worlds(server.server_type):
        return WorldResetTargetsOut(supported=False)
    try:
        layout = await asyncio.to_thread(detect_layout, server)
    except WorldResetError as exc:
        return WorldResetTargetsOut(
            supported=True, is_bedrock=server.server_type == "bedrock", error=str(exc)
        )
    return WorldResetTargetsOut(
        supported=True,
        is_bedrock=layout.is_bedrock,
        level_name=layout.level_name,
        targets=[
            WorldResetTargetOut(id=item.id, label=item.label, kind=item.kind, ambiguous=item.id in layout.ambiguous)
            for item in layout.targets
        ],
    )


def _job_out(job: WorldResetJob) -> WorldResetJobOut:
    try:
        mode = str(json.loads(job.options_json or "{}").get("mode") or "terrain")
    except (TypeError, ValueError, AttributeError):
        mode = "terrain"
    return WorldResetJobOut(
        id=job.id,
        status=job.status,
        timing=job.timing,
        mode=mode,
        automation_id=job.automation_id,
        automation_name=job.automation_name,
        error=f"i18n:api.world_reset.{job.error_code}" if job.error_code else "",
        backup_filename=job.backup_filename,
        created_at=service.as_utc(job.created_at),
        started_at=service.as_utc(job.started_at),
        finished_at=service.as_utc(job.finished_at),
    )


async def _planned_resets(db: AsyncSession, server_id: str, include_global: bool) -> list[WorldResetPlannedOut]:
    """
    EN: Collect enabled automations that reset this server, with their next scheduled time.
    JA: 対象サーバーをリセットする有効なオートメーションと、その次回予定日時を集める。
    """
    scope = AutomationProfile.server_id == server_id
    if include_global:
        scope = scope | AutomationProfile.server_id.is_(None)
    rows = await db.execute(select(AutomationProfile).where(AutomationProfile.is_enabled.is_(True), scope))
    default_tz = await get_app_timezone(db)
    planned: list[WorldResetPlannedOut] = []
    for profile in rows.scalars().all():
        tasks = [
            task
            for task in parse_tasks_field(profile.tasks, profile.server_id)
            if task["task_type"] == "world_reset" and task["enabled"] and task["server_id"] == server_id
        ]
        if not tasks:
            continue
        next_run = None
        try:
            definition = load_definition(profile)
        except ValueError as exc:
            logger.warning("Automation %s could not be read: %s", profile.id, str(exc))
            continue
        trigger = definition.trigger
        if isinstance(trigger, ScheduleTrigger):
            schedule: dict[str, Any] = {
                **trigger.to_dict(),
                "timezone": trigger.timezone.strip() or default_tz,
                "start_at": definition.execution.start_at,
                "end_at": definition.execution.end_at,
            }
            next_run = next(iter(next_runs_for_schedule(schedule, count=1)), None)
        params = tasks[0]["params"]
        planned.append(
            WorldResetPlannedOut(
                automation_id=profile.id,
                automation_name=profile.name,
                is_global=profile.server_id is None,
                timing=str(params.get("timing") or "scheduled"),
                mode=str(params.get("mode") or "terrain"),
                next_run=next_run,
            )
        )
    return sorted(planned, key=lambda item: (item.next_run is None, item.next_run))


@router.get("/{server_id}/world/reset-jobs", response_model=WorldResetOverviewOut)
async def get_reset_overview(*, server_id: str, db: DbSession, current_user: ReadUser) -> WorldResetOverviewOut:
    """
    EN: Return the active reservation or run, upcoming automated resets, and recent results.
    JA: 予約中または実行中のリセット、今後の自動リセット予定、最近の結果を返す。
    """
    await _get_server(db, server_id)
    is_admin = current_user.role == "admin"
    can_read = is_admin or await perms.user_has_server_permission(
        db, current_user, "server.automation.read", server_id
    )
    active = await service.get_active_job(db, server_id)
    return WorldResetOverviewOut(
        active=_job_out(active) if active else None,
        planned=await _planned_resets(db, server_id, is_admin) if can_read else [],
        history=[_job_out(job) for job in await service.list_jobs(db, server_id)],
    )


@router.delete("/{server_id}/world/reset-jobs/active")
async def cancel_reset_reservation(*, server_id: str, db: DbSession, current_user: WriteUser) -> dict[str, str]:
    """
    EN: Cancel the reservation for the next launch. A reset that is already running returns 409.
    JA: 次の起動時の予約を取り消す。既に実行中の場合は 409 を返す。
    """
    server = await _get_server(db, server_id)
    try:
        await service.cancel_reservation(db, server, current_user)
    except WorldResetError as exc:
        raise HTTPException(409 if exc.code == "already_running" else 404, detail=str(exc)) from exc
    return {"message": "i18n:api.world_reset.reservation_cancelled"}
