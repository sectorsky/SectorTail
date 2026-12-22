# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: In-memory state tracker recording one-shot trigger events and continuous metrics persistence.
JA: 単発トリガーイベントおよび継続メトリクス状態を管理・評価するインメモリステートトラッカー。
"""

from __future__ import annotations

from collections import OrderedDict, defaultdict, deque
from datetime import datetime, timezone
from typing import Any, Deque, Optional, Sequence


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
        # EN: Monotonic sequence numbers and metadata records enabling duplicate-free event consumption.
        # JA: 単調増加イベント番号と付帯メタ情報を保持し、同一イベントの多重発火と連続参加の取りこぼしを防ぐ。
        self._event_seq: int = 0
        self._event_records: dict[tuple[str, str], Deque[dict[str, Any]]] = defaultdict(lambda: deque(maxlen=200))
        self._consumed_event_seqs: dict[tuple[str, str], int] = {}
        # EN: Volatile per-server online player names updated immediately from console join/leave logs.
        # JA: コンソール入退室ログから即時更新されるサーバー単位の揮発性オンラインプレイヤー名集合。
        self._online_players: dict[str, dict[str, str]] = {}
        # EN: Bounded volatile per-server player identity cache retained across disconnects (XUID/UUID/edition).
        # JA: 切断後も退出通知や事後参照に利用できる上限付き揮発性プレイヤー識別子キャッシュ（XUID/UUID/エディション）。
        self._player_identities: dict[str, OrderedDict[str, dict[str, str]]] = {}
        self._max_player_identities_per_server: int = 512
        # EN: Volatile detected software version strings (e.g., Bedrock startup Version log).
        # JA: コンソール起動ログ等から検出したバージョン文字列の揮発性キャッシュ（例: Bedrock 起動時 Version 行）。
        self._detected_versions: dict[str, str] = {}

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

    def record_event(
        self,
        server_id: str,
        kind: str,
        at: Optional[datetime] = None,
        meta: Optional[dict[str, Any]] = None,
    ) -> int:
        """
        EN: Record an occurrence event with monotonic sequence number and optional metadata payload.
        JA: 単調増加シーケンス番号と任意の付帯メタ情報付きでイベント発生を記録する。
        """
        at = at or datetime.now(timezone.utc)
        key = (server_id or "_global", kind)
        self._event_seq += 1
        seq = self._event_seq
        self._events[key].append(at)
        self._event_records[key].append({"seq": seq, "at": at, "meta": dict(meta or {})})
        return seq

    def latest_event_record(self, server_id: str, kind: str) -> Optional[dict[str, Any]]:
        """
        EN: Return the latest recorded event entry including sequence number, timestamp, and metadata.
        JA: 指定サーバー・種別の最新イベント記録（連番・日時・メタ情報）を返す。
        """
        key = (server_id or "_global", kind)
        recs = self._event_records.get(key)
        if not recs:
            return None
        return recs[-1]

    def recent_event_records(
        self,
        server_id: str,
        kind: str,
        window_seconds: int,
        now: Optional[datetime] = None,
    ) -> list[dict[str, Any]]:
        """
        EN: Return recorded events matching kind within the specified trailing time window.
        JA: 指定された直近秒数ウィンドウ内に発生したイベント記録一覧を返す。
        """
        key = (server_id or "_global", kind)
        recs = self._event_records.get(key)
        if not recs:
            return []
        if window_seconds <= 0:
            return list(recs)
        cur_now = now or datetime.now(timezone.utc)
        return [r for r in recs if (cur_now - r["at"]).total_seconds() <= window_seconds]

    def unconsumed_event_records(
        self,
        server_id: str,
        kind: str,
        leaf_key: str,
        window_seconds: int,
        now: Optional[datetime] = None,
    ) -> list[dict[str, Any]]:
        """
        EN: Return unconsumed event records within window_seconds ordered by monotonic sequence ascending.
        JA: 指定ウィンドウ内で未消費のイベント記録を単調増加シーケンス番号の昇順で返す。
        """
        consumed_seq = self.get_leaf_consumed_seq(server_id, leaf_key)
        recs = self.recent_event_records(server_id, kind, window_seconds, now=now)
        return sorted(
            (r for r in recs if int(r.get("seq", 0)) > consumed_seq),
            key=lambda r: int(r.get("seq", 0)),
        )

    def recent_event_records_multi(
        self,
        server_id: str,
        kinds: Sequence[str],
        window_seconds: int,
        now: Optional[datetime] = None,
    ) -> list[dict[str, Any]]:
        """
        EN: Merge recorded events across multiple event kinds ordered chronologically by (timestamp, seq).
        JA: 複数イベント種別を横断して指定ウィンドウ内の記録を (日時, 連番) 昇順で返す。
        """
        merged: list[dict[str, Any]] = []
        for kind in kinds:
            for rec in self.recent_event_records(server_id, kind, window_seconds, now=now):
                item = dict(rec)
                item["kind"] = kind
                merged.append(item)
        merged.sort(key=lambda r: (r["at"], int(r.get("seq", 0))))
        return merged

    def record_player_identity(
        self,
        server_id: str,
        player_name: str,
        *,
        xuid: str = "",
        uuid: str = "",
        edition: str = "",
    ) -> None:
        """
        EN: Merge player identity attributes (XUID, UUID, edition) into a bounded LRU volatile cache.
        JA: プレイヤーの識別子情報（XUID・UUID・エディション）を上限付き LRU 揮発キャッシュへマージ保存する。
        """
        clean_name = (player_name or "").strip()
        if not clean_name:
            return
        clean_xuid = str(xuid or "").strip()
        if not clean_xuid or clean_xuid == "0" or not clean_xuid.isdigit():
            clean_xuid = ""
        clean_uuid = str(uuid or "").strip()
        clean_edition = str(edition or "").strip().lower()

        bucket = self._player_identities.setdefault(server_id or "_global", OrderedDict())
        k = clean_name.lower()
        existing = dict(bucket.get(k) or {"player": clean_name})
        existing["player"] = clean_name
        if clean_xuid:
            existing["xuid"] = clean_xuid
        if clean_uuid:
            existing["uuid"] = clean_uuid
        if clean_edition:
            existing["edition"] = clean_edition
        bucket[k] = existing
        bucket.move_to_end(k)
        while len(bucket) > self._max_player_identities_per_server:
            bucket.popitem(last=False)

    def get_player_identity(self, server_id: str, player_name: str) -> dict[str, str]:
        """
        EN: Retrieve cached player identity metadata case-insensitively without mutating online state.
        JA: 在席状態を変更せず大文字小文字を区別せずにキャッシュ済みプレイヤー識別子情報を返す。
        """
        clean_name = (player_name or "").strip()
        if not clean_name:
            return {}
        bucket = self._player_identities.get(server_id or "_global")
        if not bucket:
            return {}
        entry = bucket.get(clean_name.lower())
        return dict(entry) if entry else {}

    def record_detected_version(self, server_id: str, version: str) -> None:
        """
        EN: Cache a version string observed in server console logs (e.g., Bedrock startup banner).
        JA: サーバーコンソール出力から検出したバージョン文字列を揮発キャッシュへ保存する。
        """
        clean_ver = str(version or "").strip()
        if clean_ver:
            self._detected_versions[server_id or "_global"] = clean_ver

    def get_detected_version(self, server_id: str) -> str:
        """
        EN: Return the last detected console version string for a server, or empty string if absent.
        JA: 指定サーバーの直近検出バージョン文字列を返す（未検出時は空文字）。
        """
        return self._detected_versions.get(server_id or "_global", "")

    def get_leaf_consumed_seq(self, server_id: str, leaf_key: str) -> int:
        """
        EN: Return the highest event sequence number already consumed by a condition leaf.
        JA: 指定条件リーフが消費済みの最大イベント連番を返す。
        """
        return int(self._consumed_event_seqs.get((server_id or "_global", leaf_key), 0))

    def mark_leaf_consumed_seq(self, server_id: str, leaf_key: str, seq: int) -> None:
        """
        EN: Record an event sequence number as consumed so the same occurrence does not refire on subsequent polls.
        JA: 同一イベントによる次回評価時の重複発火を防ぐため消費済みイベント連番を記録する。
        """
        key = (server_id or "_global", leaf_key)
        prev = self._consumed_event_seqs.get(key, 0)
        if seq > prev:
            self._consumed_event_seqs[key] = seq

    def record_player_join(self, server_id: str, player_name: str) -> None:
        """
        EN: Add a player name to the volatile tracked online set upon join log detection.
        JA: 参加ログ検出時に揮発性オンラインプレイヤー追跡集合へプレイヤー名を登録する。
        """
        clean = (player_name or "").strip()
        if not clean:
            return
        bucket = self._online_players.setdefault(server_id or "_global", {})
        bucket[clean.lower()] = clean

    def record_player_leave(self, server_id: str, player_name: str) -> None:
        """
        EN: Remove a player name from the volatile tracked online set upon leave log detection.
        JA: 退出ログ検出時に揮発性オンラインプレイヤー追跡集合からプレイヤー名を削除する。
        """
        clean = (player_name or "").strip()
        if not clean:
            return
        bucket = self._online_players.get(server_id or "_global")
        if bucket is not None:
            bucket.pop(clean.lower(), None)

    def get_tracked_online_players(self, server_id: str) -> set[str]:
        """
        EN: Return set of currently tracked online player names for a server.
        JA: 指定サーバーで現在在席として追跡中のプレイヤー名集合を返す。
        """
        bucket = self._online_players.get(server_id or "_global")
        if not bucket:
            return set()
        return set(bucket.values())

    def clear_tracked_online_players(self, server_id: str) -> None:
        """
        EN: Clear volatile online player tracking state when a server process stops or restarts.
        JA: サーバー停止・再起動時に揮発性オンラインプレイヤー追跡状態を初期化する。
        """
        self._online_players.pop(server_id or "_global", None)

    def sync_tracked_online_players(self, server_id: str, names) -> None:
        """
        EN: Replace volatile tracked online player set atomically from an authoritative list query.
        JA: 権威あるプレイヤー一覧取得結果に基づき、揮発性オンラインプレイヤー追跡集合を一括置換する。
        """
        key = server_id or "_global"
        updated: dict[str, str] = {}
        for raw in names or ():
            clean = str(raw or "").strip()
            if clean:
                updated[clean.lower()] = clean
        if updated:
            self._online_players[key] = updated
        else:
            self._online_players.pop(key, None)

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
