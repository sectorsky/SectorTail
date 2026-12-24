# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Automation service scheduling time triggers, dispatching event triggers, and executing guarded runs.
JA: 時間トリガーの登録、イベントトリガーの配信、および保護制御つき実行を担うオートメーションサービス。
"""

from __future__ import annotations

import asyncio
import json
import random
import time
from collections.abc import Coroutine
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from apscheduler.events import EVENT_JOB_MISSED
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger
from apscheduler.triggers.interval import IntervalTrigger
from core.i18n_helper import _i18n_param
from core.logging import get_logger

from services.automation_engine.condition_eval import evaluate_conditions
from services.automation_engine.cron_utils import (
    is_within_active_period,
    normalize_apscheduler_day,
    parse_schedule_bound,
    posix_dow_to_apscheduler,
)
from services.automation_engine.event_dispatcher import ActiveAutomation, EventDispatcher, make_active
from services.automation_engine.event_matching import collect_log_filters
from services.automation_engine.loader import collect_referenced_server_ids, context_availability, load_definition
from services.automation_engine.log_event_bridge import scan_logs_and_record
from services.automation_engine.models import AutomationDefinition, ExecutionControl, ScheduleTrigger
from services.automation_engine.play_time import load_play_time, play_time_server_ids
from services.automation_engine.runtime_resolver import build_runtime_state
from services.automation_engine.server_status_bridge import check_server_tag_filter, emit_server_status_change
from services.automation_engine.state_tracker import AutomationStateTracker
from services.automation_engine.task_executor import run_profile_tasks
from services.automation_engine.task_normalize import WORLD_RESET_TASK, contains_world_reset, parse_tasks_field
from services.automation_engine.timezone_resolver import resolve_tz
from services.automation_engine.tz_utils import get_app_timezone
from services.notification_service import NotificationService, notified_members

logger = get_logger("tasks.automation")

# EN: Shared reference letting task handlers (such as automation_enable/disable) reload the service without a request.
# JA: リクエストを持たないタスクハンドラ（automation_enable / disable 等）が再読込を行うための共有参照。
_GLOBAL_AUTOMATION_REF: Optional["AutomationService"] = None


def get_automation_service() -> Optional["AutomationService"]:
    """
    EN: The running service, or None before startup and in tests that do without it.
    JA: 動作中のサービスを返す。起動前や、サービスを使わないテストでは None を返す。
    """
    return _GLOBAL_AUTOMATION_REF

_PLAYER_FALLBACK_EVENT_KINDS = (
    "player.join",
    "player.leave",
    "player.kick",
    "player.ban",
    "player.first_join",
    "player.join_from_empty",
    "player.last_left",
)
_PLAYER_META_KEYS = ("player", "xuid", "uuid", "edition")
_MAX_PENDING_EVENT_WAITERS = 32
_LOG_SCAN_SECONDS = 2
_STATE_POLL_SECONDS = 5
# EN: Counting play time reads many samples, so condition polling reuses a result for this long.
# JA: 遊ばれた時間の集計は多くの記録を読むため、条件の定期確認ではこの秒数だけ結果を使い回す。
_PLAY_TIME_CACHE_SECONDS = 30

# EN: Automations can trigger each other, so runs carry their chain depth and stop past this limit.
# JA: オートメーション同士は連鎖し得るため、連鎖の深さを引き継ぎ、この上限を超えたら停止する。
MAX_CHAIN_DEPTH = 8

# EN: Reasons that simply mean an event did not concern this automation; they are kept in history only.
# JA: イベントが対象外だっただけの理由。通知はせず実行履歴にのみ残す。
_SILENT_EVENT_SKIPS = frozenset({"conditions_not_met", "skip_no_include_tag", "skip_excluded_tag"})


class AutomationService:
    def __init__(self, tracker: Optional[AutomationStateTracker] = None) -> None:
        # EN: Initialize AsyncIOScheduler falling back to UTC if localzone resolution fails (e.g. Android/Termux lacking tzdata).
        # JA: AsyncIOScheduler を生成。Android/Termux 等で localzone 解決が失敗する場合は UTC 指定でフォールバック生成する。
        try:
            self.scheduler = AsyncIOScheduler()
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Could not resolve local timezone (%s). Starting APScheduler with timezone=UTC instead.",
                str(exc),
            )
            self.scheduler = AsyncIOScheduler(timezone=resolve_tz("UTC"))
        self.tracker = tracker or AutomationStateTracker.instance()
        self.dispatcher = EventDispatcher(self.tracker, self.execute, self._runtime_extras, self._polled_play_time)
        self._play_time_cache: dict[str, tuple[float, dict[str, float]]] = {}
        self._loops: list[asyncio.Task[Any]] = []
        self._running = False
        self._boot_seq: Optional[int] = None
        self._run_history_status: dict[str, dict[str, Any]] = {}
        self._last_server_status: dict[str, str] = {}
        self._running_tasks: dict[str, asyncio.Task[Any]] = {}
        self._execution_locks: dict[str, asyncio.Lock] = {}
        self._pending_event_waiters: dict[str, int] = {}
        self._background_tasks: set[asyncio.Task[Any]] = set()
        global _GLOBAL_AUTOMATION_REF
        _GLOBAL_AUTOMATION_REF = self

    # ------------------------------------------------------------------ lifecycle

    def start(self) -> None:
        self.scheduler.add_listener(self._on_job_missed, EVENT_JOB_MISSED)
        self.scheduler.start()
        self._running = True
        self._boot_seq = self.tracker.current_seq
        self.tracker.record_event("", "system.app_started")
        self._loops = [asyncio.create_task(self._scan_loop()), asyncio.create_task(self._state_loop())]
        logger.info("Automation service started")

    def stop(self) -> None:
        self._running = False
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)
        for task in self._loops:
            task.cancel()

    # ------------------------------------------------------------------ reload

    async def reload_from_db(self) -> None:
        """
        EN: Re-register schedule jobs and event watches for every enabled automation.
        JA: 有効な全オートメーションについて、スケジュールジョブとイベント監視を登録し直す。
        """
        self.scheduler.remove_all_jobs()
        try:
            import database as db_module
            from models import AutomationProfile, MinecraftServer
            from sqlalchemy import select

            async with db_module.AsyncSessionLocal() as db:
                default_tz = await get_app_timezone(db)
                rows = await db.execute(select(AutomationProfile).where(AutomationProfile.is_enabled.is_(True)))
                profiles = rows.scalars().all()
                members: dict[str, dict[str, str]] = {}
                grouped = await db.execute(
                    select(MinecraftServer.group_id, MinecraftServer.id, MinecraftServer.server_type).where(
                        MinecraftServer.group_id.is_not(None)
                    )
                )
                for group_id, server_id, server_type in grouped.all():
                    members.setdefault(group_id, {})[server_id] = server_type
        except Exception as exc:  # noqa: BLE001
            logger.error("Automation reload failed: %s", str(exc))
            return

        active: list[ActiveAutomation] = []
        for profile in profiles:
            try:
                definition = load_definition(profile)
                self._register_schedule(profile.id, definition, default_tz)
                active.append(make_active(profile, definition, members.get(profile.group_id, {}) if profile.group_id else None))
            except Exception as exc:  # noqa: BLE001
                logger.warning("Failed to register automation %s: %s", profile.id, str(exc))
        self.tracker.log_filters = collect_log_filters(a.definition for a in active)
        # EN: The first load starts from the boot position so app-start events are not missed.
        # JA: 初回読込はアプリ起動イベントを取りこぼさないよう、起動時点の位置から開始する。
        self.dispatcher.sync(active, start_seq=self._boot_seq)
        self._boot_seq = None
        logger.info("Automation: loaded %d enabled automation(s)", len(active))

    def _register_schedule(self, automation_id: str, definition: AutomationDefinition, default_tz: str = "") -> None:
        if not isinstance(definition.trigger, ScheduleTrigger):
            return
        trigger = self._build_trigger(definition.trigger, definition.execution, default_tz)
        if trigger is None:
            return
        self.scheduler.add_job(
            self.execute,
            trigger=trigger,
            id=automation_id,
            replace_existing=True,
            args=[automation_id],
            misfire_grace_time=120,
        )

    def _build_trigger(self, schedule: ScheduleTrigger, execution: ExecutionControl, default_tz: str = "") -> Any:
        tz_name = schedule.timezone.strip() or default_tz
        bounds: dict[str, Any] = {}
        start_date = parse_schedule_bound(execution.start_at, tz_name)
        end_date = parse_schedule_bound(execution.end_at, tz_name)
        if start_date is not None:
            bounds["start_date"] = start_date
        if end_date is not None:
            bounds["end_date"] = end_date

        if schedule.kind == "cron":
            minute, hour, day, month, day_of_week = (schedule.cron.split() + ["*"] * 5)[:5]
            kwargs: dict[str, Any] = {
                "minute": minute,
                "hour": hour,
                "day": normalize_apscheduler_day(day),
                "month": month,
                "day_of_week": posix_dow_to_apscheduler(day_of_week),
                **bounds,
            }
            if schedule.seconds and schedule.seconds != "0":
                kwargs["second"] = schedule.seconds
            if schedule.year and schedule.year != "*":
                kwargs["year"] = schedule.year
            if tz_name:
                # EN: Resolve timezone to tzinfo with pytz/UTC fallback for environments lacking system tzdata.
                # JA: システムtzdataの無い環境でも CronTrigger が例外を出さないよう resolve_tz で tzinfo へ変換して渡す。
                kwargs["timezone"] = resolve_tz(tz_name)
            return CronTrigger(**kwargs)
        if schedule.kind == "interval":
            return IntervalTrigger(
                seconds=max(1, schedule.interval_seconds), jitter=schedule.jitter_seconds or None, **bounds
            )
        if schedule.kind == "once":
            run_date = parse_schedule_bound(schedule.run_at, tz_name)
            if run_date is None or (start_date and run_date < start_date) or (end_date and run_date > end_date):
                return None
            return DateTrigger(run_date=run_date)
        return None

    # ------------------------------------------------------------------ missed world resets

    def _on_job_missed(self, _event: Any) -> None:
        # EN: Happens when the machine slept through a scheduled time or was too busy to run the job.
        # JA: 予定時刻に端末がスリープしていた場合や、過負荷でジョブを実行できなかった場合に発生する。
        task = asyncio.get_running_loop().create_task(self.recover_missed_world_resets())
        self._background_tasks.add(task)
        task.add_done_callback(self._background_tasks.discard)

    async def recover_missed_world_resets(self) -> int:
        """
        EN: Handle world resets whose scheduled time passed unnoticed. Reservations are made up for once, while
            timed resets are only reported, so that nothing is erased at an unexpected moment.
        JA: 予定時刻を過ぎたまま実行されなかったワールドリセットを処理する。予約は 1 回分にまとめて行い、
            定時のリセットは通知だけにとどめて、想定外のタイミングでの消去を防ぐ。
        """
        import database as db_module
        from models import AutomationProfile
        from sqlalchemy import select

        now = datetime.now(timezone.utc)
        missed: list[tuple[str, bool]] = []
        try:
            async with db_module.AsyncSessionLocal() as db:
                default_tz = await get_app_timezone(db)
                rows = await db.execute(
                    select(AutomationProfile).where(
                        AutomationProfile.is_enabled.is_(True), AutomationProfile.trigger_type == "schedule"
                    )
                )
                for profile in rows.scalars().all():
                    if not contains_world_reset(profile.tasks, profile.server_id):
                        continue
                    if self._missed_since(profile, now, default_tz):
                        # EN: Approval is only worth asking for when a reservation would follow.
                        # JA: 承認を求めるのは、続けて予約を行う場合だけとする。
                        reserves = any(
                            task["params"].get("timing") == "next_start"
                            for task in parse_tasks_field(profile.tasks, profile.server_id)
                            if task["task_type"] == WORLD_RESET_TASK
                        )
                        missed.append((profile.id, reserves))
                    profile.schedule_checked_at = now
                await db.commit()
        except Exception as exc:  # noqa: BLE001
            logger.error("Missed world resets could not be checked: %s", str(exc))
            return 0
        for profile_id, reserves in missed:
            logger.warning("Automation %s missed a scheduled world reset", profile_id)
            await self.execute(profile_id, trigger_meta={"missed": True}, skip_confirmation=not reserves)
        return len(missed)

    def _missed_since(self, profile: Any, now: datetime, default_tz: str) -> bool:
        checked_at = profile.schedule_checked_at
        if checked_at is None:
            return False
        if checked_at.tzinfo is None:
            checked_at = checked_at.replace(tzinfo=timezone.utc)
        try:
            definition = load_definition(profile)
        except ValueError:
            return False
        schedule = definition.trigger
        if not isinstance(schedule, ScheduleTrigger):
            return False
        in_period, _ = is_within_active_period(
            definition.execution.start_at, definition.execution.end_at, schedule.timezone or default_tz
        )
        if not in_period:
            return False
        if schedule.kind == "interval":
            return checked_at + timedelta(seconds=max(1, schedule.interval_seconds)) <= now
        trigger = self._build_trigger(schedule, definition.execution, default_tz)
        due = trigger.get_next_fire_time(None, checked_at + timedelta(microseconds=1)) if trigger else None
        return due is not None and checked_at < due <= now

    # ------------------------------------------------------------------ background loops

    async def _scan_loop(self) -> None:
        while self._running:
            try:
                from services.minecraft import MinecraftManager

                for sid, proc in MinecraftManager.all().items():
                    try:
                        scan_logs_and_record(
                            sid,
                            list(getattr(proc, "log_buffer", []) or []),
                            self.tracker,
                            total_lines=getattr(proc, "_total_log_lines", None),
                        )
                    except Exception as exc:  # noqa: BLE001
                        logger.debug("scan_logs_and_record failed for %s: %s", sid, str(exc))
                    cur = getattr(proc, "status", "stopped") or "stopped"
                    last = self._last_server_status.get(sid)
                    if cur != last:
                        emit_server_status_change(self.tracker, sid, last, cur)
                        self._last_server_status[sid] = cur
                self.dispatcher.poll_events()
            except Exception as exc:  # noqa: BLE001
                logger.error("Automation event loop error: %s", str(exc))
            await asyncio.sleep(_LOG_SCAN_SECONDS)

    async def _state_loop(self) -> None:
        while self._running:
            try:
                await self.dispatcher.poll_states()
            except Exception as exc:  # noqa: BLE001
                logger.error("Automation condition loop error: %s", str(exc))
            await asyncio.sleep(_STATE_POLL_SECONDS)

    async def _runtime_extras(self) -> dict[str, Any]:
        """
        EN: Load evaluation inputs that live in the database or in this service rather than in server processes.
        JA: サーバープロセスではなく DB や本サービスが保持する評価用の値を取得する。
        """
        import database as db_module
        from models import MinecraftServer
        from sqlalchemy import select

        async with db_module.AsyncSessionLocal() as db:
            rows = await db.execute(select(MinecraftServer.id, MinecraftServer.maintenance_mode))
            return {
                "maintenance_by_server": {sid: bool(flag) for sid, flag in rows.all()},
                "timezone": await get_app_timezone(db),
                "dependencies": dict(self._run_history_status),
            }

    async def _polled_play_time(self, automation: ActiveAutomation, server_ids: set[str]) -> dict[str, float]:
        import database as db_module
        from models import AutomationProfile

        now = time.monotonic()
        cached_at, values = self._play_time_cache.get(automation.id, (0.0, {}))
        if server_ids <= values.keys() and now - cached_at < _PLAY_TIME_CACHE_SECONDS:
            return values
        async with db_module.AsyncSessionLocal() as db:
            profile = await db.get(AutomationProfile, automation.id)
            values = await load_play_time(db, profile, server_ids) if profile is not None else {}
        self._play_time_cache[automation.id] = (now, values)
        return values

    # ------------------------------------------------------------------ execute

    async def execute(
        self,
        profile_id: str,
        *,
        run_mode: str = "normal",
        skip_confirmation: bool = False,
        skip_conditions: bool = False,
        trigger_meta: Optional[dict[str, Any]] = None,
        queue_if_running: bool = False,
    ) -> Optional[dict[str, Any]]:
        """
        EN: Run one automation honoring concurrency, active period, approval, If conditions, and exclusive locks.
        JA: 同時実行・有効期間・承認・If 条件・排他ロックを検証し、オートメーションを 1 回実行する。
        """
        import database as db_module
        from models import AutomationProfile
        from sqlalchemy import select

        lock = self._execution_locks.setdefault(profile_id, asyncio.Lock())
        cur_task = asyncio.current_task()
        acquired = False
        try:
            if queue_if_running:
                # EN: Take the per-automation FIFO lock before any other await so event bursts keep their order.
                # JA: 連続イベントの順序逆転を防ぐため、他の await より前に FIFO ロックを取得する。
                acquired = await self._acquire_in_order(profile_id, lock)
                if not acquired:
                    logger.warning("Automation %s: too many queued events, dropping one", profile_id)
                    return {"status": "suppressed", "reason": "already_running"}

            async with db_module.AsyncSessionLocal() as db:
                row = await db.execute(select(AutomationProfile).where(AutomationProfile.id == profile_id))
                profile = row.scalar_one_or_none()
                if profile is None:
                    return None
                definition = load_definition(profile)
                meta = dict(trigger_meta or {})
                if run_mode == "normal" and contains_world_reset(profile.tasks, profile.server_id):
                    profile.schedule_checked_at = datetime.now(timezone.utc)
                    await db.commit()

                if not acquired:
                    previous = self._running_tasks.get(profile_id)
                    if lock.locked() or (previous is not None and previous is not cur_task and not previous.done()):
                        policy = definition.execution.if_already_running
                        if policy == "skip":
                            return await self._skip(db, profile, "already_running", run_mode, meta)
                        if policy == "cancel_previous" and previous is not None and previous is not cur_task:
                            previous.cancel()
                            await asyncio.gather(previous, return_exceptions=True)
                    await lock.acquire()
                    acquired = True

                if cur_task is not None:
                    self._running_tasks[profile_id] = cur_task
                try:
                    return await self._run_guarded(
                        db,
                        profile,
                        definition,
                        meta,
                        run_mode=run_mode,
                        skip_confirmation=skip_confirmation,
                        skip_conditions=skip_conditions,
                    )
                finally:
                    if self._running_tasks.get(profile_id) is cur_task:
                        self._running_tasks.pop(profile_id, None)
        finally:
            if acquired:
                lock.release()

    async def _acquire_in_order(self, profile_id: str, lock: asyncio.Lock) -> bool:
        waiting = self._pending_event_waiters.get(profile_id, 0)
        if lock.locked() and waiting >= _MAX_PENDING_EVENT_WAITERS:
            return False
        self._pending_event_waiters[profile_id] = waiting + 1
        try:
            await lock.acquire()
        finally:
            self._pending_event_waiters[profile_id] -= 1
        return True

    async def _run_guarded(
        self,
        db: Any,
        profile: Any,
        definition: AutomationDefinition,
        meta: dict[str, Any],
        *,
        run_mode: str,
        skip_confirmation: bool,
        skip_conditions: bool,
    ) -> dict[str, Any]:
        from models import MinecraftServer
        from sqlalchemy import select
        from sqlalchemy.orm import selectinload

        execution = definition.execution
        trigger = definition.trigger
        app_tz = await get_app_timezone(db)
        if run_mode == "normal":
            delay = 0.0 if meta.get("missed") else float(execution.delay_seconds)
            jitters = isinstance(trigger, ScheduleTrigger) and trigger.kind != "interval" and trigger.jitter_seconds
            if jitters and not meta.get("missed"):
                delay += random.uniform(0, trigger.jitter_seconds)
            if delay > 0:
                await asyncio.sleep(delay)
            schedule_tz = trigger.timezone if isinstance(trigger, ScheduleTrigger) else ""
            in_period, reason = is_within_active_period(execution.start_at, execution.end_at, schedule_tz or app_tz)
            if not in_period:
                return await self._skip(db, profile, reason, run_mode, meta)

        if int(meta.get("chain_depth") or 0) > MAX_CHAIN_DEPTH:
            logger.warning("Automation %s stopped: trigger chain exceeded %d runs", profile.id, MAX_CHAIN_DEPTH)
            return await self._skip(db, profile, "chain_depth_exceeded", run_mode, meta)
        if execution.max_runs_per_period > 0 and execution.period_seconds > 0:
            if self.tracker.runs_within(profile.id, execution.period_seconds) >= execution.max_runs_per_period:
                return await self._skip(db, profile, "max_runs_reached", run_mode, meta)

        rows = await db.execute(select(MinecraftServer).options(selectinload(MinecraftServer.tags)))
        servers = {server.id: server for server in rows.scalars().all()}
        referenced = collect_referenced_server_ids(definition, profile)
        group_members = (
            {server.id: server.server_type for server in servers.values() if server.group_id == profile.group_id}
            if profile.group_id
            else None
        )
        # EN: A server may have left the group since the automation was saved. Nothing outside the group is touched.
        # JA: 保存後にサーバーがグループから外れている場合がある。グループ外のサーバーには何も行わない。
        if group_members is not None and not set(referenced) <= group_members.keys():
            return await self._skip(db, profile, "group_changed", run_mode, meta)
        for server_id in referenced or [None]:
            blocked = check_server_tag_filter(execution, servers.get(server_id or ""))
            if blocked:
                return await self._skip(db, profile, blocked, run_mode, meta)

        if not skip_conditions:
            default_id = profile.server_id or (referenced[0] if len(referenced) == 1 else "")
            play_time = await load_play_time(db, profile, play_time_server_ids(definition.conditions, default_id))
            met, reasons, extra = self._evaluate_if(
                definition,
                profile,
                servers,
                referenced,
                meta,
                app_tz,
                play_time,
                read_only=run_mode == "test_safe",
                group_members=group_members,
            )
            if not met:
                logger.info("Automation %s skipped: conditions not met %s", profile.id, reasons)
                return await self._skip(db, profile, "conditions_not_met", run_mode, meta, reasons=reasons)
            meta = {**extra, **meta}
        if run_mode == "manual" and not meta.get("player"):
            meta.update(self._recent_player(definition, referenced))

        if execution.require_confirmation and not skip_confirmation and run_mode != "test_safe":
            conf_id = await self._create_pending_confirmation(db, profile, run_mode=run_mode, trigger_meta=meta)
            return {"status": "awaiting_confirmation", "confirmation_id": conf_id}

        group = execution.exclusive_group
        if run_mode == "test_safe":
            if not self.tracker.exclusive_available(group, profile.id):
                return {"status": "suppressed", "reason": "exclusive_group_busy"}
            return await run_profile_tasks(db, profile, profile.server_id, run_mode=run_mode, trigger_meta=meta)
        if not self.tracker.acquire_exclusive(group, profile.id):
            return await self._skip(db, profile, "exclusive_group_busy", run_mode, meta)
        try:
            return await self._run_tasks(db, profile, definition, meta, run_mode)
        finally:
            self.tracker.release_exclusive(group, profile.id)

    def _evaluate_if(
        self,
        definition: AutomationDefinition,
        profile: Any,
        servers: dict[str, Any],
        referenced: list[str],
        meta: dict[str, Any],
        app_tz: str,
        play_time: dict[str, float],
        *,
        read_only: bool = False,
        group_members: Optional[dict[str, str]] = None,
    ) -> tuple[bool, list[str], dict[str, Any]]:
        """
        EN: Evaluate the If tree at fire time and return context supplied by matched events or players.
        JA: 発火時点の If ツリーを評価し、一致したイベントやプレイヤーから得た付帯情報もあわせて返す。
        """
        if not definition.conditions.children:
            return True, [], {}
        runtime = build_runtime_state(profile.server_id, read_only=read_only)
        matched: list[dict[str, Any]] = []
        runtime.update(
            {
                "read_only": read_only,
                "group_members": group_members,
                "leaf_scope": f"{profile.id}:if",
                "timezone": app_tz,
                "dependencies": dict(self._run_history_status),
                "maintenance_by_server": {sid: bool(srv.maintenance_mode) for sid, srv in servers.items()},
                "played_minutes": play_time,
                "_matched_metas": matched,
            }
        )
        if meta.get("event_at"):
            runtime["event_at"] = datetime.fromisoformat(str(meta["event_at"]))
        if not profile.server_id and len(referenced) == 1:
            runtime["default_target_server_id"] = referenced[0]
        reasons: list[str] = []
        met = evaluate_conditions(definition.conditions, runtime, self.tracker, reasons)
        extra: dict[str, Any] = {}
        for item in matched:
            extra = {**item, **extra}
        return met, reasons, extra

    def _recent_player(self, definition: AutomationDefinition, referenced: list[str]) -> dict[str, Any]:
        """
        EN: For manual runs of player-related automations, borrow the latest event player or an online player.
        JA: プレイヤー系オートメーションの手動実行時に、直近イベントのプレイヤーまたは在席プレイヤーを補完する。
        """
        if context_availability(definition)["player"] == "none" or len(referenced) != 1:
            return {}
        server_id = referenced[0]
        events = self.tracker.recent_event_records_multi(server_id, _PLAYER_FALLBACK_EVENT_KINDS, window_seconds=0)
        for record in reversed(events):
            if record["meta"].get("player"):
                return {k: record["meta"][k] for k in _PLAYER_META_KEYS if record["meta"].get(k)}
        online = sorted(self.tracker.get_tracked_online_players(server_id))
        if not online:
            from services.metrics_service import get_cached_player_snapshot

            online = list((get_cached_player_snapshot(server_id) or {}).get("names") or [])
        if not online:
            return {}
        name = str(online[0]).strip()
        identity = self.tracker.get_player_identity(server_id, name)
        return {"player": name, **{k: identity[k] for k in _PLAYER_META_KEYS[1:] if identity.get(k)}}

    async def _run_tasks(
        self,
        db: Any,
        profile: Any,
        definition: AutomationDefinition,
        meta: dict[str, Any],
        run_mode: str,
    ) -> dict[str, Any]:
        trigger = definition.trigger
        default_reason = trigger.kind if isinstance(trigger, ScheduleTrigger) and run_mode == "normal" else run_mode
        meta.setdefault("trigger_reason", default_reason)
        depth = int(meta.get("chain_depth") or 0) + 1
        started_at = datetime.now(timezone.utc)
        self._record_run_event("started", profile, depth)
        outcome: dict[str, Any] = {"status": "failed", "results": [], "summary": ""}
        cancelled = False
        try:
            outcome = await run_profile_tasks(db, profile, profile.server_id, run_mode=run_mode, trigger_meta=meta)
        except asyncio.CancelledError:
            cancelled = True
            outcome = {"status": "aborted", "results": [], "summary": "aborted"}
        except Exception as exc:  # noqa: BLE001
            logger.error("Automation %s execution error: %s", profile.id, str(exc))
            outcome = {"status": "failed", "results": [], "summary": str(exc), "error_message": str(exc)}

        status = str(outcome.get("status") or "success")
        self._run_history_status[profile.id] = {"status": status, "started_at": started_at.isoformat()}
        self._play_time_cache.pop(profile.id, None)
        self.tracker.mark_run(profile.id)
        self._record_run_event("finished", profile, depth)
        detail = str(outcome.get("error_message") or "")
        self._record_run_event("succeeded" if status == "success" else status, profile, depth, detail=detail)
        await self._save_history(
            profile,
            run_mode=run_mode,
            status=status,
            started_at=started_at,
            summary=str(outcome.get("summary") or ""),
            results=list(outcome.get("results") or []),
            mark_last_run=True,
        )
        if cancelled:
            raise asyncio.CancelledError
        payload = {"status": status, "summary": outcome.get("summary") or "", "results": outcome.get("results") or []}
        if detail:
            payload["error_message"] = detail
        return payload

    def _record_run_event(self, kind: str, profile: Any, depth: int, *, detail: str = "") -> None:
        meta = {"automation_id": profile.id, "automation_name": profile.name, "chain_depth": depth, "detail": detail}
        self.tracker.record_event("", f"automation.{kind}", meta=meta)

    # ------------------------------------------------------------------ history / skips

    async def _save_history(
        self,
        profile: Any,
        *,
        run_mode: str,
        status: str,
        started_at: datetime,
        summary: str,
        results: list[dict[str, Any]],
        mark_last_run: bool = False,
    ) -> None:
        """
        EN: Persist a history row in its own session so a failed task transaction cannot lose it.
        JA: タスク側のトランザクション失敗で失われないよう、独立したセッションで実行履歴を保存する。
        """
        import database as db_module
        from models import AutomationExecutionLog, AutomationProfile
        from sqlalchemy import update

        finished_at = datetime.now(timezone.utc)
        try:
            async with db_module.AsyncSessionLocal() as db:
                db.add(
                    AutomationExecutionLog(
                        profile_id=profile.id,
                        server_id=profile.server_id,
                        group_id=profile.group_id,
                        profile_name=profile.name,
                        trigger_type=profile.trigger_type,
                        run_mode=run_mode,
                        status=status,
                        started_at=started_at,
                        finished_at=finished_at,
                        duration_ms=max(0, int((finished_at - started_at).total_seconds() * 1000)),
                        summary=summary,
                        task_results_json=json.dumps(results, ensure_ascii=False),
                    )
                )
                if mark_last_run:
                    await db.execute(
                        update(AutomationProfile).where(AutomationProfile.id == profile.id).values(last_run=finished_at)
                    )
                await db.commit()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to save history for automation %s: %s", profile.id, str(exc))

    async def _skip(
        self,
        db: Any,
        profile: Any,
        reason: str,
        run_mode: str,
        meta: dict[str, Any],
        *,
        reasons: Optional[list[str]] = None,
    ) -> dict[str, Any]:
        """
        EN: Record a skipped run in history and, when the display mode is "always", in the notification center.
        JA: 見送った実行を履歴へ記録し、表示モードが "always" の場合のみ通知センターにも表示する。
        """
        if run_mode == "test_safe":
            return {"status": "suppressed", "reason": reason}
        results = [{"ok": False, "skipped": True, "message": reason, "detail": {"reasons": reasons or []}}]
        await self._save_history(
            profile,
            run_mode=run_mode,
            status="skipped",
            started_at=datetime.now(timezone.utc),
            summary=reason,
            results=results,
        )
        silent = bool(meta.get("event_kind")) and reason in _SILENT_EVENT_SKIPS
        if profile.notification_center_mode == "always" and not silent:
            try:
                await NotificationService.create(
                    db,
                    type="automation_skipped",
                    title=f"i18n:automation.notif_suppressed_title?profile={_i18n_param(profile.name)}",
                    message=f"i18n:automation.suppressed_reason_{reason}",
                    detail=json.dumps({"suppressed": reason, "evaluation_notes": reasons or []}, ensure_ascii=False),
                    server_id=profile.server_id,
                    member_ids=await notified_members(db, profile),
                    status="failed",
                    progress=100,
                )
            except Exception as exc:  # noqa: BLE001
                logger.warning("Skip notification failed for automation %s: %s", profile.id, str(exc))
        return {"status": "suppressed", "reason": reason}

    # ------------------------------------------------------------------ approval

    async def _create_pending_confirmation(
        self,
        db: Any,
        profile: Any,
        *,
        run_mode: str,
        server_id: Optional[str] = None,
        trigger_meta: Optional[dict[str, Any]] = None,
    ) -> Optional[str]:
        from models import AutomationConfirmation
        from sqlalchemy import select

        await self.expire_confirmations(db)
        existing_res = await db.execute(
            select(AutomationConfirmation)
            .where(AutomationConfirmation.profile_id == profile.id)
            .where(AutomationConfirmation.status == "pending")
            .order_by(AutomationConfirmation.requested_at.desc())
        )
        existing = existing_res.scalars().first()
        if existing is not None:
            return existing.id

        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(minutes=30)
        run_ctx_payload: dict[str, Any] = {"run_mode": run_mode}
        if trigger_meta:
            run_ctx_payload["trigger_meta"] = dict(trigger_meta)
        conf = AutomationConfirmation(
            profile_id=profile.id,
            server_id=server_id or profile.server_id,
            status="pending",
            run_context_json=json.dumps(run_ctx_payload, ensure_ascii=False),
            requested_at=now,
            expires_at=expires_at,
        )
        db.add(conf)
        await db.flush()

        detail = json.dumps(
            {
                "confirmation_id": conf.id,
                "profile_id": profile.id,
                "profile_name": profile.name,
                "run_mode": run_mode,
                "expires_at": expires_at.isoformat(),
            },
            ensure_ascii=False,
        )
        await NotificationService.create(
            db,
            type="automation_confirmation",
            title=f"i18n:automation.notif_confirmation_title?profile={_i18n_param(profile.name)}",
            message=f"i18n:automation.notif_confirmation_message?profile={_i18n_param(profile.name)}",
            detail=detail,
            server_id=conf.server_id,
            member_ids=await notified_members(db, profile),
        )
        await db.commit()
        return conf.id

    async def _resolve_confirmation_notification(
        self,
        db: Any,
        confirmation_id: str,
        *,
        status: str,
        decision: str,
    ) -> None:
        """
        EN: Transition the Notification linked to a automation confirmation request into a terminal state.
        JA: 実行確認リクエストに紐づく通知を、承認・拒否・期限切れに応じた完了状態へ更新する。
        """
        from models import Notification
        from sqlalchemy import select

        res = await db.execute(
            select(Notification)
            .where(Notification.type == "automation_confirmation")
            .where(Notification.status == "running")
        )
        now = datetime.now(timezone.utc)
        for notif in res.scalars().all():
            try:
                d = json.loads(notif.detail or "{}")
            except Exception:  # noqa: BLE001
                continue
            if not isinstance(d, dict) or d.get("confirmation_id") != confirmation_id:
                continue
            d["decision"] = decision
            notif.status = status
            notif.progress = 100
            notif.completed_at = notif.completed_at or now
            notif.detail = json.dumps(d, ensure_ascii=False)

    async def expire_confirmations(self, db: Any) -> int:
        """
        EN: Mark pending automation confirmations whose expiration timestamp has elapsed as expired.
        JA: 有効期限を超過した承認待ちリクエストを期限切れ(expired)へ更新する。
        """
        from models import AutomationConfirmation
        from sqlalchemy import select

        now = datetime.now(timezone.utc)
        res = await db.execute(
            select(AutomationConfirmation)
            .where(AutomationConfirmation.status == "pending")
            .where(AutomationConfirmation.expires_at <= now)
        )
        stale = list(res.scalars().all())
        for item in stale:
            item.status = "expired"
            item.decided_at = now
            await self._resolve_confirmation_notification(db, item.id, status="failed", decision="expired")
        if stale:
            await db.commit()
        return len(stale)

    async def approve_confirmation(
        self,
        db: Any,
        confirmation_id: str,
        *,
        decided_by: str,
    ) -> tuple[bool, Any, str]:
        """
        EN: Approve a pending confirmation request and asynchronously dispatch the underlying profile execution.
        JA: 承認待ちリクエストを承認済みに更新し、対象プロファイルの実行をディスパッチする。
        """
        from models import AutomationConfirmation
        from sqlalchemy import select

        res = await db.execute(select(AutomationConfirmation).where(AutomationConfirmation.id == confirmation_id))
        conf = res.scalar_one_or_none()
        if conf is None:
            return False, None, "not_found"

        now = datetime.now(timezone.utc)
        exp = conf.expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if conf.status == "pending" and exp <= now:
            conf.status = "expired"
            conf.decided_at = now
            await self._resolve_confirmation_notification(db, conf.id, status="failed", decision="expired")
            await db.commit()
            return False, conf, "expired"
        if conf.status != "pending":
            return False, conf, "expired" if conf.status == "expired" else "already_decided"

        conf.status = "approved"
        conf.decided_by = decided_by
        conf.decided_at = now
        await self._resolve_confirmation_notification(db, conf.id, status="success", decision="approved")
        await db.flush()

        try:
            ctx = json.loads(conf.run_context_json or "{}")
        except Exception:  # noqa: BLE001
            ctx = {}
        ctx_run_mode = str(ctx.get("run_mode") or "normal")
        if ctx_run_mode not in ("normal", "manual"):
            ctx_run_mode = "normal"

        ctx_trigger_meta = ctx.get("trigger_meta") if isinstance(ctx.get("trigger_meta"), dict) else None
        task = asyncio.create_task(
            self.execute(
                conf.profile_id,
                run_mode=ctx_run_mode,
                skip_confirmation=True,
                trigger_meta=ctx_trigger_meta,
            )
        )
        self._background_tasks.add(task)
        task.add_done_callback(self._background_tasks.discard)
        return True, conf, ""

    async def reject_confirmation(
        self,
        db: Any,
        confirmation_id: str,
        *,
        decided_by: str,
    ) -> tuple[bool, Any, str]:
        """
        EN: Reject a pending confirmation request without dispatching execution.
        JA: 承認待ちリクエストを実行せず拒否済み(rejected)として記録する。
        """
        from models import AutomationConfirmation
        from sqlalchemy import select

        res = await db.execute(select(AutomationConfirmation).where(AutomationConfirmation.id == confirmation_id))
        conf = res.scalar_one_or_none()
        if conf is None:
            return False, None, "not_found"

        now = datetime.now(timezone.utc)
        exp = conf.expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if conf.status == "pending" and exp <= now:
            conf.status = "expired"
            conf.decided_at = now
            await self._resolve_confirmation_notification(db, conf.id, status="failed", decision="expired")
            await db.commit()
            return False, conf, "expired"
        if conf.status != "pending":
            return False, conf, "expired" if conf.status == "expired" else "already_decided"

        conf.status = "rejected"
        conf.decided_by = decided_by
        conf.decided_at = now
        await self._resolve_confirmation_notification(db, conf.id, status="cancelled", decision="rejected")
        await db.flush()
        return True, conf, ""

    def run_in_background(self, run: Coroutine[Any, Any, Any]) -> dict[str, Any]:
        """
        EN: Let a long run continue after the response and keep a reference to it.
        JA: 時間のかかる実行を応答後も継続させ、完了まで参照を保持する。
        """
        task = asyncio.create_task(run)
        self._background_tasks.add(task)
        task.add_done_callback(self._background_tasks.discard)
        return {"status": "queued"}

    async def run_now(
        self, profile_id: str, run_mode: str = "manual", *, bypass_conditions: bool = False
    ) -> Optional[dict[str, Any]]:
        """
        EN: Run an automation on demand, optionally ignoring its If conditions.
        JA: オートメーションを手動で即時実行する。必要に応じて If 条件を無視できる。
        """
        return await self.execute(profile_id, run_mode=run_mode or "manual", skip_conditions=bypass_conditions)
