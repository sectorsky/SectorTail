"""[第4回追加: 監査 Phase2 / 改修4] アラート通知チャネル配送サービス。

対応チャネル (改修4):
  - web      : 既存の通知センター (NotificationService, type="alert")
  - discord  : 既存の Discord 連携 (DiscordCredentialSet の webhook / サーバーBot)
  - email    : SMTP (app_settings の alert_smtp_* 設定。標準ライブラリ smtplib)
  - webhook  : 汎用 Webhook (app_settings の alert_webhook_url 設定)

セキュリティ方針 (改修4, 10):
  - Webhook URL / SMTP パスワード等の秘密情報は core.crypto で暗号化して
    DB に保存し (routers/settings.py 側)、本モジュール内でのみ復号する。
  - ログ・通知文・エラーメッセージに秘密情報を一切出力しない。
    URL は mask_url() でホスト名のみ残してマスクする。
  - 送信は httpx / smtplib ともにタイムアウト付き (既定10秒)。
    Webhook タイムアウト・SMTP 失敗は delivery_error として結果に記録し、
    収集・評価処理をブロックしない (改修8)。

i18n 方針 (改修9):
  - 通知文のタイトル / 本文テンプレートは data/lang の alerts.notify_* キーから
    生成する。言語は app_settings の language 設定 (ja_JP / en_US) を使う。
    ソース中に日本語・英語の通知文をハードコードしない。
"""

from __future__ import annotations

import asyncio
import json
import logging
import smtplib
from email.message import EmailMessage
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import httpx

logger = logging.getLogger(__name__)

CHANNEL_WEB = "web"
CHANNEL_DISCORD = "discord"
CHANNEL_EMAIL = "email"
CHANNEL_WEBHOOK = "webhook"
ALL_CHANNELS = (CHANNEL_WEB, CHANNEL_DISCORD, CHANNEL_EMAIL, CHANNEL_WEBHOOK)

_SEND_TIMEOUT_SECONDS = 10.0

# 通知テンプレートのフォールバック (辞書読込に失敗した場合のみ使用。
# 通常は data/lang/<lang>.json の alerts.notify_* が使われる)。
_FALLBACK_TEMPLATES: Dict[str, Dict[str, str]] = {
    "ja_JP": {
        "fire_title": "[{severity}] {server} の {metric} が閾値超過",
        "fire_body": "現在値 {value}{unit} が条件 {operator} {threshold}{unit} に達しました (発生 {fired_at})。",
        "resolve_title": "[{severity}] {server} の {metric} が復旧",
        "resolve_body": "値 {value}{unit} が復旧条件を満たしました (復旧 {resolved_at})。",
        "action_warning": "自動対応: サーバーへ警告を送信しました。",
        "action_backup_proposal": "自動対応: バックアップの実行を提案します (承認待ち)。",
        "action_restart_proposal": "自動対応: 再起動を提案します (承認待ち)。",
    },
    "en_US": {
        "fire_title": "[{severity}] {server} {metric} breached threshold",
        "fire_body": "Current value {value}{unit} met condition {operator} {threshold}{unit} (fired at {fired_at}).",
        "resolve_title": "[{severity}] {server} {metric} recovered",
        "resolve_body": "Value {value}{unit} met the recovery condition (resolved at {resolved_at}).",
        "action_warning": "Auto action: a warning was sent to the server.",
        "action_backup_proposal": "Auto action: backup execution proposed (awaiting approval).",
        "action_restart_proposal": "Auto action: restart proposed (awaiting approval).",
    },
}


def mask_url(url: str) -> str:
    """URL をログ/通知向けにマスクする (スキームとホスト名のみ残す)。"""
    try:
        parsed = urlparse(url or "")
        host = parsed.hostname or ""
        if not host:
            return "***"
        port = f":{parsed.port}" if parsed.port else ""
        return f"{parsed.scheme or 'https'}://{host}{port}/***"
    except Exception:  # noqa: BLE001
        return "***"


async def _get_setting(key: str, default: str = "") -> str:
    from services.app_settings_helper import get_app_setting

    try:
        return await get_app_setting(key)
    except Exception:  # noqa: BLE001
        return default


async def _get_secret_setting(key: str) -> str:
    """暗号化された設定値 (SMTP パスワード / Webhook URL) を復号して返す。"""
    raw = await _get_setting(key, "")
    if not raw:
        return ""
    try:
        from core.crypto import decrypt_str

        return decrypt_str(raw)
    except Exception:  # noqa: BLE001
        return ""


async def available_channels() -> Dict[str, bool]:
    """[改修4] 現在有効な (設定済みの) 通知チャネル一覧を返す。

    UI はこの情報を使い、利用可能な設定があるチャネルのみを選択肢に出す。
    """
    from database import AsyncSessionLocal
    from models import DiscordCredentialSet
    from sqlalchemy import select

    channels = {c: False for c in ALL_CHANNELS}
    channels[CHANNEL_WEB] = True  # 通知センターは常に利用可能
    try:
        async with AsyncSessionLocal() as db:
            row = (
                (
                    await db.execute(
                        select(DiscordCredentialSet)
                        .where(
                            DiscordCredentialSet.is_enabled == True  # noqa: E712
                        )
                        .limit(1)
                    )
                )
                .scalars()
                .first()
            )
            channels[CHANNEL_DISCORD] = row is not None
    except Exception:  # noqa: BLE001
        channels[CHANNEL_DISCORD] = False
    smtp_host = await _get_setting("alert_smtp_host", "")
    smtp_to = await _get_setting("alert_smtp_to", "")
    channels[CHANNEL_EMAIL] = bool(smtp_host and smtp_to)
    webhook_url = await _get_secret_setting("alert_webhook_url")
    channels[CHANNEL_WEBHOOK] = bool(webhook_url)
    return channels


async def _load_templates() -> Dict[str, str]:
    """app_settings の language に応じた通知テンプレートを読み込む。"""
    lang = (await _get_setting("language", "ja_JP")) or "ja_JP"
    if lang not in _FALLBACK_TEMPLATES:
        lang = "en_US" if lang.startswith("en") else "ja_JP"
    templates = dict(_FALLBACK_TEMPLATES.get(lang, _FALLBACK_TEMPLATES["ja_JP"]))
    try:
        from pathlib import Path

        path = Path(__file__).resolve().parents[2] / "data" / "lang" / f"{lang}.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        alerts = data.get("alerts") or {}
        for key in list(templates.keys()):
            value = alerts.get(f"notify_{key}")
            if isinstance(value, str) and value:
                templates[key] = value
    except Exception:  # noqa: BLE001
        pass
    return templates


def _fmt(template: str, params: Dict[str, Any]) -> str:
    out = template
    for k, v in params.items():
        out = out.replace("{" + k + "}", str(v))
    return out


async def build_notification_text(
    kind: str,
    *,
    severity: str,
    server_name: str,
    metric: str,
    value: Any,
    unit: str,
    operator: str,
    threshold: Any,
    fired_at: str,
    resolved_at: str = "",
    link: str = "",
) -> Dict[str, str]:
    """発火/復旧通知のタイトルと本文を i18n テンプレートから生成する。"""
    templates = await _load_templates()
    params = {
        "severity": severity.upper(),
        "server": server_name,
        "metric": metric,
        "value": value if value is not None else "-",
        "unit": unit or "",
        "operator": operator,
        "threshold": threshold,
        "fired_at": fired_at,
        "resolved_at": resolved_at,
        "link": link,
    }
    if kind == "fire":
        title = _fmt(templates["fire_title"], params)
        body = _fmt(templates["fire_body"], params)
    else:
        title = _fmt(templates["resolve_title"], params)
        body = _fmt(templates["resolve_body"], params)
    if link:
        body = f"{body}\n{link}"
    return {"title": title, "body": body}


async def _send_web(channel: str, title: str, body: str, server_id: Optional[str]) -> str:
    """通知センターへ記録する (常に成功扱い。失敗時はログのみ)。"""
    try:
        from database import AsyncSessionLocal

        from services.notification_service import NotificationService

        async with AsyncSessionLocal() as session:
            notif = await NotificationService.create(
                session,
                type="alert",
                title=title,
                message=body,
                detail=json.dumps({"channel": channel}, ensure_ascii=False),
                server_id=server_id,
            )
            await NotificationService.update(session, notif.id, status="success", progress=100)
        return "ok"
    except Exception as exc:  # noqa: BLE001
        logger.warning("web notification failed: %s", exc)
        return "delivery_error"


async def _send_discord(title: str, body: str, server_id: Optional[str]) -> str:
    """既存 Discord 連携 (サーバー webhook 優先 → グローバル webhook) へ送信する。"""
    from database import AsyncSessionLocal
    from models import DiscordCredentialSet
    from sqlalchemy import select

    try:
        async with AsyncSessionLocal() as db:
            stmt = select(DiscordCredentialSet).where(
                DiscordCredentialSet.is_enabled == True  # noqa: E712
            )
            creds = (await db.execute(stmt)).scalars().all()
        webhook_url = ""
        # サーバー個別 (scope=server かつ server_id 一致) を優先する
        for cred in creds:
            if cred.kind == "webhook" and cred.scope == "server" and server_id and cred.server_id == server_id:
                webhook_url = cred.secret_value
                break
        if not webhook_url:
            for cred in creds:
                if cred.kind == "webhook" and cred.scope == "global":
                    webhook_url = cred.secret_value
                    break
        if not webhook_url:
            return "not_configured"
        async with httpx.AsyncClient(timeout=_SEND_TIMEOUT_SECONDS, follow_redirects=False) as client:
            resp = await client.post(webhook_url, json={"content": f"**{title}**\n{body}"})
            if resp.status_code not in (200, 204):
                logger.warning("discord webhook returned %s", resp.status_code)
                return "delivery_error"
        return "ok"
    except asyncio.TimeoutError:
        logger.warning("discord webhook timeout")
        return "delivery_timeout"
    except Exception as exc:  # noqa: BLE001
        logger.warning("discord send failed: %s", type(exc).__name__)
        return "delivery_error"


async def _send_generic_webhook(title: str, body: str, payload: Dict[str, Any]) -> str:
    """汎用 Webhook へ JSON POST する。URL は復号後にのみ使用し、記録しない。"""
    url = await _get_secret_setting("alert_webhook_url")
    if not url:
        return "not_configured"
    # [第6回追加: 指示9] SSRF 防止: 送信直前に URL を再検証する
    # (設定保存後に DNS レコードが書き換えられる DNS リバインド攻撃を考慮)。
    try:
        from services import webhook_guard

        ok, _reason = await webhook_guard.validate_webhook_url(url)
    except Exception:  # noqa: BLE001
        ok = False  # 検証自体の失敗は安全側 (拒否)
    if not ok:
        logger.warning("webhook blocked by SSRF guard (%s)", mask_url(url))
        return "delivery_error"
    try:
        async with httpx.AsyncClient(timeout=_SEND_TIMEOUT_SECONDS, follow_redirects=False) as client:
            resp = await client.post(url, json=payload)
            if resp.status_code >= 400:
                logger.warning("webhook returned %s (%s)", resp.status_code, mask_url(url))
                return "delivery_error"
        return "ok"
    except asyncio.TimeoutError:
        logger.warning("webhook timeout (%s)", mask_url(url))
        return "delivery_timeout"
    except Exception as exc:  # noqa: BLE001
        logger.warning("webhook send failed: %s (%s)", type(exc).__name__, mask_url(url))
        return "delivery_error"


def _send_email_sync(
    host: str,
    port: int,
    user: str,
    password: str,
    mail_from: str,
    to_list: List[str],
    subject: str,
    body: str,
    use_tls: bool,
) -> str:
    """SMTP 送信 (同期)。asyncio.to_thread から呼ばれる。"""
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = mail_from or user
    msg["To"] = ", ".join(to_list)
    msg.set_content(body)
    try:
        with smtplib.SMTP(host, port, timeout=_SEND_TIMEOUT_SECONDS) as smtp:
            if use_tls:
                smtp.starttls()
            if user:
                smtp.login(user, password)
            smtp.send_message(msg)
        return "ok"
    except smtplib.SMTPException as exc:
        logger.warning("smtp send failed: %s", type(exc).__name__)
        return "delivery_error"
    except OSError as exc:
        logger.warning("smtp connection failed: %s", type(exc).__name__)
        return "delivery_error"


async def _send_email(title: str, body: str) -> str:
    host = await _get_setting("alert_smtp_host", "")
    to_raw = await _get_setting("alert_smtp_to", "")
    if not host or not to_raw:
        return "not_configured"
    port_raw = await _get_setting("alert_smtp_port", "587")
    try:
        port = int(port_raw)
    except (TypeError, ValueError):
        port = 587
    user = await _get_setting("alert_smtp_user", "")
    password = await _get_secret_setting("alert_smtp_password")
    mail_from = await _get_setting("alert_smtp_from", "") or user
    use_tls = (await _get_setting("alert_smtp_tls", "true")).strip().lower() in ("true", "1", "yes", "on")
    to_list = [a.strip() for a in to_raw.split(",") if a.strip()]
    if not to_list:
        return "not_configured"
    return await asyncio.to_thread(
        _send_email_sync, host, port, user, password, mail_from, to_list, title, body, use_tls
    )


async def deliver(
    channels: List[str],
    *,
    kind: str,
    severity: str,
    server_id: Optional[str],
    server_name: str,
    metric: str,
    value: Any,
    unit: str,
    operator: str,
    threshold: Any,
    fired_at: str,
    resolved_at: str = "",
    link: str = "",
) -> Dict[str, str]:
    """[改修4] 指定チャネルへ通知を配送し、チャネルごとの結果を返す。

    戻り値: {channel: "ok" | "not_configured" | "delivery_error" | "delivery_timeout"}
    通知には重大度・サーバー・指標・現在値・閾値・発生時刻・復旧時刻・
    分析画面へのリンクを含める (改修4)。
    1 チャネルの失敗が他チャネルを妨げない (並行配送・例外隔離)。
    """
    text = await build_notification_text(
        kind,
        severity=severity,
        server_name=server_name,
        metric=metric,
        value=value,
        unit=unit,
        operator=operator,
        threshold=threshold,
        fired_at=fired_at,
        resolved_at=resolved_at,
        link=link,
    )
    title, body = text["title"], text["body"]
    payload = {
        "type": "sectortail.alert",
        "kind": kind,
        "severity": severity,
        "server_id": server_id,
        "server_name": server_name,
        "metric": metric,
        "value": value,
        "unit": unit,
        "operator": operator,
        "threshold": threshold,
        "fired_at": fired_at,
        "resolved_at": resolved_at,
        "link": link,
        "title": title,
        "body": body,
    }
    results: Dict[str, str] = {}
    tasks = []
    names = []
    for ch in channels:
        if ch == CHANNEL_WEB:
            tasks.append(_send_web(ch, title, body, server_id))
        elif ch == CHANNEL_DISCORD:
            tasks.append(_send_discord(title, body, server_id))
        elif ch == CHANNEL_EMAIL:
            tasks.append(_send_email(title, body))
        elif ch == CHANNEL_WEBHOOK:
            tasks.append(_send_generic_webhook(title, body, payload))
        else:
            continue
        names.append(ch)
    if not tasks:
        return results
    outcomes = await asyncio.gather(*tasks, return_exceptions=True)
    for name, outcome in zip(names, outcomes):  # noqa: B905
        if isinstance(outcome, Exception):
            logger.warning("channel %s raised: %s", name, type(outcome).__name__)
            results[name] = "delivery_error"
        else:
            results[name] = str(outcome)
    return results
