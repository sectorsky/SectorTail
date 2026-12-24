# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Typed When / If / execution-control models shared by the automation API, storage, and engine.
JA: オートメーションの API・保存形式・実行エンジンで共有する When / If / 実行制御の型定義。
"""

from __future__ import annotations

from typing import Annotated, Any, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field

NotificationCenterMode = Literal["always", "on_error", "none"]
TriggerType = Literal["schedule", "event"]
EdgeKind = Literal["", "rising", "falling", "changed", "increased", "decreased", "recovered"]

# EN: Event kind that fires when a condition tree turns true instead of when a single occurrence is recorded.
# JA: 単発の発生記録ではなく、条件ツリーが成立へ変化したときに発火するイベント種別。
STATE_CHANGED = "state.changed"

# EN: Condition category whose leaves look back at recorded events instead of reading a metric.
# JA: 指標ではなく、記録済みイベントの直近の発生有無を参照する条件カテゴリ。
RECENT_EVENT_CATEGORY = "event"

# EN: Condition category that looks at all members of a server group together. Only automations of a group have it.
# JA: サーバーグループの全メンバーをまとめて見る条件カテゴリ。グループのオートメーションだけで使える。
GROUP_CATEGORY = "server_group"

DEFAULT_EVENT_WINDOW_SECONDS = 60
_MAX_SECONDS = 366 * 86400


class _EngineModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(mode="json")


class EventFilter(_EngineModel):
    """
    EN: Comparison narrowing an event to a specific player, log text, external value, or automation.
    JA: イベントを特定のプレイヤー・ログ文字列・外部値・オートメーションへ絞り込む比較条件。
    """

    operator: str = "eq"
    value: Any = None


class ConditionLeaf(_EngineModel):
    """
    EN: Single state check, or a look-back at recorded events when category is "event".
    JA: 単一の状態チェック。category が "event" の場合は記録済みイベントの直近参照。
    """

    id: str = ""
    type: Literal["leaf"] = "leaf"
    category: str = "host"
    kind: str = ""
    operator: str = "eq"
    value: Any = None
    value2: Any = None
    negate: bool = False
    target_server_id: str = ""
    duration_seconds: int = Field(default=0, ge=0, le=_MAX_SECONDS)
    debounce_seconds: int = Field(default=0, ge=0, le=_MAX_SECONDS)
    edge: EdgeKind = ""
    timezone: str = ""
    within_seconds: int = Field(default=0, ge=0, le=_MAX_SECONDS)
    occurrences: int = Field(default=0, ge=0, le=200)
    filter: Optional[EventFilter] = None


class ConditionGroup(_EngineModel):
    """
    EN: Group of conditions supporting AND/OR logical composition, negation, and nested subgroups.
    JA: AND/OR論理合成、否定、および入れ子サブグループをサポートする条件グループ。
    """

    id: str = ""
    type: Literal["group"] = "group"
    op: Literal["and", "or"] = "and"
    negate: bool = False
    children: list["ConditionNode"] = Field(default_factory=list, max_length=100)


ConditionNode = Annotated[Union[ConditionGroup, ConditionLeaf], Field(discriminator="type")]
ConditionGroup.model_rebuild()


class ScheduleTrigger(_EngineModel):
    """
    EN: Time-based trigger describing cron, interval, one-off, or manual-only execution.
    JA: Cron・一定間隔・1回のみ・手動のみを表す時間ベースのトリガー。
    """

    type: Literal["schedule"] = "schedule"
    kind: Literal["cron", "interval", "once", "manual"] = "cron"
    cron: str = "0 3 * * *"
    seconds: str = "0"
    year: str = "*"
    timezone: str = ""
    interval_seconds: int = Field(default=0, ge=0, le=_MAX_SECONDS)
    run_at: str = ""
    jitter_seconds: int = Field(default=0, ge=0, le=86400)
    builder_state: dict[str, Any] = Field(default_factory=dict)


class EventSpec(_EngineModel):
    """
    EN: One registered event. `condition` and `repeat_interval_seconds` apply only to state.changed.
    JA: 登録イベント 1 件。`condition` と `repeat_interval_seconds` は state.changed 専用。
    """

    id: str = Field(min_length=1, max_length=64)
    kind: str
    target_server_id: str = ""
    filter: Optional[EventFilter] = None
    cooldown_seconds: int = Field(default=0, ge=0, le=_MAX_SECONDS)
    condition: Optional[ConditionGroup] = None
    repeat_interval_seconds: int = Field(default=0, ge=0, le=_MAX_SECONDS)


class EventTrigger(_EngineModel):
    """
    EN: Event-based trigger that fires whenever any registered event occurs.
    JA: 登録イベントのいずれかが発生するたびに発火するイベントベースのトリガー。
    """

    type: Literal["event"] = "event"
    events: list[EventSpec] = Field(min_length=1, max_length=20)


Trigger = Annotated[Union[ScheduleTrigger, EventTrigger], Field(discriminator="type")]


class ExecutionControl(_EngineModel):
    """
    EN: Active period, concurrency, rate limit, approval, and tag scope applied to every run.
    JA: すべての実行に適用する有効期間・同時実行・回数上限・承認・タグ範囲の設定。
    """

    start_at: str = ""
    end_at: str = ""
    delay_seconds: int = Field(default=0, ge=0, le=86400)
    if_already_running: Literal["skip", "wait", "cancel_previous"] = "skip"
    exclusive_group: str = ""
    max_runs_per_period: int = Field(default=0, ge=0, le=500)
    period_seconds: int = Field(default=0, ge=0, le=_MAX_SECONDS)
    require_confirmation: bool = False
    include_tags: list[str] = Field(default_factory=list)
    exclude_tags: list[str] = Field(default_factory=list)


class AutomationDefinition(_EngineModel):
    """
    EN: Complete When / If / execution-control definition of one automation.
    JA: オートメーション 1 件分の When / If / 実行制御をまとめた定義。
    """

    trigger: Trigger
    conditions: ConditionGroup = Field(default_factory=ConditionGroup)
    execution: ExecutionControl = Field(default_factory=ExecutionControl)


def default_notification_mode(trigger_type: str) -> NotificationCenterMode:
    """
    EN: Return the initial notification center mode for a newly created automation.
    JA: 新規作成するオートメーションの通知センター表示モードの初期値を返す。
    """
    return "on_error" if trigger_type == "event" else "always"


def iter_leaves(node: Any) -> list[ConditionLeaf]:
    """
    EN: Flatten a condition tree into its leaves in display order.
    JA: 条件ツリーを表示順のリーフ一覧へ平坦化する。
    """
    if isinstance(node, ConditionLeaf):
        return [node]
    if isinstance(node, ConditionGroup):
        return [leaf for child in node.children for leaf in iter_leaves(child)]
    return []
