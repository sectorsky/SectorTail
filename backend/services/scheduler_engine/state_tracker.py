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

    def event_count_within(self, server_id: str, kind: str, window_seconds: int) -> int:
        key = (server_id or "_global", kind)
        if key not in self._events:
            return 0
        if window_seconds <= 0:
            return len(self._events[key])
        now = datetime.now(timezone.utc)
        return sum(1 for t in self._events[key] if (now - t).total_seconds() <= window_seconds)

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

    def runs_within(self, profile_id: str, window_seconds: int) -> int:
        if profile_id not in self._run_history or window_seconds <= 0:
            return 0
        now = datetime.now(timezone.utc)
        return sum(1 for t in self._run_history[profile_id] if (now - t).total_seconds() <= window_seconds)

    def cooldown_active(self, profile_id: str, cooldown_seconds: int) -> bool:
        if cooldown_seconds <= 0:
            return False
        last = self._cooldowns.get(profile_id)
        if not last:
            return False
        return (datetime.now(timezone.utc) - last).total_seconds() < cooldown_seconds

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
