# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Loads, scopes, and validates automation definitions, and reports which run context they can provide.
JA: オートメーション定義の読み込み・対象範囲の固定・検証、および実行時に得られる情報の判定を行う。
"""

from __future__ import annotations

import json
from collections.abc import Collection
from typing import Any, Optional

from .cron_utils import parse_hhmm, parse_schedule_bound, validate_cron
from .definitions import COMPARISON_OPERATORS, CONDITION_KINDS_BY_ID, EVENT_KINDS_BY_ID
from .event_matching import is_safe_regex
from .models import (
    RECENT_EVENT_CATEGORY,
    STATE_CHANGED,
    AutomationDefinition,
    ConditionGroup,
    ConditionLeaf,
    EventFilter,
    EventSpec,
    EventTrigger,
    iter_leaves,
)

# EN: Run-context groups that Discord placeholders may depend on.
# JA: Discord プレースホルダーが依存し得る実行コンテキストの種類。
CONTEXT_GROUPS: tuple[str, ...] = ("player", "backup", "detail", "event")


class AutomationValidationError(ValueError):
    """
    EN: Raised with an i18n key when a definition is well-formed but cannot work as configured.
    JA: 形式は正しいものの設定どおりに動作できない定義に対し、i18n キー付きで送出する例外。
    """

    def __init__(self, key: str) -> None:
        super().__init__(key)
        self.key = key


def dump_definition(definition: AutomationDefinition) -> dict[str, str]:
    """
    EN: Serialize a definition into the JSON text columns of AutomationProfile.
    JA: 定義を AutomationProfile の JSON テキスト列へシリアライズする。
    """
    return {
        "trigger_type": definition.trigger.type,
        "trigger_config": json.dumps(definition.trigger.to_dict(), ensure_ascii=False),
        "conditions": json.dumps(definition.conditions.to_dict(), ensure_ascii=False),
        "execution": json.dumps(definition.execution.to_dict(), ensure_ascii=False),
    }


def load_definition(profile: Any) -> AutomationDefinition:
    """
    EN: Parse stored JSON columns and pin every server reference when the automation belongs to one server.
    JA: 保存済み JSON 列を解析し、サーバー単位のオートメーションでは全サーバー参照を所属サーバーへ固定する。
    """
    trigger = json.loads(profile.trigger_config or "{}")
    trigger["type"] = profile.trigger_type
    definition = AutomationDefinition.model_validate(
        {
            "trigger": trigger,
            "conditions": json.loads(profile.conditions or "{}"),
            "execution": json.loads(profile.execution or "{}"),
        }
    )
    if profile.server_id:
        pin_server_scope(definition, profile.server_id)
    return definition


def _event_specs(definition: AutomationDefinition) -> list[EventSpec]:
    return definition.trigger.events if isinstance(definition.trigger, EventTrigger) else []


def all_condition_leaves(definition: AutomationDefinition) -> list[ConditionLeaf]:
    """
    EN: Return leaves from the If tree and from every state.changed trigger tree.
    JA: If ツリーおよび state.changed トリガーの条件ツリーに含まれる全リーフを返す。
    """
    leaves = iter_leaves(definition.conditions)
    for spec in _event_specs(definition):
        leaves.extend(iter_leaves(spec.condition))
    return leaves


def pin_server_scope(definition: AutomationDefinition, server_id: str) -> None:
    for spec in _event_specs(definition):
        spec.target_server_id = server_id
    for leaf in all_condition_leaves(definition):
        leaf.target_server_id = server_id


def foreign_server_ids(definition: AutomationDefinition, server_id: str) -> set[str]:
    """
    EN: Return explicitly referenced server IDs that differ from the owning server.
    JA: 所属サーバー以外に明示的に参照されているサーバー ID を返す。
    """
    return referenced_server_ids(definition) - {server_id}


def referenced_server_ids(definition: AutomationDefinition) -> set[str]:
    """
    EN: Server IDs that the trigger and the conditions name.
    JA: トリガーと条件が指定しているサーバー ID を返す。
    """
    refs = {spec.target_server_id for spec in _event_specs(definition)}
    refs |= {leaf.target_server_id for leaf in all_condition_leaves(definition)}
    return refs - {""}


def collect_referenced_server_ids(definition: AutomationDefinition, profile: Any) -> list[str]:
    """
    EN: Collect distinct server IDs referenced by the profile scope, enabled tasks, events, and conditions.
    JA: プロファイル範囲・有効タスク・イベント・条件が参照する重複のないサーバー ID 一覧を抽出する。
    """
    from .task_normalize import parse_tasks_field

    profile_sid = getattr(profile, "server_id", None)
    refs: list[Any] = [profile_sid]
    for task in parse_tasks_field(getattr(profile, "tasks", None), profile_sid):
        if task.get("enabled", True):
            refs.append(task.get("server_id") or (task.get("params") or {}).get("server_id"))
    refs.extend(spec.target_server_id for spec in _event_specs(definition))
    refs.extend(leaf.target_server_id for leaf in all_condition_leaves(definition))
    return list(dict.fromkeys(str(ref).strip() for ref in refs if str(ref or "").strip()))


# ---------------------------------------------------------------------------
# EN: Validation
# JA: 検証
# ---------------------------------------------------------------------------


_OPERATOR_IDS = frozenset(item["id"] for item in COMPARISON_OPERATORS)


def _blank(value: Any) -> bool:
    return value is None or (isinstance(value, (str, list)) and not value) or (isinstance(value, str) and not value.strip())


def _validate_operator(operator: str) -> None:
    # EN: An unknown operator always compares as false, which would silently keep the automation from running.
    # JA: 未知の演算子は常に不成立となり、気付かないまま実行されなくなるため保存時に拒否する。
    if operator not in _OPERATOR_IDS:
        raise AutomationValidationError("api.automation.unknown_operator")


def _validate_filter(kind: str, event_filter: Optional[EventFilter]) -> None:
    entry = EVENT_KINDS_BY_ID[kind]
    if event_filter is None or (_blank(event_filter.value) and event_filter.operator not in ("exists", "not_exists")):
        if entry["filter_required"]:
            raise AutomationValidationError("api.automation.event_filter_required")
        return
    if entry["filter"] is None:
        raise AutomationValidationError("api.automation.event_filter_unsupported")
    _validate_operator(event_filter.operator)
    if event_filter.operator == "regex" and not is_safe_regex(str(event_filter.value)):
        raise AutomationValidationError("api.automation.unsafe_regex")


def _validate_leaf(leaf: ConditionLeaf, *, server_scoped: bool, allow_edge: bool, in_group: bool) -> None:
    if leaf.category == RECENT_EVENT_CATEGORY:
        entry = EVENT_KINDS_BY_ID.get(leaf.kind)
        if entry is None or leaf.kind == STATE_CHANGED:
            raise AutomationValidationError("api.automation.unknown_event")
        _validate_filter(leaf.kind, leaf.filter)
        needs_server = entry["scope"] == "server"
    else:
        entry = CONDITION_KINDS_BY_ID.get((leaf.category, leaf.kind))
        if entry is None:
            raise AutomationValidationError("api.automation.unknown_condition")
        if entry["group_only"] and not in_group:
            raise AutomationValidationError("api.automation.group_condition_only")
        _validate_operator(leaf.operator)
        needs_server = entry["server_scoped"]
        if entry["value_type"] == "time_range" and (parse_hhmm(leaf.value) is None or parse_hhmm(leaf.value2) is None):
            raise AutomationValidationError("api.automation.time_range_invalid")
        if leaf.operator == "regex" and not is_safe_regex(str(leaf.value or "")):
            raise AutomationValidationError("api.automation.unsafe_regex")
    if needs_server and not server_scoped and not leaf.target_server_id:
        raise AutomationValidationError("api.automation.condition_server_required")
    if leaf.edge and not allow_edge:
        # EN: If is evaluated only at fire time, so a transition between polls cannot be observed there.
        # JA: If は発火時点でのみ評価され、定期評価間の変化を観測できないため変化検出は許可しない。
        raise AutomationValidationError("api.automation.edge_only_in_trigger")


def validate_definition(
    definition: AutomationDefinition,
    server_id: Optional[str] = None,
    member_ids: Optional[Collection[str]] = None,
) -> None:
    """
    EN: Reject definitions that could never fire or evaluate as configured, raising AutomationValidationError.
        `member_ids` is given for an automation of a server group, whose references must stay inside the group.
    JA: 設定どおりに発火・評価できない定義を AutomationValidationError で拒否する。
        `member_ids` はサーバーグループのオートメーションで指定し、参照先をグループ内に限る。
    """
    scoped = bool(server_id)
    in_group = member_ids is not None
    if member_ids is not None:
        if referenced_server_ids(definition) - set(member_ids):
            raise AutomationValidationError("api.automation.outside_group")
        if definition.execution.include_tags or definition.execution.exclude_tags:
            raise AutomationValidationError("api.automation.group_tags_unsupported")
    trigger = definition.trigger
    if isinstance(trigger, EventTrigger):
        if len({spec.id for spec in trigger.events}) != len(trigger.events):
            raise AutomationValidationError("api.automation.duplicate_event_id")
        for spec in trigger.events:
            entry = EVENT_KINDS_BY_ID.get(spec.kind)
            if entry is None:
                raise AutomationValidationError("api.automation.unknown_event")
            if spec.kind == STATE_CHANGED:
                leaves = iter_leaves(spec.condition)
                if not leaves:
                    raise AutomationValidationError("api.automation.state_condition_required")
                for leaf in leaves:
                    _validate_leaf(leaf, server_scoped=scoped, allow_edge=True, in_group=in_group)
                continue
            if spec.condition is not None or spec.repeat_interval_seconds:
                raise AutomationValidationError("api.automation.state_condition_unsupported")
            _validate_filter(spec.kind, spec.filter)
            # EN: An external event may name no server, but a group must not react to servers outside it.
            # JA: 外部イベントはサーバーを省略できるが、グループがグループ外のサーバーに反応することは防ぐ。
            bound = entry["scope"] == "server" or (in_group and entry["scope"] == "any")
            if bound and not scoped and not spec.target_server_id:
                raise AutomationValidationError("api.automation.event_server_required")
    elif trigger.kind == "cron":
        if not validate_cron(trigger.cron)[0]:
            raise AutomationValidationError("api.automation.cron_invalid")
    elif trigger.kind == "interval" and trigger.interval_seconds < 1:
        raise AutomationValidationError("api.automation.interval_invalid")
    elif trigger.kind == "once" and parse_schedule_bound(trigger.run_at, trigger.timezone) is None:
        raise AutomationValidationError("api.automation.run_at_required")

    for leaf in iter_leaves(definition.conditions):
        _validate_leaf(leaf, server_scoped=scoped, allow_edge=False, in_group=in_group)


# ---------------------------------------------------------------------------
# EN: Run context availability
# JA: 実行時に得られる情報の判定
# ---------------------------------------------------------------------------


def _leaf_provides(leaf: ConditionLeaf) -> set[str]:
    if leaf.negate:
        return set()
    if leaf.category == RECENT_EVENT_CATEGORY:
        return set(EVENT_KINDS_BY_ID.get(leaf.kind, {}).get("provides", ()))
    if (leaf.category, leaf.kind) == ("player", "specific_player") and leaf.operator not in ("ne", "none_of", "not_contains", "not_exists"):
        return {"player"}
    return set()


def _tree_provides(node: Optional[ConditionGroup]) -> tuple[set[str], set[str]]:
    """
    EN: Return (guaranteed, possible) context groups supplied when the condition tree is satisfied.
    JA: 条件ツリー成立時に（必ず得られる, 得られる可能性がある）情報の組を返す。
    """
    if node is None:
        return set(), set()
    possible: set[str] = set()
    for leaf in iter_leaves(node):
        possible |= _leaf_provides(leaf)
    guaranteed: set[str] = set()
    if not node.negate and (node.op == "and" or len(node.children) == 1):
        for child in node.children:
            if isinstance(child, ConditionLeaf):
                guaranteed |= _leaf_provides(child)
            else:
                guaranteed |= _tree_provides(child)[0]
    return guaranteed, possible


def context_availability(definition: AutomationDefinition, tasks: list[dict[str, Any]] | None = None) -> dict[str, str]:
    """
    EN: Classify each context group as "always", "sometimes", or "none" for the given definition.
    JA: 定義に対し、各コンテキスト情報を "always" / "sometimes" / "none" に分類する。
    """
    guaranteed, possible = _tree_provides(definition.conditions)
    specs = _event_specs(definition)
    if specs:
        per_event: list[tuple[set[str], set[str]]] = []
        for spec in specs:
            if spec.kind == STATE_CHANGED:
                sure, maybe = _tree_provides(spec.condition)
            else:
                sure = maybe = set(EVENT_KINDS_BY_ID.get(spec.kind, {}).get("provides", ()))
            per_event.append((sure | {"event"}, maybe | {"event"}))
        guaranteed |= set.intersection(*(sure for sure, _ in per_event))
        possible |= set.union(*(maybe for _, maybe in per_event))
    if any(t.get("task_type") == "backup_run_profile" and t.get("enabled", True) for t in tasks or []):
        # EN: A backup task publishes its file name and size to the tasks that follow it.
        # JA: バックアップタスクはファイル名とサイズを後続タスクへ引き渡す。
        possible.add("backup")
    return {
        group: "always" if group in guaranteed else "sometimes" if group in possible else "none"
        for group in CONTEXT_GROUPS
    }
