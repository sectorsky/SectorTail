"""
条件評価エンジン本体。

- グループ (AND / OR / NOT / 入れ子) を再帰的に評価
- ConditionLeaf を category × kind × operator に基づき評価
- 時間修飾 (継続秒 / 以内 / クールダウン / デバウンス)
- 回数条件 (一定時間内に N 回)
- 単発イベントと継続状態を区別

評価未実装の条件 (外部イベント・更新検知・ログ正規表現等) は
ベストエフォートで「未評価」とし、グループ全体を不必要にブロックしない。
未評価フラグは reasons に積んで呼び出し側でデバッグ可能にする。
"""
from __future__ import annotations

import logging
import re
from typing import Any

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
            # 条件未指定 → 真 (時刻スケジュールのみで実行する場合に該当)
            return not node.negate
        results: list[bool] = []
        for child in node.children:
            results.append(evaluate_conditions(child, runtime, tracker, reasons))
        if node.op == "and":
            outcome = all(results)
        else:
            outcome = any(results)
        return (not outcome) if node.negate else outcome

    if isinstance(node, ConditionLeaf):
        try:
            outcome = _evaluate_leaf(node, runtime, tracker, reasons)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Condition leaf evaluation failed: %s", exc)
            reasons.append(f"leaf_error:{node.category}.{node.kind}:{exc}")
            outcome = True  # ベストエフォート: 評価不能は通過させる
        return (not outcome) if node.negate else outcome

    return True


# ----------------------------------------------------------------------------

def _evaluate_leaf(
    leaf: ConditionLeaf,
    runtime: dict[str, Any],
    tracker: SchedulerStateTracker,
    reasons: list[str],
) -> bool:
    server_id = leaf.target_server_id or runtime.get("server_id") or ""
    metrics = runtime.get("metrics") or {}

    # 直接判定可能なメトリクス
    metric_key = _metric_key_for(leaf.category, leaf.kind)
    if metric_key is not None:
        current = metrics.get(metric_key)
        if current is None:
            reasons.append(f"missing_metric:{leaf.category}.{leaf.kind}")
            return True  # 値が取れない → 評価不能 → 通過 (安全側)
        if leaf.duration_seconds > 0:
            cont = tracker.update_continuous(server_id, f"{leaf.category}.{leaf.kind}", current)
            satisfied = _compare(current, leaf.operator, leaf.value, leaf.value2)
            if not satisfied:
                # 値が条件を満たさなくなったら継続秒リセット (update_continuous で値変更扱い)
                return False
            return cont["duration_seconds"] >= leaf.duration_seconds
        return _compare(current, leaf.operator, leaf.value, leaf.value2)

    # 単発イベント系
    if _is_event_kind(leaf.category, leaf.kind):
        if leaf.occurrences > 0:
            count = tracker.event_count_within(server_id, f"{leaf.category}.{leaf.kind}", leaf.occurrences_window_seconds)
            return count >= leaf.occurrences
        last = tracker.last_event_at(server_id, f"{leaf.category}.{leaf.kind}")
        if not last:
            return False
        if leaf.within_seconds > 0:
            from datetime import datetime, timezone
            return (datetime.now(timezone.utc) - last).total_seconds() <= leaf.within_seconds
        return True

    # ログ条件: ログ文字列マッチは最近行のバッファを runtime["recent_logs"] から検査する
    if leaf.category == "log" and leaf.kind in ("match_string", "match_regex"):
        logs: list[str] = list(runtime.get("recent_logs") or [])
        if not logs:
            reasons.append(f"no_recent_logs")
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

    # 依存条件: 直近のタスク履歴から判定 (runtime に外部から注入される想定)
    if leaf.category == "dependency":
        deps = runtime.get("dependencies") or {}
        ref = deps.get(str(leaf.value or "")) or {}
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

    # 外部条件: 外部イベントバッファから一致を検索
    if leaf.category == "external":
        events = tracker.list_external_events()
        return any(e.get("kind") == leaf.kind and (leaf.value is None or e.get("value") == leaf.value) for e in events)

    # それ以外は未対応 → 安全側で通過させ、ログに残す
    reasons.append(f"unsupported_condition:{leaf.category}.{leaf.kind}")
    return True


# ----------------------------------------------------------------------------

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
    ("host", "idle"): "host_idle",
    ("mc_perf", "tps"): "mc_tps",
    ("mc_perf", "mspt"): "mc_mspt",
    ("mc_perf", "tick_lag_ms"): "mc_tick_lag_ms",
    ("mc_perf", "entity_count"): "mc_entity_count",
    ("mc_perf", "tile_entity_count"): "mc_tile_entity_count",
    ("mc_perf", "world_size_gb"): "mc_world_size_gb",
    ("player", "count"): "player_count",
    ("player", "afk_count"): "afk_count",
    ("server_state", "consecutive_start_failed"): "consecutive_start_failed",
    ("server_state", "exit_code_eq"): "last_exit_code",
}


def _metric_key_for(category: str, kind: str) -> str | None:
    return _METRIC_MAP.get((category, kind))


def _is_event_kind(category: str, kind: str) -> bool:
    event_categories = {"server_state", "world", "backup", "update", "log", "manual", "player"}
    if category not in event_categories:
        return False
    # メトリクスマップにあるものはイベント扱いしない
    if (category, kind) in _METRIC_MAP:
        return False
    return True


def _compare(actual: Any, op: str, value: Any, value2: Any = None) -> bool:
    try:
        if op == "exists":
            return actual is not None
        if op == "not_exists":
            return actual is None
        if actual is None:
            return False
        if op in ("eq", "ne", "ge", "le", "gt", "lt"):
            a = float(actual) if isinstance(actual, (int, float)) else actual
            b = float(value) if isinstance(value, (int, float, str)) and _is_number(value) else value
            if op == "eq":
                return a == b
            if op == "ne":
                return a != b
            if op == "ge":
                return a >= b  # type: ignore[operator]
            if op == "le":
                return a <= b  # type: ignore[operator]
            if op == "gt":
                return a > b  # type: ignore[operator]
            if op == "lt":
                return a < b  # type: ignore[operator]
        if op == "between":
            return float(value) <= float(actual) <= float(value2)
        if op == "not_between":
            return not (float(value) <= float(actual) <= float(value2))
        if op == "contains":
            return str(value) in str(actual)
        if op == "not_contains":
            return str(value) not in str(actual)
        if op == "starts_with":
            return str(actual).startswith(str(value))
        if op == "ends_with":
            return str(actual).endswith(str(value))
        if op == "regex":
            return bool(re.search(str(value), str(actual)))
        if op == "one_of":
            values = value if isinstance(value, (list, tuple)) else [value]
            return actual in values
        if op == "none_of":
            values = value if isinstance(value, (list, tuple)) else [value]
            return actual not in values
    except Exception as exc:
        logger.warning("compare error op=%s actual=%r value=%r: %s", op, actual, value, exc)
    return False


def _is_number(v: Any) -> bool:
    if isinstance(v, (int, float)):
        return True
    try:
        float(v)
        return True
    except Exception:
        return False
