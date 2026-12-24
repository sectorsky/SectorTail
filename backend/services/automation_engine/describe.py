# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Natural language description generator for schedules, condition groups, and execution controls.
JA: スケジュール、条件グループ、および実行制御を自然言語説明文へ変換する記述生成モジュール。
"""

from __future__ import annotations

from typing import Any

from .models import (
    RECENT_EVENT_CATEGORY,
    STATE_CHANGED,
    ConditionGroup,
    ConditionLeaf,
    EventTrigger,
    ExecutionControl,
    ScheduleTrigger,
)


def describe_trigger(trigger: ScheduleTrigger | EventTrigger) -> dict[str, Any]:
    """
    EN: Describe a trigger as a schedule sentence or as the list of registered events.
    JA: トリガーを、スケジュールの説明文または登録イベントの一覧として表現する。
    """
    if isinstance(trigger, ScheduleTrigger):
        return describe_schedule(trigger)
    events = []
    for spec in trigger.events:
        entry: dict[str, Any] = {
            "key": f"automation.event.{spec.kind}",
            "params": {"filter": spec.filter.to_dict() if spec.filter else None},
            "fallback": spec.kind,
        }
        if spec.kind == STATE_CHANGED:
            entry["children"] = [describe_conditions(spec.condition)]
        events.append(entry)
    return {
        "key": "automation.desc.events",
        "params": {"count": len(events)},
        "children": events,
        "fallback": " OR ".join(e["fallback"] for e in events),
    }


def describe_schedule(schedule: ScheduleTrigger) -> dict[str, Any]:
    if schedule.kind == "manual":
        return {"key": "automation.desc.schedule_manual", "params": {}, "fallback": "Manual trigger only"}
    if schedule.kind == "once":
        return {
            "key": "automation.desc.schedule_once",
            "params": {"at": schedule.run_at or "-"},
            "fallback": f"Run once at {schedule.run_at or '-'}",
        }
    if schedule.kind == "interval":
        return {
            "key": "automation.desc.schedule_interval",
            "params": {"seconds": int(schedule.interval_seconds or 0)},
            "fallback": f"Every {schedule.interval_seconds}s",
        }
    return {
        "key": "automation.desc.schedule_cron",
        "params": {"cron": schedule.cron, "seconds": schedule.seconds, "year": schedule.year},
        "fallback": f"Cron: {schedule.cron} (sec={schedule.seconds}, year={schedule.year})",
    }


def describe_conditions(node: Any, depth: int = 0) -> dict[str, Any]:
    if isinstance(node, ConditionGroup):
        children_desc = [describe_conditions(c, depth + 1) for c in node.children]
        joiner_key = "automation.desc.join_and" if node.op == "and" else "automation.desc.join_or"
        return {
            "key": "automation.desc.group",
            "params": {
                "negate": node.negate,
                "op": node.op,
                "joiner_key": joiner_key,
            },
            "children": children_desc,
            "fallback": _group_fallback(node, children_desc),
        }
    if isinstance(node, ConditionLeaf):
        return _describe_leaf(node)
    return {"key": "automation.desc.unknown", "params": {}, "fallback": "(unknown)"}


def _describe_leaf(leaf: ConditionLeaf) -> dict[str, Any]:
    if leaf.category == RECENT_EVENT_CATEGORY:
        return {
            "key": "automation.desc.event_not_occurred" if leaf.negate else "automation.desc.event_occurred",
            "params": {
                "event_key": f"automation.event.{leaf.kind}",
                "within_seconds": leaf.within_seconds,
                "occurrences": leaf.occurrences,
                "filter": leaf.filter.to_dict() if leaf.filter else None,
            },
            "fallback": f"{leaf.kind} {'not ' if leaf.negate else ''}within {leaf.within_seconds}s",
        }
    return {
        "key": f"automation.cond.{leaf.category}.{leaf.kind}",
        "params": {
            "operator_key": f"automation.op.{leaf.operator}",
            "value": leaf.value,
            "value2": leaf.value2,
            "duration_seconds": leaf.duration_seconds,
            "edge_key": f"automation.edge.{leaf.edge}" if leaf.edge else "",
            "negate": leaf.negate,
        },
        "fallback": _leaf_fallback(leaf),
    }


def _leaf_fallback(leaf: ConditionLeaf) -> str:
    parts = [f"{leaf.category}.{leaf.kind} {leaf.operator}"]
    if leaf.value is not None:
        parts.append(str(leaf.value))
    if leaf.value2 is not None:
        parts.append(f"..{leaf.value2}")
    if leaf.duration_seconds:
        parts.append(f"for {leaf.duration_seconds}s")
    if leaf.edge:
        parts.append(f"edge={leaf.edge}")
    if leaf.negate:
        parts.append("(NOT)")
    return " ".join(parts)


def _group_fallback(group: ConditionGroup, children_desc: list[dict]) -> str:
    sep = " AND " if group.op == "and" else " OR "
    body = sep.join(c.get("fallback", "?") for c in children_desc) if children_desc else "(empty)"
    if group.negate:
        return f"NOT ({body})"
    return f"({body})"


def describe_execution_control(exec_ctl: ExecutionControl) -> dict[str, Any]:
    flags: list[str] = []
    if exec_ctl.require_confirmation:
        flags.append("automation.exec.require_confirmation")
    return {
        "flags": flags,
        "start_at": exec_ctl.start_at,
        "end_at": exec_ctl.end_at,
        "if_already_running": exec_ctl.if_already_running,
        "exclusive_group": exec_ctl.exclusive_group,
        "max_runs_per_period": exec_ctl.max_runs_per_period,
        "period_seconds": exec_ctl.period_seconds,
        "include_tags": exec_ctl.include_tags,
        "exclude_tags": exec_ctl.exclude_tags,
        "fallback": ",".join(flags) or "no execution control",
    }


def describe_task(task: dict[str, Any]) -> dict[str, Any]:
    """
    EN: Generate localized description payload for an individual automation task.
    JA: オートメーションタスク個別のローカライズ説明文ペイロードを生成する。
    """
    task_type = str(task.get("task_type") or "").strip()
    params = task.get("params") or {}

    if task_type == "clone_server":
        template = str(params.get("name_template") or "{server_name} - Clone")
        port_mode = str(params.get("port_mode") or "inherit")
        return {
            "key": "automation.desc.task_clone_server",
            "params": {"name": template, "port_mode": port_mode},
            "fallback": f"Clone server to '{template}' (port: {port_mode})",
        }

    if task_type == "world_reset":
        mode = str(params.get("mode") or "terrain")
        timing = str(params.get("timing") or "scheduled")
        return {
            "key": f"automation.desc.task_world_reset_{mode}_{timing}",
            "params": {},
            "fallback": f"Reset world ({mode}, {timing})",
        }

    return {
        "key": f"automation.task_label.{task_type}",
        "params": params,
        "fallback": task.get("label") or task_type or "(unnamed task)",
    }
