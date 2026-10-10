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
from core.security import (
    get_current_user,
    require_admin,
    require_permission,
    require_reauth,
)

# [今回改修: 環境変数表示] core.config.settings から .env 由来の実値を返すための参照。
from core.config import settings as _config

# [AUDIT-07] 設定保存直後に実行時キャッシュを破棄し、
# 各サービス (メトリクス収集間隔 / バックアップ保持数 / 自動再起動) が
# 即座に新しい値を読めるようにする。
from services.app_settings_helper import invalidate_app_settings_cache

# [第4回追加: 監査 Phase2 / 改修4] アラート通知チャネル設定の秘密値
# (SMTP パスワード / 汎用 Webhook URL) を暗号化保存するためのヘルパー。
from core.crypto import encrypt_str

router = APIRouter()

_DEFAULTS = {
    "timezone": "Asia/Tokyo",
    "language": "ja_JP",
    "backup_max_count": "10",
    "metrics_interval_seconds": "10",
    "auto_restart_on_crash": "true",
    # [第4回追加: 監査 Phase2 / 改修4, 8] アラート通知チャネル設定。
    # 既定は全て無効 (空)。設定されたチャネルのみが通知先として選択可能になる。
    "alert_eval_interval_seconds": "30",
    "alert_smtp_host": "",
    "alert_smtp_port": "587",
    "alert_smtp_user": "",
    "alert_smtp_password": "",
    "alert_smtp_from": "",
    "alert_smtp_to": "",
    "alert_smtp_tls": "true",
    "alert_webhook_url": "",
}

# [第4回追加] 暗号化して保存する秘密設定キー。
# GET では値を返さず "********" (設定済み) または "" (未設定) のみ返す。
_SECRET_SETTING_KEYS = {"alert_smtp_password", "alert_webhook_url"}

# [今回修正] 言語コード検証を routers/i18n.py の canonical 形式
# ([a-z]{2,3}_[A-Z]{2,4}) に統一。旧正規表現は大文字小文字が混在可能かつ
# 地域部 3 文字までで、4 文字地域コードを持つ辞書が設定できない片落ちだった。
_VALID_LANG_RE = _re.compile(r"^[a-z]{2,3}_[A-Z]{2,4}$")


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


# [F-101] スラッシュ有り/無しの両方で直接マッチさせ、FastAPI の 307 リダイレクト (redirect_slashes) を根絶する。
@router.get("")
@router.get("/")
async def get_all_settings(
    db: AsyncSession = Depends(get_db),
    # [今回改修] 全体設定の閲覧は menu.settings.read を要求。
    current_user=Depends(require_permission("menu.settings.read")),
):
    """全設定値を返す"""
    settings_out = {}
    for key, default in _DEFAULTS.items():
        result = await db.execute(select(AppSetting).where(AppSetting.key == key))
        row = result.scalar_one_or_none()
        value = row.value if row else default
        # [第4回追加] 秘密設定は平文を返さない (マスク表示のみ)。
        if key in _SECRET_SETTING_KEYS:
            value = "********" if value else ""
        settings_out[key] = value
    return settings_out


# [F-101] スラッシュ有り/無しの両方で直接マッチさせ、FastAPI の 307 リダイレクト (redirect_slashes) を根絶する。
@router.patch("")
@router.patch("/")
async def update_settings(
    body: dict,
    db: AsyncSession = Depends(get_db),
    # [今回改修] 全体設定の更新は menu.settings.write を要求。
    # エラーメッセージは i18n キー形式 (?key= で対象キーをフロントに渡す)。
    current_user=Depends(require_permission("menu.settings.write")),
):
    """設定値を更新する"""
    allowed = set(_DEFAULTS.keys())
    for key, value in body.items():
        if key not in allowed:
            # [i18n 化] ハードコードされていた英語メッセージを i18n キーに変更。
            raise HTTPException(400, detail=f"i18n:api.settings.unknown_key?key={key}")
        if key == "timezone":
            if value not in pytz.all_timezones_set:
                raise HTTPException(400, detail=f"i18n:api.settings.invalid_timezone?key={value}")
        if key == "language":
            if not _VALID_LANG_RE.match(str(value)):
                raise HTTPException(400, detail=f"i18n:api.settings.invalid_language?key={value}")
        # [第4回追加] 秘密設定は暗号化して保存する。
        # マスク表示値 ("********") が送られた場合は既存値を維持する (上書きしない)。
        if key in _SECRET_SETTING_KEYS:
            if value == "********":
                continue
            # [第6回追加: 指示9 / セキュリティ総点検] Webhook URL は保存前に
            # SSRF 検証する (プライベート IP / 非 HTTP スキーム / userinfo 拒否)。
            # 送信時にも alert_notify 側で再検証する二重防御。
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
    # [AUDIT-07] 保存した設定を実行時参照側に即時反映させるためキャッシュを破棄
    invalidate_app_settings_cache()
    # [i18n] ハードコードされていた英語メッセージを i18n キー形式に変更
    return {"message": "i18n:api.settings.saved"}


# ── [F-013] OAuth クライアント設定 (client_secret のバックエンド金庫) ────
# セルフホスト型 OAuth アプリの client_id / client_secret をバックエンド DB に
# 暗号化保存する。管理は管理者 + 再認証トークン必須、OAuth コールバック側は
# この金庫のみを参照し、client_secret がフロントエンドを経由しないようにする。


@router.get("/oauth-clients")
async def list_oauth_clients(
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    """登録済み OAuth クライアント一覧 (client_secret 本体は含まない)。"""
    from services import oauth_client_store

    return {"clients": await oauth_client_store.list_clients(db)}


@router.post("/oauth-clients")
async def upsert_oauth_client(
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
    _=Depends(require_reauth),  # 高危険操作: 再認証必須
):
    """OAuth クライアント (client_id / client_secret) を登録・更新する。

    client_secret は暗号化して保存し、API レスポンスには一切含めない。
    client_secret を空欄にした場合は既存のシークレットを保持する。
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
    return {"message": "i18n:api.oauth.client_saved"}


@router.delete("/oauth-clients/{provider}")
async def delete_oauth_client(
    provider: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
    _=Depends(require_reauth),  # 高危険操作: 再認証必須
):
    """OAuth クライアント設定を削除する。"""
    from services import oauth_client_store

    if provider not in oauth_client_store.OAUTH_PROVIDERS:
        raise HTTPException(400, detail="i18n:api.oauth.invalid_provider")
    await oauth_client_store.delete_client(db, provider)
    return {"message": "i18n:api.oauth.client_deleted"}


# ── [今回改修: 環境変数表示] .env 由来の設定値を返す API ─────────────
#
# 背景: フロントエンド全体設定画面 (admin/settings) の「⚙️ 環境変数設定情報」
# セクションは、従来 ENV_ROWS に '(未設定)' やポート番号がハードコードされており、
# 実際の .env の内容が画面上に反映されない仮実装状態だった。
# 本エンドポイントは core.config.settings (pydantic-settings が .env を読み込んだ
# 実効値) から該当キーを返し、フロントが正確な設定状態を表示できるようにする。

# 公開を許可する環境変数キーとマスク要否。
#   (キー名, 機密フラグ) — 機密フラグ=True の値は末尾 4 文字以外を '*' でマスクする。
_ENV_PUBLIC_KEYS: list[tuple[str, bool]] = [
    ("APP_PORT", False),
    ("SFTP_PORT", False),
    ("CURSEFORGE_API_KEY", True),
    ("DISCORD_BOT_TOKEN", True),
]


def _mask_secret(value: str) -> str:
    """機密値のマスキング。末尾 4 文字のみ表示し、それ以外を '*' に置き換える。

    ・空文字 → "" (フロント側で「未設定」表示に変換)
    ・4 文字以下 → 全体を '****' にマスク (末尾推測を防ぐ)
    ・それ以外 → '******' + 末尾 4 文字
    """
    if not value:
        return ""
    if len(value) <= 4:
        return "****"
    return "******" + value[-4:]


@router.get("/env")
async def get_env_settings(
    current_user=Depends(require_permission("menu.settings.read")),
):
    """.env 由来の環境変数の実効値を返す (機密値はマスク済み)。

    Response format:
    {
      "env": [
        { "key": "APP_PORT", "value": "11443", "is_set": true,  "masked": false },
        { "key": "DISCORD_BOT_TOKEN", "value": "******abcd", "is_set": true, "masked": true },
        ...
      ]
    }

    値は core.config.settings (.env を読み込んだ実効値) から取得するため、
    .env の変更はプロセス再起動後に正しく反映される。
    機密値 (API キー / Bot トークン) は末尾 4 文字以外を '*' でマスクして返却し、
    平文のシークレットが API レスポンスに載らないようにする。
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
            result_priority.append(
                {
                    "iana": iana,
                    "label": label,
                    "offset_minutes": offset_min,
                }
            )
            seen.add(iana)

    # PRIORITY 以外の IANA タイムゾーンを追加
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
