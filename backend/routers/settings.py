# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Application settings router providing global preferences, environment variables, OAuth clients, and timezones.
JA: グローバル設定、環境変数実効値、OAuthクライアント、およびタイムゾーン一覧を提供するアプリケーション設定ルーター。
"""

import re as _re
from datetime import datetime
from typing import Annotated

import pytz

# EN: Reference to runtime application configuration loaded from environment variables.
# JA: 環境変数から読み込まれた実行時設定値への参照。
from core.config import settings as _config

# EN: Helper to encrypt secret settings (e.g. SMTP password, alert webhook URL).
# JA: アラート通知チャネル設定の機密値（SMTPパスワード、汎用Webhook URL等）を暗号化保存するためのヘルパー。
from core.crypto import encrypt_str
from core.dependencies import CurrentUser, DbSession, ReauthDep
from core.security import (
    require_permission,
)
from fastapi import APIRouter, Depends, HTTPException, Request
from models import AppSetting, User
from services import audit_service

# EN: Invalidate runtime configuration cache so background services pick up changed settings immediately.
# JA: 設定保存直後に実行時キャッシュを破棄し、各サービスが即座に最新値を読めるようにする。
from services.app_settings_helper import invalidate_app_settings_cache
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()

_DEFAULTS = {
    "timezone": "Asia/Tokyo",
    "language": "ja_JP",
    "backup_max_count": "10",
    "metrics_interval_seconds": "10",
    "metrics_console_probe_interval_seconds": "60",
    "metrics_player_probe_mode": "auto",
    "auto_restart_on_crash": "true",
    # EN: Alert notification channel settings (empty by default; configured channels become selectable destinations).
    # JA: アラート通知チャネル設定（既定はすべて空。設定されたチャネルのみが通知先として選択可能）。
    "alert_eval_interval_seconds": "30",
    "alert_smtp_host": "",
    "alert_smtp_port": "587",
    "alert_smtp_user": "",
    "alert_smtp_password": "",
    "alert_smtp_from": "",
    "alert_smtp_to": "",
    "alert_smtp_tls": "true",
    "alert_webhook_url": "",
    "alert_discord_template_json": "",
    # EN: Optional JMX metrics endpoint settings restricted to loopback addresses.
    # JA: ループバックアドレスのみに制限された任意の JMX メトリクスエンドポイント設定。
    "metrics_jmx_enabled": "false",
    "metrics_jmx_url": "",
}

# EN: Secret setting keys to encrypt at rest; masked in read responses ("********" when configured, "" when unset).
# JA: 暗号化して保存する秘密設定キー（GETレスポンスでは設定済みの場合 "********"、未設定の場合 "" でマスク返却）。
_SECRET_SETTING_KEYS = {"alert_smtp_password", "alert_webhook_url"}

# EN: Canonical language code validation regex matching routers/i18n.py format ([a-z]{2,3}_[A-Z]{2,4}).
# JA: routers/i18n.py の canonical 形式（[a-z]{2,3}_[A-Z]{2,4}）と整合させた言語コード検証正規表現。
_VALID_LANG_RE = _re.compile(r"^[a-z]{2,3}_[A-Z]{2,4}$")

# EN: Server-side inclusive integer range bounds enforced on numeric application settings.
# JA: 数値系アプリケーション設定に対するサーバー側上下限バリデーション定義。
_NUMERIC_RANGE_RULES: dict[str, tuple[int, int, bool]] = {
    "backup_max_count": (1, 1000, False),
    "metrics_interval_seconds": (5, 3600, False),
    "metrics_console_probe_interval_seconds": (10, 3600, False),
    "alert_eval_interval_seconds": (10, 3600, False),
    "alert_smtp_port": (1, 65535, True),
}
_VALID_PLAYER_PROBE_MODES = frozenset({"auto", "log_only", "console_list"})


async def _get_setting(db: AsyncSession, key: str) -> str:
    """
    EN: Retrieve single setting value by key or fallback to defaults.
    JA: キーで単一設定値を取得し、未設定の場合はデフォルト値を返す。
    """
    result = await db.execute(select(AppSetting).where(AppSetting.key == key))
    row = result.scalar_one_or_none()
    if row:
        return row.value
    return _DEFAULTS.get(key, "")


async def _set_setting(db: AsyncSession, key: str, value: str):
    """
    EN: Upsert single setting key-value pair and commit to database.
    JA: 単一設定のキー・値ペアを挿入または更新してコミットする。
    """
    result = await db.execute(select(AppSetting).where(AppSetting.key == key))
    row = result.scalar_one_or_none()
    if row:
        row.value = value
    else:
        db.add(AppSetting(key=key, value=value))
    await db.commit()


# EN: Route both trailing and non-trailing slash patterns to avoid FastAPI 307 redirects.
# JA: FastAPI の 307 リダイレクトを避けるため、末尾スラッシュの有無双方のパスを直接定義する。
@router.get("")
@router.get("/")
async def get_all_settings(
    *,
    db: DbSession,
    # EN: Require menu.settings.read permission for viewing global settings.
    # JA: 全体設定の閲覧には menu.settings.read 権限を要求する。
    current_user: Annotated[User, Depends(require_permission("menu.settings.read"))],
):
    """
    EN: Return dictionary of all global application settings with secrets masked.
    JA: 秘密値をマスクした全アプリケーション設定の辞書を返す。
    """
    settings_out = {}
    for key, default in _DEFAULTS.items():
        result = await db.execute(select(AppSetting).where(AppSetting.key == key))
        row = result.scalar_one_or_none()
        value = row.value if row else default
        # EN: Mask secret configuration entries to prevent plaintext exposure in API response.
        # JA: APIレスポンスでの平文露出を防ぐため、秘密設定値はマスク表示する。
        if key in _SECRET_SETTING_KEYS:
            value = "********" if value else ""
        settings_out[key] = value
    return settings_out


# EN: Route both trailing and non-trailing slash patterns to avoid FastAPI 307 redirects.
# JA: FastAPI の 307 リダイレクトを避けるため、末尾スラッシュの有無双方のパスを直接定義する。
@router.patch("")
@router.patch("/")
async def update_settings(
    *,
    body: dict,
    request: Request,
    db: DbSession,
    # EN: Require menu.settings.write permission for updating global settings.
    # JA: 全体設定の更新には menu.settings.write 権限を要求する。
    current_user: Annotated[User, Depends(require_permission("menu.settings.write"))],
):
    """
    EN: Validate and persist updated application configuration entries.
    JA: 入力検証を行った上で更新されたアプリケーション設定を永続化する。
    """
    allowed = set(_DEFAULTS.keys())
    for key, value in body.items():
        if key not in allowed:
            # EN: Return structured i18n key for client-side localized message rendering.
            # JA: クライアント側でローカライズ表示できるよう構造化 i18n キーを返却する。
            raise HTTPException(400, detail=f"i18n:api.settings.unknown_key?key={key}")
        if key == "timezone":
            if value not in pytz.all_timezones_set:
                raise HTTPException(400, detail=f"i18n:api.settings.invalid_timezone?key={value}")
        if key == "language":
            if not _VALID_LANG_RE.match(str(value)):
                raise HTTPException(400, detail=f"i18n:api.settings.invalid_language?key={value}")
        if key in _NUMERIC_RANGE_RULES:
            lo, hi, allow_empty = _NUMERIC_RANGE_RULES[key]
            raw_num = str("" if value is None else value).strip()
            if allow_empty and raw_num == "":
                value = ""
            else:
                if isinstance(value, bool) or not _re.fullmatch(r"[+-]?\d+", raw_num):
                    raise HTTPException(
                        400,
                        detail=f"i18n:api.settings.invalid_range?key={key}&min={lo}&max={hi}",
                    )
                parsed_num = int(raw_num)
                if parsed_num < lo or parsed_num > hi:
                    raise HTTPException(
                        400,
                        detail=f"i18n:api.settings.invalid_range?key={key}&min={lo}&max={hi}",
                    )
                value = str(parsed_num)
        if key == "metrics_player_probe_mode":
            mode_val = str(value or "").strip().lower()
            if mode_val not in _VALID_PLAYER_PROBE_MODES:
                raise HTTPException(400, detail="i18n:api.settings.invalid_player_probe_mode")
            value = mode_val
        if key == "metrics_jmx_enabled":
            value = "true" if str(value).strip().lower() in ("true", "1", "yes", "on") else "false"
        if key == "metrics_jmx_url":
            raw_jmx = str(value or "").strip()
            if raw_jmx:
                from urllib.parse import urlparse

                if raw_jmx.startswith("service:jmx:"):
                    idx = raw_jmx.find("//")
                    parsed_jmx = urlparse("jmx:" + raw_jmx[idx:]) if idx != -1 else urlparse("")
                    scheme_ok = True
                elif "://" in raw_jmx:
                    parsed_jmx = urlparse(raw_jmx)
                    scheme_ok = parsed_jmx.scheme.lower() in ("http", "https", "rmi", "jmx")
                else:
                    parsed_jmx = urlparse(f"http://{raw_jmx}")
                    scheme_ok = True
                host_jmx = (parsed_jmx.hostname or "").lower().strip("[]")
                if not scheme_ok or host_jmx not in ("127.0.0.1", "localhost", "::1"):
                    raise HTTPException(422, detail="i18n:settings.invalid_jmx_url")
            value = raw_jmx
        # EN: Encrypt sensitive settings at rest; preserve existing value when receiving mask string ("********").
        # JA: 機密設定は暗号化して保存し、マスク値（"********"）を受信した場合は既存値を保持する。
        if key in _SECRET_SETTING_KEYS:
            if value == "********":
                continue
            # EN: Validate webhook URL against SSRF threats (private IP, non-HTTP scheme, userinfo rejection).
            # JA: Webhook URL を保存前に SSRF 検証（プライベートIP、非HTTPスキーム、userinfoの拒絶）する。
            if key == "alert_webhook_url" and value:
                from services import webhook_guard

                ok, reason = await webhook_guard.validate_webhook_url(str(value))
                if not ok:
                    raise HTTPException(
                        400,
                        detail=f"i18n:api.settings.invalid_webhook_url?reason={reason}",
                    )
            value = encrypt_str(str(value)) if value else ""
        await _set_setting(db, key, str(value))
    # EN: Invalidate runtime configuration cache to apply changes immediately across services.
    # JA: 保存した設定を実行時参照側へ即時反映させるためキャッシュを破棄する。
    invalidate_app_settings_cache()
    audit_service.record(
        db,
        audit_service.AuditAction.SETTINGS_UPDATE,
        actor=current_user,
        target="app_settings",
        detail={"keys": sorted(str(k) for k in body.keys())},
        request=request,
    )
    await db.commit()
    # EN: Return localized success message identifier.
    # JA: ローカライズ成功メッセージ識別子を返却する。
    return {"message": "i18n:api.settings.saved"}


# ── OAuth Client Settings (Encrypted Storage) ───────────────────────────
# EN: Securely store self-hosted OAuth client ID and encrypted client secret in database.
# JA: セルフホスト型 OAuth クライアント ID および暗号化シークレットを安全にデータベースへ保管する。


@router.get("/oauth-clients")
async def list_oauth_clients(
    *,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("menu.settings.read"))],
):
    """
    EN: List registered OAuth client providers without sensitive client secret values.
    JA: client_secret 本体を含まない登録済み OAuth クライアント一覧を返す。
    """
    from services import oauth_client_store

    return {"clients": await oauth_client_store.list_clients(db)}


@router.post("/oauth-clients")
async def upsert_oauth_client(
    *,
    body: dict,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("menu.settings.write"))],
    _: ReauthDep,  # 高危険操作: 再認証必須
):
    """
    EN: Register or update OAuth client credentials with encrypted storage at rest.
    JA: OAuth クライアント（client_id / client_secret）を暗号化保存して登録・更新する。
    """
    from services import oauth_client_store

    provider = str(body.get("provider") or "")
    client_id = str(body.get("client_id") or "").strip()
    client_secret = str(body.get("client_secret") or "")
    if provider not in oauth_client_store.OAUTH_PROVIDERS:
        raise HTTPException(400, detail="i18n:api.oauth.invalid_provider")
    if not client_id:
        raise HTTPException(400, detail="i18n:api.oauth.client_id_required")
    await oauth_client_store.upsert_client(db, provider, client_id, client_secret)
    audit_service.record(
        db,
        "settings.oauth_client.upsert",
        actor=current_user,
        target=provider,
        detail={"provider": provider},
        request=request,
    )
    await db.commit()
    return {"message": "i18n:api.oauth.client_saved"}


@router.delete("/oauth-clients/{provider}")
async def delete_oauth_client(
    *,
    provider: str,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("menu.settings.write"))],
    _: ReauthDep,  # 高危険操作: 再認証必須
):
    """
    EN: Delete registered OAuth client provider configuration from database.
    JA: 登録済み OAuth クライアント設定をデータベースから削除する。
    """
    from services import oauth_client_store

    if provider not in oauth_client_store.OAUTH_PROVIDERS:
        raise HTTPException(400, detail="i18n:api.oauth.invalid_provider")
    await oauth_client_store.delete_client(db, provider)
    audit_service.record(
        db,
        "settings.oauth_client.delete",
        actor=current_user,
        target=provider,
        detail={"provider": provider},
        request=request,
    )
    await db.commit()
    return {"message": "i18n:api.oauth.client_deleted"}


# ── Environment Variable Settings API ─────────────────────────────────
# EN: Provide masked effective values from environment settings for administrative visibility.
# JA: 管理画面表示向けに環境変数設定の実効値（機密値はマスク済み）を提供する。

# EN: Permitted environment variable keys and sensitivity flag for masking.
# JA: 公開を許可する環境変数キーとマスキング要否フラグの定義リスト。
_ENV_PUBLIC_KEYS: list[tuple[str, bool]] = [
    ("APP_PORT", False),
    ("SFTP_PORT", False),
    ("CURSEFORGE_API_KEY", True),
    ("DISCORD_BOT_TOKEN", True),
]


def _mask_secret(value: str) -> str:
    """
    EN: Mask secret string showing only the last 4 characters for safe display.
    JA: 安全な表示のため末尾4文字のみ残して機密文字列をマスクする。
    """
    if not value:
        return ""
    if len(value) <= 4:
        return "****"
    return "******" + value[-4:]


@router.get("/env")
async def get_env_settings(
    *,
    current_user: Annotated[User, Depends(require_permission("menu.settings.read"))],
):
    """
    EN: Return list of effective environment settings with sensitive values safely masked.
    JA: 機密値をマスクした上で、環境変数から読み込まれた実効設定値一覧を返す。
    """
    env = []
    for key, is_secret in _ENV_PUBLIC_KEYS:
        raw = getattr(_config, key, "")
        value = "" if raw is None else str(raw)
        is_set = bool(value)
        env.append(
            {
                "key": key,
                "value": _mask_secret(value) if is_secret else value,
                "is_set": is_set,
                "masked": is_secret,
            }
        )
    return {"env": env}


# ── Timezone List Generation Logic ────────────────────────────────────


def _make_offset_label(iana: str) -> tuple[int, str]:
    """
    EN: Calculate current UTC offset in minutes and human-readable label for IANA timezone.
    JA: IANA タイムゾーン名から現在の UTC オフセット（分）と表示ラベルを生成する。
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
    except Exception:  # noqa: BLE001
        return 0, f"{iana} (UTC)"


def _build_timezone_list() -> list[dict]:
    """
    EN: Build structured list of valid IANA timezones ordered by priority and UTC offset.
    JA: 優先タイムゾーンおよび UTC オフセット順に整列された IANA タイムゾーン一覧を構築する。
    """
    # EN: Priority IANA timezones placed at the top of the list.
    # JA: 一覧の先頭に優先配置する主要 IANA タイムゾーン。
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
        "Etc/GMT",  # Etc/GMT+8 等（符号が逆なので混乱を招く）
        "US/",  # US/Eastern → America/New_York で代替
        "Canada/",  # Canada/Eastern → America/Toronto で代替
        "Brazil/",  # Brazil/East → America/Sao_Paulo で代替
        "Mexico/",
        "Chile/",
        "Cuba",
        "Egypt",
        "Eire",
        "GB",
        "GMT+",  # GMT+0 等
        "GMT-",
        "Hongkong",
        "Iceland",
        "Iran",
        "Israel",
        "Jamaica",
        "Japan",  # Asia/Tokyo で代替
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
        "Singapore",  # Asia/Singapore で代替
        "Turkey",
        "UCT",
        "Universal",
        "W-SU",
        "Zulu",
    )

    def _is_valid(iana: str) -> bool:
        """
        EN: Check whether timezone identifier follows standard Region/City format.
        JA: タイムゾーン識別子が標準的な Region/City 形式に合致するか判定する。
        """
        # EN: Allow explicit UTC / Etc/UTC identifiers.
        # JA: 明示的な UTC / Etc/UTC 識別子は許可する。
        if iana == "UTC" or iana == "Etc/UTC":
            return True
        # EN: Filter out legacy or deprecated timezone prefixes.
        # JA: 非推奨または古いプレフィックスを除外する。
        for prefix in EXCLUDE_PREFIXES:
            if iana.startswith(prefix) or iana == prefix.rstrip("/"):
                return False
        # EN: Require standard Region/City format containing forward slash.
        # JA: スラッシュを含む標準的な Region/City 形式を要求する。
        if "/" not in iana:
            return False
        return True

    # EN: Add prioritized timezones at the beginning of the list.
    # JA: 優先タイムゾーンを一覧の先頭に確定配置する。
    seen: set[str] = set()
    result_priority: list[dict] = []
    for iana in PRIORITY:
        if iana in pytz.all_timezones_set and iana not in seen:
            offset_min, label = _make_offset_label(iana)
            result_priority.append(
                {
                    "iana": iana,
                    "label": label,
                    "offset_minutes": offset_min,
                }
            )
            seen.add(iana)

    # EN: Append remaining validated IANA timezones.
    # JA: 優先外の有効な IANA タイムゾーンを追加する。
    rest: list[dict] = []
    for iana in sorted(pytz.all_timezones):
        if iana in seen:
            continue
        if not _is_valid(iana):
            continue
        offset_min, label = _make_offset_label(iana)
        rest.append(
            {
                "iana": iana,
                "label": label,
                "offset_minutes": offset_min,
            }
        )
        seen.add(iana)

    # EN: Sort remaining timezones by UTC offset, then alphabetically by name.
    # JA: 優先外タイムゾーンを UTC オフセット順、次いでアルファベット順にソートする。
    rest.sort(key=lambda x: (x["offset_minutes"], x["iana"]))

    return result_priority + rest


@router.get("/timezones")
async def list_timezones(*, current_user: CurrentUser):
    """
    EN: Return list of all supported timezones with display labels and UTC offsets.
    JA: 表示ラベルと UTC オフセットを含む利用可能なタイムゾーン一覧を返す。
    """
    return {"timezones": _build_timezone_list()}
