# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Condition tree evaluator for state checks and look-back checks on recorded events.
JA: 状態チェックおよび記録済みイベントの直近参照を評価する条件ツリー評価エンジン。
"""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Any, Optional

from services.server_capabilities import get_server_capabilities

from .comparison import compare as _compare
from .comparison import to_number as _to_number
from .cron_utils import is_within_daily_range
from .event_matching import is_safe_regex, matches_filter, record_kind, record_scope
from .models import (
    DEFAULT_EVENT_WINDOW_SECONDS,
    GROUP_CATEGORY,
    RECENT_EVENT_CATEGORY,
    ConditionGroup,
    ConditionLeaf,
)
from .play_time import PLAYED_MINUTES
from .state_tracker import AutomationStateTracker

logger = logging.getLogger(__name__)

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
    ("host", "disk_io_mbps"): "host_disk_io_mbps",
    ("host", "net_bandwidth_mbps"): "host_net_bandwidth_mbps",
    ("host", "power_state"): "host_power_state",
    ("mc_perf", "tps"): "mc_tps",
    ("mc_perf", "mspt"): "mc_mspt",
    ("mc_perf", "tick_lag_ms"): "mc_tick_lag_ms",
    ("mc_perf", "process_cpu_percent"): "mc_cpu_percent",
    ("mc_perf", "process_memory_mb"): "mc_memory_mb",
    ("mc_perf", "entity_count"): "mc_entity_count",
    ("mc_perf", "tile_entity_count"): "mc_tile_entity_count",
    ("mc_perf", "world_size_gb"): "mc_world_size_gb",
    ("mc_perf", "chunk_loads_per_sec"): "mc_chunk_loads_per_sec",
    ("mc_perf", "world_growth_mb"): "mc_world_growth_mb",
    ("player", "count"): "player_count",
    ("player", "count_change"): "player_count_change",
    ("server_state", "exit_code_eq"): "last_exit_code",
}

_QUIET_PERIOD_EVENTS: dict[tuple[str, str], str] = {
    ("log", "no_log_for_minutes"): "log.any",
    ("world", "no_save_for_minutes"): "world.save_complete",
}


def evaluate_conditions(
    node: Any,
    runtime: dict[str, Any],
    tracker: AutomationStateTracker,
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
        # EN: Evaluate every child without short-circuiting so duration and debounce tracking stays continuous.
        # JA: 継続時間・安定待機の計測を途切れさせないよう、短絡せず全ての子を評価する。
        results = [evaluate_conditions(child, runtime, tracker, reasons) for child in node.children]
        outcome = all(results) if node.op == "and" else any(results)
        return (not outcome) if node.negate else outcome

    if isinstance(node, ConditionLeaf):
        try:
            return bool(_evaluate_leaf(node, runtime, tracker, reasons))
        except Exception as exc:  # noqa: BLE001
            logger.warning("Condition leaf evaluation failed: %s", str(exc))
            reasons.append(f"leaf_error:{node.category}.{node.kind}:{exc}")
            return False

    return False


def metric_key_for(category: str, kind: str) -> str | None:
    return _METRIC_MAP.get((category, kind))


def resolve_leaf_server_id(leaf: ConditionLeaf, runtime: dict[str, Any]) -> str:
    return leaf.target_server_id or runtime.get("server_id") or runtime.get("default_target_server_id") or ""


def resolve_leaf_runtime(runtime: dict[str, Any], server_id: str) -> dict[str, Any]:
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
        for shared in ("now", "timezone", "maintenance_by_server"):
            if shared in runtime:
                srv_rt[shared] = runtime[shared]
        srv_rt["read_only"] = read_only
        override_fn = runtime.get("_dry_run_override_fn")
        if callable(override_fn):
            override_fn(srv_rt, server_id)
        cache[server_id] = srv_rt
    return cache[server_id]


def group_count(kind: str, runtime: dict[str, Any]) -> Optional[int]:
    """
    EN: Servers running, or people playing, in the whole server group. None when the number of players on a running
        server is not known, because a wrong zero could stop servers that people are playing on.
    JA: サーバーグループ全体の稼働台数または参加人数を返す。稼働中のサーバーに人数を取得できないものがある場合は
        None を返す。誤って 0 人とみなすと、遊んでいる人がいるサーバーを止めてしまうおそれがある。
    """
    fixed = (runtime.get("group_counts") or {}).get(kind)
    members: Optional[dict[str, str]] = runtime.get("group_members")
    if fixed is not None or members is None:
        return fixed
    running = {
        server_id: server_type
        for server_id, server_type in members.items()
        if (resolve_leaf_runtime(runtime, server_id).get("server_status") or "stopped") == "running"
    }
    if kind == "running_count":
        return len(running)
    # EN: People behind a proxy are already counted on the server they play on.
    # JA: プロキシを通る人は、遊んでいるサーバー側ですでに数えている。
    games = [server_id for server_id, kind_ in running.items() if not get_server_capabilities(kind_).is_proxy_or_aux]
    has_games = any(not get_server_capabilities(kind_).is_proxy_or_aux for kind_ in members.values())
    counted = games if has_games else [s for s, k in running.items() if get_server_capabilities(k).supports_player_tracking]
    total = 0
    for server_id in counted:
        metrics = resolve_leaf_runtime(runtime, server_id).get("metrics") or {}
        if not metrics.get("player_count_measured") or metrics.get("player_count") is None:
            return None
        total += int(metrics["player_count"])
    return total


def _leaf_tracker_key(leaf: ConditionLeaf, runtime: dict[str, Any]) -> str:
    base_id = leaf.id or f"{leaf.category}.{leaf.kind}:{leaf.operator}:{leaf.value}:{leaf.value2}:{leaf.edge}:{leaf.negate}"
    return f"{runtime.get('leaf_scope') or '_'}:{base_id}"


def _evaluate_leaf(
    leaf: ConditionLeaf,
    runtime: dict[str, Any],
    tracker: AutomationStateTracker,
    reasons: list[str],
) -> Optional[bool]:
    server_id = "" if leaf.category == GROUP_CATEGORY else resolve_leaf_server_id(leaf, runtime)
    if leaf.category == RECENT_EVENT_CATEGORY:
        occurred = _evaluate_recent_event(leaf, server_id, runtime, tracker)
        if occurred == leaf.negate:
            reasons.append(f"event_{'occurred' if occurred else 'not_occurred'}:{leaf.kind}")
        return occurred != leaf.negate
    leaf_key = _leaf_tracker_key(leaf, runtime)
    outcome, observed = _evaluate_state(leaf, runtime, tracker, reasons, server_id, leaf_key)
    return _apply_leaf_modifiers(leaf, outcome, observed, tracker, server_id, leaf_key, reasons)


def _evaluate_recent_event(
    leaf: ConditionLeaf,
    server_id: str,
    runtime: dict[str, Any],
    tracker: AutomationStateTracker,
) -> bool:
    """
    EN: Check whether a matching event was recorded often enough within the look-back window.
        The window is anchored to the triggering event so dispatch latency cannot expire it.
    JA: 参照期間内に条件へ合うイベントが指定回数以上記録されたかを判定する。
        起動遅延で期限切れにならないよう、参照期間は発火元イベントの時刻を基準とする。
    """
    anchor = runtime.get("event_at") or runtime.get("now") or datetime.now(timezone.utc)
    records = tracker.recent_event_records(
        record_scope(leaf.kind, server_id),
        record_kind(leaf.kind, leaf.filter),
        leaf.within_seconds or DEFAULT_EVENT_WINDOW_SECONDS,
        now=anchor,
    )
    matched = [rec for rec in records if matches_filter(leaf.kind, leaf.filter, rec["meta"])]
    if len(matched) < max(1, leaf.occurrences):
        return False
    if not leaf.negate:
        runtime.setdefault("_matched_metas", []).append(dict(matched[-1]["meta"]))
    return True


def _evaluate_state(
    leaf: ConditionLeaf,
    runtime: dict[str, Any],
    tracker: AutomationStateTracker,
    reasons: list[str],
    server_id: str,
    leaf_key: str,
) -> tuple[Optional[bool], Any]:
    """
    EN: Evaluate a state leaf, returning (None, None) when the value is unavailable so negation cannot invert it.
    JA: 状態リーフを評価する。値が取得できない場合は (None, None) を返し、否定指定による誤成立を防ぐ。
    """
    key = (leaf.category, leaf.kind)
    leaf_runtime = resolve_leaf_runtime(runtime, server_id)
    metrics = leaf_runtime.get("metrics") or {}

    if key == ("time", "between"):
        inside = is_within_daily_range(
            leaf.value, leaf.value2, leaf.timezone or str(runtime.get("timezone") or ""), runtime.get("now")
        )
        return inside, inside

    if key == ("server_state", "status"):
        # EN: A server that was never launched has no process entry, which is equivalent to stopped.
        # JA: 未起動のサーバーはプロセス情報を持たないため、停止中として扱う。
        current = (leaf_runtime.get("server_status") or "stopped") if server_id else None
        if current is None:
            reasons.append("missing_server:server_state.status")
            return None, None
        if leaf.operator in ("one_of", "none_of") and isinstance(leaf.value, str):
            values = [v.strip() for v in leaf.value.split(",") if v.strip()]
            return _compare(current, leaf.operator, values), current
        return _compare(current, leaf.operator, leaf.value), current

    if key == ("server_state", "maintenance_mode"):
        in_maintenance = bool((runtime.get("maintenance_by_server") or {}).get(server_id))
        expected = leaf.value not in (False, "false", "0", 0)
        return in_maintenance == expected, in_maintenance

    # EN: Minecraft performance metrics are unevaluable whenever the server runtime explicitly reports non-running state.
    # JA: Minecraft性能メトリクスはサーバー停止中に古い値や欠測で誤発火しないよう評価不能とする。
    if leaf.category == "mc_perf" and leaf_runtime.get("server_status") not in (None, "running"):
        reasons.append(f"server_not_running:{leaf.category}.{leaf.kind}")
        return None, None

    if key == ("player", "specific_player"):
        return _evaluate_specific_player(leaf, server_id, leaf_runtime, runtime, tracker)

    if key in _QUIET_PERIOD_EVENTS:
        quiet = _is_quiet_for_minutes(leaf, server_id, tracker, _QUIET_PERIOD_EVENTS[key], now=runtime.get("now"))
        return quiet, quiet

    if leaf.category == "dependency":
        result = _evaluate_dependency(leaf, runtime, reasons)
        return result, result

    if key == ("server_state", "consecutive_start_failed"):
        current: Any = tracker.consecutive_events_since(
            server_id, ("server_state.start_failed",), "server_state.start_complete"
        )
    elif leaf.category == GROUP_CATEGORY:
        current = group_count(leaf.kind, runtime)
        if current is None:
            reasons.append(f"missing_metric:{leaf.category}.{leaf.kind}")
            return None, None
    elif key == PLAYED_MINUTES:
        # EN: Counted from stored samples by the caller, so it stays known while the server is stopped.
        # JA: 呼び出し元が保存済みの記録から集計して渡すため、サーバーの停止中も値が分かる。
        current = (runtime.get("played_minutes") or {}).get(server_id)
        if current is None:
            reasons.append(f"missing_metric:{leaf.category}.{leaf.kind}")
            return None, None
    else:
        metric_key = metric_key_for(*key)
        if metric_key is None:
            reasons.append(f"unsupported_condition:{leaf.category}.{leaf.kind}")
            return None, None
        current = metrics.get(metric_key)
        if current is None:
            reasons.append(f"missing_metric:{leaf.category}.{leaf.kind}")
            return None, None

    satisfied = _compare(current, leaf.operator, leaf.value, leaf.value2)
    if leaf.duration_seconds > 0:
        sustained = tracker.update_satisfied_duration(server_id, f"{leaf_key}:dur", satisfied)
        satisfied = satisfied and (sustained >= leaf.duration_seconds)
    return satisfied, current


def _apply_leaf_modifiers(
    leaf: ConditionLeaf,
    raw_outcome: Optional[bool],
    observed_value: Any,
    tracker: AutomationStateTracker,
    server_id: str,
    leaf_key: str,
    reasons: list[str],
) -> Optional[bool]:
    """
    EN: Apply negation, debounce stability delay, and edge detection in deterministic order.
    JA: 否定(negate)・状態安定待機(debounce_seconds)・エッジ検出(edge)を決定論的順序で適用する。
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

    if not triggered and edge and edge != "none":
        reasons.append(f"edge_not_triggered:{edge}")
    elif not triggered and leaf.debounce_seconds and leaf.debounce_seconds > 0 and logical_now and not stable_val:
        reasons.append(f"debouncing:{leaf.category}.{leaf.kind}")

    return triggered


def _evaluate_specific_player(
    leaf: ConditionLeaf,
    server_id: str,
    leaf_runtime: dict[str, Any],
    runtime: dict[str, Any],
    tracker: AutomationStateTracker,
) -> tuple[bool, list[str]]:
    """
    EN: Evaluate player.specific_player against live online players and recent join events.
    JA: オンラインプレイヤー一覧および直近の参加イベントメタ情報に対して特定プレイヤー条件を評価する。
    """
    candidates_map: dict[str, str] = {}
    for name in leaf_runtime.get("online_players") or []:
        clean = str(name or "").strip()
        if clean:
            candidates_map[clean.lower()] = clean

    cur_now = runtime.get("now") or datetime.now(timezone.utc)
    win_sec = DEFAULT_EVENT_WINDOW_SECONDS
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
        meta: dict[str, Any] = {"player": matched_name}
        for k in ("xuid", "uuid", "edition"):
            if ident.get(k):
                meta[k] = ident[k]
        runtime.setdefault("_matched_metas", []).append(meta)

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
        if not is_safe_regex(target):
            return False, candidates
        rx = re.compile(target, re.IGNORECASE)
        matched_name = next((c for c in candidates if rx.search(c)), "")
        if matched_name:
            _record_matched(matched_name)
        return bool(matched_name), candidates
    matched_name = next((c for c in candidates if _compare(c, op, leaf.value, leaf.value2)), "")
    if matched_name:
        _record_matched(matched_name)
    return bool(matched_name), candidates


def _is_quiet_for_minutes(
    leaf: ConditionLeaf,
    server_id: str,
    tracker: AutomationStateTracker,
    event_kind: str,
    *,
    now: Optional[datetime] = None,
) -> bool:
    threshold_seconds = max(0, int(_to_number(leaf.value) or 0)) * 60
    if threshold_seconds <= 0:
        return False
    last = tracker.last_event_at(server_id, event_kind)
    if last is None:
        return True
    return ((now or datetime.now(timezone.utc)) - last).total_seconds() >= threshold_seconds


_FINISHED = ("success", "failed", "aborted")


def _evaluate_dependency(leaf: ConditionLeaf, runtime: dict[str, Any], reasons: list[str]) -> Optional[bool]:
    """
    EN: Compare the last recorded result of other automations.
    JA: 他のオートメーションの直近の実行結果を判定する。
    """
    results: dict[str, Any] = runtime.get("dependencies") or {}
    refs = _split_task_ref_list(leaf.value)
    if not refs:
        return False
    statuses = [str((results.get(ref) or {}).get("status") or "") for ref in refs]
    if leaf.kind in ("task_succeeded", "all_succeeded"):
        return all(s == "success" for s in statuses)
    if leaf.kind in ("task_failed", "any_failed"):
        return any(s == "failed" for s in statuses)
    if leaf.kind in ("task_finished", "chain_completed"):
        return all(s in _FINISHED for s in statuses)
    if leaf.kind == "task_aborted":
        return statuses[0] == "aborted"
    reasons.append(f"unsupported_dep:{leaf.kind}")
    return None


def _split_task_ref_list(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    if isinstance(value, str):
        return [v.strip() for v in re.split(r"[\s,]+", value) if v.strip()]
    return []
