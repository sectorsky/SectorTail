# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Scheduler task handler for dynamic profile state management (enabling, disabling, and triggers).
JA: プロファイル状態の動的管理（有効化、無効化、即時発火）を実行するスケジューラタスクハンドラ。
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from models import SchedulerProfile
from sqlalchemy import select, update

from .task_handlers import TaskExecContext, TaskExecResult, register

logger = logging.getLogger(__name__)


async def _reload_scheduler_safely() -> None:
    """app.state.scheduler.reload_from_db() を best-effort で呼び出す。

    スケジューラ実行コンテキストには FastAPI Request が無いため、以下の
    順序で SchedulerService にアクセスを試みる:

      1. main.app.state.scheduler  (通常経路)
      2. services.scheduler_service のシングルトンホルダー (テスト経路)

    どちらも取れなければ、DB の is_enabled は既に反映済みなので黙って成功
    扱いとする (次回の reload 機会で APScheduler 側も正常化される)。
    """
    scheduler = None
    # 1) main.app.state 経由
    try:
        from main import app  # type: ignore

        scheduler = getattr(app.state, "scheduler", None)
    except Exception as exc:  # noqa: BLE001
        logger.debug("scheduler reload: main.app not importable (non-fatal): %s", exc)

    # 2) フォールバック: scheduler_service モジュールに shared instance が保持されている場合
    if scheduler is None:
        try:
            from services import scheduler_service as sched_mod

            scheduler = getattr(sched_mod, "_GLOBAL_SCHEDULER_REF", None)
        except Exception as exc:  # noqa: BLE001
            logger.debug("scheduler reload: services.scheduler_service no shared ref (%s)", exc)

    if scheduler and hasattr(scheduler, "reload_from_db"):
        try:
            await scheduler.reload_from_db()
        except Exception as exc:  # noqa: BLE001
            logger.debug("scheduler reload_from_db failed (non-fatal): %s", exc)


async def _set_enabled(
    db: Any,
    target_profile_id: str,
    value: bool,
) -> tuple[bool, Optional[SchedulerProfile], str]:
    """
    EN: Update is_enabled state of a target scheduler profile.
    JA: 対象スケジューラプロファイルのis_enabled状態を更新する。
    """
    if not target_profile_id:
        return False, None, "target_profile_id_required"
    res = await db.execute(select(SchedulerProfile).where(SchedulerProfile.id == target_profile_id))
    target = res.scalar_one_or_none()
    if not target:
        return False, None, "target_profile_not_found"

    # 既に同じ値ならノーオペレーション (成功扱い)
    if bool(target.is_enabled) == value:
        return True, target, "noop_already_same_state"

    await db.execute(update(SchedulerProfile).where(SchedulerProfile.id == target_profile_id).values(is_enabled=value))
    await db.commit()
    return True, target, "updated"


@register("schedule_enable")
async def _h_schedule_enable(ctx: TaskExecContext) -> TaskExecResult:
    target_id = str(ctx.params.get("target_profile_id") or "").strip()
    self_id = getattr(ctx.profile, "id", None)
    is_self = bool(self_id and target_id == self_id)

    if is_self:
        # 自分自身を有効化: 既に動作中なので no-op の成功扱い
        return TaskExecResult(
            ok=True,
            skipped=True,
            message="schedule_enable_self_noop",
            detail={"target_profile_id": target_id, "self": True},
        )

    ok, target, msg = await _set_enabled(ctx.db, target_id, True)
    if not ok:
        return TaskExecResult(ok=False, message=msg, detail={"target_profile_id": target_id})

    await _reload_scheduler_safely()
    return TaskExecResult(
        ok=True,
        message="schedule_enabled",
        detail={
            "target_profile_id": target_id,
            "target_profile_name": getattr(target, "name", ""),
            "state": "enabled",
            "result": msg,
        },
    )


@register("schedule_disable")
async def _h_schedule_disable(ctx: TaskExecContext) -> TaskExecResult:
    target_id = str(ctx.params.get("target_profile_id") or "").strip()
    self_id = getattr(ctx.profile, "id", None)
    is_self = bool(self_id and target_id == self_id)

    ok, target, msg = await _set_enabled(ctx.db, target_id, False)
    if not ok:
        return TaskExecResult(ok=False, message=msg, detail={"target_profile_id": target_id, "self": is_self})

    # 自分自身の無効化を許容: 現在実行中の本タスク列は完走し、
    # 次回発火が APScheduler から取り除かれる。
    await _reload_scheduler_safely()
    return TaskExecResult(
        ok=True,
        message="schedule_disabled_self" if is_self else "schedule_disabled",
        detail={
            "target_profile_id": target_id,
            "target_profile_name": getattr(target, "name", ""),
            "state": "disabled",
            "self": is_self,
            "note": "applies_to_next_runs_only" if is_self else "applied",
            "result": msg,
        },
    )
