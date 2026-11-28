# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: In-memory state tracker recording one-shot trigger events and continuous metrics persistence.
JA: 単発トリガーイベントおよび継続メトリクス状態を管理・評価するインメモリステートトラッカー。
"""

from __future__ import annotations

from collections import defaultdict, deque
from datetime import datetime, timezone
from typing import Any, Deque, Optional


class SchedulerStateTracker:
    """
    EN: In-memory state repository tracking event occurrences and metric persistence.
    JA: イベント発生履歴およびメトリクス継続状態を追跡するインメモリーリポジトリ。
    """

    _instance: Optional["SchedulerStateTracker"] = None

    def __init__(self) -> None:
        # キー: (server_id, condition_kind) → 状態
        self._continuous: dict[tuple[str, str], dict[str, Any]] = {}
        # キー: (server_id, event_kind) → 発火時刻 deque (最新数十件)
        self._events: dict[tuple[str, str], Deque[datetime]] = defaultdict(lambda: deque(maxlen=200))
        # 抑制 (クールダウン) キー: profile_id → last_run_dt
        self._cooldowns: dict[str, datetime] = {}
        # 排他グループ: group_name → profile_id (実行中のみ)
        self._exclusive: dict[str, str] = {}
        # max_runs_per_period 用: profile_id → 実行時刻 deque
        self._run_history: dict[str, Deque[datetime]] = defaultdict(lambda: deque(maxlen=500))
        # 外部イベントバッファ (webhook / file event 等)
        self._external_events: Deque[dict[str, Any]] = deque(maxlen=500)
        # リーフ単位の継続成立・デバウンス・エッジ・クールダウン状態
        self._sustained_true: dict[tuple[str, str], datetime] = {}
        self._leaf_states: dict[tuple[str, str], dict[str, Any]] = {}
        self._leaf_cooldowns: dict[tuple[str, str], datetime] = {}

    @classmethod
    def instance(cls) -> "SchedulerStateTracker":
        if cls._instance is None:
            cls._instance = SchedulerStateTracker()
        return cls._instance

    # ---- 継続状態 -----------------------------------------------------------

    def update_continuous(self, server_id: str, kind: str, current_value: Any) -> dict[str, Any]:
        """
        EN: Update continuously observed metric state and calculate sustained duration.
        JA: 連続的に観測されるメトリクス状態を更新し、しきい値超過の継続時間を算出する。
        """
        now = datetime.now(timezone.utc)
        key = (server_id or "_global", kind)
        prev = self._continuous.get(key)
        if prev is None:
            self._continuous[key] = {
                "current": current_value,
                "prev": None,
                "since": now,
            }
            return {"prev": None, "since": now, "duration_seconds": 0}
        prev_value = prev.get("current")
        if prev_value != current_value:
            self._continuous[key] = {
                "current": current_value,
                "prev": prev_value,
                "since": now,
            }
            return {"prev": prev_value, "since": now, "duration_seconds": 0}
        # 値が変わっていない → 継続中
        since = prev.get("since") or now
        duration = (now - since).total_seconds()
        return {"prev": prev_value, "since": since, "duration_seconds": int(duration)}

    def get_continuous(self, server_id: str, kind: str) -> Optional[dict[str, Any]]:
        return self._continuous.get((server_id or "_global", kind))

    # ---- 単発イベント -------------------------------------------------------

    def record_event(self, server_id: str, kind: str, at: Optional[datetime] = None) -> None:
        at = at or datetime.now(timezone.utc)
        key = (server_id or "_global", kind)
        self._events[key].append(at)

    def event_count_within(
        self,
        server_id: str,
        kind: str,
        window_seconds: int,
        now: Optional[datetime] = None,
    ) -> int:
        key = (server_id or "_global", kind)
        if key not in self._events:
            return 0
        if window_seconds <= 0:
            return len(self._events[key])
        cur_now = now or datetime.now(timezone.utc)
        return sum(1 for t in self._events[key] if (cur_now - t).total_seconds() <= window_seconds)

    def last_event_at(self, server_id: str, kind: str) -> Optional[datetime]:
        key = (server_id or "_global", kind)
        if key not in self._events or not self._events[key]:
            return None
        return self._events[key][-1]

    # ---- クールダウン / 抑制 ------------------------------------------------

    def mark_run(self, profile_id: str) -> None:
        now = datetime.now(timezone.utc)
        self._cooldowns[profile_id] = now
        self._run_history[profile_id].append(now)

    def runs_within(
        self,
        profile_id: str,
        window_seconds: int,
        now: Optional[datetime] = None,
    ) -> int:
        if profile_id not in self._run_history or window_seconds <= 0:
            return 0
        cur_now = now or datetime.now(timezone.utc)
        return sum(1 for t in self._run_history[profile_id] if (cur_now - t).total_seconds() <= window_seconds)

    def cooldown_active(
        self,
        profile_id: str,
        cooldown_seconds: int,
        now: Optional[datetime] = None,
    ) -> bool:
        if cooldown_seconds <= 0:
            return False
        last = self._cooldowns.get(profile_id)
        if not last:
            return False
        cur_now = now or datetime.now(timezone.utc)
        return (cur_now - last).total_seconds() < cooldown_seconds

    # ---- 排他グループ -------------------------------------------------------

    def acquire_exclusive(self, group: str, profile_id: str) -> bool:
        if not group:
            return True
        cur = self._exclusive.get(group)
        if cur and cur != profile_id:
            return False
        self._exclusive[group] = profile_id
        return True

    def release_exclusive(self, group: str, profile_id: str) -> None:
        if not group:
            return
        if self._exclusive.get(group) == profile_id:
            self._exclusive.pop(group, None)

    # ---- 外部イベント -------------------------------------------------------

    def push_external_event(self, payload: dict[str, Any]) -> None:
        payload = dict(payload)
        payload.setdefault("at", datetime.now(timezone.utc).isoformat())
        self._external_events.append(payload)

    def list_external_events(self) -> list[dict[str, Any]]:
        return list(self._external_events)

    # ---- リーフ単位修飾子 (duration / debounce / edge / cooldown) -----------

    def update_satisfied_duration(self, server_id: str, leaf_key: str, satisfied: bool) -> float:
        """
        EN: Track how many seconds a condition has continuously remained satisfied without resetting on fluctuating numeric values.
        JA: 数値の微変動でリセットされずに条件が連続成立している秒数を記録・返却する。
        """
        key = (server_id or "_global", leaf_key)
        if not satisfied:
            self._sustained_true.pop(key, None)
            return 0.0
        now = datetime.now(timezone.utc)
        since = self._sustained_true.get(key)
        if since is None:
            self._sustained_true[key] = now
            return 0.0
        return (now - since).total_seconds()

    def get_leaf_state(self, server_id: str, leaf_key: str) -> Optional[dict[str, Any]]:
        return self._leaf_states.get((server_id or "_global", leaf_key))

    def set_leaf_state(self, server_id: str, leaf_key: str, state: dict[str, Any]) -> None:
        self._leaf_states[(server_id or "_global", leaf_key)] = dict(state)

    def clear_leaf_pending(self, server_id: str, leaf_key: str) -> None:
        key = (server_id or "_global", leaf_key)
        state = self._leaf_states.get(key)
        if state is not None:
            state["pending_val"] = None
            state["pending_since"] = None
        self._sustained_true.pop((server_id or "_global", f"{leaf_key}:dur"), None)

    def leaf_cooldown_active(self, server_id: str, leaf_key: str, cooldown_seconds: int) -> bool:
        if cooldown_seconds <= 0:
            return False
        last = self._leaf_cooldowns.get((server_id or "_global", leaf_key))
        if not last:
            return False
        return (datetime.now(timezone.utc) - last).total_seconds() < cooldown_seconds

    def mark_leaf_fired(self, server_id: str, leaf_key: str) -> None:
        self._leaf_cooldowns[(server_id or "_global", leaf_key)] = datetime.now(timezone.utc)

    def consecutive_events_since(
        self,
        server_id: str,
        failure_kinds: tuple[str, ...],
        reset_kind: str,
    ) -> int:
        """
        EN: Count failure events occurring after the most recent reset event timestamp.
        JA: 直近のリセットイベント発生時刻以降に記録された連続失敗イベント回数を算出する。
        """
        reset_at = self.last_event_at(server_id, reset_kind)
        total = 0
        for kind in failure_kinds:
            events = self._events.get((server_id or "_global", kind))
            if not events:
                continue
            for ts in events:
                if reset_at is None or ts > reset_at:
                    total += 1
        return total
