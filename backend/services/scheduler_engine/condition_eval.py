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

[Fix ⑥] host カテゴリの net_anomaly / idle / wake_from_sleep / logon /
        host_started はイベント型として扱う。power_state は enum として
        現在値と比較する。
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

# host カテゴリのうち、状態として参照する項目 (enum / bool 比較)。
_HOST_STATE_KINDS: set[str] = {"power_state"}

# host カテゴリのうち、イベント型として扱う項目。
# [Fix ⑥] net_anomaly / idle 等は値比較ではなくイベント発生として判定する。
_HOST_EVENT_KINDS: set[str] = {
    "host_started",
    "logon",
    "idle",
    "wake_from_sleep",
    "net_anomaly",
}


def _evaluate_leaf(
    leaf: ConditionLeaf,
    runtime: dict[str, Any],
    tracker: SchedulerStateTracker,
    reasons: list[str],
) -> bool:
    server_id = leaf.target_server_id or runtime.get("server_id") or ""
    metrics = runtime.get("metrics") or {}

    # host カテゴリの状態比較 (enum / bool 値)
    if leaf.category == "host" and leaf.kind in _HOST_STATE_KINDS:
        metric_key = _metric_key_for(leaf.category, leaf.kind)
        current = metrics.get(metric_key) if metric_key else None
        if current is None:
            reasons.append(f"missing_metric:{leaf.category}.{leaf.kind}")
            return True
        return _compare(current, leaf.operator, leaf.value, leaf.value2)

    # host カテゴリのイベント型 (発生したか / N 秒以内 / N 回 等)
    if leaf.category == "host" and leaf.kind in _HOST_EVENT_KINDS:
        return _evaluate_event(leaf, server_id, tracker)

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
        return _evaluate_event(leaf, server_id, tracker)

    # ログ条件: ログ文字列マッチは最近行のバッファを runtime["recent_logs"] から検査する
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


def _evaluate_event(leaf: ConditionLeaf, server_id: str, tracker: SchedulerStateTracker) -> bool:
    """単発イベント条件の評価 (発生回数 / 直近 N 秒以内など)。"""
    kind_key = f"{leaf.category}.{leaf.kind}"
    if leaf.occurrences and leaf.occurrences > 0:
        count = tracker.event_count_within(
            server_id, kind_key, leaf.occurrences_window_seconds or 0
        )
        return count >= leaf.occurrences
    last = tracker.last_event_at(server_id, kind_key)
    if not last:
        return False
    if leaf.within_seconds and leaf.within_seconds > 0:
        from datetime import datetime, timezone
        return (datetime.now(timezone.utc) - last).total_seconds() <= leaf.within_seconds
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
    # [Fix ⑥] power_state は state として比較する。
    ("host", "power_state"): "host_power_state",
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
    if category == "host" and kind in _HOST_EVENT_KINDS:
        return True
    if category not in event_categories:
        return False
    # メトリクスマップにあるものはイベント扱いしない
    if (category, kind) in _METRIC_MAP:
        return False
    return True


def _compare(actual: Any, op: str, value: Any, value2: Any = None) -> bool:
    try:
        # event 系の "occurred" 演算子は到達した時点で True
        if op == "occurred":
            return actual is not None
        if op == "exists":
            return actual is not None
        if op == "not_exists":
            return actual is None
        if actual is None:
            return False
        if op in ("eq", "ne", "ge", "le", "gt", "lt"):
            # 数値比較ができる場合は数値比較、できなければ文字列比較
            a_num = _to_number(actual)
            b_num = _to_number(value)
            if a_num is not None and b_num is not None:
                a, b = a_num, b_num
            else:
                a, b = str(actual), str(value)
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


def _to_number(v: Any) -> float | None:
    if isinstance(v, bool):
        # bool を数値化すると 0/1 になり比較が壊れるので明示的に弾く
        return None
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        try:
            return float(v)
        except Exception:
            return None
    return None
