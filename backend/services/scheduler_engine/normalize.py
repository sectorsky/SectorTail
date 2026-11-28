# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Normalizer converting legacy trigger configuration structures to the unified scheduler model.
JA: 旧形式のトリガー設定構造を統合スケジューラモデルへ変換する正規化モジュール。
"""

from __future__ import annotations

import json
import logging
from typing import Any, Optional

from .definitions import is_obsolete_condition
from .models import (
    ConditionGroup,
    ConditionLeaf,
    ExecutionControl,
    NormalizedProfile,
    ScheduleSpec,
    TargetSelector,
)

logger = logging.getLogger(__name__)


def normalize_profile_config(
    trigger_type: str,
    trigger_config_raw: str,
    server_id: Optional[str] = None,
) -> NormalizedProfile:
    try:
        cfg = json.loads(trigger_config_raw or "{}") or {}
        if not isinstance(cfg, dict):
            cfg = {}
    except Exception:  # noqa: BLE001
        cfg = {}

    version = int(cfg.get("version") or 0)
    if version >= 2:
        return _from_v2(cfg, server_id)

    profile = NormalizedProfile()
    profile.legacy = cfg
    if trigger_type == "cron":
        profile.schedule = ScheduleSpec(kind="cron", cron=cfg.get("cron") or "0 3 * * *")
    elif trigger_type == "resource":
        metric = cfg.get("metric") or "cpu"
        threshold = cfg.get("threshold") or 90
        kind = "cpu_percent" if metric == "cpu" else "ram_percent"
        leaf = ConditionLeaf(
            id="legacy-1",
            category="host",
            kind=kind,
            operator="ge",
            value=threshold,
        )
        profile.conditions = ConditionGroup(op="and", children=[leaf])
        profile.schedule = ScheduleSpec(kind="manual")
    if server_id:
        profile.targets = TargetSelector(mode="single", server_ids=[server_id])
    else:
        profile.targets = TargetSelector(mode="global")
    return profile


def _from_v2(cfg: dict, server_id: Optional[str]) -> NormalizedProfile:
    schedule_raw = cfg.get("schedule") or {}
    schedule = ScheduleSpec(
        kind=schedule_raw.get("kind", "cron"),
        cron=schedule_raw.get("cron", "0 3 * * *"),
        seconds=str(schedule_raw.get("seconds", "0")),
        year=str(schedule_raw.get("year", "*")),
        timezone=schedule_raw.get("timezone", ""),
        interval_seconds=int(schedule_raw.get("interval_seconds") or 0),
        run_at=schedule_raw.get("run_at", ""),
        start_at=schedule_raw.get("start_at", ""),
        end_at=schedule_raw.get("end_at", ""),
        time_window_start=schedule_raw.get("time_window_start", ""),
        time_window_end=schedule_raw.get("time_window_end", ""),
        delay_seconds=int(schedule_raw.get("delay_seconds") or 0),
        jitter_seconds=int(schedule_raw.get("jitter_seconds") or 0),
        builder_state=schedule_raw.get("builder_state") or {},
    )

    conditions = _parse_condition_node(
        cfg.get("conditions") or {"type": "group", "op": "and", "children": []},
        server_id=server_id,
    )
    if not isinstance(conditions, ConditionGroup):
        conditions = ConditionGroup(op="and", children=[conditions])

    exec_raw = cfg.get("execution") or {}
    # EN: Parse active execution control flags while ignoring retired fields cleanly.
    # JA: 現行の実行制御フラグを正規化して読み込む。
    execution = ExecutionControl(
        only_when_empty=bool(exec_raw.get("only_when_empty")),
        only_when_running=bool(exec_raw.get("only_when_running")),
        only_when_stopped=bool(exec_raw.get("only_when_stopped")),
        only_when_healthy=bool(exec_raw.get("only_when_healthy")),
        only_when_unhealthy=bool(exec_raw.get("only_when_unhealthy")),
        only_when_maintenance=bool(exec_raw.get("only_when_maintenance")),
        if_already_running=exec_raw.get("if_already_running") or "skip",
        exclusive_group=exec_raw.get("exclusive_group", ""),
        max_runs_per_period=int(exec_raw.get("max_runs_per_period") or 0),
        period_seconds=int(exec_raw.get("period_seconds") or 0),
        # EN: Normalize require_user_approval alias cleanly into require_confirmation.
        # JA: require_confirmation キーへ承認フラグを正規化する。
        require_confirmation=bool(exec_raw.get("require_confirmation") or exec_raw.get("require_user_approval")),
        include_tags=list(exec_raw.get("include_tags") or []),
        exclude_tags=list(exec_raw.get("exclude_tags") or []),
    )

    targets_raw = cfg.get("targets") or {}
    if server_id:
        targets = TargetSelector(
            mode="single",
            server_ids=[server_id],
            tags=[],
            status=[],
        )
    else:
        targets = TargetSelector(
            mode=targets_raw.get("mode") or "global",
            server_ids=list(targets_raw.get("server_ids") or []),
            tags=list(targets_raw.get("tags") or []),
            status=list(targets_raw.get("status") or []),
        )

    return NormalizedProfile(
        schedule=schedule,
        conditions=conditions,
        execution=execution,
        targets=targets,
        version=2,
    )


def _parse_condition_node(node: Any, server_id: Optional[str] = None) -> Any:
    if not isinstance(node, dict):
        return ConditionGroup(op="and")
    if node.get("type") == "group":
        children = [_parse_condition_node(c, server_id=server_id) for c in node.get("children") or []]
        return ConditionGroup(
            id=node.get("id", ""),
            op=node.get("op", "and"),
            negate=bool(node.get("negate")),
            children=children,
        )
    category = node.get("category", "host")
    kind = node.get("kind", "")
    # EN: Normalize player.online_count alias onto canonical player.count identifier.
    # JA: テンプレートや既存データの player.online_count 表記を正式識別子 player.count へ正規化する。
    if category == "player" and kind == "online_count":
        kind = "count"
    # EN: Preserve inactive historical condition leaves so rule evaluation safely resolves them to False.
    # JA: サポート対象外の条件ノードもツリー構造上リーフとして保持し、評価層で False として安全に扱う。
    if is_obsolete_condition(category, kind):
        logger.info("Loaded obsolete condition (kept as no-op): %s.%s", category, kind)
    # EN: Pin target_server_id on server-scoped profiles so conditions never inspect another server.
    # JA: サーバー単位プロファイルでは他サーバーを参照しないよう条件の target_server_id を固定する。
    pinned_target = server_id if server_id else str(node.get("target_server_id") or "")
    return ConditionLeaf(
        id=node.get("id", ""),
        category=category,
        kind=kind,
        operator=node.get("operator", "eq"),
        value=node.get("value"),
        value2=node.get("value2"),
        duration_seconds=int(node.get("duration_seconds") or 0),
        within_seconds=int(node.get("within_seconds") or 0),
        debounce_seconds=int(node.get("debounce_seconds") or 0),
        cooldown_seconds=int(node.get("cooldown_seconds") or 0),
        occurrences=int(node.get("occurrences") or 0),
        occurrences_window_seconds=int(node.get("occurrences_window_seconds") or 0),
        edge=node.get("edge", ""),
        negate=bool(node.get("negate")),
        target_server_id=pinned_target,
    )


def collect_referenced_server_ids(normalized: Any, profile: Any) -> list[str]:
    """
    EN: Collect distinct non-empty server IDs referenced by profile scope, enabled tasks, and condition leaves.
    JA: プロファイル単位・有効タスク・条件リーフが参照する重複のないサーバー ID 一覧を抽出する。
    """
    from .task_normalize import parse_tasks_field

    seen: list[str] = []

    def _add(sid: Any) -> None:
        val = str(sid or "").strip()
        if val and val not in seen:
            seen.append(val)

    profile_sid = getattr(profile, "server_id", None)
    _add(profile_sid)

    tasks = parse_tasks_field(getattr(profile, "tasks", None), profile_sid)
    for task in tasks:
        if not task.get("enabled", True):
            continue
        _add(task.get("server_id") or (task.get("params") or {}).get("server_id"))

    def _walk(node: Any) -> None:
        if isinstance(node, ConditionGroup):
            for child in node.children:
                _walk(child)
        elif isinstance(node, ConditionLeaf):
            _add(node.target_server_id)

    _walk(getattr(normalized, "conditions", None))
    return seen


def serialize_profile_config(profile: NormalizedProfile) -> str:
    return json.dumps(profile.to_dict(), ensure_ascii=False)
