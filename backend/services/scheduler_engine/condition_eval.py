# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Scheduler condition evaluation engine supporting nested AND/OR/NOT groups and time persistence.
JA: ネストされたAND/OR/NOTグループおよび時間継続条件を評価するスケジューラ条件評価エンジン。
"""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Any, Optional

from .comparison import compare as _compare
from .comparison import to_number as _to_number
from .definitions import is_obsolete_condition
from .models import ConditionGroup, ConditionLeaf
from .state_tracker import SchedulerStateTracker

logger = logging.getLogger(__name__)


def evaluate_conditions(
    node: Any,
    runtime: dict[str, Any],
    tracker: SchedulerStateTracker,
    reasons: list[str] | None = None,
) -> bool:
    """
    EN: Recursively evaluate condition tree against runtime state and return boolean result.
    JA: ランタイム状態に対して条件ツリーを再帰的に評価しブール結果を返す。
    """
    reasons = reasons if reasons is not None else []
    if isinstance(node, ConditionGroup):
        if not node.children:
            return not node.negate
        results: list[bool] = []
        for child in node.children:
            results.append(evaluate_conditions(child, runtime, tracker, reasons))
        outcome = all(results) if node.op == "and" else any(results)
        return (not outcome) if node.negate else outcome

    if isinstance(node, ConditionLeaf):
        try:
            outcome = _evaluate_leaf(node, runtime, tracker, reasons)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Condition leaf evaluation failed: %s", exc)
            reasons.append(f"leaf_error:{node.category}.{node.kind}:{exc}")
            return False
        if outcome is None:
            return False
        return bool(outcome)

    return False


# host カテゴリのうち、状態として参照する項目 (enum / bool 比較)。
_HOST_STATE_KINDS: set[str] = {"power_state"}

# host カテゴリのうち、イベント型として扱う項目。
# 削除済み (logon / idle / wake_from_sleep) は除外。
_HOST_EVENT_KINDS: set[str] = {
    "host_started",
    "net_anomaly",
}


_MAX_REGEX_LEN = 256
_MAX_LOG_LINE_LEN = 2000
_UNSAFE_REGEX_RE = re.compile(r"\([^)]*[+*][^)]*\)[+*?{]")


def _resolve_leaf_runtime(runtime: dict[str, Any], server_id: str) -> dict[str, Any]:
    """
    EN: Resolve and cache per-server runtime snapshots when a condition leaf targets an explicit server ID.
    JA: 条件リーフに個別サーバー ID が指定されている場合、対象サーバーのランタイム状態を遅延解決してキャッシュする。
    """
    if not server_id or server_id == (runtime.get("server_id") or ""):
        return runtime
    cache: dict[str, dict[str, Any]] = runtime.setdefault("_server_runtimes", {})
    if server_id not in cache:
        from .runtime_resolver import build_runtime_state

        read_only = bool(runtime.get("read_only", True))
        srv_rt = build_runtime_state(server_id, read_only=read_only)
        if "now" in runtime:
            srv_rt["now"] = runtime["now"]
        srv_rt["dependencies"] = runtime.get("dependencies") or {}
        srv_rt["profile_id"] = runtime.get("profile_id")
        srv_rt["read_only"] = read_only
        override_fn = runtime.get("_dry_run_override_fn")
        if callable(override_fn):
            override_fn(srv_rt, server_id)
        cache[server_id] = srv_rt
    return cache[server_id]


def _leaf_tracker_key(leaf: ConditionLeaf, runtime: dict[str, Any]) -> str:
    scope_prefix = str(runtime.get("profile_id") or "_")
    base_id = leaf.id or f"{leaf.category}.{leaf.kind}:{leaf.operator}:{leaf.value}:{leaf.value2}:{leaf.edge}:{leaf.negate}"
    return f"{scope_prefix}:{base_id}"


def _evaluate_leaf(
    leaf: ConditionLeaf,
    runtime: dict[str, Any],
    tracker: SchedulerStateTracker,
    reasons: list[str],
) -> Optional[bool]:
    if leaf.category == "player" and leaf.kind == "online_count":
        leaf = ConditionLeaf(**{**leaf.to_dict(), "kind": "count"})
    server_id = leaf.target_server_id or runtime.get("server_id") or runtime.get("default_target_server_id") or ""
    leaf_key = _leaf_tracker_key(leaf, runtime)
    leaf_runtime = _resolve_leaf_runtime(runtime, server_id)
    raw_outcome, observed_value = _evaluate_leaf_raw(leaf, leaf_runtime, tracker, reasons, server_id, leaf_key)
    return _apply_leaf_modifiers(leaf, raw_outcome, observed_value, tracker, server_id, leaf_key, reasons)


def _evaluate_leaf_raw(
    leaf: ConditionLeaf,
    runtime: dict[str, Any],
    tracker: SchedulerStateTracker,
    reasons: list[str],
    server_id: str,
    leaf_key: str,
) -> tuple[Optional[bool], Any]:
    # EN: Obsolete conditions are treated as unevaluable so negation cannot invert them into false positives.
    # JA: UIから削除済みの旧条件は評価不能として扱い、negate指定時でも誤発火させない。
    if is_obsolete_condition(leaf.category, leaf.kind):
        reasons.append(f"obsolete_condition:{leaf.category}.{leaf.kind}")
        return None, None

    # EN: Minecraft performance metrics are unevaluable whenever the server runtime explicitly reports non-running state.
    # JA: Minecraft性能メトリクスはサーバー停止中に古い値や欠測で誤発火しないよう評価不能とする。
    if leaf.category == "mc_perf":
        server_status = runtime.get("server_status")
        if server_status is not None and server_status != "running":
            reasons.append(f"server_not_running:{leaf.category}.{leaf.kind}")
            return None, None

    metrics = runtime.get("metrics") or {}

    if leaf.category == "host" and leaf.kind in _HOST_STATE_KINDS:
        metric_key = _metric_key_for(leaf.category, leaf.kind)
        current = metrics.get(metric_key) if metric_key else None
        if current is None:
            reasons.append(f"missing_metric:{leaf.category}.{leaf.kind}")
            return None, None
        return _compare(current, leaf.operator, leaf.value, leaf.value2), current

    if leaf.category == "host" and leaf.kind in _HOST_EVENT_KINDS:
        res = _evaluate_event(leaf, server_id, tracker, now=runtime.get("now"), leaf_key=leaf_key, runtime=runtime)
        return res, res

    if leaf.category == "player" and leaf.kind == "specific_player":
        res, observed = _evaluate_specific_player(leaf, server_id, runtime, tracker)
        return res, observed

    if (leaf.category, leaf.kind) in _NO_EVENT_FOR_MINUTES:
        target_kind = _NO_EVENT_FOR_MINUTES[(leaf.category, leaf.kind)]
        res = _evaluate_no_event_for_minutes(leaf, server_id, tracker, target_kind, now=runtime.get("now"))
        return res, res

    metric_key = _metric_key_for(leaf.category, leaf.kind)
    if metric_key is not None:
        if leaf.category == "server_state" and leaf.kind == "consecutive_start_failed":
            current = metrics.get(metric_key)
            if current is None:
                current = tracker.consecutive_events_since(
                    server_id,
                    ("server_state.start_failed",),
                    "server_state.start_complete",
                )
            target_val = leaf.value if leaf.value not in (None, "") else (leaf.occurrences or 1)
            satisfied = _compare(current, leaf.operator, target_val, leaf.value2)
            if leaf.duration_seconds > 0:
                sustained = tracker.update_satisfied_duration(server_id, f"{leaf_key}:dur", satisfied)
                satisfied = satisfied and (sustained >= leaf.duration_seconds)
            return satisfied, current

        current = metrics.get(metric_key)
        if current is None:
            reasons.append(f"missing_metric:{leaf.category}.{leaf.kind}")
            return None, None
        satisfied = _compare(current, leaf.operator, leaf.value, leaf.value2)
        if leaf.duration_seconds > 0:
            tracker.update_continuous(server_id, f"{leaf.category}.{leaf.kind}", current)
            sustained = tracker.update_satisfied_duration(server_id, f"{leaf_key}:dur", satisfied)
            satisfied = satisfied and (sustained >= leaf.duration_seconds)
        return satisfied, current

    if _is_event_kind(leaf.category, leaf.kind):
        res = _evaluate_event(leaf, server_id, tracker, now=runtime.get("now"), leaf_key=leaf_key, runtime=runtime)
        return res, res

    if leaf.category == "log" and leaf.kind in ("match_string", "match_regex"):
        logs: list[str] = list(runtime.get("recent_logs") or [])
        if not logs:
            reasons.append("no_recent_logs")
            return False, False
        pattern = str(leaf.value or "")
        if not pattern:
            return False, False
        if leaf.kind == "match_regex":
            # EN: Enforce pattern length, nested quantifier guards, and line truncation to prevent ReDoS stalls.
            # JA: パターン長上限・入れ子量指定子拒否・行長制限により正規表現の ReDoS 停滞を防止する。
            if len(pattern) > _MAX_REGEX_LEN:
                reasons.append("regex_too_long")
                return False, False
            if _UNSAFE_REGEX_RE.search(pattern):
                reasons.append("unsafe_regex_pattern")
                return False, False
            try:
                rx = re.compile(pattern)
                matched = any(rx.search(str(line)[:_MAX_LOG_LINE_LEN]) for line in logs)
                return matched, matched
            except re.error as exc:
                reasons.append(f"bad_regex:{exc}")
                return False, False
        matched = any(pattern in str(line)[:_MAX_LOG_LINE_LEN] for line in logs)
        return matched, matched

    if leaf.category == "log" and leaf.kind == "rcon_response":
        res = _evaluate_external(leaf, tracker, reasons, kind_filter="rcon_response")
        return res, res

    if leaf.category == "dependency":
        dep_res = _evaluate_dependency(leaf, runtime, reasons)
        return dep_res, dep_res

    if leaf.category == "external":
        res = _evaluate_external(leaf, tracker, reasons)
        return res, res

    if leaf.category == "update":
        res = _evaluate_external(leaf, tracker, reasons, kind_filter=leaf.kind)
        return res, res

    reasons.append(f"unsupported_condition:{leaf.category}.{leaf.kind}")
    return None, None


def _apply_leaf_modifiers(
    leaf: ConditionLeaf,
    raw_outcome: Optional[bool],
    observed_value: Any,
    tracker: SchedulerStateTracker,
    server_id: str,
    leaf_key: str,
    reasons: list[str],
) -> Optional[bool]:
    """
    EN: Apply negation, debounce stability delay, edge detection, and per-leaf cooldown in deterministic order.
    JA: 否定(negate)・状態安定待機(debounce_seconds)・エッジ検出(edge)・リーフ単位クールダウンを決定論的順序で適用する。
    """
    if raw_outcome is None:
        tracker.clear_leaf_pending(server_id, leaf_key)
        return None

    logical_now = (not raw_outcome) if leaf.negate else bool(raw_outcome)
    now = datetime.now(timezone.utc)
    prev_state = tracker.get_leaf_state(server_id, leaf_key)

    if leaf.debounce_seconds and leaf.debounce_seconds > 0:
        if prev_state is None:
            stable_prev: Optional[bool] = False
            stable_val = False
            pending_val: Optional[bool] = True if logical_now else None
            pending_since: Optional[datetime] = now if logical_now else None
        else:
            stable_prev = bool(prev_state.get("stable_val", False))
            pending_val = prev_state.get("pending_val")
            pending_since = prev_state.get("pending_since")
            if logical_now == stable_prev:
                stable_val = stable_prev
                pending_val = None
                pending_since = None
            elif pending_val == logical_now and pending_since is not None:
                if (now - pending_since).total_seconds() >= leaf.debounce_seconds:
                    stable_val = logical_now
                    pending_val = None
                    pending_since = None
                else:
                    stable_val = stable_prev
            else:
                stable_val = stable_prev
                pending_val = logical_now
                pending_since = now
    else:
        stable_prev = prev_state.get("stable_val") if prev_state is not None else None
        stable_val = logical_now
        pending_val = None
        pending_since = None

    edge = (leaf.edge or "").strip()
    prev_value = prev_state.get("value") if prev_state is not None else None

    if edge in ("", "none"):
        triggered = bool(stable_val)
    elif edge == "rising":
        triggered = (stable_prev is False) and (stable_val is True)
    elif edge in ("falling", "recovered"):
        triggered = (stable_prev is True) and (stable_val is False)
    elif edge == "changed":
        if prev_state is None:
            triggered = False
        elif not isinstance(observed_value, bool) and observed_value is not None:
            triggered = bool(stable_val) and (observed_value != prev_value)
        else:
            triggered = stable_val != stable_prev
    elif edge in ("increased", "decreased"):
        cur_num = _to_number(observed_value)
        prev_num = _to_number(prev_value)
        if cur_num is not None and prev_num is not None:
            delta_ok = (cur_num > prev_num) if edge == "increased" else (cur_num < prev_num)
            triggered = bool(stable_val) and delta_ok
        else:
            triggered = (
                (stable_prev is False and stable_val is True)
                if edge == "increased"
                else (stable_prev is True and stable_val is False)
            )
    else:
        triggered = bool(stable_val)

    tracker.set_leaf_state(
        server_id,
        leaf_key,
        {
            "stable_val": stable_val,
            "value": observed_value,
            "pending_val": pending_val,
            "pending_since": pending_since,
        },
    )

    if triggered and leaf.cooldown_seconds and leaf.cooldown_seconds > 0:
        if tracker.leaf_cooldown_active(server_id, leaf_key, leaf.cooldown_seconds):
            reasons.append(f"leaf_cooldown:{leaf.category}.{leaf.kind}")
            return False
        tracker.mark_leaf_fired(server_id, leaf_key)

    if not triggered and edge and edge != "none":
        reasons.append(f"edge_not_triggered:{edge}")
    elif not triggered and leaf.debounce_seconds and leaf.debounce_seconds > 0 and logical_now and not stable_val:
        reasons.append(f"debouncing:{leaf.category}.{leaf.kind}")

    return triggered


def _evaluate_specific_player(
    leaf: ConditionLeaf,
    server_id: str,
    runtime: dict[str, Any],
    tracker: SchedulerStateTracker,
) -> tuple[bool, list[str]]:
    """
    EN: Evaluate player.specific_player against live online players and recent join events.
    JA: オンラインプレイヤー一覧および直近の参加イベントメタ情報に対して特定プレイヤー条件を評価する。
    """
    candidates_map: dict[str, str] = {}
    for name in runtime.get("online_players") or []:
        clean = str(name or "").strip()
        if clean:
            candidates_map[clean.lower()] = clean

    cur_now = runtime.get("now") or datetime.now(timezone.utc)
    win_sec = int(leaf.within_seconds or 60)
    for rec in tracker.recent_event_records(server_id, "player.join", win_sec, now=cur_now):
        pname = str((rec.get("meta") or {}).get("player") or "").strip()
        if pname:
            candidates_map.setdefault(pname.lower(), pname)

    candidates = sorted(candidates_map.values())
    op = (leaf.operator or "eq").strip().lower()

    def _record_matched(matched_name: str) -> None:
        if not matched_name:
            return
        ident = tracker.get_player_identity(server_id, matched_name)
        meta: dict[str, Any] = {
            "event_kind": "player.specific_player",
            "trigger_reason": "player.specific_player",
            "server_id": server_id,
            "player": matched_name,
        }
        for k in ("xuid", "uuid", "edition"):
            if ident.get(k):
                meta[k] = ident[k]
        runtime.setdefault("_matched_event_metas", []).append(meta)

    if op == "exists":
        if candidates:
            _record_matched(candidates[-1])
        return bool(candidates), candidates
    if op == "not_exists":
        return not candidates, candidates

    target = str(leaf.value or "").strip()
    if not target and op not in ("one_of", "none_of"):
        return False, candidates

    if op == "eq":
        hit = target.lower() in candidates_map
        if hit:
            _record_matched(candidates_map[target.lower()])
        return hit, candidates
    if op == "ne":
        return target.lower() not in candidates_map, candidates
    if op == "one_of":
        vals = leaf.value if isinstance(leaf.value, (list, tuple)) else [v.strip() for v in str(leaf.value or "").split(",") if v.strip()]
        wanted = {str(v).strip().lower() for v in vals if str(v).strip()}
        matched_name = next((candidates_map[k] for k in candidates_map if k in wanted), "")
        if matched_name:
            _record_matched(matched_name)
        return bool(matched_name), candidates
    if op == "none_of":
        vals = leaf.value if isinstance(leaf.value, (list, tuple)) else [v.strip() for v in str(leaf.value or "").split(",") if v.strip()]
        wanted = {str(v).strip().lower() for v in vals if str(v).strip()}
        return all(k not in wanted for k in candidates_map), candidates
    if op == "not_contains":
        return all(target.lower() not in c.lower() for c in candidates), candidates
    if op == "contains":
        matched_name = next((c for c in candidates if target.lower() in c.lower()), "")
        if matched_name:
            _record_matched(matched_name)
        return bool(matched_name), candidates
    if op == "regex":
        if len(target) > _MAX_REGEX_LEN or _UNSAFE_REGEX_RE.search(target):
            return False, candidates
        try:
            rx = re.compile(target, re.IGNORECASE)
            matched_name = next((c for c in candidates if rx.search(c)), "")
            if matched_name:
                _record_matched(matched_name)
            return bool(matched_name), candidates
        except re.error:
            return False, candidates
    matched_name = next((c for c in candidates if _compare(c, op, leaf.value, leaf.value2)), "")
    if matched_name:
        _record_matched(matched_name)
    return bool(matched_name), candidates


def _evaluate_event(
    leaf: ConditionLeaf,
    server_id: str,
    tracker: SchedulerStateTracker,
    *,
    now: Optional[datetime] = None,
    leaf_key: str = "",
    runtime: Optional[dict[str, Any]] = None,
) -> bool:
    cur_now = now or datetime.now(timezone.utc)
    kind_key = f"{leaf.category}.{leaf.kind}"
    if leaf.occurrences and leaf.occurrences > 0:
        count = tracker.event_count_within(server_id, kind_key, leaf.occurrences_window_seconds or 0, now=cur_now)
        if count >= leaf.occurrences and runtime is not None:
            latest_rec = tracker.latest_event_record(server_id, kind_key)
            meta = dict((latest_rec or {}).get("meta") or {})
            runtime.setdefault("_matched_event_metas", []).append(
                {**meta, "event_kind": kind_key, "trigger_reason": kind_key, "server_id": server_id}
            )
        return count >= leaf.occurrences

    win_seconds = leaf.within_seconds if (leaf.within_seconds and leaf.within_seconds > 0) else 60
    consuming = bool(
        runtime is not None and runtime.get("consume_events") and not runtime.get("read_only") and leaf_key
    )
    rec: Optional[dict[str, Any]] = None
    seq = 0
    if consuming:
        unconsumed = tracker.unconsumed_event_records(server_id, kind_key, leaf_key, win_seconds, now=cur_now)
        if unconsumed:
            # EN: Consume the oldest unconsumed event first so rapid consecutive joins emit in chronological order.
            # JA: 短時間の連続参加イベントを時系列順で漏れなく通知するため最古の未消費イベントから 1 件ずつ消費する。
            rec = unconsumed[0]
            seq = int(rec.get("seq", 0))
            if len(unconsumed) > 1 and runtime is not None:
                runtime["_has_more_unconsumed_events"] = True
        else:
            last_fallback = tracker.last_event_at(server_id, kind_key)
            latest_rec = tracker.latest_event_record(server_id, kind_key)
            if latest_rec is not None or last_fallback is None:
                return False
            if (cur_now - last_fallback).total_seconds() > win_seconds:
                return False
    else:
        rec = tracker.latest_event_record(server_id, kind_key)
        if rec is not None:
            last = rec["at"]
            seq = int(rec["seq"])
        else:
            last = tracker.last_event_at(server_id, kind_key)
            seq = 0
        if not last:
            return False
        if (cur_now - last).total_seconds() > win_seconds:
            return False

    if consuming and seq > 0 and runtime is not None:
        pending = runtime.setdefault("_pending_consumed_events", [])
        pending.append((server_id, leaf_key, seq))
    if runtime is not None:
        meta = dict((rec or {}).get("meta") or {})
        runtime.setdefault("_matched_event_metas", []).append(
            {**meta, "event_kind": kind_key, "trigger_reason": kind_key, "server_id": server_id}
        )
    return True


def _evaluate_no_event_for_minutes(
    leaf: ConditionLeaf,
    server_id: str,
    tracker: SchedulerStateTracker,
    target_event_kind: str,
    *,
    now: Optional[datetime] = None,
) -> bool:
    threshold_seconds = max(0, int(_to_number(leaf.value) or 0)) * 60
    if threshold_seconds <= 0:
        return False
    last = tracker.last_event_at(server_id, target_event_kind)
    if last is None:
        return True
    cur_now = now or datetime.now(timezone.utc)

    return (cur_now - last).total_seconds() >= threshold_seconds


_NO_EVENT_FOR_MINUTES: dict[tuple[str, str], str] = {
    ("log", "no_log_for_minutes"): "log.any",
    ("world", "no_save_for_minutes"): "world.save_complete",
}


def _evaluate_dependency(leaf: ConditionLeaf, runtime: dict[str, Any], reasons: list[str]) -> Optional[bool]:
    deps: dict[str, Any] = runtime.get("dependencies") or {}

    def _ref(key: Any) -> dict:
        return deps.get(str(key or "")) or {}

    if leaf.kind in ("all_succeeded", "any_failed", "chain_completed"):
        ids = _split_task_ref_list(leaf.value)
        if not ids:
            return False
        statuses = [(_ref(i).get("status") or "") for i in ids]
        if leaf.kind == "all_succeeded":
            return all(s == "success" for s in statuses)
        if leaf.kind == "any_failed":
            return any(s == "failed" for s in statuses)
        if leaf.kind == "chain_completed":
            return all(s in ("success", "failed", "aborted") for s in statuses)

    ref = _ref(leaf.value)
    if leaf.kind == "task_succeeded":
        return ref.get("status") == "success"
    if leaf.kind == "task_failed":
        return ref.get("status") == "failed"
    if leaf.kind == "task_started":
        return bool(ref.get("started_at"))
    if leaf.kind == "task_finished":
        return ref.get("status") in ("success", "failed", "aborted")
    if leaf.kind == "task_aborted":
        return ref.get("status") == "aborted"
    if leaf.kind == "task_timeout":
        return bool(ref.get("timed_out"))
    if leaf.kind == "task_exit_code":
        return _compare(ref.get("exit_code"), leaf.operator, leaf.value, leaf.value2)
    reasons.append(f"unsupported_dep:{leaf.kind}")
    return None


def _split_task_ref_list(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    if isinstance(value, str):
        return [v.strip() for v in re.split(r"[\s,]+", value) if v.strip()]
    return []


def _evaluate_external(
    leaf: ConditionLeaf,
    tracker: SchedulerStateTracker,
    reasons: list[str],
    kind_filter: str | None = None,
) -> bool:
    target_kind = kind_filter or leaf.kind
    events = tracker.list_external_events()
    candidates = [e for e in events if e.get("kind") == target_kind]
    if not candidates:
        return False
    if leaf.operator in ("exists", "occurred"):
        return True
    if leaf.operator == "not_exists":
        return False
    if leaf.value in (None, ""):
        return True
    return any(_compare(e.get("value"), leaf.operator, leaf.value, leaf.value2) for e in candidates)


_METRIC_MAP: dict[tuple[str, str], str] = {
    ("host", "cpu_percent"): "host_cpu_percent",
    ("host", "ram_percent"): "host_ram_percent",
    ("host", "ram_free_mb"): "host_ram_free_mb",
    ("host", "swap_percent"): "host_swap_percent",
    ("host", "disk_percent"): "host_disk_percent",
    ("host", "disk_free_gb"): "host_disk_free_gb",
    ("host", "load_average"): "host_load_average",
    ("host", "process_count"): "host_process_count",
    ("host", "host_uptime_minutes"): "host_uptime_minutes",
    ("host", "cpu_temp"): "host_cpu_temp",
    ("host", "disk_io_mbps"): "host_disk_io_mbps",
    ("host", "net_bandwidth_mbps"): "host_net_bandwidth_mbps",
    ("host", "power_state"): "host_power_state",
    ("mc_perf", "tps"): "mc_tps",
    ("mc_perf", "mspt"): "mc_mspt",
    ("mc_perf", "tick_lag_ms"): "mc_tick_lag_ms",
    ("mc_perf", "entity_count"): "mc_entity_count",
    ("mc_perf", "tile_entity_count"): "mc_tile_entity_count",
    ("mc_perf", "world_size_gb"): "mc_world_size_gb",
    ("mc_perf", "chunk_loads_per_sec"): "mc_chunk_loads_per_sec",
    ("mc_perf", "world_growth_mb"): "mc_world_growth_mb",
    ("player", "count"): "player_count",
    ("player", "count_change"): "player_count_change",
    ("server_state", "consecutive_start_failed"): "consecutive_start_failed",
    ("server_state", "exit_code_eq"): "last_exit_code",
    ("backup", "size_changed_mb"): "backup_size_changed_mb",
    ("world", "dimension_size_growth_mb"): "world_dimension_size_growth_mb",
}


def _metric_key_for(category: str, kind: str) -> str | None:
    return _METRIC_MAP.get((category, kind))


_NON_EVENT_KINDS: set[tuple[str, str]] = {
    ("log", "match_string"),
    ("log", "match_regex"),
    ("log", "rcon_response"),
}


def _is_event_kind(category: str, kind: str) -> bool:
    if (category, kind) in _NON_EVENT_KINDS:
        return False
    event_categories = {"server_state", "world", "backup", "update", "log", "manual", "player"}
    if category == "host" and kind in _HOST_EVENT_KINDS:
        return True
    if category not in event_categories:
        return False
    if (category, kind) in _METRIC_MAP:
        return False
    return True
