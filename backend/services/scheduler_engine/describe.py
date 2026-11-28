# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Natural language description generator for schedules, condition groups, and execution controls.
JA: スケジュール、条件グループ、および実行制御を自然言語説明文へ変換する記述生成モジュール。
"""

from __future__ import annotations

from typing import Any

from .models import ConditionGroup, ConditionLeaf, ExecutionControl, ScheduleSpec


def describe_schedule(schedule: ScheduleSpec) -> dict[str, Any]:
    if schedule.kind == "manual":
        return {"key": "scheduler.desc.schedule_manual", "params": {}, "fallback": "Manual trigger only"}
    if schedule.kind == "once":
        return {
            "key": "scheduler.desc.schedule_once",
            "params": {"at": schedule.run_at or "-"},
            "fallback": f"Run once at {schedule.run_at or '-'}",
        }
    if schedule.kind == "interval":
        return {
            "key": "scheduler.desc.schedule_interval",
            "params": {"seconds": int(schedule.interval_seconds or 0)},
            "fallback": f"Every {schedule.interval_seconds}s",
        }
    return {
        "key": "scheduler.desc.schedule_cron",
        "params": {"cron": schedule.cron, "seconds": schedule.seconds, "year": schedule.year},
        "fallback": f"Cron: {schedule.cron} (sec={schedule.seconds}, year={schedule.year})",
    }


def describe_conditions(node: Any, depth: int = 0) -> dict[str, Any]:
    if isinstance(node, ConditionGroup):
        children_desc = [describe_conditions(c, depth + 1) for c in node.children]
        joiner_key = "scheduler.desc.join_and" if node.op == "and" else "scheduler.desc.join_or"
        return {
            "key": "scheduler.desc.group",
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
    return {"key": "scheduler.desc.unknown", "params": {}, "fallback": "(unknown)"}


def _describe_leaf(leaf: ConditionLeaf) -> dict[str, Any]:
    return {
        "key": f"scheduler.desc.leaf.{leaf.category}.{leaf.kind}",
        "params": {
            "operator_key": f"scheduler.op.{leaf.operator}",
            "value": leaf.value,
            "value2": leaf.value2,
            "duration_seconds": leaf.duration_seconds,
            "occurrences": leaf.occurrences,
            "occurrences_window_seconds": leaf.occurrences_window_seconds,
            "edge_key": f"scheduler.edge.{leaf.edge}" if leaf.edge else "",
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
    if leaf.occurrences:
        parts.append(f"x{leaf.occurrences}")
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
    if exec_ctl.only_when_empty:
        flags.append("scheduler.exec.only_when_empty")
    if exec_ctl.only_when_running:
        flags.append("scheduler.exec.only_when_running")
    if exec_ctl.only_when_stopped:
        flags.append("scheduler.exec.only_when_stopped")
    if exec_ctl.only_when_healthy:
        flags.append("scheduler.exec.only_when_healthy")
    if exec_ctl.only_when_unhealthy:
        flags.append("scheduler.exec.only_when_unhealthy")
    if exec_ctl.only_when_maintenance:
        flags.append("scheduler.exec.only_when_maintenance")
    if exec_ctl.require_confirmation:
        flags.append("scheduler.exec.require_confirmation")
    return {
        "flags": flags,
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
    EN: Generate localized description payload for an individual scheduler task.
    JA: スケジューラタスク個別のローカライズ説明文ペイロードを生成する。
    """
    task_type = str(task.get("task_type") or "").strip()
    params = task.get("params") or {}

    if task_type == "clone_server":
        template = str(params.get("name_template") or "{server_name} - Clone")
        port_mode = str(params.get("port_mode") or "inherit")
        return {
            "key": "scheduler.desc.task_clone_server",
            "params": {"name": template, "port_mode": port_mode},
            "fallback": f"Clone server to '{template}' (port: {port_mode})",
        }

    return {
        "key": f"scheduler.task_label.{task_type}",
        "params": params,
        "fallback": task.get("label") or task_type or "(unnamed task)",
    }
