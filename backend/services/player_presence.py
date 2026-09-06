"""
[第3回追加: 改修1] プレイヤー名スナップショットの保持と集計補助。
[第3回追加 / 第8回拡張: 監査 F-17/F-42] プレイヤー在席スナップショットおよび
プライバシー配慮型セッションハッシュ永続化サービス。

設計方針 (第6回方針と矛盾しない最小限設計):
  - プレイヤー名は「在席状況の算出」のみに使い、永続化しない (メモリ内のみ)。
  - ユニークユーザー数・初回/再訪は「識別子を保存しない」方針のため本フェーズでは
    永続化しない。保存する場合の同意・保持・匿名化方針は改修レポート §2 改修1 を参照。
  - ここでは「直近 N サンプルで在席したプレイヤー名の集合」のみを
    サーバー単位でオンメモリ保持し、ユニーク数の概算に利用する。
設計方針:
  - プレイヤー名平文は絶対に DB / ログに保存しない (メモリ内一時スナップショットのみ)。
  - 管理者が「プレイヤー分析の詳細収集」を明示的に有効化した場合のみ、
    暗号論的疑似乱数によるサーバー別ソルト付き SHA-256 ハッシュを
    player_session_hashes テーブルへ保存する。
  - 管理者が「ソルト再生成」を実行すると新しいソルトが即時生成され、
    過去データはプレイヤー名との照合が数学的に永久遮断され、即時完全匿名化される。
  - 保持期限 (metrics_retention_days) 超過分は日次ジョブで自動削除される。
  - Windows / Ubuntu / Termux 完全互換 (Python 標準ライブラリ hashlib, secrets のみ使用)。
"""
from __future__ import annotations

import hashlib
import logging
import secrets
import threading
import time
from collections import OrderedDict
from typing import Dict, List, Set
from datetime import datetime, timezone
from typing import Dict, List, Optional, Set, Tuple

from sqlalchemy import delete, select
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
    """在席プレイヤー名を記録する (メモリ内のみ・永続化しない)。"""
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
    """直近スナップショットで在席が確認できたユニークプレイヤー数の概算。"""
    with _LOCK:
        return len(_SEEN.get(server_id, {}))


def reset(server_id: str) -> None:
    with _LOCK:
        _SEEN.pop(server_id, None)
    with _CACHE_LOCK:
        _ENABLED_CACHE.pop(server_id, None)
        _SALT_CACHE.pop(server_id, None)


# ──────────────────────────────────────────────────────────────
# [F-17/F-42] プライバシー配慮型ソルト管理 & ハッシュ永続化
# ──────────────────────────────────────────────────────────────

def _invalidate_server_cache(server_id: str) -> None:
    with _CACHE_LOCK:
        _ENABLED_CACHE.pop(server_id, None)
        _SALT_CACHE.pop(server_id, None)


async def is_detail_enabled(db: AsyncSession, server_id: str) -> bool:
    """管理者がプレイヤー分析の詳細収集を有効化しているかを判定する (デフォルト: False)。"""
    now = time.monotonic()
    with _CACHE_LOCK:
        if server_id in _ENABLED_CACHE:
            val, exp = _ENABLED_CACHE[server_id]
            if now < exp:
                return val

    from models import AppSetting
    key = f"player_detail_analysis_enabled_{server_id}"
    res = await db.execute(select(AppSetting).where(AppSetting.key == key))
    setting = res.scalar_one_or_none()
    enabled = bool(setting and setting.value.lower() in ("true", "1", "yes"))

    with _CACHE_LOCK:
        _ENABLED_CACHE[server_id] = (enabled, now + _CACHE_TTL)
    return enabled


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
    """サーバー別ソルトを取得する (未設定時は暗号論的疑似乱数で自動生成)。"""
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
    """ソルトを再生成して保存する。過去ハッシュとの照合が数学的に永久遮断される。"""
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
    """ソルトの最終更新 (再生成) 時刻を返す。"""
    from models import AppSetting
    ts_key = f"player_salt_updated_at_{server_id}"
    res_ts = await db.execute(select(AppSetting).where(AppSetting.key == ts_key))
    ts_setting = res_ts.scalar_one_or_none()
    return ts_setting.value if ts_setting else None


def hash_player_name(player_name: str, salt: str) -> str:
    """プレイヤー名をソルト付き SHA-256 で不可逆ハッシュ化する。"""
    clean_name = player_name.strip()
    return hashlib.sha256((clean_name + salt).encode("utf-8")).hexdigest()


async def record_names_persistent(
    db: AsyncSession,
    server_id: str,
    names: List[str],
    sampled_at: datetime,
) -> None:
    """管理者の同意がある場合のみ、ソルト付き SHA-256 ハッシュを保存する。

    同意が無効な場合は一切の DB 保存を行わない。平文はメモリ一時参照後に破棄される。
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
