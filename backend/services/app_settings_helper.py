# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Application settings helper reading configuration with DB-first, env-var fallback hierarchy.
JA: DB優先、環境変数フォールバック階層で設定値を読み取るアプリケーション設定ヘルパー。
"""

from __future__ import annotations

import logging
import time
from typing import TYPE_CHECKING, Optional

from core.config import settings as _env_settings
from core.setting_registry import SPEC_BY_KEY

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

# キャッシュの有効期限 (秒)
_CACHE_TTL_SECONDS = 30.0

# key -> (value_str, fetched_at_monotonic)
_cache: dict[str, tuple[str, float]] = {}

# EN: Defaults of settings that have no counterpart in .env. The others are defined in core/setting_registry.py.
# JA: .env に対応する項目がない設定の既定値。それ以外の設定は core/setting_registry.py で定義する。
_DEFAULTS: dict[str, str] = {
    "metrics_console_probe_interval_seconds": "60",
    "metrics_player_probe_mode": "auto",
    "auto_restart_on_crash": "true",
}


def invalidate_app_settings_cache() -> None:
    """
    EN: Invalidate in-memory app settings cache immediately upon configuration updates.
    JA: 設定更新時にインメモリアプリケーション設定キャッシュを即時破棄する。
    """
    _cache.clear()


async def _fetch_from_db(key: str, db: Optional[AsyncSession] = None) -> Optional[str]:
    """
    EN: Fetch raw setting value string from database, returning None if absent or upon error.
    JA: データベースから設定値文字列を取得し、未設定またはエラー時は None を返す。
    """
    try:
        from database import AsyncSessionLocal
        from models import AppSetting
        from sqlalchemy import select

        if db is not None:
            result = await db.execute(select(AppSetting).where(AppSetting.key == key))
            row = result.scalar_one_or_none()
            return row.value if row else None

        async with AsyncSessionLocal() as session:
            result = await session.execute(select(AppSetting).where(AppSetting.key == key))
            row = result.scalar_one_or_none()
            return row.value if row else None
    except Exception as exc:  # noqa: BLE001
        # EN: Format exc as str so LogRecord arguments never retain live tracebacks and frame locals.
        # JA: LogRecord 引数がトレースバック経由で呼び出し元フレームの ORM オブジェクトを保持しないよう str(exc) を渡す。
        logger.debug("app_settings read failed (%s): %s", key, str(exc))
        return None


def _fallback_value(key: str) -> str:
    spec = SPEC_BY_KEY.get(key)
    if spec is not None:
        return spec.serialize(getattr(_env_settings, spec.name))
    return _DEFAULTS.get(key, "")


async def get_app_setting(key: str, db: Optional[AsyncSession] = None) -> str:
    """
    EN: Retrieve string setting value following precedence: cached DB -> .env -> code default.
    JA: キャッシュ済みDB設定 → .env → コード既定値の優先順位で設定文字列を取得する。
    """
    now = time.monotonic()
    hit = _cache.get(key)
    if hit and (now - hit[1]) < _CACHE_TTL_SECONDS:
        return hit[0]

    value = await _fetch_from_db(key, db=db)
    if value is None:
        # DB 未登録 / 障害時はフォールバック (キャッシュには積まず毎回再試行する)
        return _fallback_value(key)
    _cache[key] = (value, now)
    return value


async def get_app_setting_int(key: str, default: int, db: Optional[AsyncSession] = None) -> int:
    """
    EN: Retrieve integer setting value, returning default value if parsing fails.
    JA: 整数設定値を取得し、数値変換に失敗した場合は既定値を返す。
    """
    raw = await get_app_setting(key, db=db)
    try:
        return int(str(raw).strip())
    except (TypeError, ValueError):
        return default


async def get_app_setting_bool(key: str, default: bool, db: Optional[AsyncSession] = None) -> bool:
    """
    EN: Retrieve boolean setting value, parsing common truthy and falsy strings.
    JA: 一般的な真偽値文字列をパースして真偽値設定を取得する。
    """
    raw = (await get_app_setting(key, db=db) or "").strip().lower()
    if raw in ("true", "1", "yes", "on"):
        return True
    if raw in ("false", "0", "no", "off"):
        return False
    return default
