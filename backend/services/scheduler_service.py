"""
スケジューラサービス本体 (新エンジン版)。

- composite (新形式) の trigger_config から ScheduleSpec / Conditions / ExecutionControl を復元
- APScheduler の CronTrigger / IntervalTrigger / DateTrigger に変換して登録
- 発火時に conditions / execution を評価して、満たさない場合は実行を抑制

詳細なタスク実行ロジックは scheduler_engine/task_executor.py に分離。

[今回修正]
  ・ExecutionControl の整理に伴い、削除フィールド (only_when_idle /
    require_user_approval / skip_when_maintenance) のチェックを除去。
  ・include_tags / exclude_tags を「対象サーバーのタグでフィルタ」する
    実評価として実装 (これまで UI 上だけで実装が無かった)。
  ・状態遷移の橋渡し / server_tag フィルタは server_status_bridge.py に、
    旧 resource プロファイル監視は legacy_resource_monitor.py に分離。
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
    scan_logs_and_record,
)
from services.scheduler_engine.legacy_resource_monitor import monitor_legacy_resource_profiles
from services.scheduler_engine.runtime_resolver import (
    build_runtime_state,
    resolve_target_servers,
)
from services.scheduler_engine.server_status_bridge import (
    check_server_tag_filter,
    emit_server_status_change,
)
from services.scheduler_engine.task_executor import run_profile_tasks

# [Termux修正] タイムゾーン解決の共通ヘルパー。
# Android (Termux) にはシステム tzdata が無く ZoneInfo が常に失敗するため、
# pytz (tzdata 内蔵) → UTC の順でフォールバックする。
# Windows / Ubuntu では従来どおり zoneinfo が解決されるため挙動は不変。
from services.scheduler_engine.timezone_resolver import resolve_tz

logger = logging.getLogger(__name__)

# [修正] schedule_enable / schedule_disable タスクハンドラが FastAPI Request
# 不在の状態でも reload_from_db を使えるように、シングルトン参照を提供する。
# main.py が app.state.scheduler を作る際に同時にここにも出しておくと、
# scheduler_engine.task_handler_schedule が safe に取り出せる。
_GLOBAL_SCHEDULER_REF: Optional["SchedulerService"] = None


class SchedulerService:
    def __init__(self) -> None:
        # [Termux修正] AsyncIOScheduler() の既定引数は内部で
        # tzlocal.get_localzone() を呼ぶ。Android/Termux では /etc/localtime が
        # 無いため zoneinfo.ZoneInfo("Asia/Tokyo") 等の解決に進み、
        # tzdata 不在のまま ZoneInfoNotFoundError で起動失敗していた。
        # 既定生成を試み、失敗した場合のみ timezone=UTC を明示して生成する
        # (UTC の解決には tzdata が不要。apscheduler 内部の fixed-offset
        # 実装で動作する)。Windows / Ubuntu では従来どおりローカル TZ が
        # 使われるため互換性は完全に維持される。
        try:
            self.scheduler = AsyncIOScheduler()
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Could not resolve local timezone (%s). "
                "Starting APScheduler with timezone=UTC instead.",
                exc,
            )
            self.scheduler = AsyncIOScheduler(timezone=resolve_tz("UTC"))
        self._resource_monitor_task: Optional[asyncio.Task[Any]] = None
        self._log_scanner_task: Optional[asyncio.Task[Any]] = None
        self._running = False
        self.tracker = SchedulerStateTracker.instance()
        self._run_history_status: dict[str, dict[str, Any]] = {}
        self._last_server_status: dict[str, str] = {}
        # モジュールグローバル参照を更新 (最後に作られたインスタンスを指す)
        global _GLOBAL_SCHEDULER_REF
        _GLOBAL_SCHEDULER_REF = self

    # ------------------------------------------------------------------ lifecycle

    def start(self) -> None:
        self.scheduler.start()
        self._running = True
        self._resource_monitor_task = asyncio.create_task(
            monitor_legacy_resource_profiles(
                lambda: self._running, self.tracker, self._execute_profile
            )
        )
        self._log_scanner_task = asyncio.create_task(self._scan_logs_loop())
        self.tracker.record_event("", "host.host_started")
        self.tracker.record_event("", "manual.system_started")
        logger.info("Scheduler started")

    def stop(self) -> None:
        self._running = False
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)
        for task in (self._resource_monitor_task, self._log_scanner_task):
            if task:
                task.cancel()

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
                # [Termux修正] cron トリガー側にタイムゾーン指定がある場合、
                # 文字列のまま渡すと CronTrigger 内部で zoneinfo 解決され、
                # tzdata の無い Termux で同様に失敗する。
                # resolve_tz() で pytz/UTC フォールバック付きの tzinfo に
                # 変換してから渡す。Windows / Ubuntu では従来どおり
                # zoneinfo が返るため挙動は不変。
                kwargs["timezone"] = resolve_tz(schedule.timezone)
            return CronTrigger(**kwargs)
        if schedule.kind == "interval":
            seconds = max(1, int(schedule.interval_seconds or 60))
            return IntervalTrigger(seconds=seconds, jitter=schedule.jitter_seconds or None)
        if schedule.kind == "once":
            try:
                run_date = datetime.fromisoformat((schedule.run_at or "").replace("Z", "+00:00"))
                return DateTrigger(run_date=run_date)
            except Exception:
                return None
        return None

    # ------------------------------------------------------------------ log scanner

    async def _scan_logs_loop(self) -> None:
        while self._running:
            try:
                from services.minecraft import MinecraftManager

                for sid, proc in MinecraftManager.all().items():
                    try:
                        scan_logs_and_record(sid, list(getattr(proc, "log_buffer", []) or []), self.tracker)
                    except Exception as exc:
                        logger.debug("scan_logs_and_record failed for %s: %s", sid, exc)
                    cur = getattr(proc, "status", "stopped") or "stopped"
                    last = self._last_server_status.get(sid)
                    if cur != last:
                        emit_server_status_change(self.tracker, sid, last, cur)
                        self._last_server_status[sid] = cur
            except Exception as exc:  # noqa: BLE001
                logger.debug("log scanner error: %s", exc)
            await asyncio.sleep(2)

    # ------------------------------------------------------------------ execute

    async def _execute_profile(self, profile_id: str) -> None:
        from database import AsyncSessionLocal
        from models import SchedulerProfile, MinecraftServer
        from sqlalchemy import select, update

        deps_snapshot = dict(self._run_history_status)

        async with AsyncSessionLocal() as db:
            result = await db.execute(select(SchedulerProfile).where(SchedulerProfile.id == profile_id))
            profile = result.scalar_one_or_none()
            if not profile:
                return

            normalized = normalize_profile_config(profile.trigger_type, profile.trigger_config, profile.server_id)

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
            servers_by_id = {s.id: s for s in all_servers}
            target_ids = resolve_target_servers(
                normalized.targets.to_dict(), profile.server_id, all_servers
            ) or [None]

            suppressed = await self._check_global_execution(profile, normalized.execution)
            if suppressed:
                await self._record_suppression(profile, suppressed)
                return

            run_status = "success"
            run_started_at = datetime.now(timezone.utc).isoformat()
            try:
                for server_id in target_ids:
                    server_obj = servers_by_id.get(server_id) if server_id else None
                    blocked_by_tag = check_server_tag_filter(normalized.execution, server_obj)
                    if blocked_by_tag:
                        await self._record_suppression(profile, blocked_by_tag, server_id=server_id)
                        continue
                    runtime = build_runtime_state(server_id)
                    runtime["dependencies"] = deps_snapshot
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
                    # [修正] APScheduler 起動 は "normal"、run_now() 経路は "manual" を
                    # 使う。run_mode は self._current_run_mode で一時保持する。
                    rm = getattr(self, "_current_run_mode", "normal") or "normal"
                    await run_profile_tasks(db, profile, server_id, run_mode=rm)
                    self.tracker.mark_run(profile.id)
            except Exception as exc:  # noqa: BLE001
                run_status = "failed"
                logger.error("Profile %s execution error: %s", profile.id, exc)

            if normalized.execution.exclusive_group:
                self.tracker.release_exclusive(normalized.execution.exclusive_group, profile.id)

            self._run_history_status[profile.id] = {
                "status": run_status,
                "started_at": run_started_at,
                "exit_code": 0 if run_status == "success" else 1,
                "timed_out": False,
            }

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
        if exec_ctl.require_confirmation:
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
            # 改修⑤: タイトル/本文を i18n キー形式へ変更。
            # reason (exclusive_group_busy / max_runs_reached / awaiting_confirmation /
            # skip_not_running 等の機械コード) は辞書キー scheduler.suppressed_reason_<code>
            # として翻訳する。
            async with AsyncSessionLocal() as db:
                await NotificationService.create(
                    db,
                    type="schedule_suppressed",
                    title=f"i18n:scheduler.notif_suppressed_title?profile={profile.name}",
                    message=f"i18n:scheduler.suppressed_reason_{reason}",
                    detail=detail,
                    server_id=server_id or profile.server_id,
                )
        except Exception as exc:  # noqa: BLE001
            logger.warning("record_suppression failed: %s", exc)

    async def run_now(self, profile_id: str, run_mode: str = "manual") -> None:
        """手動実行。run_mode は "manual" / "test_safe" / "test_real" / "compensate"。"""
        prev = getattr(self, "_current_run_mode", "normal")
        self._current_run_mode = run_mode or "manual"
        try:
            await self._execute_profile(profile_id)
        finally:
            self._current_run_mode = prev

    # ------------------------------------------------------------------ external hooks

    def record_backup_event(self, server_id: Optional[str], kind: str, value: Any = None) -> None:
        try:
            self.tracker.record_event(server_id or "", f"backup.{kind}")
        except Exception:
            pass
