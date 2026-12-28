# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Application settings router providing global preferences, environment variables, OAuth clients, and timezones.
JA: グローバル設定、環境変数実効値、OAuthクライアント、およびタイムゾーン一覧を提供するアプリケーション設定ルーター。
"""

import re as _re
from datetime import datetime
from typing import Annotated, Any

import pytz

# EN: Reference to runtime application configuration loaded from environment variables.
# JA: 環境変数から読み込まれた実行時設定値への参照。
from core.config import NAMES_FROM_ENV
from core.config import settings as _config

# EN: Helper to encrypt secret settings (e.g. SMTP password, alert webhook URL).
# JA: アラート通知チャネル設定の機密値（SMTPパスワード、汎用Webhook URL等）を暗号化保存するためのヘルパー。
from core.crypto import encrypt_str
from core.dependencies import CurrentUser, DbSession, ReauthDep
from core.security import (
    require_admin,
    require_permission,
    require_reauth,
)
from core.setting_registry import APP_SETTINGS, ENV_ONLY_SETTINGS, SPEC_BY_KEY, SPEC_BY_NAME, AppSettingSpec
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from models import AppSetting, User
from pydantic import BaseModel, Field
from services import audit_service, runtime_settings

# EN: Invalidate runtime configuration cache so background services pick up changed settings immediately.
# JA: 設定保存直後に実行時キャッシュを破棄し、各サービスが即座に最新値を読めるようにする。
from services.app_settings_helper import invalidate_app_settings_cache
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()

_DEFAULTS = {
    "timezone": "Asia/Tokyo",
    "language": "ja_JP",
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

# EN: Settings with a counterpart in .env that this API has always offered as well.
# JA: .env にも対応する項目があり、以前からこの API でも扱っている設定。
_ENV_BACKED_KEYS = ("backup_max_count", "metrics_interval_seconds")

# EN: Secret setting keys to encrypt at rest; masked in read responses ("********" when configured, "" when unset).
# JA: 暗号化して保存する秘密設定キー（GETレスポンスでは設定済みの場合 "********"、未設定の場合 "" でマスク返却）。
_SECRET_SETTING_KEYS = {"alert_smtp_password", "alert_webhook_url"}

# EN: Canonical language code validation regex matching routers/i18n.py format ([a-z]{2,3}_[A-Z]{2,4}).
# JA: routers/i18n.py の canonical 形式（[a-z]{2,3}_[A-Z]{2,4}）と整合させた言語コード検証正規表現。
_VALID_LANG_RE = _re.compile(r"^[a-z]{2,3}_[A-Z]{2,4}$")

# EN: Server-side inclusive integer range bounds enforced on numeric application settings.
# JA: 数値系アプリケーション設定に対するサーバー側上下限バリデーション定義。
_NUMERIC_RANGE_RULES: dict[str, tuple[int, int, bool]] = {
    "metrics_console_probe_interval_seconds": (10, 3600, False),
    "alert_eval_interval_seconds": (10, 3600, False),
    "alert_smtp_port": (1, 65535, True),
}
_VALID_PLAYER_PROBE_MODES = frozenset({"auto", "log_only", "console_list"})


async def _set_setting(db: AsyncSession, key: str, value: str):
    """
    EN: Upsert a single setting without committing, so that a request is saved as a whole.
    JA: 単一設定を挿入または更新する。リクエスト全体をまとめて保存できるよう、コミットはしない。
    """
    result = await db.execute(select(AppSetting).where(AppSetting.key == key))
    row = result.scalar_one_or_none()
    if row:
        row.value = value
    else:
        db.add(AppSetting(key=key, value=value))


def _invalid_range(key: str, minimum: int, maximum: int) -> HTTPException:
    return HTTPException(400, detail=f"i18n:api.settings.invalid_range?key={key}&min={minimum}&max={maximum}")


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
    for key in _ENV_BACKED_KEYS:
        spec = SPEC_BY_KEY[key]
        settings_out[key] = spec.serialize(getattr(_config, spec.name))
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
    env_backed = {key: value for key, value in body.items() if key in _ENV_BACKED_KEYS}
    updates: dict[str, str] = {}
    for key, value in body.items():
        if key in env_backed:
            continue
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
                    raise _invalid_range(key, lo, hi)
                parsed_num = int(raw_num)
                if parsed_num < lo or parsed_num > hi:
                    raise _invalid_range(key, lo, hi)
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
        updates[key] = str(value)
    changes = await _stage_changes(db, {SPEC_BY_KEY[key].name: value for key, value in env_backed.items()})
    for key, value in updates.items():
        await _set_setting(db, key, value)
    audit_service.record(
        db,
        audit_service.AuditAction.SETTINGS_UPDATE,
        actor=current_user,
        target="app_settings",
        detail={"keys": sorted(str(k) for k in body.keys()), "changes": [change.describe() for change in changes]},
        request=request,
    )
    await db.commit()
    # EN: Apply only what has been committed, and drop the cache so every service reads the new values.
    # JA: コミット済みの内容だけを反映し、各サービスが新しい値を読むようキャッシュを破棄する。
    runtime_settings.apply(changes)
    invalidate_app_settings_cache()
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


# ── Settings Shared with .env ─────────────────────────────────────────
# EN: Settings whose initial value comes from .env and which can be changed here without a restart.
# JA: 初期値を .env から読み込み、再起動なしでここで変更できる設定。

_SFTP_SETTINGS = frozenset({"SFTP_ENABLED", "SFTP_PORT", "SFTP_HOST"})

# EN: Values of .env-only settings that help the reader and reveal nothing sensitive.
# JA: .env でだけ変更できる設定のうち、確認に役立ち、機密に当たらない値を表示するもの。
_ENV_VISIBLE_KEYS = frozenset({"APP_HOST", "APP_PORT", "APP_DEBUG", "COOKIE_SECURE_MODE", "GITHUB_REPO"})


class RuntimeSettingsUpdate(BaseModel):
    """
    EN: New values by .env name, and names whose change is to be removed.
    JA: .env での名前ごとの新しい値と、変更を取り消して初期値に戻す設定の名前。
    """

    values: dict[str, Any] = Field(default_factory=dict)
    reset: list[str] = Field(default_factory=list)


def _mask_secret(value: str) -> str:
    """
    EN: Mask secret string showing only the last 4 characters for safe display.
    JA: 安全な表示のため末尾4文字のみ残して機密文字列をマスクする。
    """
    if not value:
        return ""
    if len(value) <= 8:
        return "****"
    return "******" + value[-4:]


async def _stage_changes(
    db: AsyncSession, values: dict[str, Any], reset: list[str] | None = None
) -> list[runtime_settings.SettingChange]:
    try:
        return await runtime_settings.stage(db, values, reset or [])
    except runtime_settings.InvalidSetting as exc:
        if exc.spec.kind == "int":
            raise _invalid_range(exc.spec.key, exc.spec.minimum, exc.spec.maximum) from None
        raise HTTPException(400, detail=f"i18n:api.settings.invalid_value?key={exc.spec.key}") from None


def _describe_setting(spec: AppSettingSpec) -> dict[str, Any]:
    value, initial = getattr(_config, spec.name), runtime_settings.initial_value(spec)
    if spec.kind == "secret":
        value, initial = _mask_secret(value), _mask_secret(initial)
    return {
        "name": spec.name,
        "kind": spec.kind,
        "value": value,
        "initial": initial,
        "initial_from_env": spec.name in NAMES_FROM_ENV,
        "changed": runtime_settings.is_changed(spec),
        "protected": spec.protected,
        "minimum": spec.minimum if spec.kind == "int" else None,
        "maximum": spec.maximum if spec.kind == "int" else None,
        "choices": list(spec.choices),
    }


def _list_runtime_settings() -> list[dict[str, Any]]:
    return [_describe_setting(spec) for spec in APP_SETTINGS if not spec.own_api]


@router.get("/runtime")
async def get_runtime_settings(
    *,
    current_user: Annotated[User, Depends(require_permission("menu.settings.read"))],
):
    """
    EN: Return each setting with its effective value, its initial value, and whether it was changed in the app.
    JA: 各設定について、現在の値、初期値、アプリで変更したかどうかを返す。
    """
    return {"settings": _list_runtime_settings()}


@router.patch("/runtime")
async def update_runtime_settings(
    *,
    body: RuntimeSettingsUpdate,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("menu.settings.write"))],
    x_reauth_token: Annotated[str | None, Header(alias="X-Reauth-Token")] = None,
):
    """
    EN: Save or remove changes as a whole and put them into effect at once. Protected settings also need an
        administrator and a fresh confirmation of identity.
    JA: 変更の保存と取り消しをまとめて行い、すぐに反映する。保護された設定には、管理者であることと、直前の本人確認も
        必要とする。
    """
    names = [*body.values, *body.reset]
    for name in names:
        spec = SPEC_BY_NAME.get(name)
        if spec is None or spec.own_api:
            raise HTTPException(400, detail=f"i18n:api.settings.unknown_key?key={name[:64]}")
    if any(SPEC_BY_NAME[name].protected for name in names):
        await require_admin(current_user)
        await require_reauth(current_user, x_reauth_token)

    changes = await _stage_changes(db, body.values, body.reset)
    # EN: One record per setting, because a record has a length limit and must keep the old and new values.
    # JA: 記録には長さの上限があり、変更前後の値を欠かせないため、設定ごとに 1 件ずつ記録する。
    for change in changes:
        audit_service.record(
            db,
            audit_service.AuditAction.SETTINGS_UPDATE,
            actor=current_user,
            target=change.spec.name,
            detail=change.describe(),
            request=request,
        )
    await db.commit()
    changed_names = runtime_settings.apply(changes)

    sftp = getattr(request.app.state, "sftp", None)
    if sftp is not None and not _SFTP_SETTINGS.isdisjoint(changed_names):
        await sftp.restart()
    return {"message": "i18n:api.settings.saved", "settings": _list_runtime_settings()}


@router.get("/env")
async def get_env_settings(
    *,
    current_user: Annotated[User, Depends(require_permission("menu.settings.read"))],
):
    """
    EN: List the settings that only .env can change, with the reason. Most values are withheld.
    JA: .env でだけ変更できる設定を理由とともに返す。大半の値は伏せる。
    """
    env = []
    for key, reason in ENV_ONLY_SETTINGS.items():
        raw = getattr(_config, key, "")
        visible = key in _ENV_VISIBLE_KEYS
        env.append(
            {
                "key": key,
                "value": (str(raw).lower() if isinstance(raw, bool) else str(raw)) if visible else "",
                "is_set": bool(str(raw)),
                "masked": not visible,
                "reason": reason,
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
