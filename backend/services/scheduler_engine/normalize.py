"""
旧 trigger_config 形式 → 新統合モデル (NormalizedProfile) への正規化。

DB 上の SchedulerProfile.trigger_config は JSON 文字列。
バージョン変更を伴うフィールドは "version": 2 を含めて新形式として保存する。

[今回修正]
  ・ExecutionControl の整理に伴い、削除されたフィールド
    (only_when_idle / require_user_approval / skip_when_maintenance) は
    旧データから読み込んでも黙って捨てる (= 互換維持)。
  ・UI から削除された条件 (definitions.OBSOLETE_CONDITION_KINDS) を保存値に
    含むプロファイルは、当該リーフを「無効リーフ」マーク付きで残し、
    評価エンジン側で常時 False になるようにする。クラッシュは起こさない。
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
    except Exception:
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

    conditions = _parse_condition_node(cfg.get("conditions") or {"type": "group", "op": "and", "children": []})
    if not isinstance(conditions, ConditionGroup):
        conditions = ConditionGroup(op="and", children=[conditions])

    exec_raw = cfg.get("execution") or {}
    # 削除済みフィールド (only_when_idle / require_user_approval / skip_when_maintenance)
    # は明示的に無視する。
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
        # require_user_approval は廃止 — require_confirmation に統合
        require_confirmation=bool(
            exec_raw.get("require_confirmation") or exec_raw.get("require_user_approval")
        ),
        include_tags=list(exec_raw.get("include_tags") or []),
        exclude_tags=list(exec_raw.get("exclude_tags") or []),
    )

    targets_raw = cfg.get("targets") or {}
    targets = TargetSelector(
        mode=targets_raw.get("mode") or ("single" if server_id else "all"),
        server_ids=list(targets_raw.get("server_ids") or ([server_id] if server_id else [])),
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


def _parse_condition_node(node: Any) -> Any:
    if not isinstance(node, dict):
        return ConditionGroup(op="and")
    if node.get("type") == "group":
        children = [_parse_condition_node(c) for c in node.get("children") or []]
        return ConditionGroup(
            id=node.get("id", ""),
            op=node.get("op", "and"),
            negate=bool(node.get("negate")),
            children=children,
        )
    category = node.get("category", "host")
    kind = node.get("kind", "")
    # 廃止条件はそのまま leaf として残し、評価層で False に倒す
    if is_obsolete_condition(category, kind):
        logger.info("Loaded obsolete condition (kept as no-op): %s.%s", category, kind)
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
        target_server_id=node.get("target_server_id", ""),
    )


def serialize_profile_config(profile: NormalizedProfile) -> str:
    return json.dumps(profile.to_dict(), ensure_ascii=False)
