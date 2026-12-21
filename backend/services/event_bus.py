# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: In-memory Pub/Sub realtime event bus with per-subscriber RBAC scope filtering and bounded queues.
JA: 購読者単位の RBAC スコープフィルタと上限付きキューを備えるインメモリ Pub/Sub リアルタイムイベントバス。
"""

from __future__ import annotations

import asyncio
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

from core.logging import get_logger

logger = get_logger(__name__)

VALID_CHANNELS: frozenset[str] = frozenset(
    {
        "notifications",
        "server_status",
        "dashboard_alerts",
        "metrics",
    }
)


@dataclass
class EventSubscriber:
    """
    EN: Active WebSocket subscriber state capturing user identity, cached RBAC permissions, and outbound queue.
    JA: アクティブなイベント WebSocket 購読者のユーザー識別子・権限キャッシュ・送信キューを保持する状態クラス。
    """

    subscriber_id: str
    user_id: str
    is_admin: bool
    permissions: set[str] = field(default_factory=set)
    allowed_server_ids: Optional[set[str]] = None
    queue: asyncio.Queue[Optional[dict[str, Any]]] = field(default_factory=lambda: asyncio.Queue(maxsize=128))


def _can_receive(
    sub: EventSubscriber,
    channel: str,
    server_id: Optional[str],
    target_user_id: Optional[str],
) -> bool:
    """
    EN: Evaluate strict server-side authorization and RoleServerScope access before queueing an event.
    JA: イベントを送信キューへ積む前に、サーバー側権限および RoleServerScope を厳格に評価する。
    """
    if channel == "notifications":
        if target_user_id and not sub.is_admin and sub.user_id != target_user_id:
            return False
        if sub.is_admin:
            return True
        if server_id and sub.allowed_server_ids is not None and server_id not in sub.allowed_server_ids:
            return False
        return True

    if sub.is_admin:
        return True

    if server_id and sub.allowed_server_ids is not None and server_id not in sub.allowed_server_ids:
        return False

    if channel == "server_status":
        return bool(sub.permissions & {"server.read", "menu.servers.read", "menu.dashboard.read"})
    if channel == "dashboard_alerts":
        return bool(sub.permissions & {"menu.dashboard.read", "menu.alerts.read", "alert.read"})
    if channel == "metrics":
        return bool(sub.permissions & {"menu.dashboard.read", "menu.metrics.read", "metrics.read", "server.read"})
    return False


class EventBus:
    """
    EN: Lightweight asyncio Pub/Sub hub delivering non-console events with queue backpressure shedding.
    JA: キュー飽和時の古い要素間引きとグレースフルクローズを備えた軽量 asyncio Pub/Sub イベントハブ。
    """

    def __init__(self) -> None:
        self._subscribers: dict[str, EventSubscriber] = {}
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._throttle_timestamps: dict[str, float] = {}

    def subscribe(
        self,
        *,
        user_id: str,
        is_admin: bool,
        permissions: set[str],
        allowed_server_ids: Optional[set[str]],
    ) -> EventSubscriber:
        try:
            self._loop = asyncio.get_running_loop()
        except RuntimeError:
            pass
        sub = EventSubscriber(
            subscriber_id=str(uuid.uuid4()),
            user_id=user_id,
            is_admin=is_admin,
            permissions=set(permissions),
            allowed_server_ids=None if allowed_server_ids is None else set(allowed_server_ids),
        )
        self._subscribers[sub.subscriber_id] = sub
        return sub

    def update_authorization(
        self,
        subscriber_id: str,
        *,
        is_admin: bool,
        permissions: set[str],
        allowed_server_ids: Optional[set[str]],
    ) -> None:
        sub = self._subscribers.get(subscriber_id)
        if sub is None:
            return
        sub.is_admin = is_admin
        sub.permissions = set(permissions)
        sub.allowed_server_ids = None if allowed_server_ids is None else set(allowed_server_ids)

    def unsubscribe(self, subscriber_id: str) -> None:
        self._subscribers.pop(subscriber_id, None)

    def _dispatch_envelope(self, envelope: dict[str, Any], target_user_id: Optional[str]) -> None:
        channel = str(envelope.get("channel") or "")
        server_id = envelope.get("server_id")
        for sub in list(self._subscribers.values()):
            if not _can_receive(sub, channel, server_id, target_user_id):
                continue
            if sub.queue.full():
                try:
                    sub.queue.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            try:
                sub.queue.put_nowait(envelope)
            except asyncio.QueueFull:
                pass

    def publish_sync(
        self,
        channel: str,
        event: str,
        *,
        server_id: Optional[str] = None,
        target_user_id: Optional[str] = None,
        payload: Optional[dict[str, Any]] = None,
        throttle_key: Optional[str] = None,
        throttle_seconds: float = 0.0,
    ) -> None:
        """
        EN: Broadcast an event envelope synchronously from loop or background threads with optional throttling.
        JA: イベントループまたはバックグラウンドスレッドから任意のスロットリング付きでイベントを同期送出する。
        """
        if channel not in VALID_CHANNELS or not self._subscribers:
            return

        if throttle_key and throttle_seconds > 0:
            now_mono = time.monotonic()
            last = self._throttle_timestamps.get(throttle_key)
            if last is not None and (now_mono - last) < throttle_seconds:
                return
            self._throttle_timestamps[throttle_key] = now_mono
            if len(self._throttle_timestamps) > 1000:
                cutoff = now_mono - max(throttle_seconds * 4.0, 10.0)
                self._throttle_timestamps = {
                    k: v for k, v in self._throttle_timestamps.items() if v >= cutoff
                }

        envelope: dict[str, Any] = {
            "type": "event",
            "channel": channel,
            "event": event,
            "server_id": str(server_id) if server_id is not None else None,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "payload": dict(payload or {}),
        }

        try:
            running = asyncio.get_running_loop()
            if self._loop is None or running is self._loop:
                self._dispatch_envelope(envelope, target_user_id)
                return
        except RuntimeError:
            pass

        if self._loop is not None and not self._loop.is_closed():
            self._loop.call_soon_threadsafe(self._dispatch_envelope, envelope, target_user_id)

    async def publish(
        self,
        channel: str,
        event: str,
        *,
        server_id: Optional[str] = None,
        target_user_id: Optional[str] = None,
        payload: Optional[dict[str, Any]] = None,
        throttle_key: Optional[str] = None,
        throttle_seconds: float = 0.0,
    ) -> None:
        """
        EN: Asynchronous helper publishing an event envelope onto the shared bus.
        JA: 共有イベントバスへイベントエンベロープを配信する非同期ヘルパー。
        """
        self.publish_sync(
            channel,
            event,
            server_id=server_id,
            target_user_id=target_user_id,
            payload=payload,
            throttle_key=throttle_key,
            throttle_seconds=throttle_seconds,
        )

    async def close_all(self) -> None:
        """
        EN: Signal all active WebSocket event streams to close cleanly during backend shutdown.
        JA: バックエンド終了時に接続中の全イベント WebSocket ストリームへ終了シグナルを送出する。
        """
        for sub in list(self._subscribers.values()):
            if sub.queue.full():
                try:
                    sub.queue.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            try:
                sub.queue.put_nowait(None)
            except asyncio.QueueFull:
                pass
        self._subscribers.clear()
        self._throttle_timestamps.clear()


event_bus = EventBus()
