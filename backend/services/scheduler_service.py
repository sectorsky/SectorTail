# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Scheduled task coordination service bridging scheduled job definitions with the execution engine.
JA: 定期スケジュールタスク定義と実行エンジンを連携調整するスケジューラー連携サービス。
"""

from __future__ import annotations

import asyncio
import inspect
import json
import random
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger
from apscheduler.triggers.interval import IntervalTrigger
from core.i18n_helper import _i18n_param
from core.logging import get_logger

from services.notification_service import NotificationService
from services.scheduler_engine import (
    SchedulerStateTracker,
    evaluate_conditions,
    normalize_profile_config,
    scan_logs_and_record,
)
from services.scheduler_engine.cron_utils import (
    is_within_schedule_window,
    normalize_apscheduler_day,
    parse_schedule_bound,
    posix_dow_to_apscheduler,
)
from services.scheduler_engine.legacy_resource_monitor import monitor_legacy_resource_profiles
from services.scheduler_engine.normalize import collect_referenced_server_ids
from services.scheduler_engine.runtime_resolver import build_runtime_state
from services.scheduler_engine.server_status_bridge import (
    check_server_tag_filter,
    emit_server_status_change,
)
from services.scheduler_engine.task_executor import run_profile_tasks

# EN: Shared timezone resolution helper supporting environments without system tzdata (such as Android/Termux).
# JA: システムtzdataが存在しない環境（Android/Termux等）でも動作するタイムゾーン解決ヘルパー。
from services.scheduler_engine.timezone_resolver import resolve_tz
from services.scheduler_engine.tz_utils import get_app_timezone

logger = get_logger("tasks.scheduler")

# EN: Global singleton reference enabling task handlers (such as schedule_enable/disable) to reload scheduler state.
# JA: schedule_enable / schedule_disable 等のタスクハンドラから安全にリロードを行うためのシングルトン参照。
_GLOBAL_SCHEDULER_REF: Optional["SchedulerService"] = None


_PLAYER_CONTEXT_CONDITION_KINDS = frozenset(
    {
        "join",
        "leave",
        "join_from_empty",
        "last_left",
        "first_join",
        "kick",
        "ban",
        "whitelist_reject",
        "specific_player",
    }
)
_PLAYER_FALLBACK_EVENT_KINDS = (
    "player.join",
    "player.leave",
    "player.kick",
    "player.ban",
    "player.first_join",
    "player.join_from_empty",
    "player.last_left",
)
_MAX_PENDING_EVENT_WAITERS = 32


def _has_player_context_condition(node: Any) -> bool:
    """
    EN: Return True when a condition tree contains any player event or specific-player leaf.
    JA: 条件ツリー内にプレイヤー系イベントまたは特定プレイヤー条件リーフが含まれるか判定する。
    """
    from services.scheduler_engine.models import ConditionGroup, ConditionLeaf

    if isinstance(node, ConditionGroup):
        return any(_has_player_context_condition(child) for child in node.children)
    if isinstance(node, ConditionLeaf):
        return node.category == "player" and node.kind in _PLAYER_CONTEXT_CONDITION_KINDS
    return False


class SchedulerService:
    def __init__(self) -> None:
        # EN: Initialize AsyncIOScheduler falling back to UTC if localzone resolution fails (e.g. Android/Termux lacking tzdata).
        # JA: AsyncIOScheduler を生成。Android/Termux 等で localzone 解決が失敗する場合は UTC 指定でフォールバック生成する。
        try:
            self.scheduler = AsyncIOScheduler()
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Could not resolve local timezone (%s). Starting APScheduler with timezone=UTC instead.",
                exc,
            )
            self.scheduler = AsyncIOScheduler(timezone=resolve_tz("UTC"))
        self._resource_monitor_task: Optional[asyncio.Task[Any]] = None
        self._log_scanner_task: Optional[asyncio.Task[Any]] = None
        self._running = False
        self.tracker = SchedulerStateTracker.instance()
        self._run_history_status: dict[str, dict[str, Any]] = {}
        self._last_server_status: dict[str, str] = {}
        self._running_tasks: dict[str, asyncio.Task[Any]] = {}
        self._execution_locks: dict[str, asyncio.Lock] = {}
        self._pending_event_waiters: dict[str, int] = {}
        self._background_tasks: set[asyncio.Task[Any]] = set()
        # モジュールグローバル参照を更新 (最後に作られたインスタンスを指す)
        global _GLOBAL_SCHEDULER_REF
        _GLOBAL_SCHEDULER_REF = self

    # ------------------------------------------------------------------ lifecycle

    def start(self) -> None:
        self.scheduler.start()
        self._running = True
        self._resource_monitor_task = asyncio.create_task(
            monitor_legacy_resource_profiles(
                lambda: self._running,
                self.tracker,
                self._execute_profile,
                deps_provider=lambda: dict(self._run_history_status),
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
                default_tz = await get_app_timezone(db)
                result = await db.execute(
                    select(SchedulerProfile).where(SchedulerProfile.is_enabled == True)  # noqa: E712
                )
                profiles = result.scalars().all()
                for p in profiles:
                    self._register_profile(p, default_tz=default_tz)
            logger.info("Scheduler: reloaded %d job(s) from DB", len(profiles))
        except Exception as exc:  # noqa: BLE001
            logger.error("Scheduler reload_from_db error: %s", exc)

    def _register_profile(self, profile: Any, default_tz: str = "") -> None:
        try:
            normalized = normalize_profile_config(profile.trigger_type, profile.trigger_config, profile.server_id)
            schedule = normalized.schedule
            if schedule.kind == "manual":
                logger.info("Profile %s is manual — no APScheduler job registered", profile.id)
                return
            trigger = self._build_trigger(schedule, default_tz=default_tz)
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

    def _build_trigger(self, schedule: Any, default_tz: str = "") -> Any:
        tz_name = str(getattr(schedule, "timezone", "") or "").strip() or default_tz
        start_date = parse_schedule_bound(getattr(schedule, "start_at", ""), tz_name)
        end_date = parse_schedule_bound(getattr(schedule, "end_at", ""), tz_name)

        if schedule.kind == "cron":
            cron_parts = (schedule.cron or "0 3 * * *").split()
            if len(cron_parts) < 5:
                cron_parts = ["0", "3", "*", "*", "*"]
            kwargs: dict[str, Any] = {
                "minute": cron_parts[0],
                "hour": cron_parts[1],
                "day": normalize_apscheduler_day(cron_parts[2]),
                "month": cron_parts[3],
                "day_of_week": posix_dow_to_apscheduler(cron_parts[4]),
            }
            if schedule.seconds and schedule.seconds != "0":
                kwargs["second"] = schedule.seconds
            if schedule.year and schedule.year != "*":
                kwargs["year"] = schedule.year
            if tz_name:
                # EN: Resolve timezone to tzinfo with pytz/UTC fallback for environments lacking system tzdata.
                # JA: システムtzdataの無い環境でも CronTrigger が例外を出さないよう resolve_tz で tzinfo へ変換して渡す。
                kwargs["timezone"] = resolve_tz(tz_name)
            if start_date is not None:
                kwargs["start_date"] = start_date
            if end_date is not None:
                kwargs["end_date"] = end_date
            return CronTrigger(**kwargs)
        if schedule.kind == "interval":
            seconds = max(1, int(schedule.interval_seconds or 60))
            kwargs = {"seconds": seconds, "jitter": schedule.jitter_seconds or None}
            if start_date is not None:
                kwargs["start_date"] = start_date
            if end_date is not None:
                kwargs["end_date"] = end_date
            return IntervalTrigger(**kwargs)
        if schedule.kind == "once":
            run_date = parse_schedule_bound(schedule.run_at or "", tz_name)
            if not run_date:
                return None
            if start_date is not None and run_date < start_date:
                return None
            if end_date is not None and run_date > end_date:
                return None
            return DateTrigger(run_date=run_date)
        return None

    # ------------------------------------------------------------------ log scanner

    async def _scan_logs_loop(self) -> None:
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
            except Exception as exc:  # noqa: BLE001
                logger.debug("log scanner error: %s", str(exc))
            await asyncio.sleep(2)

    # ------------------------------------------------------------------ execute

    async def _persist_skipped_execution_log(
        self,
        db: Any,
        profile: Any,
        *,
        run_mode: str,
        summary: str,
        task_results: Optional[list[dict[str, Any]]] = None,
    ) -> None:
        """
        EN: Persist a skipped execution log entry so manual or guarded skips remain visible in history.
        JA: 手動実行や保護制御でスキップされた実行も履歴画面から原因追跡できるよう実行ログへ記録する。
        """
        try:
            from models import SchedulerExecutionLog

            now_dt = datetime.now(timezone.utc)
            db.add(
                SchedulerExecutionLog(
                    profile_id=profile.id,
                    server_id=profile.server_id,
                    profile_name=profile.name,
                    trigger_type=profile.trigger_type,
                    run_mode=run_mode,
                    status="skipped",
                    started_at=now_dt,
                    finished_at=now_dt,
                    duration_ms=0,
                    summary=summary,
                    task_results_json=json.dumps(task_results or [], ensure_ascii=False),
                )
            )
            await db.commit()
        except Exception as exc:  # noqa: BLE001
            logger.debug("skipped execution log persist failed: %s", str(exc))
            try:
                await db.rollback()
            except Exception:  # noqa: BLE001
                pass

    async def _execute_profile(
        self,
        profile_id: str,
        *,
        run_mode: str = "normal",
        skip_confirmation: bool = False,
        skip_conditions: bool = False,
        include_details: bool = False,
        trigger_meta: Optional[dict[str, Any]] = None,
        queue_if_running: bool = False,
    ) -> Optional[dict[str, Any]]:
        """
        EN: Execute a scheduler profile honoring concurrency policy, schedule windows, confirmations, conditions, and exclusive locks.
        JA: 同時実行制御・スケジュール時間帯・承認フロー・実行条件・排他ロックを検証してスケジューラプロファイルを実行する。
        """
        import database as db_module
        from models import MinecraftServer, SchedulerProfile
        from sqlalchemy import select, update
        from sqlalchemy.orm import selectinload

        deps_snapshot = dict(self._run_history_status)
        lock = self._execution_locks.setdefault(profile_id, asyncio.Lock())
        cur_task = asyncio.current_task()
        waiter_registered = False
        pre_acquired = False

        if queue_if_running:
            # EN: Acquire the per-profile FIFO lock before the first await so bursts of player events keep exact order.
            # JA: 連続プレイヤーイベントの順序逆転を防ぐため、最初の await より前にプロファイル別 FIFO ロックを取得する。
            if lock.locked():
                waiting = self._pending_event_waiters.get(profile_id, 0)
                if waiting >= _MAX_PENDING_EVENT_WAITERS:
                    return {"status": "suppressed", "reason": "already_running"}
                self._pending_event_waiters[profile_id] = waiting + 1
                waiter_registered = True
            try:
                await lock.acquire()
                pre_acquired = True
            finally:
                if waiter_registered:
                    self._pending_event_waiters[profile_id] = max(
                        0, self._pending_event_waiters.get(profile_id, 1) - 1
                    )
                    waiter_registered = False

        try:
            async with db_module.AsyncSessionLocal() as db:
                result = await db.execute(select(SchedulerProfile).where(SchedulerProfile.id == profile_id))
                profile = result.scalar_one_or_none()
                if not profile:
                    return None

                normalized = normalize_profile_config(profile.trigger_type, profile.trigger_config, profile.server_id)
                policy = getattr(normalized.execution, "if_already_running", "skip") or "skip"
                prev_task = self._running_tasks.get(profile_id)
                already_running = (not pre_acquired) and (
                    lock.locked()
                    or (prev_task is not None and prev_task is not cur_task and not prev_task.done())
                )

                if already_running:
                    if policy == "skip":
                        await self._record_suppression(profile, "already_running")
                        return {"status": "suppressed", "reason": "already_running"}
                    elif policy == "cancel_previous" and prev_task is not None and prev_task is not cur_task:
                        prev_task.cancel()
                        try:
                            await prev_task
                        except BaseException:  # noqa: BLE001
                            pass

                if not pre_acquired:
                    await lock.acquire()
                    pre_acquired = True
                if cur_task is not None:
                    self._running_tasks[profile_id] = cur_task
                    exclusive_acquired = False
                    run_status = "success"
                    run_started_dt = datetime.now(timezone.utc)
                    run_started_at = run_started_dt.isoformat()
                    collected_results: list[dict[str, Any]] = []
                    exec_summary = ""
                    first_error_msg = ""
                    try:
                        if run_mode == "normal":
                            if normalized.schedule.delay_seconds and normalized.schedule.delay_seconds > 0:
                                await asyncio.sleep(int(normalized.schedule.delay_seconds))
                            if (
                                normalized.schedule.jitter_seconds
                                and normalized.schedule.jitter_seconds > 0
                                and normalized.schedule.kind != "interval"
                            ):
                                await asyncio.sleep(random.uniform(0, normalized.schedule.jitter_seconds))

                        if run_mode in ("normal", "compensate"):
                            if not (normalized.schedule.timezone or "").strip():
                                normalized.schedule.timezone = await get_app_timezone(db)
                            in_win, win_reason = is_within_schedule_window(normalized.schedule)
                            if not in_win:
                                await self._record_suppression(profile, win_reason)
                                return {"status": "suppressed", "reason": win_reason}

                        srv_result = await db.execute(
                            select(MinecraftServer).options(selectinload(MinecraftServer.tags))
                        )
                        all_servers = srv_result.scalars().all()
                        servers_by_id = {s.id: s for s in all_servers}
                        # EN: Run single pipeline per trigger; global profiles scope each task/condition to its configured server ID.
                        # JA: 1トリガーにつき1パイプラインのみ実行し、全体プロファイルでもサーバー数分の多重ループを発生させない。
                        target_ids: list[Optional[str]] = [profile.server_id] if profile.server_id else [None]
                        referenced_sids = collect_referenced_server_ids(normalized, profile)

                        suppressed = await self._check_global_execution(
                            profile,
                            normalized.execution,
                            run_mode=run_mode,
                            skip_confirmation=skip_confirmation,
                        )
                        if suppressed == "awaiting_confirmation":
                            conf_id = await self._create_pending_confirmation(
                                db, profile, run_mode=run_mode, trigger_meta=trigger_meta
                            )
                            return {"status": "awaiting_confirmation", "confirmation_id": conf_id}
                        if suppressed:
                            if run_mode != "test_safe":
                                await self._record_suppression(profile, suppressed)
                                if run_mode == "manual":
                                    await self._persist_skipped_execution_log(
                                        db,
                                        profile,
                                        run_mode=run_mode,
                                        summary=f"suppressed:{suppressed}",
                                        task_results=[{"ok": False, "skipped": True, "message": suppressed}],
                                    )
                            return {"status": "suppressed", "reason": suppressed}

                        exclusive_acquired = bool(normalized.execution.exclusive_group) and run_mode != "test_safe"
                        executed_any = False

                        for server_id in target_ids:
                            server_obj = servers_by_id.get(server_id) if server_id else None
                            blocked_by_tag = check_server_tag_filter(normalized.execution, server_obj)
                            if blocked_by_tag:
                                if run_mode != "test_safe":
                                    await self._record_suppression(profile, blocked_by_tag, server_id=server_id)
                                    if run_mode == "manual":
                                        await self._persist_skipped_execution_log(
                                            db,
                                            profile,
                                            run_mode=run_mode,
                                            summary=f"suppressed:{blocked_by_tag}",
                                            task_results=[{"ok": False, "skipped": True, "message": blocked_by_tag}],
                                        )
                                if include_details and run_mode == "manual":
                                    return {"status": "suppressed", "reason": blocked_by_tag}
                                continue
                            runtime = build_runtime_state(server_id, read_only=(run_mode == "test_safe"))
                            runtime["read_only"] = run_mode == "test_safe"
                            runtime["dependencies"] = deps_snapshot
                            runtime["profile_id"] = profile.id
                            matched_metas: list[dict[str, Any]] = []
                            runtime["_matched_event_metas"] = matched_metas
                            if server_id is None and len(referenced_sids) == 1:
                                runtime["default_target_server_id"] = referenced_sids[0]
                            reasons: list[str] = []
                            ok = (
                                True
                                if skip_conditions
                                else evaluate_conditions(normalized.conditions, runtime, self.tracker, reasons)
                            )
                            if not ok:
                                logger.info(
                                    "Profile %s skipped on server=%s reasons=%s",
                                    profile.id,
                                    server_id,
                                    reasons,
                                )
                                if run_mode != "test_safe":
                                    await self._record_suppression(
                                        profile, "conditions_not_met", server_id=server_id, reasons=reasons
                                    )
                                    await self._persist_skipped_execution_log(
                                        db,
                                        profile,
                                        run_mode=run_mode,
                                        summary="conditions_not_met",
                                        task_results=[
                                            {
                                                "ok": False,
                                                "skipped": True,
                                                "message": "conditions_not_met",
                                                "detail": {"reasons": reasons},
                                            }
                                        ],
                                    )
                                if include_details and run_mode == "manual":
                                    return {"status": "suppressed", "reason": "conditions_not_met"}
                                continue
                            blocked: Optional[str] = None
                            if server_id is None and referenced_sids:
                                cached_runtimes = runtime.get("_server_runtimes") or {}
                                for ref_sid in referenced_sids:
                                    ref_rt = cached_runtimes.get(ref_sid) or build_runtime_state(
                                        ref_sid, read_only=(run_mode == "test_safe")
                                    )
                                    blocked = self._check_per_server_execution(
                                        normalized.execution,
                                        ref_rt,
                                        server_obj=servers_by_id.get(ref_sid),
                                    )
                                    if blocked:
                                        break
                            else:
                                blocked = self._check_per_server_execution(
                                    normalized.execution,
                                    runtime,
                                    server_obj=server_obj,
                                )
                            if blocked:
                                if run_mode != "test_safe":
                                    await self._record_suppression(profile, blocked, server_id=server_id)
                                    if run_mode == "manual":
                                        await self._persist_skipped_execution_log(
                                            db,
                                            profile,
                                            run_mode=run_mode,
                                            summary=f"suppressed:{blocked}",
                                            task_results=[{"ok": False, "skipped": True, "message": blocked}],
                                        )
                                if include_details and run_mode == "manual":
                                    return {"status": "suppressed", "reason": blocked}
                                continue

                            eff_trigger_meta: dict[str, Any] = dict(trigger_meta or {})
                            if not skip_conditions and matched_metas:
                                from services.scheduler_engine.legacy_resource_monitor import (
                                    _extract_primary_trigger_meta,
                                )

                                derived_meta = _extract_primary_trigger_meta(matched_metas)
                                for mk, mv in derived_meta.items():
                                    if mv not in (None, "") and mk not in eff_trigger_meta:
                                        eff_trigger_meta[mk] = mv

                            # EN: For manual Run-Now on player-conditioned profiles only, backfill the latest player event or first online player.
                            # JA: プレイヤー条件を持つプロファイルの「今すぐ実行」時のみ直近イベントまたは在席先頭プレイヤーを補完する。
                            if (
                                run_mode == "manual"
                                and not eff_trigger_meta.get("player")
                                and _has_player_context_condition(normalized.conditions)
                            ):
                                fb_sid = server_id or (referenced_sids[0] if len(referenced_sids) == 1 else "")
                                if fb_sid:
                                    fb_events = self.tracker.recent_event_records_multi(
                                        fb_sid,
                                        _PLAYER_FALLBACK_EVENT_KINDS,
                                        window_seconds=0,
                                    )
                                    if fb_events:
                                        last_ev = fb_events[-1]
                                        last_meta = last_ev.get("meta") or {}
                                        if isinstance(last_meta, dict) and last_meta.get("player"):
                                            for k in ("player", "xuid", "uuid", "edition"):
                                                if last_meta.get(k):
                                                    eff_trigger_meta[k] = last_meta[k]
                                    if not eff_trigger_meta.get("player"):
                                        online_cands = sorted(self.tracker.get_tracked_online_players(fb_sid))
                                        if not online_cands:
                                            from services.metrics_service import get_cached_player_snapshot

                                            snap = get_cached_player_snapshot(fb_sid)
                                            online_cands = list((snap or {}).get("names") or [])
                                        if online_cands:
                                            first_p = str(online_cands[0]).strip()
                                            ident = self.tracker.get_player_identity(fb_sid, first_p)
                                            eff_trigger_meta["player"] = first_p
                                            for k in ("xuid", "uuid", "edition"):
                                                if ident.get(k):
                                                    eff_trigger_meta[k] = ident[k]

                            run_task_kwargs: dict[str, Any] = {"run_mode": run_mode}
                            try:
                                _rt_sig = inspect.signature(run_profile_tasks)
                                _rt_params = _rt_sig.parameters
                                if "trigger_meta" in _rt_params or any(
                                    p.kind == inspect.Parameter.VAR_KEYWORD for p in _rt_params.values()
                                ):
                                    run_task_kwargs["trigger_meta"] = eff_trigger_meta or None
                            except (TypeError, ValueError):
                                run_task_kwargs["trigger_meta"] = eff_trigger_meta or None

                            exec_out = await run_profile_tasks(
                                db,
                                profile,
                                server_id,
                                **run_task_kwargs,
                            )
                            executed_any = True
                            if isinstance(exec_out, dict):
                                if exec_out.get("status") == "failed":
                                    run_status = "failed"
                                if isinstance(exec_out.get("results"), list):
                                    collected_results.extend(exec_out["results"])
                                if exec_out.get("summary") and not exec_summary:
                                    exec_summary = str(exec_out["summary"])
                                if exec_out.get("error_message") and not first_error_msg:
                                    first_error_msg = str(exec_out["error_message"])

                        if executed_any and run_mode != "test_safe":
                            self.tracker.mark_run(profile.id)
                            await db.execute(
                                update(SchedulerProfile)
                                .where(SchedulerProfile.id == profile_id)
                                .values(last_run=datetime.now(timezone.utc))
                            )
                            await db.commit()
                    except asyncio.CancelledError:
                        run_status = "aborted"
                        raise
                    except Exception as exc:  # noqa: BLE001
                        run_status = "failed"
                        exec_summary = exec_summary or str(exc)
                        first_error_msg = first_error_msg or str(exc)
                        logger.error("Profile %s execution error: %s", profile.id, str(exc))
                    finally:
                        if exclusive_acquired and normalized.execution.exclusive_group:
                            self.tracker.release_exclusive(normalized.execution.exclusive_group, profile.id)
                        if cur_task is not None and self._running_tasks.get(profile_id) is cur_task:
                            self._running_tasks.pop(profile_id, None)

                    if run_mode != "test_safe" and (executed_any or run_status != "success"):
                        finished_dt = datetime.now(timezone.utc)
                        duration_ms = max(0, int((finished_dt - run_started_dt).total_seconds() * 1000))
                        try:
                            from models import SchedulerExecutionLog

                            db.add(
                                SchedulerExecutionLog(
                                    profile_id=profile.id,
                                    server_id=profile.server_id,
                                    profile_name=profile.name,
                                    trigger_type=profile.trigger_type,
                                    run_mode=run_mode,
                                    status=run_status,
                                    started_at=run_started_dt,
                                    finished_at=finished_dt,
                                    duration_ms=duration_ms,
                                    summary=exec_summary,
                                    task_results_json=json.dumps(collected_results, ensure_ascii=False),
                                )
                            )
                            await db.commit()
                        except Exception:  # noqa: BLE001
                            await db.rollback()

                    if run_mode != "test_safe":
                        self._run_history_status[profile.id] = {
                            "status": run_status,
                            "started_at": run_started_at,
                            "exit_code": 0 if run_status == "success" else 1,
                            "timed_out": False,
                        }
                    if include_details:
                        out_payload: dict[str, Any] = {
                            "status": run_status,
                            "summary": exec_summary,
                            "results": collected_results,
                        }
                        if first_error_msg:
                            out_payload["error_message"] = first_error_msg
                        return out_payload
                    return {"status": run_status}
        finally:
            if waiter_registered:
                self._pending_event_waiters[profile_id] = max(
                    0, self._pending_event_waiters.get(profile_id, 1) - 1
                )
            if pre_acquired and lock.locked():
                lock.release()

    # --- 抑制チェック / 実行前承認 -------------------------------------------

    async def _create_pending_confirmation(
        self,
        db: Any,
        profile: Any,
        *,
        run_mode: str,
        server_id: Optional[str] = None,
        trigger_meta: Optional[dict[str, Any]] = None,
    ) -> Optional[str]:
        from models import SchedulerConfirmation
        from sqlalchemy import select

        await self.expire_confirmations(db)
        existing_res = await db.execute(
            select(SchedulerConfirmation)
            .where(SchedulerConfirmation.profile_id == profile.id)
            .where(SchedulerConfirmation.status == "pending")
            .order_by(SchedulerConfirmation.requested_at.desc())
        )
        existing = existing_res.scalars().first()
        if existing is not None:
            return existing.id

        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(minutes=30)
        run_ctx_payload: dict[str, Any] = {"run_mode": run_mode}
        if trigger_meta:
            run_ctx_payload["trigger_meta"] = dict(trigger_meta)
        conf = SchedulerConfirmation(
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
            type="schedule_confirmation",
            title=f"i18n:scheduler.notif_confirmation_title?profile={_i18n_param(profile.name)}",
            message=f"i18n:scheduler.notif_confirmation_message?profile={_i18n_param(profile.name)}",
            detail=detail,
            server_id=conf.server_id,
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
        EN: Transition the Notification linked to a scheduler confirmation request into a terminal state.
        JA: スケジュール確認リクエストに紐づく通知を、承認・拒否・期限切れに応じた完了状態へ更新する。
        """
        from models import Notification
        from sqlalchemy import select

        res = await db.execute(
            select(Notification)
            .where(Notification.type == "schedule_confirmation")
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
        EN: Mark pending scheduler confirmations whose expiration timestamp has elapsed as expired.
        JA: 有効期限を超過した承認待ちスケジュールリクエストを期限切れ(expired)へ更新する。
        """
        from models import SchedulerConfirmation
        from sqlalchemy import select

        now = datetime.now(timezone.utc)
        res = await db.execute(
            select(SchedulerConfirmation)
            .where(SchedulerConfirmation.status == "pending")
            .where(SchedulerConfirmation.expires_at <= now)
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
        from models import SchedulerConfirmation
        from sqlalchemy import select

        res = await db.execute(select(SchedulerConfirmation).where(SchedulerConfirmation.id == confirmation_id))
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
        if ctx_run_mode not in ("normal", "manual", "test_safe"):
            ctx_run_mode = "normal"

        ctx_trigger_meta = ctx.get("trigger_meta") if isinstance(ctx.get("trigger_meta"), dict) else None
        task = asyncio.create_task(
            self._execute_profile(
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
        from models import SchedulerConfirmation
        from sqlalchemy import select

        res = await db.execute(select(SchedulerConfirmation).where(SchedulerConfirmation.id == confirmation_id))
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

    async def _check_global_execution(
        self,
        profile: Any,
        exec_ctl: Any,
        *,
        run_mode: str = "normal",
        skip_confirmation: bool = False,
    ) -> Optional[str]:
        if exec_ctl.max_runs_per_period > 0 and exec_ctl.period_seconds > 0:
            count = self.tracker.runs_within(profile.id, exec_ctl.period_seconds)
            if count >= exec_ctl.max_runs_per_period:
                return "max_runs_reached"
        if exec_ctl.require_confirmation and not skip_confirmation and run_mode != "test_safe":
            return "awaiting_confirmation"
        if exec_ctl.exclusive_group:
            if run_mode == "test_safe":
                # EN: Read lock ownership without mutating shared exclusive locks during dry-run checks.
                # JA: ドライラン時は共有排他ロックを取得・変更せずに競合状態のみ読み取り評価する。
                cur_owner = self.tracker._exclusive.get(exec_ctl.exclusive_group)
                if cur_owner and cur_owner != profile.id:
                    return "exclusive_group_busy"
            elif not self.tracker.acquire_exclusive(exec_ctl.exclusive_group, profile.id):
                return "exclusive_group_busy"
        return None

    def _check_per_server_execution(
        self,
        exec_ctl: Any,
        runtime: dict,
        *,
        server_obj: Any = None,
    ) -> Optional[str]:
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
        if getattr(exec_ctl, "only_when_maintenance", False):
            in_maint = bool(getattr(server_obj, "maintenance_mode", False)) if server_obj is not None else False
            if not in_maint:
                return "skip_not_maintenance"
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

            detail = json.dumps({"suppressed": reason, "evaluation_notes": reasons or []}, ensure_ascii=False)
            async with AsyncSessionLocal() as db:
                await NotificationService.create(
                    db,
                    type="schedule_suppressed",
                    title=f"i18n:scheduler.notif_suppressed_title?profile={_i18n_param(profile.name)}",
                    message=f"i18n:scheduler.suppressed_reason_{reason}",
                    detail=detail,
                    server_id=server_id or profile.server_id,
                    status="failed",
                    progress=100,
                )
        except Exception as exc:  # noqa: BLE001
            logger.warning("record_suppression failed: %s", exc)

    async def run_now(
        self,
        profile_id: str,
        run_mode: str = "manual",
        *,
        bypass_conditions: bool = False,
    ) -> Optional[dict[str, Any]]:
        """
        EN: Trigger immediate on-demand manual execution of scheduled task in specified run mode.
        JA: 指定された実行モードでスケジュールタスクのオンデマンド即時手動実行を起動する。
        """
        return await self._execute_profile(
            profile_id,
            run_mode=run_mode or "manual",
            skip_conditions=bool(bypass_conditions),
            include_details=True,
        )

    # ------------------------------------------------------------------ external hooks

    def record_backup_event(self, server_id: Optional[str], kind: str, value: Any = None) -> None:
        try:
            self.tracker.record_event(server_id or "", f"backup.{kind}")
        except Exception:  # noqa: BLE001
            pass
