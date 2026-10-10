"""[F-002] 短命・ワンタイムのファイルダウンロードチケット発行サービス。

背景:
  従来の単体ダウンロードは URL クエリ (?token=<JWT>) にアクセストークンを
  載せる設計だったが、バックエンド側にクエリトークンを読む認証経路が無く
  認証が成立しないうえ、アクセスログへのトークン残留リスクがあった。

方式:
  1. 認可済みユーザーが POST /api/files/{server_id}/download-ticket で
     (user_id, server_id, path) に紐づくワンタイムチケットを取得する。
  2. ブラウザは GET /api/files/{server_id}/download?ticket=... へ直接遷移し、
     バックエンドはチケットを 1 回だけ消費してファイルを返す。

特徴:
  - secrets.token_urlsafe(32) による opaque なトークン (平文パスワード/JWT ではない)。
  - 既定 TTL 60 秒、1 回消費で無効化 (URL コピーによる横流しを無力化)。
  - 単一プロセス運用のためメモリ保持 (asyncio.Lock 付き dict) とし、
    30 秒間隔のクリーンアップタスクで期限切れを除去する。
  - OS 依存処理なし (Windows / Ubuntu / Termux 共通)。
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


async def create_ticket(
    user_id: str,
    server_id: str,
    path: str,
    ttl_seconds: int = DEFAULT_TTL_SECONDS,
) -> dict:
    """チケットを発行する。戻り値: {"token": str, "expires_at": ISO8601 str}"""
    token = secrets.token_urlsafe(32)
    expires = time.time() + ttl_seconds
    async with _LOCK:
        _TICKETS[token] = {
            "user_id": user_id,
            "server_id": server_id,
            "path": path,
            "expires_at": expires,
        }
    return {
        "token": token,
        "expires_at": datetime.fromtimestamp(expires, tz=timezone.utc).isoformat(),
    }


async def consume_ticket(token: str) -> Optional[dict]:
    """チケットを 1 回だけ消費する。無効 / 期限切れ / 消費済みなら None。"""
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
    """期限切れチケットを定期的に除去するバックグラウンドループ。

    main.py の lifespan から asyncio.create_task で起動し、
    シャットダウン時に cancel されることを前提とする。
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
