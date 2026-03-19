"""
Settings router - アプリ全体設定（タイムゾーン・言語・Discord Webhook等）の取得・更新

[TZ FIX] タイムゾーン一覧 API の改善:
  - 旧来の略称タイムゾーン (Japan, US/Eastern など) を IANA 形式に統一
  - UTCオフセット計算して "(UTC+9)" 形式の表示名を付与
  - 重複エイリアス (Japan vs Asia/Tokyo 等) を除去
  - 検索しやすいよう { iana: str, label: str, offset_minutes: int } 形式で返す
"""
import pytz
import re as _re
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database import get_db
from models import AppSetting
from core.security import require_admin, get_current_user

router = APIRouter()

_DEFAULTS = {
    "timezone": "Asia/Tokyo",
    "language": "ja_JP",
    "discord_webhook_url": "",
    "backup_max_count": "10",
    "metrics_interval_seconds": "10",
    "auto_restart_on_crash": "true",
}

_VALID_LANG_RE = _re.compile(r'^[a-zA-Z]{2,3}_[a-zA-Z]{2,3}$')


async def _get_setting(db: AsyncSession, key: str) -> str:
    result = await db.execute(select(AppSetting).where(AppSetting.key == key))
    row = result.scalar_one_or_none()
    if row:
        return row.value
    return _DEFAULTS.get(key, "")


async def _set_setting(db: AsyncSession, key: str, value: str):
    result = await db.execute(select(AppSetting).where(AppSetting.key == key))
    row = result.scalar_one_or_none()
    if row:
        row.value = value
    else:
        db.add(AppSetting(key=key, value=value))
    await db.commit()


@router.get("/")
async def get_all_settings(
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """全設定値を返す"""
    settings_out = {}
    for key, default in _DEFAULTS.items():
        result = await db.execute(select(AppSetting).where(AppSetting.key == key))
        row = result.scalar_one_or_none()
        settings_out[key] = row.value if row else default
    return settings_out


@router.patch("/")
async def update_settings(
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    """設定値を更新する"""
    allowed = set(_DEFAULTS.keys())
    for key, value in body.items():
        if key not in allowed:
            raise HTTPException(400, detail=f"Unknown setting key: {key}")
        if key == "timezone":
            if value not in pytz.all_timezones_set:
                raise HTTPException(400, detail=f"Invalid timezone: {value}")
        if key == "language":
            if not _VALID_LANG_RE.match(str(value)):
                raise HTTPException(400, detail=f"Invalid language code: {value}")
        await _set_setting(db, key, str(value))
    return {"message": "Settings saved"}


# ── タイムゾーン一覧生成ロジック ───────────────────────────────────

def _make_offset_label(iana: str) -> tuple[int, str]:
    """
    IANA タイムゾーン名から現在の UTC オフセット（分）と表示ラベルを生成する。
    夏時間（DST）は現在時刻のオフセットを使う。

    Returns: (offset_minutes, label)
    e.g. ("Asia/Tokyo", 540, "Asia/Tokyo (UTC+9:00)")
    """
    try:
        tz = pytz.timezone(iana)
        now = datetime.now(tz)
        offset = now.utcoffset()
        total_minutes = int(offset.total_seconds() / 60)
        sign = "+" if total_minutes >= 0 else "-"
        abs_minutes = abs(total_minutes)
        hh = abs_minutes // 60
        mm = abs_minutes % 60
        if mm == 0:
            offset_str = f"UTC{sign}{hh}"
        else:
            offset_str = f"UTC{sign}{hh}:{mm:02d}"
        label = f"{iana} ({offset_str})"
        return total_minutes, label
    except Exception:
        return 0, f"{iana} (UTC)"


def _build_timezone_list() -> list[dict]:
    """
    IANA タイムゾーン一覧を構築する。

    - 旧来の略称（Japan, US/Eastern, Etc/GMT+8 等）や重複エイリアスを除外
    - Region/City 形式の IANA 名のみを残す
    - UTC オフセットでソート（同オフセット内はアルファベット順）
    - 主要タイムゾーンを先頭に固定

    Returns list of { iana, label, offset_minutes }
    """
    # 優先表示（先頭固定）する主要 IANA タイムゾーン
    PRIORITY = [
        "Asia/Tokyo",
        "Asia/Seoul",
        "Asia/Shanghai",
        "Asia/Hong_Kong",
        "Asia/Singapore",
        "Asia/Taipei",
        "Asia/Bangkok",
        "Asia/Jakarta",
        "Asia/Kolkata",
        "Asia/Dubai",
        "Asia/Karachi",
        "Asia/Dhaka",
        "Asia/Yangon",
        "Asia/Kathmandu",
        "Asia/Colombo",
        "Asia/Kabul",
        "Asia/Tehran",
        "Asia/Baku",
        "Asia/Yerevan",
        "Asia/Tbilisi",
        "Asia/Almaty",
        "Asia/Tashkent",
        "Asia/Bishkek",
        "Asia/Novosibirsk",
        "Asia/Krasnoyarsk",
        "Asia/Irkutsk",
        "Asia/Yakutsk",
        "Asia/Vladivostok",
        "Asia/Magadan",
        "Asia/Kamchatka",
        "Europe/London",
        "Europe/Dublin",
        "Europe/Lisbon",
        "Europe/Paris",
        "Europe/Berlin",
        "Europe/Amsterdam",
        "Europe/Brussels",
        "Europe/Madrid",
        "Europe/Rome",
        "Europe/Vienna",
        "Europe/Zurich",
        "Europe/Prague",
        "Europe/Warsaw",
        "Europe/Budapest",
        "Europe/Bucharest",
        "Europe/Helsinki",
        "Europe/Kiev",
        "Europe/Riga",
        "Europe/Tallinn",
        "Europe/Vilnius",
        "Europe/Sofia",
        "Europe/Athens",
        "Europe/Istanbul",
        "Europe/Moscow",
        "Europe/Samara",
        "Europe/Yekaterinburg",
        "Africa/Cairo",
        "Africa/Johannesburg",
        "Africa/Lagos",
        "Africa/Nairobi",
        "Africa/Casablanca",
        "Africa/Abidjan",
        "America/New_York",
        "America/Detroit",
        "America/Chicago",
        "America/Denver",
        "America/Phoenix",
        "America/Los_Angeles",
        "America/Anchorage",
        "America/Adak",
        "America/Honolulu",
        "America/Toronto",
        "America/Vancouver",
        "America/Edmonton",
        "America/Winnipeg",
        "America/Halifax",
        "America/St_Johns",
        "America/Mexico_City",
        "America/Monterrey",
        "America/Bogota",
        "America/Lima",
        "America/Caracas",
        "America/Santiago",
        "America/Buenos_Aires",
        "America/Sao_Paulo",
        "America/Fortaleza",
        "America/Manaus",
        "America/Montevideo",
        "America/Asuncion",
        "America/La_Paz",
        "America/Guayaquil",
        "Pacific/Auckland",
        "Pacific/Fiji",
        "Pacific/Guam",
        "Pacific/Port_Moresby",
        "Pacific/Honolulu",
        "Pacific/Tahiti",
        "Pacific/Apia",
        "Pacific/Tongatapu",
        "Australia/Sydney",
        "Australia/Melbourne",
        "Australia/Brisbane",
        "Australia/Perth",
        "Australia/Adelaide",
        "Australia/Darwin",
        "UTC",
    ]

    # 除外パターン: 略称・旧形式・Etc/GMT系（Etc/UTC は除く）
    EXCLUDE_PREFIXES = (
        "Etc/GMT",       # Etc/GMT+8 等（符号が逆なので混乱を招く）
        "US/",           # US/Eastern → America/New_York で代替
        "Canada/",       # Canada/Eastern → America/Toronto で代替
        "Brazil/",       # Brazil/East → America/Sao_Paulo で代替
        "Mexico/",
        "Chile/",
        "Cuba",
        "Egypt",
        "Eire",
        "GB",
        "GMT+",          # GMT+0 等
        "GMT-",
        "Hongkong",
        "Iceland",
        "Iran",
        "Israel",
        "Jamaica",
        "Japan",         # Asia/Tokyo で代替
        "Kwajalein",
        "Libya",
        "Mideast/",
        "Navajo",
        "NZ",
        "Poland",
        "Portugal",
        "PRC",
        "ROC",
        "ROK",
        "Singapore",     # Asia/Singapore で代替
        "Turkey",
        "UCT",
        "Universal",
        "W-SU",
        "Zulu",
    )

    def _is_valid(iana: str) -> bool:
        """IANA 名が有効な Region/City 形式かチェック"""
        # Etc/UTC は許可
        if iana == "UTC" or iana == "Etc/UTC":
            return True
        # 除外リストチェック
        for prefix in EXCLUDE_PREFIXES:
            if iana.startswith(prefix) or iana == prefix.rstrip("/"):
                return False
        # Region/City 形式を要求（スラッシュ必須）
        if "/" not in iana:
            return False
        return True

    # PRIORITY リストにある IANA 名を先頭として確定
    seen: set[str] = set()
    result_priority: list[dict] = []
    for iana in PRIORITY:
        if iana in pytz.all_timezones_set and iana not in seen:
            offset_min, label = _make_offset_label(iana)
            result_priority.append({
                "iana": iana,
                "label": label,
                "offset_minutes": offset_min,
            })
            seen.add(iana)

    # PRIORITY 以外の IANA タイムゾーンを追加
    rest: list[dict] = []
    for iana in sorted(pytz.all_timezones):
        if iana in seen:
            continue
        if not _is_valid(iana):
            continue
        offset_min, label = _make_offset_label(iana)
        rest.append({
            "iana": iana,
            "label": label,
            "offset_minutes": offset_min,
        })
        seen.add(iana)

    # PRIORITY 以外はオフセット → アルファベット順でソート
    rest.sort(key=lambda x: (x["offset_minutes"], x["iana"]))

    return result_priority + rest


@router.get("/timezones")
async def list_timezones(current_user=Depends(get_current_user)):
    """
    利用可能なタイムゾーン一覧を返す。

    Response format:
    {
      "timezones": [
        { "iana": "Asia/Tokyo", "label": "Asia/Tokyo (UTC+9)", "offset_minutes": 540 },
        ...
      ]
    }

    旧 API との後方互換のため "timezones" キーに配列を格納。
    フロントエンドは label フィールドを表示テキストとして使用。
    """
    return {"timezones": _build_timezone_list()}
