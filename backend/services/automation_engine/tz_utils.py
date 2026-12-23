# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Timezone resolution utilities mapping application settings and task overrides to tzinfo objects.
JA: アプリケーション全体設定およびタスク個別指定からtzinfoオブジェクトを解決するユーティリティ。
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Optional

# EN: Centralize timezone lookup in timezone_resolver so Termux (lacking system tzdata) falls back via pytz to UTC
#     while Windows/Linux resolve standard zoneinfo cleanly.
# JA: 共通 timezone_resolver を用いて zoneinfo → pytz → UTC の順でタイムゾーンを解決し、OS 間の互換性を確保する。
from services.automation_engine.timezone_resolver import (
    localize_tz,
    now_in_tz,
    resolve_tz,
)

logger = logging.getLogger(__name__)

DEFAULT_TIMEZONE = "Asia/Tokyo"


async def get_app_timezone(db: Any) -> str:
    """
    EN: Read configured timezone name from application settings with safe default fallback.
    JA: アプリケーション設定からタイムゾーン文字列を取得し未設定時は安全な既定値を返す。
    """
    if db is None:
        return DEFAULT_TIMEZONE
    try:
        from models import AppSetting
        from sqlalchemy import select

        result = await db.execute(select(AppSetting).where(AppSetting.key == "timezone"))
        row = result.scalar_one_or_none()
        if row and row.value:
            return str(row.value)
    except Exception as exc:  # noqa: BLE001
        logger.warning("failed to load timezone setting: %s", exc)
    return DEFAULT_TIMEZONE


def resolve_zoneinfo(tz_name: str) -> Any:
    """
    EN: Resolve string timezone identifier into tzinfo object, falling back to UTC on failure.
    JA: タイムゾーン識別子文字列からtzinfoオブジェクトを解決し、解決失敗時はUTCを返す。
    """
    return resolve_tz(tz_name)


def now_in(tz_name: str) -> datetime:
    """指定 tz 上の現在時刻 (aware datetime) を返す。"""
    return now_in_tz(tz_name)


def parse_local_datetime(value: str, tz_name: str) -> Optional[datetime]:
    """ローカル日時 (タイムゾーン非含) として渡された ISO8601 文字列を、
    tz_name で aware datetime に変換して返す。

    - 末尾 'Z' / オフセット付きの ISO8601 もそのまま受け取る (その場合は
      タイムゾーンを尊重する)
    - 解析失敗時は None
    """
    if not value:
        return None
    try:
        s = str(value).strip().replace("Z", "+00:00")
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            # EN: Attach timezone via localize_tz to prevent LMT offset errors (+09:19) when pytz handles the fallback.
            # JA: pytz フォールバック時の LMT 誤オフセットを防ぐため localize_tz() を経由してタイムゾーンを付与する。
            dt = localize_tz(dt, resolve_zoneinfo(tz_name))
        return dt
    except Exception:  # noqa: BLE001
        return None


async def resolve_task_timezone(db: Any, task_tz: Optional[str]) -> str:
    """
    EN: Resolve effective timezone prioritizing task-specific override over global setting.
    JA: タスク個別の上書き設定を最優先としてグローバル設定から有効タイムゾーンを解決する。
    """
    cand = (task_tz or "").strip()
    if cand:
        # 不正な名称が混入してもクラッシュさせず、解決可能なものなら採用。
        if resolve_zoneinfo(cand) is not timezone.utc or cand.upper() == "UTC":
            return cand
        # 不正なら全体設定にフォールバック
    return await get_app_timezone(db)
