"""
Settings router - アプリ全体設定（タイムゾーン・言語・Discord Webhook等）の取得・更新
"""
import pytz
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

# 有効な言語コードパターン (ファイルが存在するもの)
_VALID_LANG_RE = __import__("re").compile(r'^[a-zA-Z]{2,3}_[a-zA-Z]{2,3}$')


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
        # タイムゾーンの妥当性チェック
        if key == "timezone":
            if value not in pytz.all_timezones_set:
                raise HTTPException(400, detail=f"Invalid timezone: {value}")
        # 言語コードの妥当性チェック
        if key == "language":
            if not _VALID_LANG_RE.match(str(value)):
                raise HTTPException(400, detail=f"Invalid language code: {value}")
        await _set_setting(db, key, str(value))
    return {"message": "Settings saved"}


@router.get("/timezones")
async def list_timezones(current_user=Depends(get_current_user)):
    """利用可能なタイムゾーン一覧を返す（主要地域優先）"""
    priority = [
        "Asia/Tokyo", "Asia/Seoul", "Asia/Shanghai", "Asia/Singapore",
        "Asia/Taipei", "Asia/Bangkok", "Asia/Jakarta",
        "Europe/London", "Europe/Paris", "Europe/Berlin", "Europe/Moscow",
        "America/New_York", "America/Chicago", "America/Denver", "America/Los_Angeles",
        "America/Sao_Paulo", "Australia/Sydney", "Pacific/Auckland", "UTC",
    ]
    others = sorted(tz for tz in pytz.all_timezones if tz not in priority)
    return {"timezones": priority + others}
