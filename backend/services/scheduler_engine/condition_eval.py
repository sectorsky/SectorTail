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

[追加修正]
  ・disk_io_mbps / net_bandwidth_mbps を新規メトリクスとしてサポート。
  ・no_save_for_minutes / no_log_for_minutes は「直近の対象イベントから
    N 分経過した場合に成立」として実装。
  ・dependency.all_succeeded / any_failed / chain_completed (task_ref_list) を実装。
  ・external.* は外部イベントバッファに対し operator (eq / contains / regex / exists 等) を
    考慮してマッチングする。
  ・update.* / world.world_corrupted 等は外部イベントとして扱い、
    backend が POST /scheduler/events で送ってきたイベントで成立する。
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

    # 「直近の N 分間 X が起きていない」系 (no_log_for_minutes / no_save_for_minutes)
    if (leaf.category, leaf.kind) in _NO_EVENT_FOR_MINUTES:
        target_kind = _NO_EVENT_FOR_MINUTES[(leaf.category, leaf.kind)]
        return _evaluate_no_event_for_minutes(leaf, server_id, tracker, target_kind)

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

    # ログ条件: rcon_response は外部から push される event の payload と value を比較する。
    if leaf.category == "log" and leaf.kind == "rcon_response":
        return _evaluate_external(leaf, tracker, reasons, kind_filter="rcon_response")

    # 依存条件: 直近のタスク履歴から判定 (runtime に外部から注入される想定)
    if leaf.category == "dependency":
        return _evaluate_dependency(leaf, runtime, reasons)

    # 外部条件: 外部イベントバッファから一致を検索
    if leaf.category == "external":
        return _evaluate_external(leaf, tracker, reasons)

    # update カテゴリは外部イベント (POST /scheduler/events) で push される。
    if leaf.category == "update":
        return _evaluate_external(leaf, tracker, reasons, kind_filter=leaf.kind)

    # それ以外は未対応 → 安全側で通過させ、ログに残す
    reasons.append(f"unsupported_condition:{leaf.category}.{leaf.kind}")
    return True


# ----------------------------------------------------------------------------
# サブ評価関数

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
    # within_seconds 未指定の場合は「直近 60 秒以内に発生」をデフォルトにする。
    # スケジュール周期で永続的に成立し続けるのを避けるため。
    from datetime import datetime, timezone
    return (datetime.now(timezone.utc) - last).total_seconds() <= 60


def _evaluate_no_event_for_minutes(
    leaf: ConditionLeaf,
    server_id: str,
    tracker: SchedulerStateTracker,
    target_event_kind: str,
) -> bool:
    """N 分以上、対象イベントが発生していなければ True。

    leaf.value (分) を分から秒に直して比較する。
    """
    threshold_seconds = max(0, int(_to_number(leaf.value) or 0)) * 60
    if threshold_seconds <= 0:
        return False
    last = tracker.last_event_at(server_id, target_event_kind)
    if last is None:
        # 記録自体がない場合は「N 分以上発生していない」を真として扱う。
        return True
    from datetime import datetime, timezone
    elapsed = (datetime.now(timezone.utc) - last).total_seconds()
    return elapsed >= threshold_seconds


# (category, kind) → tracker に積まれている対象イベントのキー名
_NO_EVENT_FOR_MINUTES: dict[tuple[str, str], str] = {
    ("log", "no_log_for_minutes"): "log.any",
    ("world", "no_save_for_minutes"): "world.save_complete",
}


def _evaluate_dependency(leaf: ConditionLeaf, runtime: dict[str, Any], reasons: list[str]) -> bool:
    """他タスクの完了状況に依存する条件を評価する。

    runtime["dependencies"] に、 task_id → {"status", "started_at", "exit_code", "timed_out"}
    が入っている前提。
    """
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
    """task_ref_list 値を文字列のリスト化する。"""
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
    """外部イベントバッファに対し operator を考慮してマッチングする。

    leaf.kind と event["kind"] が一致するイベントの中で、operator に応じた値比較を行う。
    """
    target_kind = kind_filter or leaf.kind
    events = tracker.list_external_events()
    candidates = [e for e in events if e.get("kind") == target_kind]
    if not candidates:
        return False
    # operator が "exists" / "occurred" の場合は値を見ずに発生のみを判定。
    if leaf.operator in ("exists", "occurred"):
        return True
    if leaf.operator == "not_exists":
        return False
    if leaf.value in (None, ""):
        return True
    return any(_compare(e.get("value"), leaf.operator, leaf.value, leaf.value2) for e in candidates)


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
    # 新規実装メトリクス
    ("host", "disk_io_mbps"): "host_disk_io_mbps",
    ("host", "net_bandwidth_mbps"): "host_net_bandwidth_mbps",
    # [Fix ⑥] power_state は state として比較する。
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
    ("player", "afk_count"): "afk_count",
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
