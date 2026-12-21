# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Scheduler API router providing schedule profiles CRUD, definitions, previews, and manual triggers.
JA: スケジュールプロファイルのCRUD、定義情報、プレビュー、および手動実行トリガーを提供するスケジューラルーター。
"""

from __future__ import annotations

import json
import re
from types import SimpleNamespace
from typing import Annotated, Any, List, Optional

from core.dependencies import CurrentUser, DbSession
from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request
from models import MinecraftServer, SchedulerConfirmation, SchedulerExecutionLog, SchedulerProfile, User
from schemas import (
    SchedulerConfirmationOut,
    SchedulerCronPreviewRequest,
    SchedulerDraftDryRunRequest,
    SchedulerDryRunRequest,
    SchedulerExecutionLogOut,
    SchedulerExternalEvent,
    SchedulerProfileCreate,
    SchedulerProfileImportRequest,
    SchedulerProfileOut,
    SchedulerProfilePreviewRequest,
    SchedulerRunNowRequest,
)
from services import audit_service
from services import permission_service as perms
from services.audit_service import AuditAction
from services.scheduler_engine import (
    build_cron_from_fields,
    describe_conditions,
    describe_execution_control,
    describe_schedule,
    next_runs_for_schedule,
    normalize_profile_config,
    parse_cron_to_fields,
    validate_cron,
)
from services.scheduler_engine.definitions import get_definitions

# EN: Discord notification template definitions referenced by client UI forms.
# JA: クライアント UI フォームが参照する Discord 通知テンプレート定義。
from services.scheduler_engine.discord_templates import DISCORD_TEMPLATES
from services.scheduler_engine.dry_run_simulator import simulate_profile_dry_run
from services.scheduler_engine.models import ScheduleSpec
from services.scheduler_engine.state_tracker import SchedulerStateTracker
from services.scheduler_engine.task_definitions import (
    get_all_tasks,
    get_task_categories,
)
from services.scheduler_engine.task_normalize import (
    DEFAULT_META as TASK_DEFAULT_META,
)
from services.scheduler_engine.task_normalize import (
    parse_tasks_field,
    resolve_task_type,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()


# -----------------------------------------------------------
# EN: Profile CRUD endpoints
# JA: プロファイル CRUD エンドポイント
# -----------------------------------------------------------


@router.get("/profiles", response_model=List[SchedulerProfileOut])
async def list_profiles(
    *,
    server_id: Optional[str] = None,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: List scheduler profiles filtered by server ID or global scope.
    JA: サーバー ID またはグローバルスコープでフィルタリングされたスケジュールプロファイル一覧を返す。
    """
    stmt = select(SchedulerProfile)
    if server_id:
        # EN: Server-scoped profile listing requires server.scheduler.read permission.
        # JA: サーバー単位の一覧取得には server.scheduler.read 権限を要求する。
        await _require_sched_perm(db, current_user, server_id, "server.scheduler.read")
        stmt = stmt.where(SchedulerProfile.server_id == server_id)
    else:
        # EN: Global scheduler profile listing requires menu.scheduler.read permission.
        # JA: グローバルスケジューラプロファイルの一覧取得には menu.scheduler.read 権限を要求する。
        await _require_global_perm(db, current_user, "menu.scheduler.read")
        stmt = stmt.where(SchedulerProfile.server_id == None)  # noqa: E711
    result = await db.execute(stmt.order_by(SchedulerProfile.created_at.desc()))
    return result.scalars().all()


async def _require_global_perm(db: AsyncSession, current_user, key: str) -> None:
    """
    EN: Verify global permission for user, bypassing check for administrators.
    JA: ユーザーのグローバル権限を検証し、管理者の場合はチェックを短絡通過させる。
    """
    if getattr(current_user, "role", "user") == "admin":
        return
    if not await perms.user_has_permission(db, current_user, key):
        raise HTTPException(403, detail=f"i18n:auth.permission_required?key={key}")


async def _require_sched_perm(db: AsyncSession, current_user, server_id: str, key: str) -> None:
    """
    EN: Verify server-scoped permission for user, bypassing check for administrators.
    JA: ユーザーのサーバー単位権限を検証し、管理者の場合はチェックを短絡通過させる。
    """
    if getattr(current_user, "role", "user") == "admin":
        return
    # EN: Evaluate server permission composite (individual allow/deny, groups, and role scopes).
    # JA: サーバー個別権限、グループ権限、ロール権限を合成評価する。
    if not await perms.user_has_server_permission(db, current_user, key, server_id):
        raise HTTPException(403, detail=f"i18n:api.servers.forbidden_scope?key={key}")


async def _resolve_profile(db: AsyncSession, profile_id: str) -> SchedulerProfile:
    """
    EN: Resolve scheduler profile by ID or raise HTTP 404 with localized key.
    JA: ID でスケジュールプロファイルを取得し、存在しない場合はローカライズキー付きで HTTP 404 を送出する。
    """
    result = await db.execute(select(SchedulerProfile).where(SchedulerProfile.id == profile_id))
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(404, detail="i18n:api.scheduler.profile_not_found")
    return profile


async def _require_any_scheduler_access(
    current_user: CurrentUser,
    db: DbSession,
) -> User:
    """
    EN: Allow administrators, users with menu.scheduler.read, or users holding server-scoped scheduler permissions.
    JA: 管理者、menu.scheduler.read 保持者、またはいずれかのサーバーで scheduler 権限を持つユーザーに定義・プレビュー参照を許可する。
    """
    if getattr(current_user, "role", "user") == "admin":
        return current_user
    if await perms.user_has_permission(db, current_user, "menu.scheduler.read"):
        return current_user
    server_ids = (await db.execute(select(MinecraftServer.id))).scalars().all()
    for sid in server_ids:
        if await perms.user_has_server_permission(db, current_user, "server.scheduler.read", sid):
            return current_user
        if await perms.user_has_server_permission(db, current_user, "server.scheduler.write", sid):
            return current_user
    raise HTTPException(403, detail="i18n:auth.permission_required?key=menu.scheduler.read")


_TASK_SERVER_PERM_MAP: dict[str, tuple[str, ...]] = {
    "server_start": ("server.lifecycle.start",),
    "server_stop": ("server.lifecycle.stop",),
    "server_restart": ("server.lifecycle.restart",),
    "server_force_stop": ("server.lifecycle.force_stop",),
    "server_force_restart": ("server.lifecycle.force_stop", "server.lifecycle.restart"),
    "command": ("server.console.write",),
    "backup_run_profile": ("server.backup.create",),
}


async def _validate_task_permissions(
    db: AsyncSession,
    current_user: User,
    tasks_raw: Any,
    server_id: Optional[str] = None,
) -> None:
    """
    EN: Validate per-task URL safety against SSRF and enforce server/global permissions matching each task type.
    JA: 各タスクの URL の SSRF 安全性を検証し、非管理者に対してタスク種別ごとの実行先権限を強制する。
    """
    from services import webhook_guard

    parsed_tasks = parse_tasks_field(tasks_raw, server_id)
    is_admin = getattr(current_user, "role", "user") == "admin"

    for t in parsed_tasks:
        ttype = resolve_task_type(t.get("task_type") or t.get("type"))
        params = t.get("params") if isinstance(t.get("params"), dict) else {}

        if ttype in ("webhook", "http_request"):
            url = str(params.get("url") or "").strip()
            if url:
                ok, _ = await webhook_guard.validate_webhook_url(url, resolve_dns=False)
                if not ok:
                    raise HTTPException(400, detail="i18n:api.settings.invalid_webhook_url")
        elif ttype == "discord_send":
            wh_url = str(params.get("webhook_url") or "").strip()
            if wh_url:
                ok, _ = await webhook_guard.validate_webhook_url(wh_url, resolve_dns=False)
                if not ok:
                    raise HTTPException(400, detail="i18n:api.settings.invalid_webhook_url")
            ch_id = str(params.get("channel_id") or "").strip()
            if ch_id and not re.match(r"^\d{17,20}$", ch_id):
                raise HTTPException(400, detail="i18n:scheduler.validation.discord_channel_invalid")

        if is_admin:
            continue

        target_sid = str(t.get("server_id") or params.get("server_id") or server_id or "").strip()
        if ttype in _TASK_SERVER_PERM_MAP and target_sid:
            for req_perm in _TASK_SERVER_PERM_MAP[ttype]:
                await _require_sched_perm(db, current_user, target_sid, req_perm)
        elif ttype == "clone_server":
            await _require_global_perm(db, current_user, "server.create")
            if target_sid:
                await _require_sched_perm(db, current_user, target_sid, "server.read")
            if bool(params.get("overwrite_existing_by_name", False)):
                new_name = str(params.get("new_name") or "").strip()
                if new_name:
                    existing_srv = (
                        await db.execute(select(MinecraftServer).where(MinecraftServer.name == new_name))
                    ).scalar_one_or_none()
                    if existing_srv is not None:
                        await _require_sched_perm(db, current_user, existing_srv.id, "server.settings.write")
                        await _require_sched_perm(db, current_user, existing_srv.id, "server.file.write")


def _check_script_task_permission(current_user, tasks_raw: Any, server_id: Optional[str] = None) -> None:
    """
    EN: Restrict registration and execution of host OS script tasks to administrators.
    JA: ホスト OS スクリプトを実行するタスクの登録・編集・実行を管理者ロールのみに限定する。
    """
    if getattr(current_user, "role", "user") == "admin":
        return
    parsed_tasks = parse_tasks_field(tasks_raw, server_id)
    if any(t.get("task_type") == "script" for t in parsed_tasks):
        raise HTTPException(403, detail="i18n:api.scheduler.script_admin_only")


def _validate_server_scope_boundaries(
    server_id: Optional[str],
    trigger_config_raw: Any,
    tasks_raw: Any,
) -> None:
    """
    EN: Reject global-only tasks and cross-server target references on server-scoped profiles.
    JA: サーバー単位プロファイルにおける全体専用タスクの混入および他サーバー ID への越境参照を拒否する。
    """
    if not server_id:
        return

    raw_tasks = tasks_raw
    if isinstance(raw_tasks, str):
        try:
            raw_tasks = json.loads(raw_tasks or "[]")
        except Exception:  # noqa: BLE001
            raw_tasks = []
    if isinstance(raw_tasks, list):
        for item in raw_tasks:
            if not isinstance(item, dict):
                continue
            resolved_type = resolve_task_type(item.get("task_type") or item.get("type"))
            if resolved_type in ("schedule_enable", "schedule_disable"):
                raise HTTPException(
                    403,
                    detail="i18n:api.scheduler.global_task_forbidden_in_server_scope",
                )
            params = item.get("params") if isinstance(item.get("params"), dict) else {}
            explicit_sid = str(item.get("server_id") or params.get("server_id") or "").strip()
            if explicit_sid and explicit_sid != server_id:
                raise HTTPException(
                    403,
                    detail="i18n:api.scheduler.cross_server_target_forbidden",
                )

    raw_cfg = trigger_config_raw
    if isinstance(raw_cfg, str):
        try:
            raw_cfg = json.loads(raw_cfg or "{}")
        except Exception:  # noqa: BLE001
            raw_cfg = {}
    if isinstance(raw_cfg, dict):

        def _walk_cond(node: Any) -> None:
            if not isinstance(node, dict):
                return
            if node.get("type") == "group":
                for child in node.get("children") or []:
                    _walk_cond(child)
                return
            leaf_sid = str(node.get("target_server_id") or "").strip()
            if leaf_sid and leaf_sid != server_id:
                raise HTTPException(
                    403,
                    detail="i18n:api.scheduler.cross_server_target_forbidden",
                )

        _walk_cond(raw_cfg.get("conditions"))


@router.post("/profiles", response_model=SchedulerProfileOut)
async def create_profile(
    *,
    payload: SchedulerProfileCreate,
    request: Request,
    server_id: Optional[str] = None,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Create a new scheduler profile and notify scheduler service to reload.
    JA: 新しいスケジュールプロファイルを作成し、スケジューラサービスへ再読込を通知する。
    """
    # EN: Validate write permissions for server or global scope.
    # JA: サーバー単位またはグローバルスコープの書き込み権限を検証する。
    if server_id:
        await _require_sched_perm(db, current_user, server_id, "server.scheduler.write")
    else:
        if getattr(current_user, "role", "user") != "admin":
            raise HTTPException(403, detail="i18n:api.scheduler.global_admin_only")
    _check_script_task_permission(current_user, payload.tasks, server_id)
    _validate_server_scope_boundaries(server_id, payload.trigger_config, payload.tasks)
    await _validate_task_permissions(db, current_user, payload.tasks, server_id)
    profile = SchedulerProfile(**payload.model_dump(), server_id=server_id)
    db.add(profile)
    await db.flush()
    audit_service.record(
        db,
        AuditAction.SCHEDULER_PROFILE_CREATE,
        actor=current_user,
        target=profile.name,
        detail={"profile_id": profile.id},
        request=request,
        server_id=server_id,
    )
    await db.commit()
    await db.refresh(profile)
    SchedulerStateTracker.instance().record_event(server_id or "", "manual.registered")
    await request.app.state.scheduler.reload_from_db()
    return profile


@router.patch("/profiles/{profile_id}", response_model=SchedulerProfileOut)
async def update_profile(
    *,
    profile_id: str,
    payload: SchedulerProfileCreate,
    request: Request,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Update an existing scheduler profile and reload running scheduler state.
    JA: 既存のスケジュールプロファイルを更新し、実行中スケジューラの状態を再読込する。
    """
    profile = await _resolve_profile(db, profile_id)
    # EN: Validate write permissions according to profile target scope.
    # JA: プロファイルの対象スコープに応じた書き込み権限を検証する。
    if profile.server_id:
        await _require_sched_perm(db, current_user, profile.server_id, "server.scheduler.write")
    else:
        if getattr(current_user, "role", "user") != "admin":
            raise HTTPException(403, detail="i18n:api.scheduler.global_admin_only")
    _check_script_task_permission(current_user, payload.tasks, profile.server_id)
    _validate_server_scope_boundaries(profile.server_id, payload.trigger_config, payload.tasks)
    await _validate_task_permissions(db, current_user, payload.tasks, profile.server_id)
    for k, v in payload.model_dump().items():
        setattr(profile, k, v)
    audit_service.record(
        db,
        AuditAction.SCHEDULER_PROFILE_UPDATE,
        actor=current_user,
        target=profile.name,
        detail={"profile_id": profile.id},
        request=request,
        server_id=profile.server_id,
    )
    await db.commit()
    await db.refresh(profile)
    SchedulerStateTracker.instance().record_event(profile.server_id or "", "manual.updated")
    await request.app.state.scheduler.reload_from_db()
    return profile


@router.delete("/profiles/{profile_id}")
async def delete_profile(
    *,
    profile_id: str,
    request: Request,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Delete scheduler profile from database and reload running scheduler.
    JA: データベースからスケジュールプロファイルを削除し、実行中スケジューラを再読込する。
    """
    profile = await _resolve_profile(db, profile_id)
    # EN: Validate write permissions according to profile target scope.
    # JA: プロファイルの対象スコープに応じた書き込み権限を検証する。
    if profile.server_id:
        await _require_sched_perm(db, current_user, profile.server_id, "server.scheduler.write")
    else:
        if getattr(current_user, "role", "user") != "admin":
            raise HTTPException(403, detail="i18n:api.scheduler.global_admin_only")
    profile_name = profile.name
    profile_server_id = profile.server_id
    await db.delete(profile)
    audit_service.record(
        db,
        AuditAction.SCHEDULER_PROFILE_DELETE,
        actor=current_user,
        target=profile_name,
        detail={"profile_id": profile_id},
        request=request,
        server_id=profile_server_id,
    )
    await db.commit()
    await request.app.state.scheduler.reload_from_db()
    return {"message": "Deleted"}


@router.patch("/profiles/{profile_id}/toggle")
async def toggle_profile(
    *,
    profile_id: str,
    request: Request,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Toggle enabled state of scheduler profile and reload scheduler state.
    JA: スケジュールプロファイルの有効/無効状態を切り替え、スケジューラ状態を再読込する。
    """
    profile = await _resolve_profile(db, profile_id)
    # EN: Validate write permissions according to profile target scope.
    # JA: プロファイルの対象スコープに応じた書き込み権限を検証する。
    if profile.server_id:
        await _require_sched_perm(db, current_user, profile.server_id, "server.scheduler.write")
    else:
        if getattr(current_user, "role", "user") != "admin":
            raise HTTPException(403, detail="i18n:api.scheduler.global_admin_only")
    profile.is_enabled = not profile.is_enabled
    audit_service.record(
        db,
        AuditAction.SCHEDULER_PROFILE_TOGGLE,
        actor=current_user,
        target=profile.name,
        detail={"profile_id": profile.id, "is_enabled": profile.is_enabled},
        request=request,
        server_id=profile.server_id,
    )
    await db.commit()
    await request.app.state.scheduler.reload_from_db()
    return {"is_enabled": profile.is_enabled}


@router.post("/profiles/{profile_id}/run-now")
async def run_now(
    *,
    profile_id: str,
    request: Request,
    db: DbSession,
    current_user: CurrentUser,
    payload: Annotated[Optional[SchedulerRunNowRequest], Body()] = None,
):
    """
    EN: Trigger immediate execution of scheduler profile without bypassing condition evaluations.
    JA: 条件評価をスキップせずにスケジュールプロファイルの即時実行をトリガーする。
    """
    profile = await _resolve_profile(db, profile_id)
    # EN: Verify execution permission for server or global scope.
    # JA: サーバー単位またはグローバルスコープの実行権限を検証する。
    if profile.server_id:
        await _require_sched_perm(db, current_user, profile.server_id, "server.scheduler.execute")
    else:
        if getattr(current_user, "role", "user") != "admin":
            raise HTTPException(403, detail="i18n:api.scheduler.global_admin_only")
    _check_script_task_permission(current_user, profile.tasks, profile.server_id)
    await _validate_task_permissions(db, current_user, profile.tasks, profile.server_id)
    run_mode = payload.run_mode if payload is not None else "manual"
    bypass_conditions = bool(payload.bypass_conditions) if payload is not None else False
    if run_mode != "test_safe":
        SchedulerStateTracker.instance().record_event(profile.server_id or "", "manual.manual_run")
    outcome = await request.app.state.scheduler.run_now(
        profile_id,
        run_mode=run_mode,
        bypass_conditions=bypass_conditions,
    )
    audit_service.record(
        db,
        AuditAction.SCHEDULER_PROFILE_DRY_RUN if run_mode == "test_safe" else AuditAction.SCHEDULER_PROFILE_RUN,
        actor=current_user,
        target=profile.name,
        detail={"profile_id": profile.id, "run_mode": run_mode, "bypass_conditions": bypass_conditions},
        request=request,
        server_id=profile.server_id,
    )
    await db.commit()
    resp: dict[str, Any] = {"message": "queued", "run_mode": run_mode}
    if isinstance(outcome, dict):
        resp.update(outcome)
    return resp


@router.post("/profiles/{profile_id}/dry-run")
async def dry_run_profile(
    *,
    profile_id: str,
    request: Request,
    db: DbSession,
    current_user: CurrentUser,
    payload: Annotated[Optional[SchedulerDryRunRequest], Body()] = None,
):
    """
    EN: Execute isolated virtual dry-run simulation for a scheduler profile without modifying production state.
    JA: 本番状態やプロセスを一切変更せず、指定プロファイルの完全隔離ドライラン検証を実行する。
    """
    profile = await _resolve_profile(db, profile_id)
    if profile.server_id:
        await _require_sched_perm(db, current_user, profile.server_id, "server.scheduler.read")
    else:
        await _require_global_perm(db, current_user, "menu.scheduler.read")

    sim_request = payload or SchedulerDryRunRequest()
    sched = getattr(request.app.state, "scheduler", None)
    live_tracker = sched.tracker if sched is not None else SchedulerStateTracker.instance()
    run_history_status = getattr(sched, "_run_history_status", {}) if sched is not None else {}

    result = await simulate_profile_dry_run(
        db,
        profile,
        sim_request,
        live_tracker=live_tracker,
        run_history_status=run_history_status,
    )
    audit_service.record(
        db,
        AuditAction.SCHEDULER_PROFILE_DRY_RUN,
        actor=current_user,
        target=profile.name,
        detail={
            "profile_id": profile.id,
            "bypass_conditions": sim_request.bypass_conditions,
            "mock_server_status": sim_request.mock_server_status,
            "mock_events": sim_request.mock_events,
        },
        request=request,
        server_id=profile.server_id,
    )
    await db.commit()
    return result


@router.post("/dry-run/draft")
async def dry_run_draft_profile(
    *,
    payload: SchedulerDraftDryRunRequest,
    request: Request,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Execute isolated dry-run simulation for an unsaved scheduler profile draft.
    JA: 未保存のスケジュールプロファイル下書きに対して完全隔離ドライランを実行する。
    """
    if payload.server_id:
        await _require_sched_perm(db, current_user, payload.server_id, "server.scheduler.read")
    else:
        await _require_global_perm(db, current_user, "menu.scheduler.read")
    _validate_server_scope_boundaries(payload.server_id, payload.trigger_config, payload.tasks)

    draft = SimpleNamespace(
        id="__draft__",
        name=payload.name or "Draft",
        server_id=payload.server_id,
        trigger_type=payload.trigger_type,
        trigger_config=payload.trigger_config,
        tasks=payload.tasks,
        is_enabled=payload.is_enabled,
    )
    sched = getattr(request.app.state, "scheduler", None)
    live_tracker = sched.tracker if sched is not None else SchedulerStateTracker.instance()
    run_history_status = getattr(sched, "_run_history_status", {}) if sched is not None else {}

    result = await simulate_profile_dry_run(
        db,
        draft,
        payload.dry_run,
        live_tracker=live_tracker,
        run_history_status=run_history_status,
    )
    audit_service.record(
        db,
        AuditAction.SCHEDULER_PROFILE_DRY_RUN,
        actor=current_user,
        target=str(draft.name),
        detail={"profile_id": "__draft__", "bypass_conditions": payload.dry_run.bypass_conditions},
        request=request,
        server_id=payload.server_id,
    )
    await db.commit()
    return result


@router.get("/executions", response_model=List[SchedulerExecutionLogOut])
async def list_execution_logs(
    *,
    server_id: Optional[str] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    db: DbSession,
    current_user: Annotated[User, Depends(_require_any_scheduler_access)],
):
    """
    EN: List persisted scheduler execution history logs filtered by scope and permissions.
    JA: 実行権限およびスコープに応じた永続化済みスケジューラ実行履歴ログ一覧を取得する。
    """
    stmt = select(SchedulerExecutionLog).order_by(
        SchedulerExecutionLog.started_at.desc(),
        SchedulerExecutionLog.id.desc(),
    )
    if server_id:
        await _require_sched_perm(db, current_user, server_id, "server.scheduler.read")
        stmt = stmt.where(SchedulerExecutionLog.server_id == server_id)
    elif getattr(current_user, "role", "user") != "admin":
        has_global = await perms.user_has_permission(db, current_user, "menu.scheduler.read")
        allowed_ids = await perms.allowed_server_ids(db, current_user, "server.scheduler.read")
        if has_global and allowed_ids is not None:
            stmt = stmt.where(
                (SchedulerExecutionLog.server_id.is_(None))
                | (SchedulerExecutionLog.server_id.in_(list(allowed_ids)))
            )
        elif not has_global and allowed_ids is not None:
            stmt = stmt.where(SchedulerExecutionLog.server_id.in_(list(allowed_ids)))
        elif not has_global:
            stmt = stmt.where(SchedulerExecutionLog.server_id.is_not(None))
    rows = (await db.execute(stmt.limit(limit))).scalars().all()
    return list(rows)


@router.get("/profiles/{profile_id}/executions", response_model=List[SchedulerExecutionLogOut])
async def list_profile_execution_logs(
    *,
    profile_id: str,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: List execution history logs recorded for a specific scheduler profile.
    JA: 指定されたスケジュールプロファイルの実行履歴ログ一覧を取得する。
    """
    profile = await _resolve_profile(db, profile_id)
    if profile.server_id:
        await _require_sched_perm(db, current_user, profile.server_id, "server.scheduler.read")
    else:
        await _require_global_perm(db, current_user, "menu.scheduler.read")
    rows = (
        await db.execute(
            select(SchedulerExecutionLog)
            .where(SchedulerExecutionLog.profile_id == profile_id)
            .order_by(SchedulerExecutionLog.started_at.desc(), SchedulerExecutionLog.id.desc())
            .limit(limit)
        )
    ).scalars().all()
    return list(rows)


@router.post("/profiles/{profile_id}/duplicate", response_model=SchedulerProfileOut)
async def duplicate_profile(
    *,
    profile_id: str,
    request: Request,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Clone an existing scheduler profile into a disabled copy in the same target scope.
    JA: 既存のスケジュールプロファイルを同一スコープ内の無効状態コピーとして複製する。
    """
    src = await _resolve_profile(db, profile_id)
    if src.server_id:
        await _require_sched_perm(db, current_user, src.server_id, "server.scheduler.write")
    else:
        if getattr(current_user, "role", "user") != "admin":
            raise HTTPException(403, detail="i18n:api.scheduler.global_admin_only")
    _check_script_task_permission(current_user, src.tasks, src.server_id)
    await _validate_task_permissions(db, current_user, src.tasks, src.server_id)
    clone = SchedulerProfile(
        server_id=src.server_id,
        name=f"{src.name[:120]} (Copy)",
        trigger_type=src.trigger_type,
        trigger_config=src.trigger_config,
        tasks=src.tasks,
        is_enabled=False,
    )
    db.add(clone)
    await db.flush()
    audit_service.record(
        db,
        AuditAction.SCHEDULER_PROFILE_CREATE,
        actor=current_user,
        target=clone.name,
        detail={"profile_id": clone.id, "duplicated_from": src.id},
        request=request,
        server_id=clone.server_id,
    )
    await db.commit()
    await db.refresh(clone)
    sched = getattr(request.app.state, "scheduler", None)
    if sched is not None:
        await sched.reload_from_db()
    return clone


@router.get("/profiles/{profile_id}/export")
async def export_profile(
    *,
    profile_id: str,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Export a portable JSON definition for an existing scheduler profile.
    JA: スケジュールプロファイル設定を再利用可能な JSON 形式でエクスポートする。
    """
    profile = await _resolve_profile(db, profile_id)
    if profile.server_id:
        await _require_sched_perm(db, current_user, profile.server_id, "server.scheduler.read")
    else:
        await _require_global_perm(db, current_user, "menu.scheduler.read")
    return {
        "format_version": 1,
        "name": profile.name,
        "trigger_type": profile.trigger_type,
        "trigger_config": profile.trigger_config,
        "tasks": profile.tasks,
        "is_enabled": bool(profile.is_enabled),
    }


@router.post("/profiles/import", response_model=SchedulerProfileOut)
async def import_profile(
    *,
    payload: SchedulerProfileImportRequest,
    request: Request,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Import a portable scheduler profile JSON definition into server or global scope.
    JA: エクスポート済みスケジュールプロファイル JSON をサーバーまたはグローバルスコープへ取り込む。
    """
    if payload.server_id:
        await _require_sched_perm(db, current_user, payload.server_id, "server.scheduler.write")
    else:
        if getattr(current_user, "role", "user") != "admin":
            raise HTTPException(403, detail="i18n:api.scheduler.global_admin_only")
    _check_script_task_permission(current_user, payload.tasks, payload.server_id)
    _validate_server_scope_boundaries(payload.server_id, payload.trigger_config, payload.tasks)
    await _validate_task_permissions(db, current_user, payload.tasks, payload.server_id)
    normalize_profile_config(payload.trigger_type, payload.trigger_config, payload.server_id)
    parse_tasks_field(payload.tasks, payload.server_id)

    profile = SchedulerProfile(
        server_id=payload.server_id,
        name=payload.name,
        trigger_type=payload.trigger_type,
        trigger_config=payload.trigger_config,
        tasks=payload.tasks,
        is_enabled=payload.is_enabled,
    )
    db.add(profile)
    await db.flush()
    audit_service.record(
        db,
        AuditAction.SCHEDULER_PROFILE_CREATE,
        actor=current_user,
        target=profile.name,
        detail={"profile_id": profile.id, "imported": True},
        request=request,
        server_id=profile.server_id,
    )
    await db.commit()
    await db.refresh(profile)
    sched = getattr(request.app.state, "scheduler", None)
    if sched is not None:
        await sched.reload_from_db()
    return profile


async def _serialize_confirmations(
    db: AsyncSession,
    rows: list[SchedulerConfirmation],
) -> list[SchedulerConfirmationOut]:
    """
    EN: Hydrate confirmation rows with resolved profile and server display names for API output.
    JA: 承認レコードへプロファイル名およびサーバー表示名を付与して API 出力形式へ整形する。
    """
    profile_ids = {r.profile_id for r in rows if r.profile_id}
    server_ids = {r.server_id for r in rows if r.server_id}

    profiles_map: dict[str, str] = {}
    if profile_ids:
        pres = await db.execute(
            select(SchedulerProfile.id, SchedulerProfile.name).where(SchedulerProfile.id.in_(profile_ids))
        )
        profiles_map = {str(pid): str(name) for pid, name in pres.all()}

    servers_map: dict[str, str] = {}
    if server_ids:
        sres = await db.execute(
            select(MinecraftServer.id, MinecraftServer.display_name, MinecraftServer.name).where(
                MinecraftServer.id.in_(server_ids)
            )
        )
        servers_map = {str(sid): str(dname or name) for sid, dname, name in sres.all()}

    out: list[SchedulerConfirmationOut] = []
    for row in rows:
        out.append(
            SchedulerConfirmationOut(
                id=row.id,
                profile_id=row.profile_id,
                profile_name=profiles_map.get(row.profile_id, ""),
                server_id=row.server_id,
                server_name=servers_map.get(row.server_id or "", ""),
                status=row.status,
                requested_at=row.requested_at,
                expires_at=row.expires_at,
                decided_by=row.decided_by or "",
                decided_at=row.decided_at,
            )
        )
    return out


@router.get("/confirmations", response_model=List[SchedulerConfirmationOut])
async def list_confirmations(
    *,
    request: Request,
    server_id: Optional[str] = None,
    status: Optional[str] = None,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: List pending or resolved scheduler confirmation requests within permitted scope.
    JA: 権限範囲内の承認待ちおよび決定済みスケジュール実行承認リクエスト一覧を返す。
    """
    if server_id:
        await _require_sched_perm(db, current_user, server_id, "server.scheduler.read")
    elif getattr(current_user, "role", "user") != "admin":
        await _require_global_perm(db, current_user, "menu.scheduler.read")

    sched = getattr(request.app.state, "scheduler", None)
    if sched is not None and hasattr(sched, "expire_confirmations"):
        await sched.expire_confirmations(db)

    stmt = select(SchedulerConfirmation).order_by(SchedulerConfirmation.requested_at.desc())
    if server_id:
        stmt = stmt.where(SchedulerConfirmation.server_id == server_id)
    if status:
        stmt = stmt.where(SchedulerConfirmation.status == status)
    res = await db.execute(stmt.limit(100))
    rows = list(res.scalars().all())

    if not server_id and getattr(current_user, "role", "user") != "admin":
        permitted: list[SchedulerConfirmation] = []
        for row in rows:
            if row.server_id and await perms.user_has_server_permission(
                db, current_user, "server.scheduler.read", row.server_id
            ):
                permitted.append(row)
        rows = permitted

    return await _serialize_confirmations(db, rows)


async def _load_confirmation_and_authorize(
    db: AsyncSession,
    confirmation_id: str,
    current_user: User,
) -> tuple[SchedulerConfirmation, SchedulerProfile]:
    """
    EN: Fetch confirmation record, verify execution permission, and return paired profile.
    JA: 承認レコードと対象プロファイルを取得し、実行承認権限を検証する。
    """
    res = await db.execute(select(SchedulerConfirmation).where(SchedulerConfirmation.id == confirmation_id))
    conf = res.scalar_one_or_none()
    if not conf:
        raise HTTPException(404, detail="i18n:api.scheduler.confirmation_not_found")
    profile = await _resolve_profile(db, conf.profile_id)
    scope_server = conf.server_id or profile.server_id
    if scope_server:
        await _require_sched_perm(db, current_user, scope_server, "server.scheduler.execute")
    else:
        if getattr(current_user, "role", "user") != "admin":
            raise HTTPException(403, detail="i18n:api.scheduler.global_admin_only")
    _check_script_task_permission(current_user, profile.tasks, scope_server)
    return conf, profile


@router.post("/confirmations/{confirmation_id}/approve", response_model=SchedulerConfirmationOut)
async def approve_confirmation(
    *,
    confirmation_id: str,
    request: Request,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Approve a pending scheduler confirmation request and immediately dispatch the profile execution.
    JA: 承認待ちのスケジュール実行リクエストを承認し、対象プロファイルのタスクを即時実行する。
    """
    conf, profile = await _load_confirmation_and_authorize(db, confirmation_id, current_user)
    sched = getattr(request.app.state, "scheduler", None)
    if sched is None or not hasattr(sched, "approve_confirmation"):
        raise HTTPException(503, detail="i18n:api.scheduler.unavailable")

    ok, updated, reason = await sched.approve_confirmation(
        db,
        confirmation_id,
        decided_by=current_user.username,
    )
    if not ok:
        status_code = 409 if reason in ("already_decided", "expired") else 404
        raise HTTPException(status_code, detail=f"i18n:api.scheduler.confirmation_{reason}")

    audit_service.record(
        db,
        action="scheduler_confirmation_approve",
        actor=current_user,
        target=profile.name,
        server_id=conf.server_id or profile.server_id,
        detail={"confirmation_id": conf.id, "profile_id": profile.id},
        request=request,
    )
    await db.commit()
    return (await _serialize_confirmations(db, [updated]))[0]


@router.post("/confirmations/{confirmation_id}/reject", response_model=SchedulerConfirmationOut)
async def reject_confirmation(
    *,
    confirmation_id: str,
    request: Request,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Reject a pending scheduler confirmation request without executing profile tasks.
    JA: 承認待ちのスケジュール実行リクエストを拒否し、プロファイルタスクを実行せずに終了する。
    """
    conf, profile = await _load_confirmation_and_authorize(db, confirmation_id, current_user)
    sched = getattr(request.app.state, "scheduler", None)
    if sched is None or not hasattr(sched, "reject_confirmation"):
        raise HTTPException(503, detail="i18n:api.scheduler.unavailable")

    ok, updated, reason = await sched.reject_confirmation(
        db,
        confirmation_id,
        decided_by=current_user.username,
    )
    if not ok:
        status_code = 409 if reason in ("already_decided", "expired") else 404
        raise HTTPException(status_code, detail=f"i18n:api.scheduler.confirmation_{reason}")

    audit_service.record(
        db,
        action="scheduler_confirmation_reject",
        actor=current_user,
        target=profile.name,
        server_id=conf.server_id or profile.server_id,
        detail={"confirmation_id": conf.id, "profile_id": profile.id},
        request=request,
    )
    await db.commit()
    return (await _serialize_confirmations(db, [updated]))[0]


# -----------------------------------------------------------
# EN: Definitions and preview endpoints
# JA: 定義情報およびプレビューエンドポイント
# -----------------------------------------------------------


@router.get("/definitions")
async def get_scheduler_definitions(
    *,
    current_user: Annotated[User, Depends(_require_any_scheduler_access)],
) -> dict[str, Any]:
    """
    EN: Return metadata definitions for categories, conditions, comparison operators, and cron presets.
    JA: カテゴリ、条件、比較演算子、および Cron プリセット等のメタデータ定義を返す。
    """
    base = get_definitions()
    base["task_categories"] = get_task_categories()
    base["tasks"] = get_all_tasks()
    base["task_default_meta"] = dict(TASK_DEFAULT_META)
    # EN: Attach Discord notification template definitions.
    # JA: Discord 送信テンプレート定義を結合する。
    base["discord_templates"] = list(DISCORD_TEMPLATES)
    return base


@router.post("/cron/preview")
async def preview_cron(
    *,
    payload: SchedulerCronPreviewRequest,
    db: DbSession,
    # EN: Cron preview allows menu.scheduler.read or server-scoped scheduler users.
    # JA: Cron プレビューには menu.scheduler.read またはサーバー単位スケジュール権限を許可する。
    current_user: Annotated[User, Depends(_require_any_scheduler_access)],
) -> dict[str, Any]:
    """
    EN: Validate cron expression, returning human-readable description and upcoming run timestamps.
    JA: Cron 式を検証し、自然文による説明および次回実行予定時刻一覧を返す。
    """
    from services.scheduler_engine.tz_utils import get_app_timezone

    if payload.fields:
        cron5, seconds, year = build_cron_from_fields(payload.fields)
    else:
        cron5 = (payload.cron or "0 3 * * *").strip()
        seconds = payload.seconds or "0"
        year = payload.year or "*"
    ok, reason = validate_cron(cron5)
    tz_resolved = (payload.timezone or "").strip() or await get_app_timezone(db)
    schedule = ScheduleSpec(
        kind="cron",
        cron=cron5,
        seconds=str(seconds),
        year=str(year),
        timezone=tz_resolved,
    )
    description = describe_schedule(schedule)
    next_runs = next_runs_for_schedule(schedule.to_dict(), count=payload.count or 5) if ok else []
    return {
        "valid": ok,
        "reason": reason,
        "cron": cron5,
        "seconds": seconds,
        "year": year,
        "fields": parse_cron_to_fields(cron5, seconds=str(seconds), year=str(year)),
        "description": description,
        "next_runs": next_runs,
    }


@router.post("/preview")
async def preview_profile(
    *,
    payload: SchedulerProfilePreviewRequest,
    db: DbSession,
    # EN: Profile preview allows menu.scheduler.read or server-scoped scheduler users.
    # JA: プロファイルプレビューには menu.scheduler.read またはサーバー単位スケジュール権限を許可する。
    current_user: Annotated[User, Depends(_require_any_scheduler_access)],
) -> dict[str, Any]:
    """
    EN: Return human-readable summary and upcoming run timestamps for profile trigger configuration.
    JA: プロファイルのトリガー設定に対する自然文サマリーおよび次回実行予定時刻一覧を返す。
    """
    from services.scheduler_engine.tz_utils import get_app_timezone

    normalized = normalize_profile_config(
        payload.trigger_type or "composite",
        payload.trigger_config or "{}",
        payload.server_id,
    )
    if not (normalized.schedule.timezone or "").strip():
        normalized.schedule.timezone = await get_app_timezone(db)
    schedule_desc = describe_schedule(normalized.schedule)
    cond_desc = describe_conditions(normalized.conditions)
    exec_desc = describe_execution_control(normalized.execution)
    next_runs = next_runs_for_schedule(normalized.schedule.to_dict(), count=payload.count or 5)
    return {
        "schedule": schedule_desc,
        "conditions": cond_desc,
        "execution": exec_desc,
        "targets": normalized.targets.to_dict(),
        "next_runs": next_runs,
    }


@router.post("/events")
async def push_external_event(
    *,
    payload: SchedulerExternalEvent,
    db: DbSession,
    current_user: CurrentUser,
) -> dict[str, Any]:
    """
    EN: Ingest external event into scheduler condition evaluation engine after write permission verification.
    JA: 書き込み権限を検証した上で外部イベントをスケジューラ条件評価エンジンへ取り込む。
    """
    if payload.server_id:
        await _require_sched_perm(db, current_user, payload.server_id, "server.scheduler.write")
    elif getattr(current_user, "role", "user") != "admin":
        raise HTTPException(403, detail="i18n:api.scheduler.global_admin_only")
    tracker = SchedulerStateTracker.instance()
    tracker.push_external_event(payload.model_dump())
    return {"accepted": True}
