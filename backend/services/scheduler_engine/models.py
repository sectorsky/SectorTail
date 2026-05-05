"""
スケジューラ拡張のデータモデル。

DB スキーマ (SchedulerProfile.trigger_config) は JSON 文字列のままで、
本モデルはその JSON 構造を Python オブジェクトとして扱うためのラッパー。
旧形式 (trigger_type=cron/resource) との互換は normalize.py 側で吸収する。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class ScheduleSpec:
    """時刻条件 (1回実行 / 間隔 / Cron / プリセット を一つで扱う統合モデル)。"""

    kind: str = "cron"  # "cron" | "interval" | "once" | "manual"
    cron: str = "0 3 * * *"  # 標準 5 フィールド (分 時 日 月 曜日)
    seconds: str = "0"  # 秒フィールド (拡張)。"0" / "*" / "*/N" 等を許容
    year: str = "*"  # 年フィールド (拡張)
    timezone: str = ""  # 空ならサーバー TZ
    interval_seconds: int = 0  # interval kind の周期 (秒)
    run_at: str = ""  # once kind の単発実行日時 (ISO8601)
    start_at: str = ""  # 有効期間 開始
    end_at: str = ""  # 有効期間 終了
    time_window_start: str = ""  # 時間帯制限 開始 "HH:MM"
    time_window_end: str = ""  # 時間帯制限 終了 "HH:MM"
    delay_seconds: int = 0  # 発火後の遅延実行
    jitter_seconds: int = 0  # ランダム分散実行 (±jitter 秒)
    builder_state: dict[str, Any] = field(default_factory=dict)  # GUI ビルダーの再編集用フィールド状態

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
    category: str = "time"  # definitions.CATEGORIES の id
    kind: str = ""  # 各カテゴリ内の条件種別 id
    operator: str = "eq"  # eq / ne / ge / le / gt / lt / between / contains / regex / one_of / exists ...
    value: Any = None
    value2: Any = None  # between 等で使う 2 値目
    duration_seconds: int = 0  # 「N 秒継続」の閾値
    within_seconds: int = 0  # 「N 秒以内」
    debounce_seconds: int = 0
    cooldown_seconds: int = 0
    occurrences: int = 0  # 「N 回発生」
    occurrences_window_seconds: int = 0
    edge: str = ""  # "" / "rising" / "falling" / "changed" / "increased" / "decreased"
    negate: bool = False
    target_server_id: str = ""  # サーバー指定 (空なら profile の server_id)

    def to_dict(self) -> dict[str, Any]:
        return {k: getattr(self, k) for k in self.__dataclass_fields__}


@dataclass
class ConditionGroup:
    """条件グループ。AND/OR、否定、入れ子。"""

    id: str = ""
    type: str = "group"
    op: str = "and"  # "and" | "or"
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
    """実行制御 (トリガー本体とは別枠)。"""

    only_when_idle: bool = False
    only_when_empty: bool = False  # 無人時のみ
    only_when_running: bool = False
    only_when_stopped: bool = False
    only_when_healthy: bool = False
    only_when_unhealthy: bool = False
    only_when_maintenance: bool = False
    skip_when_maintenance: bool = False
    if_already_running: str = "skip"  # "skip" | "wait" | "cancel_previous"
    exclusive_group: str = ""
    max_runs_per_period: int = 0
    period_seconds: int = 0
    require_confirmation: bool = False
    require_user_approval: bool = False
    include_tags: list[str] = field(default_factory=list)
    exclude_tags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {k: getattr(self, k) for k in self.__dataclass_fields__}


@dataclass
class TargetSelector:
    """管理者向けスケジューラの対象サーバー解決ルール。"""

    mode: str = "single"  # "single" | "all" | "list" | "tags" | "status"
    server_ids: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    status: list[str] = field(default_factory=list)  # ["running"], ["stopped"] 等

    def to_dict(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "server_ids": self.server_ids,
            "tags": self.tags,
            "status": self.status,
        }


@dataclass
class NormalizedProfile:
    """SchedulerProfile.trigger_config 全体を統合的に表すモデル。"""

    schedule: ScheduleSpec = field(default_factory=ScheduleSpec)
    conditions: ConditionGroup = field(default_factory=lambda: ConditionGroup(op="and"))
    execution: ExecutionControl = field(default_factory=ExecutionControl)
    targets: TargetSelector = field(default_factory=TargetSelector)
    version: int = 2  # スキーマバージョン (旧 v1 互換)
    legacy: Optional[dict[str, Any]] = None  # 旧 trigger_config のまま保持 (移行用)

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "schedule": self.schedule.to_dict(),
            "conditions": self.conditions.to_dict(),
            "execution": self.execution.to_dict(),
            "targets": self.targets.to_dict(),
        }
