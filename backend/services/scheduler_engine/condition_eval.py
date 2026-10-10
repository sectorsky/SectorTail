"""
条件評価エンジン本体。

- グループ (AND / OR / NOT / 入れ子) を再帰的に評価
- ConditionLeaf を category × kind × operator に基づき評価
- 時間修飾 (継続秒 / 以内 / クールダウン / デバウンス)
- 回数条件 (一定時間内に N 回)
- 単発イベントと継続状態を区別

評価未実装の条件 (外部イベント・更新検知・ログ正規表現等) は
ベストエフォードで「未評価」とし、グループ全体を不必要にブロックしない。
未評価フラグは reasons に積んで呼び出し側でデバッグ可能にする。

[今回修正]
  ・「実装困難」だった条件 (host.logon / host.idle / host.wake_from_sleep,
    manual.logon / session_changed / idle / wake_from_sleep, log.missing_log,
    player.join_during_sleep / permission_group / afk_count) は
    UI から削除されたが、旧保存データが流れ込む可能性があるため、
    ここでは「常時 False」として安全に評価する (= 発火しない)。
  ・_HOST_EVENT_KINDS から削除対象 (logon / idle / wake_from_sleep) を除去。
  ・比較演算 (_compare / _to_number) を comparison.py に分離。
"""

from __future__ import annotations

import logging
import re
from typing import Any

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
    """conditions ツリーを評価して bool を返す。"""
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
            outcome = True
        return (not outcome) if node.negate else outcome

    return True


# host カテゴリのうち、状態として参照する項目 (enum / bool 比較)。
_HOST_STATE_KINDS: set[str] = {"power_state"}

# host カテゴリのうち、イベント型として扱う項目。
# 削除済み (logon / idle / wake_from_sleep) は除外。
_HOST_EVENT_KINDS: set[str] = {
    "host_started",
    "net_anomaly",
}


def _evaluate_leaf(
    leaf: ConditionLeaf,
    runtime: dict[str, Any],
    tracker: SchedulerStateTracker,
    reasons: list[str],
) -> bool:
    # UI から削除済みの旧条件は、安全側に倒すため発火しない。
    if is_obsolete_condition(leaf.category, leaf.kind):
        reasons.append(f"obsolete_condition:{leaf.category}.{leaf.kind}")
        return False

    server_id = leaf.target_server_id or runtime.get("server_id") or ""
    metrics = runtime.get("metrics") or {}

    if leaf.category == "host" and leaf.kind in _HOST_STATE_KINDS:
        metric_key = _metric_key_for(leaf.category, leaf.kind)
        current = metrics.get(metric_key) if metric_key else None
        if current is None:
            reasons.append(f"missing_metric:{leaf.category}.{leaf.kind}")
            return True
        return _compare(current, leaf.operator, leaf.value, leaf.value2)

    if leaf.category == "host" and leaf.kind in _HOST_EVENT_KINDS:
        return _evaluate_event(leaf, server_id, tracker)

    if (leaf.category, leaf.kind) in _NO_EVENT_FOR_MINUTES:
        target_kind = _NO_EVENT_FOR_MINUTES[(leaf.category, leaf.kind)]
        return _evaluate_no_event_for_minutes(leaf, server_id, tracker, target_kind)

    metric_key = _metric_key_for(leaf.category, leaf.kind)
    if metric_key is not None:
        current = metrics.get(metric_key)
        if current is None:
            reasons.append(f"missing_metric:{leaf.category}.{leaf.kind}")
            return True
        if leaf.duration_seconds > 0:
            cont = tracker.update_continuous(server_id, f"{leaf.category}.{leaf.kind}", current)
            satisfied = _compare(current, leaf.operator, leaf.value, leaf.value2)
            if not satisfied:
                return False
            return cont["duration_seconds"] >= leaf.duration_seconds
        return _compare(current, leaf.operator, leaf.value, leaf.value2)

    if _is_event_kind(leaf.category, leaf.kind):
        return _evaluate_event(leaf, server_id, tracker)

    if leaf.category == "log" and leaf.kind in ("match_string", "match_regex"):
        logs: list[str] = list(runtime.get("recent_logs") or [])
        if not logs:
            reasons.append("no_recent_logs")
            return False
        pattern = str(leaf.value or "")
        if not pattern:
            return False
        if leaf.kind == "match_regex":
            try:
                rx = re.compile(pattern)
                return any(rx.search(line) for line in logs)
            except re.error as exc:
                reasons.append(f"bad_regex:{exc}")
                return False
        return any(pattern in line for line in logs)

    if leaf.category == "log" and leaf.kind == "rcon_response":
        return _evaluate_external(leaf, tracker, reasons, kind_filter="rcon_response")

    if leaf.category == "dependency":
        return _evaluate_dependency(leaf, runtime, reasons)

    if leaf.category == "external":
        return _evaluate_external(leaf, tracker, reasons)

    if leaf.category == "update":
        return _evaluate_external(leaf, tracker, reasons, kind_filter=leaf.kind)

    reasons.append(f"unsupported_condition:{leaf.category}.{leaf.kind}")
    return True


def _evaluate_event(leaf: ConditionLeaf, server_id: str, tracker: SchedulerStateTracker) -> bool:
    kind_key = f"{leaf.category}.{leaf.kind}"
    if leaf.occurrences and leaf.occurrences > 0:
        count = tracker.event_count_within(server_id, kind_key, leaf.occurrences_window_seconds or 0)
        return count >= leaf.occurrences
    last = tracker.last_event_at(server_id, kind_key)
    if not last:
        return False
    from datetime import datetime, timezone

    if leaf.within_seconds and leaf.within_seconds > 0:
        return (datetime.now(timezone.utc) - last).total_seconds() <= leaf.within_seconds
    return (datetime.now(timezone.utc) - last).total_seconds() <= 60


def _evaluate_no_event_for_minutes(
    leaf: ConditionLeaf,
    server_id: str,
    tracker: SchedulerStateTracker,
    target_event_kind: str,
) -> bool:
    threshold_seconds = max(0, int(_to_number(leaf.value) or 0)) * 60
    if threshold_seconds <= 0:
        return False
    last = tracker.last_event_at(server_id, target_event_kind)
    if last is None:
        return True
    from datetime import datetime, timezone

    return (datetime.now(timezone.utc) - last).total_seconds() >= threshold_seconds


_NO_EVENT_FOR_MINUTES: dict[tuple[str, str], str] = {
    ("log", "no_log_for_minutes"): "log.any",
    ("world", "no_save_for_minutes"): "world.save_complete",
}


def _evaluate_dependency(leaf: ConditionLeaf, runtime: dict[str, Any], reasons: list[str]) -> bool:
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
    return True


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


def _is_event_kind(category: str, kind: str) -> bool:
    event_categories = {"server_state", "world", "backup", "update", "log", "manual", "player"}
    if category == "host" and kind in _HOST_EVENT_KINDS:
        return True
    if category not in event_categories:
        return False
    if (category, kind) in _METRIC_MAP:
        return False
    return True
