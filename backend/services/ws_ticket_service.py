# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Single-use short-lived WebSocket authentication ticket store eliminating JWT query parameters.
JA: クエリパラメータでの JWT 露出を防ぐ短命・ワンタイム WebSocket 認証チケット管理サービス。
"""

from __future__ import annotations

import asyncio
import logging
import secrets
import time
from datetime import datetime, timezone
from typing import Any, Optional

logger = logging.getLogger(__name__)

_TICKETS: dict[str, dict[str, Any]] = {}
_LOCK = asyncio.Lock()

DEFAULT_TTL_SECONDS = 30
_CLEANUP_INTERVAL_SECONDS = 15
_MAX_ACTIVE_TICKETS = 2000


async def create_ticket(
    user_id: str,
    server_id: str,
    token: str,
    ttl_seconds: int = DEFAULT_TTL_SECONDS,
) -> dict[str, Any]:
    """
    EN: Issue a single-use WebSocket ticket bound to user_id and server_id with short TTL.
    JA: user_id と server_id に紐付いた短命ワンタイム WebSocket 認証チケットを発行する。
    """
    ticket = secrets.token_urlsafe(32)
    now = time.time()
    expires = now + max(1, ttl_seconds)
    async with _LOCK:
        if len(_TICKETS) >= _MAX_ACTIVE_TICKETS:
            expired = [k for k, v in _TICKETS.items() if v["expires_at"] < now]
            for k in expired:
                _TICKETS.pop(k, None)
            while len(_TICKETS) >= _MAX_ACTIVE_TICKETS:
                oldest_key = next(iter(_TICKETS))
                _TICKETS.pop(oldest_key, None)
        _TICKETS[ticket] = {
            "user_id": user_id,
            "server_id": server_id,
            "token": token,
            "expires_at": expires,
        }
    return {
        "ticket": ticket,
        "expires_in": max(1, ttl_seconds),
        "expires_at": datetime.fromtimestamp(expires, tz=timezone.utc).isoformat(),
    }


async def consume_ticket(ticket: str, server_id: str) -> Optional[dict[str, Any]]:
    """
    EN: Atomically consume a WebSocket ticket when valid, unexpired, and matching server_id.
    JA: 有効期限内で server_id が一致する WebSocket チケットをアトミックに 1 回限り消費する。
    """
    if not ticket or not server_id:
        return None
    async with _LOCK:
        record = _TICKETS.pop(ticket, None)
    if record is None:
        return None
    if record["expires_at"] < time.time():
        return None
    if record["server_id"] != server_id:
        return None
    return record


async def clear_all_tickets() -> None:
    """
    EN: Clear all issued tickets (intended for test isolation and shutdown cleanup).
    JA: 発行済みチケットを全消去する（テスト分離および終了時クリーンアップ用）。
    """
    async with _LOCK:
        _TICKETS.clear()


async def cleanup_loop() -> None:
    """
    EN: Background task periodically purging expired WebSocket tickets from memory.
    JA: 期限切れ WebSocket チケットを定期的にメモリから削除するバックグラウンドタスク。
    """
    while True:
        try:
            now = time.time()
            async with _LOCK:
                expired = [k for k, v in _TICKETS.items() if v["expires_at"] < now]
                for k in expired:
                    _TICKETS.pop(k, None)
        except Exception as exc:  # noqa: BLE001
            logger.warning("ws ticket cleanup failed: %s", exc)
        await asyncio.sleep(_CLEANUP_INTERVAL_SECONDS)
