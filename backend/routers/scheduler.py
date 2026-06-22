"""
スケジューラ API ルーター。

旧 (cron / resource) 互換に加えて、新スケジューラエンジン用の
プレビュー / 定義データ取得 / 手動実行 / 外部イベント受信 API を追加する。

[第1回拡張]
  ・/definitions のレスポンスにタスク分類 / タスク定義一覧 / タスク共通メタ
    のデフォルトを含める。フロントの分類プルダウン → タスクプルダウン →
    動的フォームは、このレスポンスだけを参照して描画される。
  ・既存の条件側 definitions は構造を維持。`tasks`, `task_categories`,
    `task_default_meta` を追加するだけの後方互換ある拡張。
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Any, List, Optional

from database import get_db
from models import SchedulerProfile
from schemas import (
    SchedulerProfileCreate,
    SchedulerProfileOut,
    SchedulerCronPreviewRequest,
    SchedulerProfilePreviewRequest,
    SchedulerExternalEvent,
)
from core.security import get_current_user
from services.scheduler_engine import (
    validate_cron,
    next_runs_for_schedule,
    parse_cron_to_fields,
    build_cron_from_fields,
    describe_schedule,
    describe_conditions,
    describe_execution_control,
    normalize_profile_config,
)
from services.scheduler_engine.definitions import get_definitions
from services.scheduler_engine.state_tracker import SchedulerStateTracker
from services.scheduler_engine.models import ScheduleSpec
from services.scheduler_engine.task_definitions import (
    get_task_categories,
    get_all_tasks,
)
from services.scheduler_engine.task_normalize import DEFAULT_META as TASK_DEFAULT_META
# [第3回追加] Discord 送信テンプレート定義 (フロントが選択肢を描画するために参照)
from services.scheduler_engine.discord_templates import DISCORD_TEMPLATES

router = APIRouter()


# ----------------------------------------------------------- profiles CRUD

@router.get("/profiles", response_model=List[SchedulerProfileOut])
async def list_profiles(
    server_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    stmt = select(SchedulerProfile)
    if server_id:
        stmt = stmt.where(SchedulerProfile.server_id == server_id)
    else:
        stmt = stmt.where(SchedulerProfile.server_id == None)  # noqa: E711
    result = await db.execute(stmt.order_by(SchedulerProfile.created_at.desc()))
    return result.scalars().all()


@router.post("/profiles", response_model=SchedulerProfileOut)
async def create_profile(
    payload: SchedulerProfileCreate,
    request: Request,
    server_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    profile = SchedulerProfile(**payload.model_dump(), server_id=server_id)
    db.add(profile)
    await db.commit()
    await db.refresh(profile)
    await request.app.state.scheduler.reload_from_db()
    return profile


@router.patch("/profiles/{profile_id}", response_model=SchedulerProfileOut)
async def update_profile(
    profile_id: str,
    payload: SchedulerProfileCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    result = await db.execute(select(SchedulerProfile).where(SchedulerProfile.id == profile_id))
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(404)
    for k, v in payload.model_dump().items():
        setattr(profile, k, v)
    await db.commit()
    await db.refresh(profile)
    await request.app.state.scheduler.reload_from_db()
    return profile


@router.delete("/profiles/{profile_id}")
async def delete_profile(
    profile_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    result = await db.execute(select(SchedulerProfile).where(SchedulerProfile.id == profile_id))
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(404)
    await db.delete(profile)
    await db.commit()
    await request.app.state.scheduler.reload_from_db()
    return {"message": "Deleted"}


@router.patch("/profiles/{profile_id}/toggle")
async def toggle_profile(
    profile_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    result = await db.execute(select(SchedulerProfile).where(SchedulerProfile.id == profile_id))
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(404)
    profile.is_enabled = not profile.is_enabled
    await db.commit()
    await request.app.state.scheduler.reload_from_db()
    return {"is_enabled": profile.is_enabled}


@router.post("/profiles/{profile_id}/run-now")
async def run_now(
    profile_id: str,
    request: Request,
    current_user=Depends(get_current_user),
):
    """手動実行 (テスト用)。条件評価をスキップせず、通常の発火経路を辿る。"""
    await request.app.state.scheduler.run_now(profile_id)
    return {"message": "queued"}


# ----------------------------------------------------------- new APIs

@router.get("/definitions")
async def get_scheduler_definitions(current_user=Depends(get_current_user)) -> dict[str, Any]:
    """カテゴリ / 条件 / 比較演算子 / Cron プリセット等の定義データ。

    [第1回拡張]
      tasks            : タスク分類別の定義一覧 (新タスクタブの分類→種別→動的フォーム)
      task_categories  : タスク分類一覧 (UI のプルダウン順)
      task_default_meta: 共通メタの初期値 (enabled / continue_on_failure / 再試行等)
    """
    base = get_definitions()
    base["task_categories"] = get_task_categories()
    base["tasks"] = get_all_tasks()
    base["task_default_meta"] = dict(TASK_DEFAULT_META)
    # [第3回追加] Discord 送信テンプレート定義
    base["discord_templates"] = list(DISCORD_TEMPLATES)
    return base


@router.post("/cron/preview")
async def preview_cron(
    payload: SchedulerCronPreviewRequest,
    current_user=Depends(get_current_user),
) -> dict[str, Any]:
    """Cron 式の検証 + 自然文 + 次回実行予定を返す。

    payload.cron / payload.fields どちらかから組み立てる。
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
    payload: SchedulerProfilePreviewRequest,
    current_user=Depends(get_current_user),
) -> dict[str, Any]:
    """profile (新形式 trigger_config) の自然文サマリ + 次回実行予定を返す。"""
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
    payload: SchedulerExternalEvent,
    current_user=Depends(get_current_user),
) -> dict[str, Any]:
    """外部イベント (webhook 等) をスケジューラ評価エンジンへ通知する。"""
    tracker = SchedulerStateTracker.instance()
    tracker.push_external_event(payload.model_dump())
    return {"accepted": True}
