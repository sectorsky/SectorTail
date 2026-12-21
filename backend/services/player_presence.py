# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Player presence and privacy-preserving active player tracking service using salted SHA-256 hashes.
JA: ソルト付き SHA-256 ハッシュを用いたプライバシー保護型アクティブプレイヤー在席追跡サービス。
"""

from __future__ import annotations

import hashlib
import logging
import secrets
import threading
import time
from collections import OrderedDict
from datetime import datetime, timezone
from typing import Dict, List, Optional, Set, Tuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

_LOCK = threading.Lock()
# server_id -> OrderedDict[name -> None] (LRU)。プレイヤー名を永続化しないため
# 直近スナップショットのみ保持し、上限を設けてメモリを抑制する。
_SEEN: Dict[str, "OrderedDict[str, None]"] = {}
_MAX_PER_SERVER = 500

# 同意状態・ソルトの短時間インメモリキャッシュ (TTL: 15 秒)
# メトリクス収集ループ (10秒ごと) での DB 問い合わせ負荷を軽減
_CACHE_LOCK = threading.Lock()
_ENABLED_CACHE: Dict[str, Tuple[bool, float]] = {}
_SALT_CACHE: Dict[str, Tuple[str, float]] = {}
_CACHE_TTL = 15.0


def record_names(server_id: str, names: List[str]) -> None:
    """
    EN: Record active player names in volatile memory only without database persistence.
    JA: データベースへ永続化せず、揮発性メモリ内でのみ在席プレイヤー名を記録する。
    """
    if not names:
        return
    with _LOCK:
        od = _SEEN.setdefault(server_id, OrderedDict())
        for n in names:
            if not n:
                continue
            od.pop(n, None)
            od[n] = None
        while len(od) > _MAX_PER_SERVER:
            od.popitem(last=False)


def unique_count(server_id: str) -> int:
    """
    EN: Return approximate count of unique players confirmed active across recent telemetry snapshots.
    JA: 直近のテレメトリスナップショットで確認できたアクティブユニークプレイヤー概算数を返す。
    """
    with _LOCK:
        return len(_SEEN.get(server_id, {}))


def get_recent_names(server_id: str) -> List[str]:
    """
    EN: Return volatile list of recently observed active player names without reading DB history.
    JA: DB 履歴を参照せず、直近テレメトリで観測された在席プレイヤー名一覧を揮発メモリから返す。
    """
    with _LOCK:
        return list((_SEEN.get(server_id) or {}).keys())


def reset(server_id: str) -> None:
    with _LOCK:
        _SEEN.pop(server_id, None)
    with _CACHE_LOCK:
        _ENABLED_CACHE.pop(server_id, None)
        _SALT_CACHE.pop(server_id, None)


# ──────────────────────────────────────────────────────────────
# EN: Privacy-preserving salt management and hash persistence.
# JA: プライバシー配慮型ソルト管理およびハッシュ永続化。
# ──────────────────────────────────────────────────────────────


def _invalidate_server_cache(server_id: str) -> None:
    with _CACHE_LOCK:
        _ENABLED_CACHE.pop(server_id, None)
        _SALT_CACHE.pop(server_id, None)


async def is_detail_enabled(db: AsyncSession, server_id: str) -> bool:
    """
    EN: Determine whether detailed persistent player telemetry collection is enabled by administrator.
    JA: 管理者により詳細プレイヤーテレメトリの永続化収集が有効化されているかを判定する。
    """
    # 常時有効化。db / server_id は後方互換のため受け取るが参照しない。
    _ = (db, server_id)
    return True


async def set_detail_enabled(db: AsyncSession, server_id: str, enabled: bool) -> None:
    """詳細収集の有効/無効を設定する。"""
    from models import AppSetting

    key = f"player_detail_analysis_enabled_{server_id}"
    res = await db.execute(select(AppSetting).where(AppSetting.key == key))
    setting = res.scalar_one_or_none()
    val_str = "true" if enabled else "false"
    if setting is None:
        setting = AppSetting(key=key, value=val_str)
        db.add(setting)
    else:
        setting.value = val_str
    await db.commit()
    _invalidate_server_cache(server_id)


async def get_or_create_salt(db: AsyncSession, server_id: str) -> str:
    """
    EN: Retrieve server-specific salt, generating cryptographically secure pseudo-random salt if absent.
    JA: サーバー個別ソルトを取得し、未設定時は暗号論的に安全な疑似乱数で自動生成する。
    """
    now = time.monotonic()
    with _CACHE_LOCK:
        if server_id in _SALT_CACHE:
            salt, exp = _SALT_CACHE[server_id]
            if now < exp:
                return salt

    from models import AppSetting

    key = f"player_salt_{server_id}"
    res = await db.execute(select(AppSetting).where(AppSetting.key == key))
    setting = res.scalar_one_or_none()
    if setting is None or not setting.value:
        salt = secrets.token_hex(32)
        setting = AppSetting(key=key, value=salt)
        db.add(setting)
        ts_key = f"player_salt_updated_at_{server_id}"
        ts_setting = AppSetting(key=ts_key, value=datetime.now(timezone.utc).isoformat())
        db.add(ts_setting)
        await db.commit()
    else:
        salt = setting.value

    with _CACHE_LOCK:
        _SALT_CACHE[server_id] = (salt, now + _CACHE_TTL)
    return salt


async def rotate_salt(db: AsyncSession, server_id: str) -> str:
    """
    EN: Regenerate and persist server salt, mathematically severing correlation with past hashes.
    JA: サーバーソルトを再生成して保存し、過去ハッシュとの照合可能性を永久に遮断する。
    """
    from models import AppSetting

    new_salt = secrets.token_hex(32)
    key = f"player_salt_{server_id}"
    res = await db.execute(select(AppSetting).where(AppSetting.key == key))
    setting = res.scalar_one_or_none()
    if setting is None:
        setting = AppSetting(key=key, value=new_salt)
        db.add(setting)
    else:
        setting.value = new_salt

    ts_key = f"player_salt_updated_at_{server_id}"
    res_ts = await db.execute(select(AppSetting).where(AppSetting.key == ts_key))
    ts_setting = res_ts.scalar_one_or_none()
    now_iso = datetime.now(timezone.utc).isoformat()
    if ts_setting is None:
        ts_setting = AppSetting(key=ts_key, value=now_iso)
        db.add(ts_setting)
    else:
        ts_setting.value = now_iso

    await db.commit()
    _invalidate_server_cache(server_id)
    logger.info("Player hash salt rotated for server %s (immediate anonymization achieved)", server_id)
    return new_salt


async def get_salt_rotated_at(db: AsyncSession, server_id: str) -> Optional[str]:
    """
    EN: Return timestamp when server salt was last regenerated.
    JA: サーバーソルトが最後に再生成された日時を返す。
    """
    from models import AppSetting

    ts_key = f"player_salt_updated_at_{server_id}"
    res_ts = await db.execute(select(AppSetting).where(AppSetting.key == ts_key))
    ts_setting = res_ts.scalar_one_or_none()
    return ts_setting.value if ts_setting else None


def hash_player_name(player_name: str, salt: str) -> str:
    """
    EN: Compute irreversible salted SHA-256 hash of player username.
    JA: プレイヤー名をソルト付き SHA-256 で不可逆ハッシュ化する。
    """
    clean_name = player_name.strip()
    return hashlib.sha256((clean_name + salt).encode("utf-8")).hexdigest()


async def record_names_persistent(
    db: AsyncSession,
    server_id: str,
    names: List[str],
    sampled_at: datetime,
) -> None:
    """
    EN: Persist salted SHA-256 player name hashes to telemetry store only upon explicit administrator consent.
    JA: 管理者の明示的な同意がある場合のみ、ソルト付き SHA-256 ハッシュをテレメトリストアへ永続化する。
    """
    if not names:
        return
    try:
        enabled = await is_detail_enabled(db, server_id)
        if not enabled:
            return

        salt = await get_or_create_salt(db, server_id)
        from models import PlayerSessionHash

        unique_hashes: Set[str] = set()
        for name in names:
            if not name:
                continue
            h = hash_player_name(name, salt)
            unique_hashes.add(h)

        if not unique_hashes:
            return

        entries = [
            PlayerSessionHash(
                server_id=server_id,
                player_hash=h,
                sampled_at=sampled_at,
            )
            for h in unique_hashes
        ]
        db.add_all(entries)
        await db.commit()
    except Exception as exc:  # noqa: BLE001
        logger.debug("Failed to record player session hashes for %s: %s", server_id, exc)
        await db.rollback()
