"""
スケジューラサービス本体 (新エンジン版)。

旧版 (cron / resource の 2 トリガーのみ) を新スケジューラエンジンに統合。
- composite (新形式) の trigger_config から ScheduleSpec / Conditions / ExecutionControl を復元
- APScheduler の CronTrigger / IntervalTrigger / DateTrigger に変換して登録
- 発火時に conditions / execution を評価して、満たさない場合は実行を抑制

詳細なタスク実行ロジックは scheduler_engine/task_executor.py に分離。

[Fix ②] delay_seconds / jitter_seconds の意味を UI 文言と整合させる:
   - delay_seconds : 発火 (= スケジュール時刻) から実際の実行開始までの固定遅延 (秒)
   - jitter_seconds: その後さらに 0〜N 秒の範囲でランダムに後ろ倒しする揺らぎ (秒)
   interval kind の場合、jitter_seconds は IntervalTrigger.jitter にも渡しているが、
   APScheduler 自身の jitter と _execute_profile 側の sleep の二重適用にならないよう、
   _execute_profile では interval kind の jitter sleep をスキップする。
"""
from __future__ import annotations

import asyncio
import json
import logging
import random
from datetime import datetime, timezone
from typing import Any, Optional

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.date import DateTrigger

from services.notification_service import NotificationService
from services.scheduler_engine import (
    SchedulerStateTracker,
    evaluate_conditions,
    normalize_profile_config,
)
from services.scheduler_engine.runtime_resolver import (
    build_runtime_state,
    resolve_target_servers,
)
from services.scheduler_engine.task_executor import run_profile_tasks

logger = logging.getLogger(__name__)


class SchedulerService:
    def __init__(self) -> None:
        self.scheduler = AsyncIOScheduler()
        self._resource_monitor_task: Optional[asyncio.Task[Any]] = None
        self._running = False
        self.tracker = SchedulerStateTracker.instance()

    # ------------------------------------------------------------------ lifecycle

    def start(self) -> None:
        self.scheduler.start()
        self._running = True
        self._resource_monitor_task = asyncio.create_task(self._monitor_resources())
        logger.info("Scheduler started")

    def stop(self) -> None:
        self._running = False
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)
        if self._resource_monitor_task:
            self._resource_monitor_task.cancel()

    # ------------------------------------------------------------------ reload

    async def reload_from_db(self) -> None:
        self.scheduler.remove_all_jobs()
        try:
            from database import AsyncSessionLocal
            from models import SchedulerProfile
            from sqlalchemy import select

            async with AsyncSessionLocal() as db:
                result = await db.execute(
                    select(SchedulerProfile).where(SchedulerProfile.is_enabled == True)  # noqa: E712
                )
                profiles = result.scalars().all()
                for p in profiles:
                    self._register_profile(p)
            logger.info("Scheduler: reloaded %d job(s) from DB", len(profiles))
        except Exception as exc:  # noqa: BLE001
            logger.error("Scheduler reload_from_db error: %s", exc)

    def _register_profile(self, profile: Any) -> None:
        try:
            normalized = normalize_profile_config(profile.trigger_type, profile.trigger_config, profile.server_id)
            schedule = normalized.schedule
            if schedule.kind == "manual":
                logger.info("Profile %s is manual — no APScheduler job registered", profile.id)
                return
            trigger = self._build_trigger(schedule)
            if trigger is None:
                return
            self.scheduler.add_job(
                self._execute_profile,
                trigger=trigger,
                id=profile.id,
                replace_existing=True,
                args=[profile.id],
                misfire_grace_time=120,
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to schedule profile %s: %s", profile.id, exc)

    def _build_trigger(self, schedule: Any) -> Any:
        if schedule.kind == "cron":
            cron_parts = (schedule.cron or "0 3 * * *").split()
            if len(cron_parts) < 5:
                cron_parts = ["0", "3", "*", "*", "*"]
            kwargs: dict[str, Any] = {
                "minute": cron_parts[0],
                "hour": cron_parts[1],
                "day": cron_parts[2],
                "month": cron_parts[3],
                "day_of_week": cron_parts[4],
            }
            if schedule.seconds and schedule.seconds != "0":
                kwargs["second"] = schedule.seconds
            if schedule.year and schedule.year != "*":
                kwargs["year"] = schedule.year
            if schedule.timezone:
                kwargs["timezone"] = schedule.timezone
            return CronTrigger(**kwargs)
        if schedule.kind == "interval":
            seconds = max(1, int(schedule.interval_seconds or 60))
            # interval kind の jitter は APScheduler 側の機能で吸収する。
            # _execute_profile 側では二重適用を避けるためスキップする。
            return IntervalTrigger(seconds=seconds, jitter=schedule.jitter_seconds or None)
        if schedule.kind == "once":
            try:
                run_date = datetime.fromisoformat((schedule.run_at or "").replace("Z", "+00:00"))
                return DateTrigger(run_date=run_date)
            except Exception:
                return None
        return None

    # ------------------------------------------------------------------ legacy resource monitor

    async def _monitor_resources(self) -> None:
        while self._running:
            try:
                from database import AsyncSessionLocal
                from models import SchedulerProfile
                from sqlalchemy import select

                async with AsyncSessionLocal() as db:
                    result = await db.execute(
                        select(SchedulerProfile).where(SchedulerProfile.is_enabled == True)  # noqa: E712
                    )
                    profiles = result.scalars().all()
                    for profile in profiles:
                        if profile.trigger_type == "resource":
                            await self._check_legacy_resource(profile)
            except Exception as exc:  # noqa: BLE001
                logger.error("Resource monitor error: %s", exc)
            await asyncio.sleep(10)

    async def _check_legacy_resource(self, profile: Any) -> None:
        try:
            cfg = json.loads(profile.trigger_config or "{}")
        except Exception:
            return
        target_server = profile.server_id or cfg.get("target_server")
        if not target_server:
            return
        runtime = build_runtime_state(target_server)
        metrics = runtime.get("metrics") or {}
        cpu = metrics.get("mc_cpu_percent", 0)
        ram = metrics.get("mc_memory_mb", 0)
        threshold = cfg.get("threshold", 100)
        condition_met = (
            (cfg.get("metric") == "cpu" and cpu >= threshold)
            or (cfg.get("metric") == "ram" and ram >= threshold)
        )
        if not condition_met:
            return
        if self.tracker.cooldown_active(profile.id, 300):
            return
        asyncio.create_task(self._execute_profile(profile.id))

    # ------------------------------------------------------------------ execute

    async def _execute_profile(self, profile_id: str) -> None:
        from database import AsyncSessionLocal
        from models import SchedulerProfile, MinecraftServer
        from sqlalchemy import select, update

        async with AsyncSessionLocal() as db:
            result = await db.execute(select(SchedulerProfile).where(SchedulerProfile.id == profile_id))
            profile = result.scalar_one_or_none()
            if not profile:
                return

            normalized = normalize_profile_config(profile.trigger_type, profile.trigger_config, profile.server_id)

            # [Fix ②] スケジュール時刻からの遅延 (delay_seconds) と
            #         そのあとに加わるランダム揺らぎ (jitter_seconds) を順に適用する。
            #         interval kind の jitter は APScheduler 側で吸収済みなのでスキップ。
            if normalized.schedule.delay_seconds and normalized.schedule.delay_seconds > 0:
                await asyncio.sleep(int(normalized.schedule.delay_seconds))
            if (
                normalized.schedule.jitter_seconds
                and normalized.schedule.jitter_seconds > 0
                and normalized.schedule.kind != "interval"
            ):
                await asyncio.sleep(random.uniform(0, normalized.schedule.jitter_seconds))

            srv_result = await db.execute(select(MinecraftServer))
            all_servers = srv_result.scalars().all()
            target_ids = resolve_target_servers(
                normalized.targets.to_dict(), profile.server_id, all_servers
            ) or [None]

            suppressed = await self._check_global_execution(profile, normalized.execution)
            if suppressed:
                await self._record_suppression(profile, suppressed)
                return

            for server_id in target_ids:
                runtime = build_runtime_state(server_id)
                reasons: list[str] = []
                ok = evaluate_conditions(normalized.conditions, runtime, self.tracker, reasons)
                if not ok:
                    logger.info(
                        "Profile %s skipped on server=%s reasons=%s", profile.id, server_id, reasons
                    )
                    await self._record_suppression(
                        profile, "conditions_not_met", server_id=server_id, reasons=reasons
                    )
                    continue
                blocked = self._check_per_server_execution(normalized.execution, runtime)
                if blocked:
                    await self._record_suppression(profile, blocked, server_id=server_id)
                    continue
                await run_profile_tasks(db, profile, server_id)
                self.tracker.mark_run(profile.id)

            if normalized.execution.exclusive_group:
                self.tracker.release_exclusive(normalized.execution.exclusive_group, profile.id)

            await db.execute(
                update(SchedulerProfile)
                .where(SchedulerProfile.id == profile_id)
                .values(last_run=datetime.now(timezone.utc))
            )
            await db.commit()

    # --- 抑制チェック -----------------------------------------------------

    async def _check_global_execution(self, profile: Any, exec_ctl: Any) -> Optional[str]:
        if exec_ctl.exclusive_group:
            if not self.tracker.acquire_exclusive(exec_ctl.exclusive_group, profile.id):
                return "exclusive_group_busy"
        if exec_ctl.max_runs_per_period > 0 and exec_ctl.period_seconds > 0:
            count = self.tracker.runs_within(profile.id, exec_ctl.period_seconds)
            if count >= exec_ctl.max_runs_per_period:
                return "max_runs_reached"
        if exec_ctl.require_confirmation or exec_ctl.require_user_approval:
            return "awaiting_confirmation"
        return None

    def _check_per_server_execution(self, exec_ctl: Any, runtime: dict) -> Optional[str]:
        metrics = runtime.get("metrics") or {}
        status = metrics.get("server_status") or "stopped"
        player_count = int(metrics.get("player_count") or 0)
        if exec_ctl.only_when_running and status != "running":
            return "skip_not_running"
        if exec_ctl.only_when_stopped and status != "stopped":
            return "skip_not_stopped"
        if exec_ctl.only_when_empty and player_count > 0:
            return "skip_not_empty"
        if exec_ctl.only_when_idle and metrics.get("host_idle") is not True:
            if player_count > 0:
                return "skip_not_idle"
        if exec_ctl.only_when_healthy and status != "running":
            return "skip_not_healthy"
        if exec_ctl.only_when_unhealthy and status in ("running", "stopped"):
            return "skip_not_unhealthy"
        return None

    async def _record_suppression(
        self,
        profile: Any,
        reason: str,
        server_id: Optional[str] = None,
        reasons: Optional[list[str]] = None,
    ) -> None:
        try:
            from database import AsyncSessionLocal

            detail = json.dumps(
                {"suppressed": reason, "evaluation_notes": reasons or []}, ensure_ascii=False
            )
            async with AsyncSessionLocal() as db:
                await NotificationService.create(
                    db,
                    type="schedule_suppressed",
                    title=f"Schedule suppressed: {profile.name}",
                    message=reason,
                    detail=detail,
                    server_id=server_id or profile.server_id,
                )
        except Exception as exc:  # noqa: BLE001
            logger.warning("record_suppression failed: %s", exc)

    async def run_now(self, profile_id: str) -> None:
        await self._execute_profile(profile_id)
