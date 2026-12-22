# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Isolated dry-run simulation engine evaluating scheduler triggers and sequential task chains without production side effects.
JA: 本番状態・プロセス・DB・通知に一切影響を与えず、スケジューラのトリガー判定とタスク連鎖を仮想評価する完全隔離ドライランエンジン。
"""

from __future__ import annotations

import logging
import re
import shlex
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Any, Optional

from models import BackupProfile, DiscordCredentialSet, MinecraftServer, SchedulerProfile
from schemas import SCHEDULER_DRY_RUN_MOCK_EVENTS, SchedulerDryRunRequest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from .condition_eval import _metric_key_for, _resolve_leaf_runtime, evaluate_conditions
from .cron_utils import is_within_schedule_window, next_runs_for_schedule
from .models import ConditionGroup, ConditionLeaf, ExecutionControl
from .normalize import collect_referenced_server_ids, normalize_profile_config
from .runtime_resolver import build_runtime_state
from .server_status_bridge import check_server_tag_filter
from .state_tracker import SchedulerStateTracker
from .task_definitions import get_task_definition
from .task_executor import _mask_result_detail
from .task_handler_io import _headers_to_dict, _safe_headers_for_log, _safe_url_for_log
from .task_handler_wait import _compute_relative_seconds, _normalize_weekdays, _parse_time_of_day
from .task_normalize import mask_task_for_log, parse_tasks_field, validate_task, visible_params
from .tz_utils import parse_local_datetime, resolve_task_timezone, resolve_zoneinfo

logger = logging.getLogger(__name__)

# EN: Canonical synthetic trigger event whitelist shared with request validation schemas.
# JA: リクエストスキーマ検証と共有するドライラン用仮想トリガーイベント種別ホワイトリスト。
ALLOWED_MOCK_EVENTS: tuple[str, ...] = SCHEDULER_DRY_RUN_MOCK_EVENTS

_OS_REBOOT_RE = re.compile(
    r"(?:^|[;&|\s\(])(?:sudo\s+)?(?:(?:/s?bin/|/usr/s?bin/)?(?:reboot|init\s+6)"
    r"|systemctl\s+reboot|shutdown\b[^\n;|&]*(?:\s-r\b|\s--reboot\b)|restart-computer\b)",
    re.IGNORECASE,
)
_OS_SHUTDOWN_RE = re.compile(
    r"(?:^|[;&|\s\(])(?:sudo\s+)?(?:(?:/s?bin/|/usr/s?bin/)?(?:poweroff|halt|init\s+0)"
    r"|systemctl\s+(?:poweroff|halt)|shutdown\b(?![^\n;|&]*(?:\s-r\b|\s--reboot\b))|stop-computer\b)",
    re.IGNORECASE,
)


@dataclass
class VirtualSimState:
    """
    EN: Ephemeral per-server state tracked sequentially across dry-run task steps.
    JA: ドライランの各タスクステップ間で逐次引き継がれるサーバー別の一時仮想状態。
    """

    server_id: Optional[str]
    virtual_server_status: str
    virtual_clock: datetime
    tracker: SchedulerStateTracker
    os_power_state: str = "online"
    os_reboot_count: int = 0
    server_statuses: dict[str, str] = field(default_factory=dict)

    def get_status(self, target_server_id: Optional[str]) -> str:
        """
        EN: Read simulated server status for the given target server ID, falling back to profile default status.
        JA: 指定された対象サーバー ID の仮想ステータスを返し、未登録時はプロファイル既定ステータスを返す。
        """
        if target_server_id and target_server_id in self.server_statuses:
            return self.server_statuses[target_server_id]
        return self.virtual_server_status

    def set_status(self, target_server_id: Optional[str], status: str) -> None:
        """
        EN: Update simulated power status for target server ID and keep profile default status synchronized.
        JA: 対象サーバー ID の仮想ステータスを更新し、必要に応じプロファイル既定ステータスと同期する。
        """
        if target_server_id:
            self.server_statuses[target_server_id] = status
        if not target_server_id or target_server_id == self.server_id:
            self.virtual_server_status = status


def _detect_os_power_command(raw_script: str) -> Optional[str]:
    """
    EN: Detect host OS reboot or shutdown instructions within script text while ignoring comment lines.
    JA: コメント行を除外したスクリプト本文から OS 再起動または電源停止命令を検出する。
    """
    active_lines = [
        line.strip()
        for line in (raw_script or "").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    cleaned = "\n".join(active_lines)
    if not cleaned:
        return None
    if _OS_REBOOT_RE.search(cleaned):
        return "os_reboot"
    if _OS_SHUTDOWN_RE.search(cleaned):
        return "os_shutdown"
    return None


def _clone_tracker(source: SchedulerStateTracker) -> SchedulerStateTracker:
    """
    EN: Deep-clone live SchedulerStateTracker without sharing mutable collections or the singleton slot.
    JA: シングルトン参照を汚さずに稼働中トラッカーの内部辞書を独立複製する。
    """
    cloned = SchedulerStateTracker()
    cloned._continuous = {k: dict(v) for k, v in source._continuous.items()}
    for key, events in source._events.items():
        cloned._events[key] = deque(events, maxlen=events.maxlen)
    cloned._cooldowns = dict(source._cooldowns)
    cloned._exclusive = dict(source._exclusive)
    for key, history in source._run_history.items():
        cloned._run_history[key] = deque(history, maxlen=history.maxlen)
    cloned._external_events = deque((dict(ev) for ev in source._external_events), maxlen=source._external_events.maxlen)
    cloned._sustained_true = dict(source._sustained_true)
    cloned._leaf_states = {k: dict(v) for k, v in source._leaf_states.items()}
    cloned._leaf_cooldowns = dict(source._leaf_cooldowns)
    return cloned


def _inject_mock_events(
    tracker: SchedulerStateTracker,
    mock_events: list[str],
    target_ids: list[Optional[str]],
    at: datetime,
) -> list[str]:
    """
    EN: Inject validated synthetic events strictly into the temporary cloned tracker.
    JA: バリデーション済みの仮想トリガーイベントを一時複製トラッカーにのみ注入する。
    """
    applied: list[str] = []
    allowed_set = set(ALLOWED_MOCK_EVENTS)
    scopes: list[str] = [""] + [sid for sid in target_ids if sid]
    for ev in mock_events:
        name = str(ev or "").strip()
        if name not in allowed_set:
            continue
        applied.append(name)
        for scope_id in scopes:
            tracker.record_event(scope_id, name, at=at)
        if name.startswith("update."):
            kind_only = name.split(".", 1)[1]
            tracker.push_external_event(
                {
                    "kind": kind_only,
                    "value": "simulated",
                    "at": at.isoformat(),
                    "simulated": True,
                }
            )
    return applied


def _make_server_proxy(
    server_obj: MinecraftServer,
    live_status: Optional[str],
    request: SchedulerDryRunRequest,
) -> SimpleNamespace:
    """
    EN: Build a detached read-only proxy object reflecting virtual overrides without mutating ORM rows.
    JA: ORM インスタンスを汚染せずに仮想ステータスおよびメンテナンス設定を反映した読み取り専用プロキシを作成する。
    """
    effective_status = request.mock_server_status or live_status or getattr(server_obj, "status", "stopped") or "stopped"
    effective_maint = (
        request.mock_maintenance_mode
        if request.mock_maintenance_mode is not None
        else bool(getattr(server_obj, "maintenance_mode", False))
    )
    return SimpleNamespace(
        id=server_obj.id,
        name=server_obj.name,
        display_name=getattr(server_obj, "display_name", None) or server_obj.name,
        status=effective_status,
        server_type=getattr(server_obj, "server_type", ""),
        maintenance_mode=effective_maint,
        directory=getattr(server_obj, "directory", ""),
        tags=list(getattr(server_obj, "tags", None) or []),
    )


def _apply_runtime_overrides(
    runtime: dict[str, Any],
    server_proxy: Optional[SimpleNamespace],
    request: SchedulerDryRunRequest,
    effective_now: datetime,
) -> None:
    """
    EN: Apply non-destructive mock metrics and baseline status onto a read-only runtime snapshot.
    JA: 読み取り専用ランタイムスナップショットへ基準状態とリクエスト指定の仮想メトリクスを上書き適用する。
    """
    metrics: dict[str, Any] = runtime.setdefault("metrics", {})
    runtime["now"] = effective_now

    if server_proxy is not None and "server_status" not in metrics:
        metrics["server_status"] = server_proxy.status

    if request.mock_server_status:
        metrics["server_status"] = request.mock_server_status
        if request.mock_server_status != "running":
            # EN: Prevent live running telemetry from falsely triggering mc_perf rules when simulating a non-running server.
            # JA: 非稼働状態の仮想テスト中に実サーバーの稼働メトリクスで誤判定されないよう性能指標を除去する。
            for k in ("mc_tps", "mc_mspt", "mc_tick_lag_ms", "mc_entity_count", "mc_tile_entity_count"):
                metrics.pop(k, None)
            if request.mock_player_count is None:
                metrics["player_count"] = 0
                metrics["player_count_change"] = 0

    if "server_status" in metrics:
        runtime["server_status"] = metrics["server_status"]
    elif server_proxy is not None:
        runtime["server_status"] = server_proxy.status

    if request.mock_player_count is not None:
        prev_count = int(metrics.get("player_count") or 0)
        metrics["player_count"] = request.mock_player_count
        metrics["player_count_change"] = request.mock_player_count - prev_count

    if request.mock_tps is not None:
        metrics["mc_tps"] = float(request.mock_tps)
        runtime["server_status"] = metrics.get("server_status") or "running"
        metrics.setdefault("server_status", "running")


def _collect_leaves(node: Any) -> list[ConditionLeaf]:
    """
    EN: Flatten ConditionGroup tree into an ordered list of leaf nodes for trace inspection.
    JA: 条件ツリーから診断表示用のリーフノード一覧を順序付きで抽出する。
    """
    if isinstance(node, ConditionLeaf):
        return [node]
    if isinstance(node, ConditionGroup):
        out: list[ConditionLeaf] = []
        for child in node.children:
            out.extend(_collect_leaves(child))
        return out
    return []


def _build_leaf_traces(
    conditions: ConditionGroup,
    runtime: dict[str, Any],
    base_tracker: SchedulerStateTracker,
) -> list[dict[str, Any]]:
    """
    EN: Evaluate each condition leaf against an isolated tracker clone to report observed values and pass/fail reasons.
    JA: 条件ツリー内の各リーフを独立複製トラッカー上で個別評価し、実測・仮想値と成否理由を診断トレース化する。
    """
    leaves = _collect_leaves(conditions)
    traces: list[dict[str, Any]] = []
    for idx, leaf in enumerate(leaves):
        leaf_reasons: list[str] = []
        single_group = ConditionGroup(op="and", children=[leaf])
        # EN: Clone per leaf so evaluating diagnostics never mutates sibling debounce or cooldown state.
        # JA: リーフ間の状態干渉を防ぐため個別複製トラッカーで評価する。
        leaf_tracker = _clone_tracker(base_tracker)
        passed = evaluate_conditions(single_group, runtime, leaf_tracker, leaf_reasons)
        eff_sid = leaf.target_server_id or runtime.get("server_id") or runtime.get("default_target_server_id") or ""
        leaf_runtime = _resolve_leaf_runtime(runtime, eff_sid)
        leaf_metrics = leaf_runtime.get("metrics") or {}
        eff_kind = "count" if (leaf.category == "player" and leaf.kind == "online_count") else leaf.kind
        metric_key = _metric_key_for(leaf.category, eff_kind)
        observed: Any = leaf_metrics.get(metric_key) if metric_key else None
        if observed is None and leaf.category == "server_state" and eff_kind == "consecutive_start_failed":
            observed = base_tracker.consecutive_events_since(
                eff_sid,
                ("server_state.start_failed",),
                "server_state.start_complete",
            )
        if observed is None and "." not in str(eff_kind):
            ev_key = f"{leaf.category}.{eff_kind}"
            last_ev = base_tracker.last_event_at(eff_sid, ev_key)
            if last_ev is not None:
                observed = f"event@{last_ev.isoformat()}"
        traces.append(
            {
                "index": idx,
                "category": leaf.category,
                "kind": eff_kind,
                "operator": leaf.operator,
                "expected": leaf.value,
                "expected2": leaf.value2,
                "negate": leaf.negate,
                "target_server_id": leaf.target_server_id or "",
                "observed": observed,
                "passed": bool(passed),
                "reasons": leaf_reasons,
            }
        )
    return traces


def _check_per_server_guards(
    exec_ctl: ExecutionControl,
    runtime: dict[str, Any],
    server_proxy: Optional[SimpleNamespace],
    tracker: SchedulerStateTracker,
    profile_id: str,
) -> tuple[bool, list[str]]:
    """
    EN: Evaluate per-server execution guards without writing suppressions or recording events.
    JA: DB 抑制記録を残さずにサーバー単位の実行ガード条件（稼働状態・メンテナンス・タグ）を非破壊評価する。
    """
    reasons: list[str] = []
    if server_proxy is not None:
        tag_block = check_server_tag_filter(exec_ctl, server_proxy)
        if tag_block:
            reasons.append(tag_block)

    metrics = runtime.get("metrics") or {}
    status = str(runtime.get("server_status") or metrics.get("server_status") or "stopped")
    player_count = int(metrics.get("player_count") or 0)

    if exec_ctl.only_when_running and status != "running":
        reasons.append("skip_not_running")
    if exec_ctl.only_when_stopped and status != "stopped":
        reasons.append("skip_not_stopped")
    if exec_ctl.only_when_empty and player_count > 0:
        reasons.append("skip_not_empty")
    if exec_ctl.only_when_healthy and status != "running":
        reasons.append("skip_not_healthy")
    if exec_ctl.only_when_unhealthy and status in ("running", "stopped"):
        reasons.append("skip_not_unhealthy")
    if getattr(exec_ctl, "only_when_maintenance", False):
        in_maint = bool(getattr(server_proxy, "maintenance_mode", False)) if server_proxy is not None else False
        if not in_maint:
            reasons.append("skip_not_maintenance")
    if getattr(exec_ctl, "cooldown_seconds", 0) > 0:
        if tracker.cooldown_active(profile_id, exec_ctl.cooldown_seconds, now=runtime.get("now")):
            reasons.append("cooldown_active")

    return len(reasons) == 0, reasons


async def _compute_virtual_wait_seconds(
    db: AsyncSession,
    params: dict[str, Any],
    virtual_clock: datetime,
) -> tuple[int, str, str]:
    """
    EN: Compute wait task seconds deterministically relative to virtual_clock without sleeping.
    JA: 実スリープを伴わずに仮想時計を基準とした待機タスクの計算秒数を算出する。
    """
    mode = str(params.get("mode") or "relative").strip().lower()
    task_tz = str(params.get("timezone") or "").strip()
    tz_name = await resolve_task_timezone(db, task_tz)
    zi = resolve_zoneinfo(tz_name)
    base_local = virtual_clock.astimezone(zi)

    if mode == "datetime":
        raw = str(params.get("run_at") or "").strip()
        if not raw:
            return 0, mode, "run_at_empty"
        target = parse_local_datetime(raw, tz_name)
        if target is None:
            return 0, mode, "run_at_invalid"
        diff = (target - base_local).total_seconds()
        if diff <= 0:
            return 0, mode, "run_at_past"
        return min(int(diff), 60 * 60 * 24 * 30), mode, "ok"

    if mode == "weekly":
        weekdays = _normalize_weekdays(params.get("weekdays"))
        if not weekdays:
            return 0, mode, "weekdays_empty"
        h, m, s = _parse_time_of_day(params.get("time_of_day"))
        candidate: Optional[datetime] = None
        for offset in range(0, 8):
            day = base_local + timedelta(days=offset)
            if (day.isoweekday() % 7) not in weekdays:
                continue
            target = day.replace(hour=h, minute=m, second=s, microsecond=0)
            if target > base_local:
                candidate = target
                break
        if candidate is None:
            return 0, mode, "weekday_not_found"
        diff = (candidate - base_local).total_seconds()
        return min(int(diff), 60 * 60 * 24 * 30), mode, "ok"

    return _compute_relative_seconds(params), "relative", "ok"


async def _simulate_single_task(
    db: AsyncSession,
    task: dict[str, Any],
    sim_state: VirtualSimState,
    servers_by_id: dict[str, SimpleNamespace],
) -> dict[str, Any]:
    """
    EN: Simulate one normalized task step strictly in memory while evolving VirtualSimState cleanly.
    JA: 単一タスクを完全にメモリ内のみで仮想実行し、仮想状態遷移とプレビュー詳細を返却する。
    """
    task_type = str(task.get("task_type") or "")
    params = dict(task.get("params") or {})
    task_sid = str(sim_state.server_id or task.get("server_id") or params.get("server_id") or "").strip() or None
    status_before = sim_state.get_status(task_sid)
    clock_before = sim_state.virtual_clock.isoformat()
    masked_task = mask_task_for_log(task)

    if not task.get("enabled", True):
        return {
            "task_type": task_type,
            "label": task.get("label") or "",
            "server_id": task_sid,
            "status": "disabled",
            "ok": True,
            "skipped": True,
            "message": "task_disabled",
            "status_before": status_before,
            "status_after": status_before,
            "clock_before": clock_before,
            "clock_after": clock_before,
            "os_power_simulated": None,
            "preview": {},
            "task": masked_task,
        }

    valid, val_err = validate_task(task)
    if not valid:
        return {
            "task_type": task_type,
            "label": task.get("label") or "",
            "server_id": task_sid,
            "status": "invalid",
            "ok": False,
            "skipped": True,
            "message": f"invalid:{val_err}",
            "status_before": status_before,
            "status_after": status_before,
            "clock_before": clock_before,
            "clock_after": clock_before,
            "os_power_simulated": None,
            "preview": {"validation_error": val_err},
            "task": masked_task,
        }

    if get_task_definition(task_type) is None:
        return {
            "task_type": task_type,
            "label": task.get("label") or "",
            "server_id": task_sid,
            "status": "skipped",
            "ok": True,
            "skipped": True,
            "message": f"no-op:{task_type}",
            "status_before": status_before,
            "status_after": status_before,
            "clock_before": clock_before,
            "clock_after": clock_before,
            "os_power_simulated": None,
            "preview": {},
            "task": masked_task,
        }

    step_status = "simulated"
    ok = True
    skipped = False
    message = f"simulated:{task_type}"
    os_power_sim: Optional[str] = None
    preview: dict[str, Any] = {}

    if task_type == "server_start":
        if not task_sid:
            ok, step_status, message = False, "failed", "server_id_required"
        elif status_before == "running":
            step_status, skipped, message = "skipped", True, "already_running_simulated"
        else:
            sim_state.set_status(task_sid, "running")
            sim_state.tracker.record_event(task_sid, "server_state.start_complete", at=sim_state.virtual_clock)
            message = "simulated_server_start"
            preview["transition"] = f"{status_before} -> running"

    elif task_type in ("server_stop", "server_force_stop"):
        if not task_sid:
            ok, step_status, message = False, "failed", "server_id_required"
        elif status_before == "stopped":
            step_status, skipped, message = "skipped", True, "already_stopped_simulated"
        else:
            sim_state.set_status(task_sid, "stopped")
            sim_state.tracker.record_event(task_sid, "server_state.stop_complete", at=sim_state.virtual_clock)
            message = f"simulated_{task_type}"
            preview["transition"] = f"{status_before} -> stopped"

    elif task_type in ("server_restart", "server_force_restart"):
        if not task_sid:
            ok, step_status, message = False, "failed", "server_id_required"
        else:
            sim_state.set_status(task_sid, "running")
            sim_state.tracker.record_event(task_sid, "server_state.stop_complete", at=sim_state.virtual_clock)
            sim_state.tracker.record_event(task_sid, "server_state.start_complete", at=sim_state.virtual_clock)
            message = f"simulated_{task_type}"
            preview["transition"] = f"{status_before} -> stopping -> starting -> running"

    elif task_type == "command":
        cmd = str(params.get("command") or "").strip()
        if not task_sid:
            ok, step_status, message = False, "failed", "server_id_required"
        elif not cmd:
            ok, step_status, message = False, "failed", "empty_command"
        elif status_before != "running":
            step_status, skipped, message = "skipped", True, "server_not_running_simulated"
            preview = {"command": cmd[:200], "virtual_server_status": status_before}
        else:
            message = "simulated_command_dispatch"
            preview = {"command": cmd[:200], "delivery": "virtual_console_stdin"}

    elif task_type == "wait":
        seconds, mode, reason = await _compute_virtual_wait_seconds(db, params, sim_state.virtual_clock)
        if seconds > 0:
            sim_state.virtual_clock = sim_state.virtual_clock + timedelta(seconds=seconds)
            message = f"simulated_wait:{mode}:{seconds}s"
        else:
            step_status, skipped = "skipped", (reason != "ok")
            message = f"wait_skipped:{mode}:{reason}"
        preview = {
            "mode": mode,
            "computed_seconds": seconds,
            "reason": reason,
            "zero_real_delay": True,
        }

    elif task_type == "notify":
        title = str(params.get("title") or "").strip()
        body = str(params.get("body") or "").strip()
        if not title:
            ok, step_status, message = False, "failed", "notify_title_required"
        elif not body:
            ok, step_status, message = False, "failed", "notify_body_required"
        else:
            message = "simulated_notify_no_db_write"
            preview = {
                "title": title[:120],
                "body_preview": body[:200],
                "category": str(params.get("category") or "info"),
            }

    elif task_type in ("webhook", "http_request"):
        from services.webhook_guard import validate_webhook_url

        url = str(params.get("url") or "").strip()
        method = str(params.get("method") or ("POST" if task_type == "webhook" else "GET")).upper().strip()
        if not url:
            ok, step_status, message = False, "failed", "url_required"
        else:
            is_safe, ssrf_reason = await validate_webhook_url(url, resolve_dns=False)
            if not is_safe:
                ok, step_status, message = False, "failed", f"ssrf_rejected:{ssrf_reason}"
            else:
                message = "simulated_http_no_network"
                headers = _headers_to_dict(params.get("headers"))
                preview = {
                    "method": method,
                    "url": _safe_url_for_log(url),
                    "request_headers": _safe_headers_for_log(headers),
                    "network_call_blocked": True,
                }

    elif task_type == "discord_send":
        mode = str(params.get("mode") or "webhook").strip().lower()
        cred_id = str(
            params.get("webhook_credential_id" if mode == "webhook" else "bot_credential_id") or ""
        ).strip()
        cred_found: Optional[bool] = None
        if cred_id:
            cres = await db.execute(select(DiscordCredentialSet).where(DiscordCredentialSet.id == cred_id))
            cred = cres.scalar_one_or_none()
            cred_found = bool(cred and cred.is_enabled)
            if cred_found is False:
                ok, step_status, message = False, "failed", "discord_credential_unavailable"
        if ok:
            message = "simulated_discord_no_network"
        preview = {
            "mode": mode,
            "credential_id": cred_id or None,
            "credential_valid": cred_found,
            "content_preview": str(params.get("content") or "")[:200],
            "embed_enabled": bool(params.get("embed_enabled")),
            "network_call_blocked": True,
        }

    elif task_type == "backup_run_profile":
        b_id = str(params.get("profile_id") or "").strip()
        if not b_id or not task_sid:
            ok, step_status, message = False, "failed", "backup_profile_or_server_missing"
        else:
            bres = await db.execute(select(BackupProfile).where(BackupProfile.id == b_id))
            bprof = bres.scalar_one_or_none()
            if not bprof:
                ok, step_status, message = False, "failed", "backup_profile_not_found"
            elif bprof.server_id and bprof.server_id != task_sid:
                ok, step_status, message = False, "failed", "backup_profile_server_mismatch"
            else:
                message = "simulated_backup_no_io"
                sim_state.tracker.record_event(task_sid, "backup.completed", at=sim_state.virtual_clock)
                preview = {"backup_profile_id": bprof.id, "backup_profile_name": bprof.name, "io_blocked": True}

    elif task_type == "clone_server":
        if not task_sid or task_sid not in servers_by_id:
            ok, step_status, message = False, "failed", "source_server_not_found"
        else:
            src = servers_by_id[task_sid]
            from .timezone_resolver import resolve_tz
            from .tz_utils import get_app_timezone

            raw_template = str(params.get("name_template") or "{server_name} - Clone").strip()
            app_tz = await get_app_timezone(db)
            today_str = sim_state.virtual_clock.astimezone(resolve_tz(app_tz)).strftime("%Y-%m-%d")
            target_name = (
                raw_template.replace("{server_name}", src.name)
                .replace("{date}", today_str)
                .replace("YYYY-MM-DD", today_str)
                .strip()
            )
            message = "simulated_clone_no_io"
            preview = {
                "source_server_id": task_sid,
                "generated_name": target_name,
                "overwrite_existing": bool(params.get("overwrite_existing", True)),
                "io_blocked": True,
            }

    elif task_type in ("schedule_enable", "schedule_disable"):
        target_pid = str(params.get("target_profile_id") or "").strip()
        if not target_pid:
            ok, step_status, message = False, "failed", "target_profile_id_required"
        else:
            pres = await db.execute(select(SchedulerProfile).where(SchedulerProfile.id == target_pid))
            tprof = pres.scalar_one_or_none()
            if not tprof:
                ok, step_status, message = False, "failed", "target_profile_not_found"
            else:
                message = f"simulated_{task_type}_no_db_write"
                preview = {
                    "target_profile_id": target_pid,
                    "target_profile_name": tprof.name,
                    "current_enabled": bool(tprof.is_enabled),
                    "simulated_next_enabled": task_type == "schedule_enable",
                }

    elif task_type == "script":
        script_body = str(params.get("script") or "").strip()
        shell = str(params.get("shell") or "bash").strip()
        if not script_body:
            ok, step_status, message = False, "failed", "empty_script"
        else:
            if shell not in ("bash", "sh", "powershell", "cmd"):
                try:
                    shlex.split(script_body)
                except ValueError as exc:
                    ok, step_status, message = False, "failed", f"invalid_script:{exc}"
            if ok:
                os_power_sim = _detect_os_power_command(script_body)
                if os_power_sim == "os_reboot":
                    sim_state.os_power_state = "rebooting_simulated"
                    sim_state.os_reboot_count += 1
                    sim_state.virtual_server_status = "stopped"
                    for tracked_sid in list(sim_state.server_statuses):
                        sim_state.server_statuses[tracked_sid] = "stopped"
                    sim_state.tracker.record_event("", "host.host_started", at=sim_state.virtual_clock)
                    message = "simulated_os_reboot_intercepted"
                elif os_power_sim == "os_shutdown":
                    sim_state.os_power_state = "shutdown_simulated"
                    sim_state.virtual_server_status = "stopped"
                    for tracked_sid in list(sim_state.server_statuses):
                        sim_state.server_statuses[tracked_sid] = "stopped"
                    message = "simulated_os_shutdown_intercepted"
                else:
                    message = "simulated_script_no_subprocess"
                preview = {
                    "shell": shell,
                    "script_preview": script_body[:200],
                    "os_power_action": os_power_sim,
                    "subprocess_blocked": True,
                }

    safe_detail = _mask_result_detail(task, preview)
    return {
        "task_type": task_type,
        "label": task.get("label") or "",
        "server_id": task_sid,
        "status": step_status,
        "ok": ok,
        "skipped": skipped,
        "message": message,
        "status_before": status_before,
        "status_after": sim_state.get_status(task_sid),
        "clock_before": clock_before,
        "clock_after": sim_state.virtual_clock.isoformat(),
        "os_power_simulated": os_power_sim,
        "preview": safe_detail,
        "task": masked_task,
    }


def _blocked_task_preview(task: dict[str, Any], server_id: Optional[str], virtual_status: str, now: datetime) -> dict[str, Any]:
    """
    EN: Build a non-executed step summary when trigger conditions prevented task execution.
    JA: トリガー条件不成立時に予定タスク構成のみを提示する未実行プレビューステップを生成する。
    """
    return {
        "task_type": str(task.get("task_type") or ""),
        "label": task.get("label") or "",
        "server_id": str(task.get("server_id") or server_id or "").strip() or None,
        "status": "blocked_by_conditions",
        "ok": True,
        "skipped": True,
        "message": "blocked_by_conditions",
        "status_before": virtual_status,
        "status_after": virtual_status,
        "clock_before": now.isoformat(),
        "clock_after": now.isoformat(),
        "os_power_simulated": _detect_os_power_command(str((task.get("params") or {}).get("script") or ""))
        if task.get("task_type") == "script"
        else None,
        "preview": {"note": "skipped_because_triggers_failed"},
        "task": mask_task_for_log(task),
    }


async def simulate_profile_dry_run(
    db: AsyncSession,
    profile: SchedulerProfile,
    request: SchedulerDryRunRequest,
    *,
    live_tracker: SchedulerStateTracker,
    run_history_status: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """
    EN: Run complete in-memory simulation for a scheduler profile covering trigger evaluation and virtual task chaining.
    JA: トリガー評価および仮想タスク状態連鎖を含むスケジューラプロファイルの完全インメモリシミュレーションを実行する。
    """
    from services.minecraft import MinecraftManager
    from services.scheduler_engine.tz_utils import get_app_timezone

    normalized = normalize_profile_config(profile.trigger_type, profile.trigger_config, profile.server_id)
    if not (normalized.schedule.timezone or "").strip():
        normalized.schedule.timezone = await get_app_timezone(db)
    effective_now = (
        request.simulated_now.replace(tzinfo=timezone.utc)
        if request.simulated_now and request.simulated_now.tzinfo is None
        else (request.simulated_now.astimezone(timezone.utc) if request.simulated_now else datetime.now(timezone.utc))
    )

    within_window, window_reason = is_within_schedule_window(normalized.schedule, now=effective_now)
    next_runs = next_runs_for_schedule(normalized.schedule.to_dict(), count=3, base=effective_now)

    srv_result = await db.execute(select(MinecraftServer).options(selectinload(MinecraftServer.tags)))
    db_servers = srv_result.scalars().all()
    proxy_servers: list[SimpleNamespace] = []
    for srv in db_servers:
        proc = MinecraftManager.get(srv.id)
        live_status = getattr(proc, "status", None) if proc else None
        proxy_servers.append(_make_server_proxy(srv, live_status, request))
    servers_by_id = {s.id: s for s in proxy_servers}
    referenced_sids = collect_referenced_server_ids(normalized, profile)

    if profile.server_id:
        target_ids: list[Optional[str]] = [profile.server_id]
    elif normalized.targets.mode == "single" and normalized.targets.server_ids:
        target_ids = [normalized.targets.server_ids[0]]
    else:
        target_ids = [None]
    raw_target_ids = list(referenced_sids)
    target_empty = False

    sim_tracker = _clone_tracker(live_tracker)
    event_scopes: list[Optional[str]] = list(target_ids) + [sid for sid in referenced_sids if sid not in target_ids]
    applied_events = _inject_mock_events(sim_tracker, request.mock_events, event_scopes, effective_now)

    exec_ctl = normalized.execution
    runs_in_period = (
        sim_tracker.runs_within(profile.id, exec_ctl.period_seconds, now=effective_now)
        if exec_ctl.period_seconds > 0
        else 0
    )
    exclusive_owner = sim_tracker._exclusive.get(exec_ctl.exclusive_group) if exec_ctl.exclusive_group else None
    global_reason: Optional[str] = None
    if exec_ctl.max_runs_per_period > 0 and exec_ctl.period_seconds > 0 and runs_in_period >= exec_ctl.max_runs_per_period:
        global_reason = "max_runs_reached"
    elif exclusive_owner and exclusive_owner != profile.id:
        global_reason = "exclusive_group_busy"
    global_ok = global_reason is None

    raw_tasks = parse_tasks_field(profile.tasks, profile.server_id)
    for task in raw_tasks:
        task["params"] = visible_params(task)

    deps_snapshot = dict(run_history_status)
    server_traces: list[dict[str, Any]] = []
    initial_status_map = {s.id: s.status for s in proxy_servers}

    for sid in target_ids:
        proxy = servers_by_id.get(sid) if sid else None
        runtime = build_runtime_state(sid, read_only=True)
        runtime["read_only"] = True
        runtime["dependencies"] = deps_snapshot
        runtime["profile_id"] = profile.id
        runtime["_dry_run_override_fn"] = lambda srv_rt, target_sid: _apply_runtime_overrides(
            srv_rt,
            servers_by_id.get(target_sid),
            request,
            effective_now,
        )
        if sid is None and len(referenced_sids) == 1:
            runtime["default_target_server_id"] = referenced_sids[0]
        _apply_runtime_overrides(runtime, proxy, request, effective_now)

        leaf_traces = _build_leaf_traces(normalized.conditions, runtime, sim_tracker)
        cond_reasons: list[str] = []
        cond_ok = evaluate_conditions(normalized.conditions, runtime, sim_tracker, cond_reasons)
        if sid is None and referenced_sids:
            guard_reasons_acc: list[str] = []
            guards_ok = True
            for ref_sid in referenced_sids:
                ref_rt = _resolve_leaf_runtime(runtime, ref_sid)
                ref_ok, ref_reasons = _check_per_server_guards(
                    exec_ctl,
                    ref_rt,
                    servers_by_id.get(ref_sid),
                    sim_tracker,
                    profile.id,
                )
                if not ref_ok:
                    guards_ok = False
                    for rr in ref_reasons:
                        if rr not in guard_reasons_acc:
                            guard_reasons_acc.append(rr)
            guard_reasons = guard_reasons_acc
        else:
            guards_ok, guard_reasons = _check_per_server_guards(exec_ctl, runtime, proxy, sim_tracker, profile.id)

        if target_empty and not request.bypass_conditions:
            would_execute = False
            guard_reasons = ["no_matching_target_servers"] + guard_reasons
        elif request.bypass_conditions:
            would_execute = True
        else:
            would_execute = within_window and global_ok and cond_ok and guards_ok

        snap_rt = (
            _resolve_leaf_runtime(runtime, referenced_sids[0])
            if (sid is None and len(referenced_sids) == 1)
            else runtime
        )
        snap_proxy = servers_by_id.get(referenced_sids[0]) if (sid is None and len(referenced_sids) == 1) else proxy
        initial_status = str(snap_rt.get("server_status") or (snap_proxy.status if snap_proxy else "stopped") or "stopped")
        sim_state = VirtualSimState(
            server_id=sid,
            virtual_server_status=initial_status,
            virtual_clock=effective_now,
            tracker=_clone_tracker(sim_tracker),
            server_statuses=dict(initial_status_map),
        )

        task_steps: list[dict[str, Any]] = []
        aborted = False
        for task in raw_tasks:
            if not would_execute or aborted:
                task_sid = str(sid or task.get("server_id") or (task.get("params") or {}).get("server_id") or "").strip() or None
                task_steps.append(
                    _blocked_task_preview(task, sid, sim_state.get_status(task_sid), sim_state.virtual_clock)
                )
                continue
            step = await _simulate_single_task(db, task, sim_state, servers_by_id)
            task_steps.append(step)
            if (not step["ok"]) and (not task.get("continue_on_failure")):
                aborted = True

        server_traces.append(
            {
                "server_id": sid,
                "server_name": (proxy.display_name if proxy else None),
                "initial_server_status": initial_status,
                "final_virtual_server_status": sim_state.virtual_server_status,
                "os_power_state": sim_state.os_power_state,
                "os_reboot_count": sim_state.os_reboot_count,
                "runtime_snapshot": {
                    "server_status": snap_rt.get("server_status") or "unknown",
                    "player_count": (snap_rt.get("metrics") or {}).get("player_count"),
                    "mc_tps": (snap_rt.get("metrics") or {}).get("mc_tps"),
                    "host_cpu_percent": (snap_rt.get("metrics") or {}).get("host_cpu_percent"),
                    "host_ram_percent": (snap_rt.get("metrics") or {}).get("host_ram_percent"),
                    "maintenance_mode": bool(getattr(snap_proxy, "maintenance_mode", False)) if snap_proxy else False,
                },
                "condition_check": {
                    "passed": bool(cond_ok),
                    "reasons": cond_reasons,
                    "leaf_traces": leaf_traces,
                },
                "guard_check": {
                    "passed": guards_ok and not (target_empty and not request.bypass_conditions),
                    "reasons": guard_reasons,
                },
                "would_execute": would_execute,
                "pipeline_aborted": aborted,
                "task_steps": task_steps,
            }
        )

    return {
        "ok": True,
        "dry_run": True,
        "side_effects_guaranteed_zero": True,
        "profile_id": profile.id,
        "profile_name": profile.name,
        "server_id": profile.server_id,
        "is_enabled": bool(profile.is_enabled),
        "bypass_conditions": request.bypass_conditions,
        "effective_now": effective_now.isoformat(),
        "applied_overrides": {
            "mock_server_status": request.mock_server_status,
            "mock_player_count": request.mock_player_count,
            "mock_tps": request.mock_tps,
            "mock_maintenance_mode": request.mock_maintenance_mode,
            "simulated_now": request.simulated_now.isoformat() if request.simulated_now else None,
            "mock_events": applied_events,
        },
        "target_resolution": {
            "mode": normalized.targets.mode,
            "matched_count": len(raw_target_ids),
            "matched_server_ids": raw_target_ids,
            "target_empty": target_empty,
        },
        "schedule_check": {
            "kind": normalized.schedule.kind,
            "cron_expr": normalized.schedule.cron,
            "timezone": normalized.schedule.timezone or "UTC",
            "within_window": within_window,
            "reason": window_reason,
            "would_proceed": request.bypass_conditions or within_window,
            "next_runs": next_runs,
        },
        "global_control_check": {
            "passed": global_ok,
            "reason": global_reason or "",
            "would_proceed": request.bypass_conditions or global_ok,
            "require_confirmation": bool(exec_ctl.require_confirmation),
            "exclusive_group": exec_ctl.exclusive_group,
            "exclusive_owner": exclusive_owner,
            "runs_in_period": runs_in_period,
            "max_runs_per_period": exec_ctl.max_runs_per_period,
            "period_seconds": exec_ctl.period_seconds,
        },
        "server_traces": server_traces,
    }
