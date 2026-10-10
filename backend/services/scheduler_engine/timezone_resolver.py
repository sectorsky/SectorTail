"""
タイムゾーン解決の共通ヘルパー (Termux / Android 対応)。

背景:
  Android (Termux) にはシステムの IANA tz database (/usr/share/zoneinfo) が
  存在せず、Termux 版 Python は `tzdata` パッケージも同梱しない。
  そのため `zoneinfo.ZoneInfo("Asia/Tokyo")` が
  ZoneInfoNotFoundError を投げ、tzlocal / APScheduler 経由で
  バックエンドの起動自体が失敗していた
  (ModuleNotFoundError: No module named 'tzdata' → ZoneInfoNotFoundError)。

方針 (3段フォールバック):
  1. zoneinfo (OS の tzdata / pip の tzdata パッケージ)
  2. pytz (本プロジェクトが既に依存しており、tzdata を内蔵しているため
     Termux でも確実に動作する)
  3. datetime.timezone.utc (最終手段。絶対に起動を失敗させない)

  ※ pytz タイムゾーンを APScheduler にそのまま渡しても、
    APScheduler 3.x は tzinfo 全般を受け付けるため正常に動作する。
    (pytz は utcoffset()/dst() ベースの実装を持つ tzinfo であり、
     localize() 済み datetime の算術は APScheduler 内部で問題にならない)

互換性:
  Windows / Ubuntu では従来どおり zoneinfo が最初に解決されるため、
  既存の挙動は一切変わらない。pytz / UTC へのフォールバックは
  zoneinfo 利用不可の環境 (= 現状 Termux のみ) でのみ発動する。
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# 1. zoneinfo (標準ライブラリ)。OS tzdata か pip tzdata が必要。
# ---------------------------------------------------------------------------
try:
    from zoneinfo import ZoneInfo  # Python 3.9+
except Exception:  # pragma: no cover - Python < 3.9  # noqa: BLE001
    ZoneInfo = None  # type: ignore[assignment]

# ---------------------------------------------------------------------------
# 2. pytz。tzdata を内蔵しており Termux / Android でも確実に解決できる。
#    requirements.txt / requirements-termux.txt の両方で既に依存している。
# ---------------------------------------------------------------------------
try:
    import pytz
except Exception:  # pragma: no cover - pytz 未インストール時の最終防衛  # noqa: BLE001
    pytz = None  # type: ignore[assignment]


def _is_pytz_tz(tz: Any) -> bool:
    """pytz タイムゾーンかどうかを判定する。

    pytz には有名な罠があり、naive datetime に対して
    ``dt.replace(tzinfo=pytz_tz)`` とすると LMT (地方平均時、例: +09:19)
    という誤ったオフセットになる。正しくは ``tz.localize(dt)`` を使う。
    この判定で「localize が必要な tz」かを区別する。
    """
    return pytz is not None and hasattr(tz, "localize") and not isinstance(tz, timezone)


def resolve_tz(tz_name: Optional[str]) -> Any:
    """IANA タイムゾーン名から tzinfo を解決する。

    - 正常系: zoneinfo.ZoneInfo(tz_name) を返す (Windows / Ubuntu 従来挙動)
    - zoneinfo が使えない / tzdata が無い環境 (Termux): pytz.timezone を返す
    - 名称が不正・両方失敗: UTC を返す (例外は絶対に投げない)

    注意:
        戻り値が pytz タイムゾーンの場合、naive datetime への適用は
        ``localize_tz(dt, tz)`` / ``datetime.now(tz)`` / ``astimezone(tz)``
        経由で行うこと (``replace(tzinfo=...)`` は LMT バグで誤オフセット)。

    Args:
        tz_name: "Asia/Tokyo" 等の IANA 名。None / 空文字は UTC 扱い。
    """
    if not tz_name:
        return timezone.utc

    if ZoneInfo is not None:
        try:
            return ZoneInfo(tz_name)
        except Exception:  # noqa: BLE001
            # tzdata 欠落 (Termux) や不正名。pytz へフォールバック。
            pass

    if pytz is not None:
        try:
            return pytz.timezone(tz_name)
        except Exception:  # noqa: BLE001
            logger.warning(
                "Unknown/unresolvable timezone %r (no system tzdata and pytz failed); falling back to UTC",
                tz_name,
            )
    else:  # pragma: no cover
        logger.warning("pytz is unavailable; falling back to UTC for timezone %r", tz_name)

    return timezone.utc


def localize_tz(dt: datetime, tz: Any) -> datetime:
    """naive datetime dt を tz の aware datetime にする (pytz 安全版)。

    pytz の LMT バグを避けるため、pytz 型には localize() を、
    それ以外 (zoneinfo / UTC) には従来どおり replace(tzinfo=...) を使う。
    """
    if _is_pytz_tz(tz):
        return tz.localize(dt)
    return dt.replace(tzinfo=tz)


def now_in_tz(tz_name: Optional[str]) -> datetime:
    """指定タイムゾーンでの現在時刻 (aware datetime) を返す。

    datetime.now(tz) は pytz でも正しいオフセットで返る (pytz が
    utcoffset() を正しく実装しているため)。replace とは経路が異なる。
    """
    return datetime.now(resolve_tz(tz_name))
