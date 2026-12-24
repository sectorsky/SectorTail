# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Dispatcher turning recorded events and condition transitions into automation runs, once per occurrence.
JA: 記録されたイベントと条件の成立変化を、発生 1 件につき 1 回だけオートメーションの実行へ変換するディスパッチャー。
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Optional

from core.logging import get_logger

from .condition_eval import evaluate_conditions
from .cron_utils import is_within_active_period
from .event_matching import matches_filter, record_kind, record_scope
from .loader import collect_referenced_server_ids
from .models import STATE_CHANGED, AutomationDefinition, EventSpec, EventTrigger, iter_leaves
from .play_time import play_time_server_ids
from .runtime_resolver import build_runtime_state
from .state_tracker import AutomationStateTracker

logger = get_logger("tasks.automation")

# EN: Upper bound of runs started per event registration and poll, so a log burst cannot flood the event loop.
# JA: ログの急増でイベントループが詰まらないよう、1 回の確認で起動する登録イベントごとの件数を制限する。
MAX_FIRES_PER_POLL = 16


@dataclass
class ActiveAutomation:
    """
    EN: Enabled automation held in memory between reloads.
    JA: 再読込までメモリ上に保持する有効なオートメーション。
    """

    id: str
    name: str
    server_id: Optional[str]
    definition: AutomationDefinition
    referenced_server_ids: list[str]
    # EN: Members of the server group by ID with their server type; None unless the automation belongs to a group.
    # JA: サーバーグループのメンバー（ID と種別）。グループのオートメーションでない場合は None。
    group_members: Optional[dict[str, str]] = None


@dataclass
class _WatchState:
    fingerprint: str
    last_seq: int
    satisfied: Optional[bool] = None
    last_fired_at: Optional[datetime] = None


RunCallback = Callable[..., Awaitable[Any]]
RuntimeExtras = Callable[[], Awaitable[dict[str, Any]]]
PlayTimeLoader = Callable[[ActiveAutomation, set[str]], Awaitable[dict[str, float]]]


class EventDispatcher:
    """
    EN: Tracks per-registration cursors and starts runs through the supplied callback.
    JA: 登録イベントごとの読み取り位置を管理し、渡されたコールバック経由で実行を開始する。
    """

    def __init__(
        self,
        tracker: AutomationStateTracker,
        run: RunCallback,
        runtime_extras: RuntimeExtras,
        load_play_time: PlayTimeLoader,
    ) -> None:
        self.tracker = tracker
        self._run = run
        self._runtime_extras = runtime_extras
        self._load_play_time = load_play_time
        self._automations: list[ActiveAutomation] = []
        self._watch: dict[tuple[str, str], _WatchState] = {}
        self._tasks: set[asyncio.Task[Any]] = set()

    def sync(self, automations: list[ActiveAutomation], *, start_seq: Optional[int] = None) -> None:
        """
        EN: Replace the watched automations. New or edited registrations start at `start_seq` (default: now),
            so events recorded before saving or enabling never fire them.
        JA: 監視対象を入れ替える。新規・変更された登録は `start_seq`（既定は現在位置）から開始し、
            保存・有効化より前のイベントでは発火しない。
        """
        initial = self.tracker.current_seq if start_seq is None else start_seq
        watch: dict[tuple[str, str], _WatchState] = {}
        for automation in automations:
            for spec in _specs(automation):
                key = (automation.id, spec.id)
                fingerprint = spec.model_dump_json()
                previous = self._watch.get(key)
                keep = previous is not None and previous.fingerprint == fingerprint
                watch[key] = previous if keep and previous else _WatchState(fingerprint, initial)
        self._automations = automations
        self._watch = watch

    # ------------------------------------------------------------------ polling

    def poll_events(self) -> int:
        """
        EN: Start one run for every new occurrence of a registered event and return the number started.
        JA: 登録イベントの新しい発生 1 件ごとに実行を 1 回開始し、開始した件数を返す。
        """
        started = 0
        for automation in self._automations:
            for spec in _specs(automation):
                if spec.kind != STATE_CHANGED:
                    started += self._poll_spec(automation, spec)
        return started

    def _poll_spec(self, automation: ActiveAutomation, spec: EventSpec) -> int:
        watch = self._watch[(automation.id, spec.id)]
        scope = record_scope(spec.kind, spec.target_server_id)
        started = 0
        for record in self.tracker.records_after(scope, record_kind(spec.kind, spec.filter), watch.last_seq):
            if started >= MAX_FIRES_PER_POLL:
                break
            watch.last_seq = record["seq"]
            meta = record["meta"]
            if not matches_filter(spec.kind, spec.filter, meta) or not self._may_fire(automation, spec):
                continue
            self._fire(automation, spec, {**meta, "server_id": spec.target_server_id}, record["at"])
            started += 1
        return started

    async def poll_states(self) -> int:
        """
        EN: Evaluate condition-based triggers and keep duration tracking of If conditions up to date.
        JA: 条件ベースのトリガーを評価し、あわせて If 条件の継続時間の計測を更新する。
        """
        watched = [a for a in self._automations if _needs_state_poll(a)]
        if not watched:
            return 0
        extras = await self._runtime_extras()
        runtimes: dict[str, dict[str, Any]] = {}
        started = 0
        for automation in watched:
            runtime = self._runtime(automation, extras, runtimes)
            play_time_servers = _play_time_servers(automation, runtime)
            if play_time_servers:
                runtime["played_minutes"] = await self._load_play_time(automation, play_time_servers)
            for spec in _specs(automation):
                if spec.kind == STATE_CHANGED:
                    started += self._poll_state_spec(automation, spec, runtime)
            if _tracks_time(automation.definition.conditions):
                runtime["leaf_scope"] = f"{automation.id}:if"
                evaluate_conditions(automation.definition.conditions, runtime, self.tracker)
        return started

    def _runtime(
        self, automation: ActiveAutomation, extras: dict[str, Any], shared: dict[str, dict[str, Any]]
    ) -> dict[str, Any]:
        """
        EN: Reuse one snapshot per server within a poll because sampling host metrics is slow.
        JA: ホスト指標の計測は重いため、1 回の確認内ではサーバーごとの状態を使い回す。
        """
        base_id = automation.server_id or ""
        if base_id not in shared:
            shared[base_id] = build_runtime_state(automation.server_id)
        runtime = {**shared[base_id], **extras, "read_only": False, "_server_runtimes": shared}
        runtime["group_members"] = automation.group_members
        if not automation.server_id and len(automation.referenced_server_ids) == 1:
            runtime["default_target_server_id"] = automation.referenced_server_ids[0]
        return runtime

    def _poll_state_spec(self, automation: ActiveAutomation, spec: EventSpec, runtime: dict[str, Any]) -> int:
        watch = self._watch[(automation.id, spec.id)]
        runtime["leaf_scope"] = f"{automation.id}:{spec.id}"
        matched: list[dict[str, Any]] = []
        runtime["_matched_metas"] = matched
        satisfied = evaluate_conditions(spec.condition, runtime, self.tracker)
        previous, watch.satisfied = watch.satisfied, satisfied
        if not satisfied:
            return 0
        now = datetime.now(timezone.utc)
        if spec.repeat_interval_seconds > 0:
            # EN: Repeating triggers also fire when already satisfied at startup; the interval limits them.
            # JA: 再発火間隔つきの場合は起動時点で成立済みでも発火し、頻度は間隔で制限する。
            elapsed = None if watch.last_fired_at is None else (now - watch.last_fired_at).total_seconds()
            due = previous is False or elapsed is None or elapsed >= spec.repeat_interval_seconds
        else:
            # EN: `None` means the first observation, which only establishes the baseline.
            # JA: `None` は初回観測を表し、基準値の記録だけを行う。
            due = previous is False
        if not due or not self._may_fire(automation, spec):
            return 0
        watch.last_fired_at = now
        meta: dict[str, Any] = {}
        for item in matched:
            meta = {**item, **meta}
        self._fire(automation, spec, meta, now)
        return 1

    # ------------------------------------------------------------------ firing

    def _may_fire(self, automation: ActiveAutomation, spec: EventSpec) -> bool:
        execution = automation.definition.execution
        if not is_within_active_period(execution.start_at, execution.end_at)[0]:
            return False
        if spec.cooldown_seconds <= 0:
            return True
        key = f"{automation.id}:{spec.id}:cooldown"
        if self.tracker.leaf_cooldown_active(spec.target_server_id, key, spec.cooldown_seconds):
            return False
        self.tracker.mark_leaf_fired(spec.target_server_id, key)
        return True

    def _fire(self, automation: ActiveAutomation, spec: EventSpec, meta: dict[str, Any], at: datetime) -> None:
        logger.info("Automation %s triggered by %s (server=%s)", automation.id, spec.kind, spec.target_server_id or "-")
        task = asyncio.create_task(
            self._run(
                automation.id,
                trigger_meta={**meta, "event_kind": spec.kind, "trigger_reason": spec.kind, "event_at": at.isoformat()},
                queue_if_running=True,
            )
        )
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)


def _specs(automation: ActiveAutomation) -> list[EventSpec]:
    trigger = automation.definition.trigger
    return trigger.events if isinstance(trigger, EventTrigger) else []


def _tracks_time(node: Any) -> bool:
    return any(leaf.duration_seconds or leaf.debounce_seconds for leaf in iter_leaves(node))


def _play_time_servers(automation: ActiveAutomation, runtime: dict[str, Any]) -> set[str]:
    default_id = automation.server_id or runtime.get("default_target_server_id") or ""
    trees = [automation.definition.conditions, *(spec.condition for spec in _specs(automation))]
    return set().union(*(play_time_server_ids(tree, default_id) for tree in trees))


def _needs_state_poll(automation: ActiveAutomation) -> bool:
    return _tracks_time(automation.definition.conditions) or any(s.kind == STATE_CHANGED for s in _specs(automation))


def make_active(
    profile: Any, definition: AutomationDefinition, group_members: Optional[dict[str, str]] = None
) -> ActiveAutomation:
    """
    EN: Build the in-memory view of a stored automation.
    JA: 保存済みオートメーションからメモリ上の監視用データを生成する。
    """
    return ActiveAutomation(
        id=profile.id,
        name=profile.name,
        server_id=profile.server_id,
        definition=definition,
        referenced_server_ids=collect_referenced_server_ids(definition, profile),
        group_members=group_members,
    )
