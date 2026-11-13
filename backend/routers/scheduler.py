"""
EN: Scheduler API router providing schedule profiles CRUD, definitions, previews, and manual triggers.
JA: スケジュールプロファイルのCRUD、定義情報、プレビュー、および手動実行トリガーを提供するスケジューラルーター。
"""

from __future__ import annotations

from typing import Annotated, Any, List, Optional

from core.dependencies import CurrentUser, DbSession
from core.security import require_permission
from fastapi import APIRouter, Depends, HTTPException, Request
from models import SchedulerProfile, User
from schemas import (
    SchedulerCronPreviewRequest,
    SchedulerExternalEvent,
    SchedulerProfileCreate,
    SchedulerProfileOut,
    SchedulerProfilePreviewRequest,
)
from services import permission_service as perms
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
    profile = SchedulerProfile(**payload.model_dump(), server_id=server_id)
    db.add(profile)
    await db.commit()
    await db.refresh(profile)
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
    for k, v in payload.model_dump().items():
        setattr(profile, k, v)
    await db.commit()
    await db.refresh(profile)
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
    await db.delete(profile)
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
    await request.app.state.scheduler.run_now(profile_id)
    return {"message": "queued"}


# -----------------------------------------------------------
# EN: Definitions and preview endpoints
# JA: 定義情報およびプレビューエンドポイント
# -----------------------------------------------------------


@router.get("/definitions")
async def get_scheduler_definitions(
    *,
    current_user: Annotated[User, Depends(require_permission("menu.scheduler.read"))],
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
    # EN: Cron preview requires menu.scheduler.read permission.
    # JA: Cron プレビューには menu.scheduler.read 権限を要求する。
    current_user: Annotated[User, Depends(require_permission("menu.scheduler.read"))],
) -> dict[str, Any]:
    """
    EN: Validate cron expression, returning human-readable description and upcoming run timestamps.
    JA: Cron 式を検証し、自然文による説明および次回実行予定時刻一覧を返す。
    """
    if payload.fields:
        cron5, seconds, year = build_cron_from_fields(payload.fields)
    else:
        cron5 = (payload.cron or "0 3 * * *").strip()
        seconds = payload.seconds or "0"
        year = payload.year or "*"
    ok, reason = validate_cron(cron5)
    schedule = ScheduleSpec(
        kind="cron",
        cron=cron5,
        seconds=str(seconds),
        year=str(year),
        timezone=payload.timezone or "",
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
    # EN: Profile preview requires menu.scheduler.read permission.
    # JA: プロファイルプレビューには menu.scheduler.read 権限を要求する。
    current_user: Annotated[User, Depends(require_permission("menu.scheduler.read"))],
) -> dict[str, Any]:
    """
    EN: Return human-readable summary and upcoming run timestamps for profile trigger configuration.
    JA: プロファイルのトリガー設定に対する自然文サマリーおよび次回実行予定時刻一覧を返す。
    """
    normalized = normalize_profile_config(
        payload.trigger_type or "composite",
        payload.trigger_config or "{}",
        payload.server_id,
    )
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
    # EN: Ingesting external events requires menu.scheduler.read permission.
    # JA: 外部イベント受信には menu.scheduler.read 権限を要求する。
    current_user: Annotated[User, Depends(require_permission("menu.scheduler.read"))],
) -> dict[str, Any]:
    """
    EN: Ingest external event into scheduler condition evaluation engine.
    JA: 外部イベントをスケジューラ条件評価エンジンへ取り込む。
    """
    tracker = SchedulerStateTracker.instance()
    tracker.push_external_event(payload.model_dump())
    return {"accepted": True}
