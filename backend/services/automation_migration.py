# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: One-time conversion of scheduler tables (v0.0.9 and earlier) into automations.
    All knowledge of the former storage format is confined to this module.
JA: v0.0.9 以前のスケジューラーテーブルをオートメーションへ変換する 1 回限りの移行処理。
    旧保存形式に関する知識は本モジュールだけに閉じ込める。
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Optional

from core.logging import get_logger
from sqlalchemy import text

from services.automation_engine.cron_utils import next_runs_for_schedule, parse_hhmm
from services.automation_engine.definitions import CONDITION_KINDS_BY_ID, EVENT_KINDS_BY_ID
from services.automation_engine.loader import (
    AutomationValidationError,
    dump_definition,
    pin_server_scope,
    validate_definition,
)
from services.automation_engine.models import (
    DEFAULT_EVENT_WINDOW_SECONDS,
    RECENT_EVENT_CATEGORY,
    STATE_CHANGED,
    AutomationDefinition,
    ConditionGroup,
    ConditionLeaf,
    EventFilter,
    EventSpec,
    EventTrigger,
    ExecutionControl,
    ScheduleTrigger,
    iter_leaves,
)

logger = get_logger("app.migration")

_FORMER_REFIRE_SECONDS = 60
_FORMER_RESOURCE_REFIRE_SECONDS = 300
_UNLIMITED_WINDOW_SECONDS = 86400
_TASK_TYPES = {"schedule_enable": "automation_enable", "schedule_disable": "automation_disable"}
_NOTIFICATION_TYPES = {
    "schedule": "automation",
    "schedule_suppressed": "automation_skipped",
    "schedule_confirmation": "automation_confirmation",
    "schedule_task_notify": "automation_message",
}
_PERMISSION_KEYS = {
    "server.scheduler.read": "server.automation.read",
    "server.scheduler.write": "server.automation.write",
    "server.scheduler.execute": "server.automation.execute",
    "menu.scheduler.read": "menu.automation.read",
}
_FORMER_NAMESPACE, _NAMESPACE = "scheduler.", "automation."
_PLAYER_MATCH_OPERATORS = ("eq", "one_of", "contains", "starts_with", "ends_with", "regex")


class _Unsupported(ValueError):
    """
    EN: The former configuration has no equivalent When / If definition.
    JA: 旧設定に対応する When / If 定義が存在しないことを表す例外。
    """


@dataclass
class ConvertedProfile:
    """
    EN: Conversion result. `problem` is set when the automation had to be disabled.
    JA: 変換結果。無効化が必要だった場合は `problem` に理由が入る。
    """

    definition: AutomationDefinition
    tasks: list[Any]
    is_enabled: bool
    problem: str = ""


# ---------------------------------------------------------------------------
# EN: Former condition leaves
# JA: 旧条件リーフの変換
# ---------------------------------------------------------------------------


def _int(raw: dict[str, Any], key: str) -> int:
    try:
        return max(0, int(raw.get(key) or 0))
    except (TypeError, ValueError):
        return 0


def _event_target(category: str, kind: str, raw: dict[str, Any]) -> Optional[tuple[str, Optional[EventFilter]]]:
    """
    EN: Map a former event-like leaf to an event kind and filter, or None when it is a state check.
    JA: 旧イベント型リーフをイベント種別とフィルターへ対応付ける。状態チェックの場合は None を返す。
    """
    value, operator = raw.get("value"), str(raw.get("operator") or "eq")
    if (category, kind) in (("host", "host_started"), ("manual", "system_started")):
        return "system.app_started", None
    if category == "log" and kind in ("match_string", "match_regex"):
        if raw.get("negate"):
            raise _Unsupported("negated log text match")
        return "log.line", EventFilter(operator="regex" if kind == "match_regex" else "contains", value=str(value or ""))
    if category == "external" or (category, kind) == ("log", "rcon_response"):
        if operator == "not_exists":
            raise _Unsupported("external event with not_exists")
        name = "api_value" if kind == "api_value_eq" else kind
        plain = operator in ("exists", "occurred") or value in (None, "")
        return f"external.{name}", None if plain else EventFilter(operator=operator, value=value)
    if (category, kind) == ("dependency", "task_started"):
        return "automation.started", EventFilter(operator="eq", value=value)
    full = f"{category}.{kind}"
    if category != "automation" and full in EVENT_KINDS_BY_ID and full != STATE_CHANGED:
        return full, None
    return None


def _convert_leaf(raw: dict[str, Any], cooldowns: dict[str, int], index: list[int]) -> ConditionLeaf:
    category, kind = str(raw.get("category") or "host"), str(raw.get("kind") or "")
    if (category, kind) == ("player", "online_count"):
        kind = "count"
    index[0] += 1
    leaf_id = f"c{index[0]}"
    cooldowns[leaf_id] = _int(raw, "cooldown_seconds")
    edge = str(raw.get("edge") or "")
    edge = "" if edge == "none" else edge
    common = {
        "id": leaf_id,
        "negate": bool(raw.get("negate")),
        "target_server_id": str(raw.get("target_server_id") or ""),
    }
    event = _event_target(category, kind, raw)
    if event is not None:
        if edge not in ("", "rising") or _int(raw, "debounce_seconds"):
            raise _Unsupported(f"transition modifiers on event {category}.{kind}")
        occurrences = _int(raw, "occurrences")
        window = _int(raw, "within_seconds") or DEFAULT_EVENT_WINDOW_SECONDS
        if occurrences:
            window = _int(raw, "occurrences_window_seconds") or _UNLIMITED_WINDOW_SECONDS
        return ConditionLeaf(
            category=RECENT_EVENT_CATEGORY,
            kind=event[0],
            filter=event[1],
            within_seconds=window,
            occurrences=min(occurrences, 200),
            **common,
        )
    if (category, kind) not in CONDITION_KINDS_BY_ID:
        raise _Unsupported(f"condition {category}.{kind}")
    return ConditionLeaf(
        category=category,
        kind=kind,
        operator=str(raw.get("operator") or "eq"),
        value=raw.get("value"),
        value2=raw.get("value2"),
        duration_seconds=_int(raw, "duration_seconds"),
        debounce_seconds=_int(raw, "debounce_seconds"),
        edge=edge,
        **common,
    )


def _convert_tree(raw: Any, cooldowns: dict[str, int], index: list[int]) -> ConditionGroup:
    if not isinstance(raw, dict):
        return ConditionGroup()
    if raw.get("type") != "group":
        return ConditionGroup(children=[_convert_leaf(raw, cooldowns, index)])
    children: list[Any] = []
    for child in raw.get("children") or []:
        if isinstance(child, dict) and child.get("type") == "group":
            children.append(_convert_tree(child, cooldowns, index))
        elif isinstance(child, dict):
            children.append(_convert_leaf(child, cooldowns, index))
    index[0] += 1
    return ConditionGroup(
        id=f"g{index[0]}", op="or" if raw.get("op") == "or" else "and", negate=bool(raw.get("negate")), children=children
    )


# ---------------------------------------------------------------------------
# EN: Splitting a mixed tree into When and If
# JA: 混在ツリーの When / If への分割
# ---------------------------------------------------------------------------


def _is_event(node: Any) -> bool:
    return isinstance(node, ConditionLeaf) and node.category == RECENT_EVENT_CATEGORY and not node.negate


def _positive_events(node: Any) -> list[ConditionLeaf]:
    if isinstance(node, ConditionGroup):
        return [] if node.negate else [leaf for child in node.children for leaf in _positive_events(child)]
    return [node] if _is_event(node) else []


def _possible_without_events(node: Any) -> bool:
    """
    EN: Return whether the tree could be satisfied while none of its positive events occurred.
    JA: 肯定形のイベントが 1 つも発生していなくてもツリーが成立し得るかを返す。
    """
    if isinstance(node, ConditionGroup) and not node.negate:
        results = [_possible_without_events(child) for child in node.children]
        return all(results) if node.op == "and" or not results else any(results)
    return not _is_event(node)


def _alternatives(node: Any) -> list[Any]:
    """
    EN: Expand top-level ORs into independently satisfiable branches.
    JA: 最上位の OR を、それぞれ単独で成立し得る枝へ展開する。
    """
    if isinstance(node, ConditionGroup) and not node.negate and (node.op == "or" or len(node.children) == 1):
        return [branch for child in node.children for branch in _alternatives(child)]
    return [node]


def _as_group(node: Any) -> ConditionGroup:
    return node if isinstance(node, ConditionGroup) else ConditionGroup(children=[node])


def _all_of(*parts: Any) -> ConditionGroup:
    """
    EN: Combine non-empty conditions with AND, avoiding needless nesting.
    JA: 空でない条件を AND で結合する。不要な入れ子は作らない。
    """
    children: list[Any] = []
    for part in parts:
        if isinstance(part, ConditionGroup) and not part.negate and (part.op == "and" or len(part.children) <= 1):
            children.extend(part.children)
        elif part is not None:
            children.append(part)
    return ConditionGroup(id="root", children=children)


def _state_spec(condition: Any, spec_id: str, repeat: int, cooldowns: dict[str, int]) -> EventSpec:
    leaves = iter_leaves(_as_group(condition))
    return EventSpec(
        id=spec_id,
        kind=STATE_CHANGED,
        condition=_as_group(condition),
        repeat_interval_seconds=repeat,
        cooldown_seconds=max((cooldowns.get(leaf.id, 0) for leaf in leaves), default=0),
    )


def _to_events(
    tree: ConditionGroup, guards: ConditionGroup, cooldowns: dict[str, int], period: int
) -> tuple[EventTrigger, ConditionGroup]:
    """
    EN: Turn a condition-driven profile into event registrations plus the remaining If tree.
    JA: 条件駆動のプロファイルを、登録イベントと残りの If ツリーへ変換する。
    """
    refire = period or _FORMER_REFIRE_SECONDS
    leaves = _positive_events(tree)
    if not leaves:
        players = [
            leaf
            for leaf in tree.children
            if isinstance(leaf, ConditionLeaf)
            and (leaf.category, leaf.kind) == ("player", "specific_player")
            and leaf.operator in _PLAYER_MATCH_OPERATORS
            and not leaf.negate
        ]
        if len(tree.children) == 1 and players and not tree.negate:
            leaf = players[0]
            spec = EventSpec(
                id="e1",
                kind="player.join",
                target_server_id=leaf.target_server_id,
                filter=EventFilter(operator=leaf.operator, value=leaf.value),
                cooldown_seconds=cooldowns.get(leaf.id, 0) or period,
            )
            return EventTrigger(events=[spec]), guards
        # EN: Guards join the watched condition so leaving the allowed window re-arms the trigger.
        # JA: 許可時間帯を外れたら再び待機状態へ戻るよう、保護条件も監視対象に含める。
        return EventTrigger(events=[_state_spec(_all_of(guards, tree), "e1", refire, cooldowns)]), ConditionGroup()

    specs: list[EventSpec] = []
    seen: set[str] = set()
    for leaf in leaves:
        identity = json.dumps([leaf.kind, leaf.target_server_id, leaf.filter and leaf.filter.to_dict()], default=str)
        if identity not in seen:
            seen.add(identity)
            specs.append(
                EventSpec(
                    id=f"e{len(specs) + 1}",
                    kind=leaf.kind,
                    target_server_id=leaf.target_server_id,
                    filter=leaf.filter,
                    cooldown_seconds=cooldowns.get(leaf.id, 0) or period,
                )
            )
    branches = _alternatives(tree)
    for branch in branches:
        if not _positive_events(branch):
            specs.append(_state_spec(branch, f"e{len(specs) + 1}", refire, cooldowns))
        elif _possible_without_events(branch):
            raise _Unsupported("event nested in OR with a state condition")

    simple_events = all(leaf.occurrences <= 1 for leaf in leaves)
    if simple_events and all(isinstance(b, ConditionLeaf) or not _positive_events(b) for b in branches):
        remaining: Any = ConditionGroup()
    elif simple_events and len(branches) == 1 and len(leaves) == 1 and leaves[0] in branches[0].children:
        remaining = ConditionGroup(id="root", children=[c for c in branches[0].children if c is not leaves[0]])
    else:
        remaining = tree
    return EventTrigger(events=specs), _all_of(guards, remaining)


# ---------------------------------------------------------------------------
# EN: Profile conversion
# JA: プロファイル単位の変換
# ---------------------------------------------------------------------------


def _guards(schedule: dict[str, Any], execution: dict[str, Any], server_ids: list[str]) -> ConditionGroup:
    """
    EN: Express the former "only when" flags and daily time window as If conditions.
    JA: 旧「〜の時だけ実行」フラグと時間帯指定を If 条件として表現する。
    """

    def status(operator: str, value: Any, server_id: str) -> ConditionLeaf:
        return ConditionLeaf(
            category="server_state", kind="status", operator=operator, value=value, target_server_id=server_id
        )

    parts: list[Any] = []
    needs_server = [
        flag
        for flag in ("only_when_running", "only_when_healthy", "only_when_unhealthy", "only_when_maintenance")
        if execution.get(flag)
    ]
    if needs_server and not server_ids:
        raise _Unsupported(f"{needs_server[0]} without a target server")
    for server_id in server_ids:
        if execution.get("only_when_running") or execution.get("only_when_healthy"):
            parts.append(status("eq", "running", server_id))
        if execution.get("only_when_stopped"):
            parts.append(status("eq", "stopped", server_id))
        if execution.get("only_when_unhealthy"):
            parts.append(status("none_of", ["running", "stopped"], server_id))
        if execution.get("only_when_empty"):
            empty = ConditionLeaf(category="player", kind="count", operator="eq", value=0, target_server_id=server_id)
            parts.append(ConditionGroup(op="or", children=[empty, status("ne", "running", server_id)]))
        if execution.get("only_when_maintenance"):
            parts.append(
                ConditionLeaf(
                    category="server_state", kind="maintenance_mode", value=True, target_server_id=server_id
                )
            )
    start, end = str(schedule.get("time_window_start") or ""), str(schedule.get("time_window_end") or "")
    if parse_hhmm(start) is not None or parse_hhmm(end) is not None:
        parts.append(
            ConditionLeaf(
                category="time",
                kind="between",
                operator="between",
                value=start if parse_hhmm(start) is not None else "00:00",
                value2=end if parse_hhmm(end) is not None else "23:59",
                timezone=str(schedule.get("timezone") or ""),
            )
        )
    for number, leaf in enumerate((leaf for part in parts for leaf in iter_leaves(part)), start=1):
        leaf.id = f"x{number}"
    return ConditionGroup(children=parts)


def _shortest_gap_seconds(schedule: dict[str, Any]) -> float:
    """
    EN: Return the shortest gap between upcoming runs, used to recognize schedules that merely poll.
    JA: 直近の実行予定の最短間隔を返す。イベントを待つための定期確認かどうかの判別に使う。
    """
    if schedule.get("kind") == "interval":
        return float(_int(schedule, "interval_seconds") or _FORMER_REFIRE_SECONDS)
    plain = {"kind": "cron", "cron": schedule.get("cron"), "timezone": schedule.get("timezone")}
    runs = [datetime.fromisoformat(run) for run in next_runs_for_schedule(plain, count=20)]
    return min(((b - a).total_seconds() for a, b in zip(runs, runs[1:], strict=False)), default=float("inf"))


def _execution(schedule: dict[str, Any], raw: dict[str, Any]) -> ExecutionControl:
    policy = str(raw.get("if_already_running") or "skip")
    max_runs = min(_int(raw, "max_runs_per_period"), 500)
    return ExecutionControl(
        start_at=str(schedule.get("start_at") or ""),
        end_at=str(schedule.get("end_at") or ""),
        delay_seconds=min(_int(schedule, "delay_seconds"), 86400),
        if_already_running=policy if policy in ("skip", "wait", "cancel_previous") else "skip",
        exclusive_group=str(raw.get("exclusive_group") or ""),
        max_runs_per_period=max_runs,
        period_seconds=_int(raw, "period_seconds") if max_runs else 0,
        require_confirmation=bool(raw.get("require_confirmation") or raw.get("require_user_approval")),
        include_tags=[str(tag) for tag in raw.get("include_tags") or []],
        exclude_tags=[str(tag) for tag in raw.get("exclude_tags") or []],
    )


def _schedule_trigger(raw: dict[str, Any]) -> ScheduleTrigger:
    return ScheduleTrigger(
        kind=raw.get("kind") or "cron",
        cron=str(raw.get("cron") or "0 3 * * *"),
        seconds=str(raw.get("seconds") or "0"),
        year=str(raw.get("year") or "*"),
        timezone=str(raw.get("timezone") or ""),
        interval_seconds=_int(raw, "interval_seconds") or (60 if raw.get("kind") == "interval" else 0),
        run_at=str(raw.get("run_at") or ""),
        jitter_seconds=min(_int(raw, "jitter_seconds"), 86400),
        builder_state=raw.get("builder_state") if isinstance(raw.get("builder_state"), dict) else {},
    )


def _referenced_servers(server_id: Optional[str], tasks: list[Any], tree: ConditionGroup) -> list[str]:
    if server_id:
        return [server_id]
    refs = [
        str(task.get("server_id") or (task.get("params") or {}).get("server_id") or "")
        for task in tasks
        if isinstance(task, dict) and task.get("enabled", True)
    ]
    refs += [leaf.target_server_id for leaf in iter_leaves(tree)]
    return list(dict.fromkeys(ref for ref in refs if ref))


def _build(trigger_type: str, cfg: dict[str, Any], server_id: Optional[str], tasks: list[Any]) -> AutomationDefinition:
    if int(cfg.get("version") or 0) < 2:
        if trigger_type == "resource":
            target = server_id or str(cfg.get("target_server") or "")
            kind = "process_cpu_percent" if cfg.get("metric") == "cpu" else "process_memory_mb"
            leaf = ConditionLeaf(
                id="c1",
                category="mc_perf",
                kind=kind,
                operator="ge",
                value=cfg.get("threshold", 100),
                target_server_id=target,
            )
            spec = _state_spec(leaf, "e1", _FORMER_RESOURCE_REFIRE_SECONDS, {})
            return AutomationDefinition(trigger=EventTrigger(events=[spec]))
        return AutomationDefinition(trigger=ScheduleTrigger(cron=str(cfg.get("cron") or "0 3 * * *")))

    schedule = dict(cfg.get("schedule") or {})
    schedule.setdefault("kind", "cron")
    raw_execution = dict(cfg.get("execution") or {})
    cooldowns: dict[str, int] = {}
    tree = _convert_tree(cfg.get("conditions") or {}, cooldowns, [0])
    servers = _referenced_servers(server_id, tasks, tree)
    if len(servers) == 1:
        # EN: The former engine applied leaves without a target to the only referenced server.
        # JA: 旧エンジンは対象未指定のリーフを、参照中の唯一のサーバーに適用していた。
        for leaf in iter_leaves(tree):
            leaf.target_server_id = leaf.target_server_id or servers[0]
    guards = _guards(schedule, raw_execution, servers)
    execution = _execution(schedule, raw_execution)
    period = 0 if execution.max_runs_per_period else _int(raw_execution, "period_seconds")

    events = _positive_events(tree)
    has_edge = any(leaf.edge for leaf in iter_leaves(tree))
    if schedule["kind"] == "manual":
        becomes_event = bool(tree.children)
    elif schedule["kind"] in ("cron", "interval") and (events or has_edge):
        window = min((leaf.within_seconds for leaf in events), default=_FORMER_REFIRE_SECONDS)
        becomes_event = _shortest_gap_seconds(schedule) <= window
    else:
        becomes_event = False

    if becomes_event:
        trigger, conditions = _to_events(tree, guards, cooldowns, period)
        return AutomationDefinition(trigger=trigger, conditions=conditions, execution=execution)
    return AutomationDefinition(
        trigger=_schedule_trigger(schedule), conditions=_all_of(guards, tree), execution=execution
    )


def convert_profile(
    trigger_type: str, trigger_config: str, tasks_raw: str, server_id: Optional[str], is_enabled: bool
) -> ConvertedProfile:
    """
    EN: Convert one former profile. Inexpressible ones become disabled, manual-only automations that keep their tasks.
    JA: 旧プロファイル 1 件を変換する。表現できないものは、タスクを保持したまま無効な「手動のみ」へ置き換える。
    """
    try:
        tasks = json.loads(tasks_raw or "[]")
    except ValueError:
        tasks = []
    tasks = [task for task in tasks if isinstance(task, dict)] if isinstance(tasks, list) else []
    for task in tasks:
        name = task.get("task_type") or task.pop("type", "")
        task["task_type"] = _TASK_TYPES.get(name, name)
        task.pop("type", None)
    try:
        cfg = json.loads(trigger_config or "{}")
        definition = _build(trigger_type, cfg if isinstance(cfg, dict) else {}, server_id, tasks)
        if server_id:
            pin_server_scope(definition, server_id)
        validate_definition(definition, server_id)
        return ConvertedProfile(definition, tasks, is_enabled)
    except (_Unsupported, AutomationValidationError, ValueError, TypeError) as exc:
        manual = AutomationDefinition(trigger=ScheduleTrigger(kind="manual"))
        return ConvertedProfile(manual, tasks, False, problem=str(exc).splitlines()[0])


# ---------------------------------------------------------------------------
# EN: Database migration
# JA: データベース移行
# ---------------------------------------------------------------------------


async def migrate_scheduler_tables(conn: Any) -> None:
    """
    EN: Move scheduler data into the automation tables, then drop the former tables.
        Runs inside the caller's transaction and raises on any mismatch so startup stops with the old data intact.
    JA: スケジューラーのデータをオートメーションテーブルへ移し、旧テーブルを削除する。
        呼び出し元のトランザクション内で動作し、不整合時は例外を送出して旧データを残したまま起動を止める。
    """
    names = {row[0] for row in await conn.execute(text("SELECT name FROM sqlite_master WHERE type = 'table'"))}
    if "scheduler_profiles" not in names:
        return

    server_ids = {row[0] for row in await conn.execute(text("SELECT id FROM minecraft_servers"))}
    rows = (await conn.execute(text("SELECT * FROM scheduler_profiles"))).mappings().all()
    migrated: dict[str, str] = {}
    for row in rows:
        if row["server_id"] and row["server_id"] not in server_ids:
            logger.warning("Skipped scheduler profile %s: its server no longer exists", row["id"])
            continue
        converted = convert_profile(
            row["trigger_type"], row["trigger_config"], row["tasks"], row["server_id"], bool(row["is_enabled"])
        )
        if converted.problem:
            logger.warning(
                "Disabled automation %s (%s) during migration: %s. Former trigger: %s",
                row["id"],
                row["name"],
                converted.problem,
                row["trigger_config"],
            )
        columns = dump_definition(converted.definition)
        await conn.execute(
            text(
                "INSERT INTO automation_profiles (id, server_id, name, trigger_type, trigger_config, conditions, "
                "execution, tasks, notification_center_mode, is_enabled, last_run, created_at) VALUES (:id, :server_id, "
                ":name, :trigger_type, :trigger_config, :conditions, :execution, :tasks, 'always', :is_enabled, "
                ":last_run, :created_at)"
            ),
            {
                **columns,
                "id": row["id"],
                "server_id": row["server_id"],
                "name": row["name"],
                "tasks": json.dumps(converted.tasks, ensure_ascii=False),
                "is_enabled": converted.is_enabled,
                "last_run": row["last_run"],
                "created_at": row["created_at"],
            },
        )
        migrated[row["id"]] = columns["trigger_type"]

    if "scheduler_execution_logs" in names:
        await _copy_rows(
            conn,
            "scheduler_execution_logs",
            "automation_execution_logs",
            "profile_name, run_mode, status, started_at, finished_at, duration_ms, summary, task_results_json",
            # EN: History outlives its automation, so missing references become NULL instead of dropping the row.
            # JA: 履歴はオートメーション削除後も残るため、参照先が無い場合は行を捨てず NULL にする。
            {
                "profile_id": "(SELECT id FROM automation_profiles WHERE id = o.profile_id)",
                "server_id": "(SELECT id FROM minecraft_servers WHERE id = o.server_id)",
                "trigger_type": "COALESCE((SELECT trigger_type FROM automation_profiles WHERE id = o.profile_id), 'schedule')",
            },
        )
    if "scheduler_confirmations" in names:
        await _copy_rows(
            conn,
            "scheduler_confirmations",
            "automation_confirmations",
            "id, profile_id, server_id, status, run_context_json, requested_at, expires_at, decided_by, decided_at",
            {},
            where="o.profile_id IN (SELECT id FROM automation_profiles)",
        )
    await _rename_stored_references(conn)
    for table in ("scheduler_confirmations", "scheduler_execution_logs", "scheduler_profiles"):
        await conn.execute(text(f"DROP TABLE IF EXISTS {table}"))
    logger.info("Migrated %d scheduler profile(s) to automations", len(migrated))


async def _copy_rows(
    conn: Any, source: str, target: str, columns: str, computed: dict[str, str], *, where: str = "1 = 1"
) -> None:
    expected = (await conn.execute(text(f"SELECT COUNT(*) FROM {source} o WHERE {where}"))).scalar_one()
    before = (await conn.execute(text(f"SELECT COUNT(*) FROM {target}"))).scalar_one()
    names = ", ".join([*computed, columns])
    values = ", ".join([*computed.values(), *(f"o.{name.strip()}" for name in columns.split(","))])
    await conn.execute(text(f"INSERT INTO {target} ({names}) SELECT {values} FROM {source} o WHERE {where} ORDER BY o.rowid"))
    after = (await conn.execute(text(f"SELECT COUNT(*) FROM {target}"))).scalar_one()
    if after - before != expected:
        raise RuntimeError(f"Automation migration copied {after - before} of {expected} rows from {source}")


async def _rename_stored_references(conn: Any) -> None:
    """
    EN: Rename identifiers stored outside the scheduler tables. Audit logs are historical records and stay unchanged.
    JA: スケジューラー以外のテーブルに保存された識別子を改名する。監査ログは過去の記録のため変更しない。
    """
    for old, new in _NOTIFICATION_TYPES.items():
        await conn.execute(text("UPDATE notifications SET type = :new WHERE type = :old"), {"old": old, "new": new})
    for column in ("title", "message"):
        await conn.execute(
            text(
                f"UPDATE notifications SET {column} = REPLACE({column}, :old, :new) "
                f"WHERE {column} LIKE :old || '%'"
            ),
            {"old": f"i18n:{_FORMER_NAMESPACE}", "new": f"i18n:{_NAMESPACE}"},
        )
    await conn.execute(text("UPDATE discord_message_templates SET category = 'automation' WHERE category = 'scheduler'"))

    for old, new in _PERMISSION_KEYS.items():
        params = {"old": old, "new": new}
        existing = {
            row[0]: row[1]
            for row in await conn.execute(text("SELECT key, id FROM permissions WHERE key IN (:old, :new)"), params)
        }
        if old not in existing:
            continue
        if new not in existing:
            # EN: Renaming in place keeps the permission ID, so every role and grant stays valid.
            # JA: 行を保ったまま改名することで権限 ID が変わらず、ロールと個別付与がそのまま有効となる。
            await conn.execute(text("UPDATE permissions SET key = :new WHERE key = :old"), params)
            continue
        for table in ("role_permissions", "user_permission_grants", "group_permission_grants"):
            await conn.execute(
                text(f"UPDATE OR IGNORE {table} SET permission_id = :new_id WHERE permission_id = :old_id"),
                {"new_id": existing[new], "old_id": existing[old]},
            )
        await conn.execute(text("DELETE FROM permissions WHERE key = :old"), params)
    for old, new in _PERMISSION_KEYS.items():
        await conn.execute(
            text("UPDATE delegation_rules SET allowed_permission_keys = REPLACE(allowed_permission_keys, :old, :new)"),
            {"old": f'"{old}"', "new": f'"{new}"'},
        )
