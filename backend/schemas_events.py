# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Pydantic v2 schemas for the shared non-console realtime event bus envelope and WS ticket responses.
JA: コンソール以外の共有リアルタイムイベントバスエンベロープおよび WS チケット応答用 Pydantic v2 スキーマ定義。
"""

from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

EventChannel = Literal["notifications", "server_status", "dashboard_alerts", "metrics"]


class RealtimeEventEnvelope(BaseModel):
    """
    EN: JSON envelope pushed over /api/events/ws to authorized active dashboard subscribers.
    JA: /api/events/ws 経由で認可済み購読クライアントへプッシュ配信されるイベント JSON エンベロープ。
    """

    type: Literal["event"] = "event"
    channel: EventChannel
    event: str
    server_id: Optional[str] = None
    timestamp: str
    payload: dict[str, Any] = Field(default_factory=dict)


class EventsWsTicketOut(BaseModel):
    """
    EN: Response payload containing a single-use short-lived WebSocket authentication ticket.
    JA: 短命・ワンタイムの共有イベント WebSocket 認証チケットを返すレスポンスペイロード。
    """

    ticket: str
    expires_in: int
    expires_at: str
