"""
スケジューラ「タスク」タブ拡張 第2回 — タイムゾーン解決ユーティリティ。

責務:
  - 「全体設定 (AppSetting.timezone)」を取得する共通関数を提供
  - wait タスク等で「タスク側に明示指定があればそれを使い、無ければ全体設定」
    という解決規則を一元化する
  - ZoneInfo (Python 3.9+) 経由でタイムゾーン解釈を行う
  - 既存の backup_runtime._get_app_timezone と挙動を揃え、二重実装を避ける

注意:
  本ユーティリティはあくまで読み取り。タイムゾーン設定の編集は
  routers/settings.py に従い AppSetting テーブル経由で行う。
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Optional

try:
    from zoneinfo import ZoneInfo  # Python 3.9+
except Exception:  # pragma: no cover
    ZoneInfo = None  # type: ignore

logger = logging.getLogger(__name__)

DEFAULT_TIMEZONE = "Asia/Tokyo"


async def get_app_timezone(db: Any) -> str:
    """AppSetting.timezone を読む。失敗時は DEFAULT_TIMEZONE。

    既存の backup_runtime._get_app_timezone と挙動を揃える。
    """
    if db is None:
        return DEFAULT_TIMEZONE
    try:
        from sqlalchemy import select
        from models import AppSetting

        result = await db.execute(
            select(AppSetting).where(AppSetting.key == "timezone")
        )
        row = result.scalar_one_or_none()
        if row and row.value:
            return str(row.value)
    except Exception as exc:  # noqa: BLE001
        logger.warning("failed to load timezone setting: %s", exc)
    return DEFAULT_TIMEZONE


def resolve_zoneinfo(tz_name: str) -> Any:
    """tz 名称から ZoneInfo を生成。失敗時は UTC を返す。"""
    if not tz_name or ZoneInfo is None:
        return timezone.utc
    try:
        return ZoneInfo(tz_name)
    except Exception:
        return timezone.utc


def now_in(tz_name: str) -> datetime:
    """指定 tz 上の現在時刻 (aware datetime) を返す。"""
    return datetime.now(resolve_zoneinfo(tz_name))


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
            tz = resolve_zoneinfo(tz_name)
            dt = dt.replace(tzinfo=tz)
        return dt
    except Exception:
        return None


async def resolve_task_timezone(db: Any, task_tz: Optional[str]) -> str:
    """タスク側に tz 指定があればそれを使い、無ければ全体設定。"""
    cand = (task_tz or "").strip()
    if cand:
        # 不正な名称が混入してもクラッシュさせず、解決可能なものなら採用。
        if resolve_zoneinfo(cand) is not timezone.utc or cand.upper() == "UTC":
            return cand
        # 不正なら全体設定にフォールバック
    return await get_app_timezone(db)
