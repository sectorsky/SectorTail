"""
スケジューラ拡張のデータモデル。

DB スキーマ (SchedulerProfile.trigger_config) は JSON 文字列のままで、
本モデルはその JSON 構造を Python オブジェクトとして扱うためのラッパー。
旧形式 (trigger_type=cron/resource) との互換は normalize.py 側で吸収する。

[今回修正]
  ・ExecutionControl から実装が曖昧 / 意味不明だった項目を整理:
      - only_when_idle        : 削除 (host idle メトリクスが取れず実装無し)
      - require_user_approval : 削除 (require_confirmation と挙動が同じだった)
      - skip_when_maintenance : 削除 (only_when_maintenance と意味重複)
  ・互換のため、normalize.py 側で旧フィールドが入ってきても無視する。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class ScheduleSpec:
    """時刻条件 (1回実行 / 間隔 / Cron / プリセット を一つで扱う統合モデル)。"""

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
    """単一条件 (例: TPS<=18 が 3分継続, プレイヤー数>=1, 等)。"""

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
    """条件グループ。AND/OR、否定、入れ子。"""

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
    """実行制御 (トリガー本体とは別枠)。

    削除済みフィールド (only_when_idle / require_user_approval /
    skip_when_maintenance) は normalize.py 側で吸収して落とす。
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
    """管理者向けスケジューラの対象サーバー解決ルール。"""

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
