# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Data models and validation schemas for scheduler profiles, triggers, conditions, and targets.
JA: スケジューラプロファイル、トリガー、条件、および対象セレクターのデータモデルと検証スキーマ。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class ScheduleSpec:
    """
    EN: Unified schedule specification representing interval, cron, preset, or one-off timing.
    JA: 間隔実行、Cron、プリセット、または1回実行のタイミングを表現する統合スケジュール仕様。
    """

    kind: str = "cron"  # "cron" | "interval" | "once" | "manual"
    cron: str = "0 3 * * *"
    seconds: str = "0"
    year: str = "*"
    timezone: str = ""
    interval_seconds: int = 0
    run_at: str = ""
    start_at: str = ""
    end_at: str = ""
    time_window_start: str = ""
    time_window_end: str = ""
    delay_seconds: int = 0
    jitter_seconds: int = 0
    builder_state: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "cron": self.cron,
            "seconds": self.seconds,
            "year": self.year,
            "timezone": self.timezone,
            "interval_seconds": self.interval_seconds,
            "run_at": self.run_at,
            "start_at": self.start_at,
            "end_at": self.end_at,
            "time_window_start": self.time_window_start,
            "time_window_end": self.time_window_end,
            "delay_seconds": self.delay_seconds,
            "jitter_seconds": self.jitter_seconds,
            "builder_state": self.builder_state,
        }


@dataclass
class ConditionLeaf:
    """
    EN: Single leaf condition evaluating metric thresholds and persistence durations.
    JA: メトリクスしきい値および継続時間を評価する単一リーフ条件。
    """

    id: str = ""
    category: str = "host"  # definitions.CATEGORIES の id
    kind: str = ""
    operator: str = "eq"
    value: Any = None
    value2: Any = None
    duration_seconds: int = 0
    within_seconds: int = 0
    debounce_seconds: int = 0
    cooldown_seconds: int = 0
    occurrences: int = 0
    occurrences_window_seconds: int = 0
    edge: str = ""
    negate: bool = False
    target_server_id: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {k: getattr(self, k) for k in self.__dataclass_fields__}


@dataclass
class ConditionGroup:
    """
    EN: Group of conditions supporting AND/OR logical composition, negation, and nested subgroups.
    JA: AND/OR論理合成、否定、および入れ子サブグループをサポートする条件グループ。
    """

    id: str = ""
    type: str = "group"
    op: str = "and"
    negate: bool = False
    children: list["ConditionGroup | ConditionLeaf"] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "type": "group",
            "op": self.op,
            "negate": self.negate,
            "children": [c.to_dict() for c in self.children],
        }


@dataclass
class ExecutionControl:
    """
    EN: Execution control policy governing cooldowns, timeouts, retries, and concurrency limits.
    JA: クールダウン、タイムアウト、再試行、および同時実行制限を制御する実行ポリシー。
    """

    only_when_empty: bool = False  # 無人時のみ
    only_when_running: bool = False
    only_when_stopped: bool = False
    only_when_healthy: bool = False
    only_when_unhealthy: bool = False
    only_when_maintenance: bool = False
    if_already_running: str = "skip"  # "skip" | "wait" | "cancel_previous"
    exclusive_group: str = ""
    max_runs_per_period: int = 0
    period_seconds: int = 0
    require_confirmation: bool = False
    include_tags: list[str] = field(default_factory=list)
    exclude_tags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {k: getattr(self, k) for k in self.__dataclass_fields__}


@dataclass
class TargetSelector:
    """
    EN: Target server selection rule resolving specific server IDs, tags, or wildcard all.
    JA: 特定サーバーID、タグ、または全対象ワイルドカードを解決するサーバー選択ルール。
    """

    mode: str = "single"
    server_ids: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    status: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "server_ids": self.server_ids,
            "tags": self.tags,
            "status": self.status,
        }


@dataclass
class NormalizedProfile:
    schedule: ScheduleSpec = field(default_factory=ScheduleSpec)
    conditions: ConditionGroup = field(default_factory=lambda: ConditionGroup(op="and"))
    execution: ExecutionControl = field(default_factory=ExecutionControl)
    targets: TargetSelector = field(default_factory=TargetSelector)
    version: int = 2
    legacy: Optional[dict[str, Any]] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "schedule": self.schedule.to_dict(),
            "conditions": self.conditions.to_dict(),
            "execution": self.execution.to_dict(),
            "targets": self.targets.to_dict(),
        }
