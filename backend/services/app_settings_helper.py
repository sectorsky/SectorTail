"""[今回追加] 実行時のアプリ全体設定リーダー (AUDIT-07 対応)。

UI の「全体設定」画面で保存された値は DB の ``app_settings`` テーブルに
格納されるが、バックエンドの各サービスは ``core.config.settings``
(起動時に確定する .env 由来の静的値) しか参照していなかった。
そのため UI で ``metrics_interval_seconds`` / ``backup_max_count`` /
``auto_restart_on_crash`` を変更しても実行時の動作に一切反映されなかった。

本モジュールは「DB 設定 → 環境変数 → コード既定値」の優先順位で
値を解決するヘルパーを提供し、各サービスが実行時に DB を引きに行ける
ようにする。

設計方針:
  - キャッシュ TTL はデフォルト 30 秒。設定画面から保存直後に
    最大 30 秒の遅延で反映される (リアルタイム性と DB 負荷のバランス)。
  - キャッシュの有効期限は ``invalidate_app_settings_cache()`` で
    即時破棄できる (routers/settings.py の PATCH 成功時に呼ぶ)。
  - DB 障害時は直前のキャッシュ値、それも無ければ .env / 既定値に
    フォールバックするため、設定テーブル未作成の初回起動でも落ちない。
  - 全て標準ライブラリ + SQLAlchemy (aiosqlite) のみで構成しており、
    Windows / Ubuntu / Termux で同一コードパスで動作する。
"""
from __future__ import annotations

import logging
import time
from typing import Optional

from core.config import settings as _env_settings

logger = logging.getLogger(__name__)

# キャッシュの有効期限 (秒)
_CACHE_TTL_SECONDS = 30.0

# key -> (value_str, fetched_at_monotonic)
_cache: dict[str, tuple[str, float]] = {}

# キーごとの既定値。
#   - env_attr があれば core.config.settings の同名属性を優先フォールバックとし、
#     無ければ fallback を使う。値は全て文字列で保持する (DB の AppSetting.value が
#     文字列型のため)。
_DEFAULTS: dict[str, dict[str, str]] = {
    "metrics_interval_seconds": {
        "env_attr": "METRICS_INTERVAL_SECONDS",
        "fallback": "10",
    },
    "backup_max_count": {
        "env_attr": "BACKUP_MAX_COUNT",
        "fallback": "10",
    },
    "auto_restart_on_crash": {
        "env_attr": "",  # .env に対応する設定は無い
        "fallback": "true",
    },
}


def invalidate_app_settings_cache() -> None:
    """設定キャッシュを全破棄する (設定保存直後に呼ぶ)。"""
    _cache.clear()


async def _fetch_from_db(key: str) -> Optional[str]:
    """DB の app_settings から値を取得する。失敗時は None。"""
    try:
        from database import AsyncSessionLocal
        from models import AppSetting
        from sqlalchemy import select

        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(AppSetting).where(AppSetting.key == key)
            )
            row = result.scalar_one_or_none()
            return row.value if row else None
    except Exception as exc:  # noqa: BLE001
        logger.debug("app_settings read failed (%s): %s", key, exc)
        return None


def _fallback_value(key: str) -> str:
    spec = _DEFAULTS.get(key) or {}
    env_attr = spec.get("env_attr") or ""
    if env_attr:
        env_val = getattr(_env_settings, env_attr, None)
        if env_val is not None:
            return str(env_val)
    return spec.get("fallback", "")


async def get_app_setting(key: str) -> str:
    """設定値を文字列で返す。優先順位: DB(キャッシュ) → .env → 既定値。"""
    now = time.monotonic()
    hit = _cache.get(key)
    if hit and (now - hit[1]) < _CACHE_TTL_SECONDS:
        return hit[0]

    value = await _fetch_from_db(key)
    if value is None:
        # DB 未登録 / 障害時はフォールバック (キャッシュには積まず毎回再試行する)
        return _fallback_value(key)
    _cache[key] = (value, now)
    return value


async def get_app_setting_int(key: str, default: int) -> int:
    """整数設定値を返す。変換不能時は default。"""
    raw = await get_app_setting(key)
    try:
        return int(str(raw).strip())
    except (TypeError, ValueError):
        return default


async def get_app_setting_bool(key: str, default: bool) -> bool:
    """真偽値設定を返す。"true/false/1/0/yes/no/on/off" を受理する。"""
    raw = (await get_app_setting(key) or "").strip().lower()
    if raw in ("true", "1", "yes", "on"):
        return True
    if raw in ("false", "0", "no", "off"):
        return False
    return default
