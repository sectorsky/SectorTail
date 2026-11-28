# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: One-time short-lived file download ticket service preventing credential leakage in download URLs.
JA: ダウンロード URL での認証情報漏洩を防ぐ短命・ワンタイムファイルダウンロードチケット発行サービス。
"""

from __future__ import annotations

import asyncio
import logging
import secrets
import time
from datetime import datetime, timezone
from typing import Optional

logger = logging.getLogger(__name__)

_TICKETS: dict[str, dict] = {}
_LOCK = asyncio.Lock()

DEFAULT_TTL_SECONDS = 60
_CLEANUP_INTERVAL_SECONDS = 30
_MAX_ACTIVE_TICKETS = 1000


async def create_ticket(
    user_id: str,
    server_id: str,
    path: str,
    ttl_seconds: int = DEFAULT_TTL_SECONDS,
    extra: Optional[dict] = None,
) -> dict:
    """
    EN: Issue single-use download ticket token with designated expiration timestamp and optional metadata.
    JA: 指定された有効期限と任意のメタデータを持つ1回限りのダウンロードチケットトークンを発行する。
    """
    token = secrets.token_urlsafe(32)
    now = time.time()
    expires = now + ttl_seconds
    async with _LOCK:
        # EN: Purge expired tickets and cap cardinality to avoid unbounded memory growth.
        # JA: メモリ枯渇を防ぐため期限切れチケットを除去し保持上限を適用する。
        expired = [k for k, v in _TICKETS.items() if v["expires_at"] < now]
        for k in expired:
            _TICKETS.pop(k, None)
        overflow = len(_TICKETS) - (_MAX_ACTIVE_TICKETS - 1)
        if overflow > 0:
            for k in sorted(_TICKETS, key=lambda item: _TICKETS[item]["expires_at"])[:overflow]:
                _TICKETS.pop(k, None)
        _TICKETS[token] = {
            "user_id": user_id,
            "server_id": server_id,
            "path": path,
            "expires_at": expires,
            "extra": dict(extra) if extra else {},
        }
    return {
        "token": token,
        "expires_at": datetime.fromtimestamp(expires, tz=timezone.utc).isoformat(),
    }


async def consume_ticket(token: str) -> Optional[dict]:
    """
    EN: Consume single-use download ticket, returning metadata or None if invalid or expired.
    JA: ワンタイムダウンロードチケットを消費し、無効または期限切れの場合は None を返す。
    """
    if not token:
        return None
    async with _LOCK:
        record = _TICKETS.pop(token, None)
    if record is None:
        return None
    if record["expires_at"] < time.time():
        return None
    return record


async def cleanup_loop() -> None:
    """
    EN: Background loop periodically purging expired download tickets from memory.
    JA: 期限切れダウンロードチケットを定期的にメモリから除去するバックグラウンドループ。
    """
    while True:
        try:
            now = time.time()
            async with _LOCK:
                expired = [k for k, v in _TICKETS.items() if v["expires_at"] < now]
                for k in expired:
                    _TICKETS.pop(k, None)
        except Exception as exc:  # noqa: BLE001
            logger.warning("download ticket cleanup failed: %s", exc)
        await asyncio.sleep(_CLEANUP_INTERVAL_SECONDS)
