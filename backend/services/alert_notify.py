# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Alert notification delivery service supporting Web, Discord, Email, and Webhook channels.
JA: Web通知センター、Discord、メール、および汎用Webhookチャネルへのアラート配送サービス。
"""

from __future__ import annotations

import asyncio
import json
import logging
import smtplib
from datetime import datetime, timezone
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
        "fire_body": "いまの値は {value}{unit} です（条件: {condition}、{fired_at} に発生）。",
        "resolve_title": "[{severity}] {server} の {metric} が復旧",
        "resolve_body": "値 {value}{unit} が復旧条件を満たしました (復旧 {resolved_at})。",
        "action_warning": "お知らせ: {metric}が {value}{unit} になっています。",
        "action_backup_proposal": "自動対応: バックアップの実行を提案します (承認待ち)。",
        "action_restart_proposal": "自動対応: 再起動を提案します (承認待ち)。",
    },
    "en_US": {
        "fire_title": "[{severity}] {server} {metric} breached threshold",
        "fire_body": "The value is {value}{unit} (rule: {condition}, started {fired_at}).",
        "resolve_title": "[{severity}] {server} {metric} recovered",
        "resolve_body": "Value {value}{unit} met the recovery condition (resolved at {resolved_at}).",
        "action_warning": "Notice: {metric} is {value}{unit}.",
        "action_backup_proposal": "Auto action: backup execution proposed (awaiting approval).",
        "action_restart_proposal": "Auto action: restart proposed (awaiting approval).",
    },
}


def mask_url(url: str) -> str:
    """
    EN: Mask sensitive URL for logs and notifications, preserving only scheme and hostname.
    JA: ログおよび通知向けにスキームとホスト名のみを残して URL をマスクする。
    """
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
    """
    EN: Retrieve and decrypt sensitive application setting (e.g. SMTP password or webhook URL).
    JA: 暗号化された設定値（SMTPパスワード、Webhook URL等）を復号して取得する。
    """
    raw = await _get_setting(key, "")
    if not raw:
        return ""
    try:
        from core.crypto import decrypt_str

        return decrypt_str(raw)
    except Exception:  # noqa: BLE001
        return ""


async def available_channels() -> Dict[str, bool]:
    """
    EN: Return dictionary of currently configured and available notification channels.
    JA: 現在設定済みで利用可能な通知チャネルの一覧辞書を返す。
    """
    from database import AsyncSessionLocal
    from models import DiscordCredentialSet, MinecraftServer
    from sqlalchemy import select

    channels = {c: False for c in ALL_CHANNELS}
    channels[CHANNEL_WEB] = True  # 通知センターは常に利用可能
    try:
        async with AsyncSessionLocal() as db:
            creds = (
                await db.execute(
                    select(DiscordCredentialSet).where(
                        DiscordCredentialSet.is_enabled == True  # noqa: E712
                    )
                )
            ).scalars().all()
            has_cred = any(
                c.kind == "webhook" or (c.kind == "bot" and bool((c.default_channel_id or "").strip()))
                for c in creds
            )
            if has_cred:
                channels[CHANNEL_DISCORD] = True
            else:
                srv_wh = (
                    await db.execute(
                        select(MinecraftServer)
                        .where(MinecraftServer.discord_webhook_url != "")
                        .limit(1)
                    )
                ).scalars().first()
                channels[CHANNEL_DISCORD] = srv_wh is not None
    except Exception:  # noqa: BLE001
        channels[CHANNEL_DISCORD] = False
    smtp_host = await _get_setting("alert_smtp_host", "")
    smtp_to = await _get_setting("alert_smtp_to", "")
    channels[CHANNEL_EMAIL] = bool(smtp_host and smtp_to)
    webhook_url = await _get_secret_setting("alert_webhook_url")
    channels[CHANNEL_WEBHOOK] = bool(webhook_url)
    return channels


async def _resolve_lang() -> str:
    """
    EN: Resolve normalized alert notification language preference from application settings.
    JA: アプリケーション設定からアラート通知に用いる正規化済み言語コードを解決する。
    """
    lang = (await _get_setting("language", "ja_JP")) or "ja_JP"
    if lang not in _FALLBACK_TEMPLATES:
        return "en_US" if lang.startswith("en") else "ja_JP"
    return lang


def localize_alert_fields(lang: str, severity: str, metric: str, operator: str) -> Dict[str, str]:
    """
    EN: Translate alert severity, metric name, and operator tokens into human-readable localized strings.
    JA: アラートの重大度・指標名・演算子識別子をユーザー言語の可読表現へローカライズする。
    """
    from services.i18n_helper import translate

    sev_key = f"alerts.severity_{(severity or '').lower()}"
    met_key = f"alerts.metric_{metric}"
    op_key = f"alerts.op_{operator}"
    sev = translate(sev_key, lang)
    met = translate(met_key, lang)
    op = translate(op_key, lang)
    return {
        "severity": sev if sev != sev_key else str(severity or "").upper(),
        "metric": met if met != met_key else str(metric or ""),
        "operator": op if op != op_key else str(operator or ""),
    }


async def _load_templates_with_lang() -> tuple[Dict[str, str], str]:
    """
    EN: Load alert notification templates together with the resolved language code.
    JA: アプリケーション言語設定に対応するアラート通知テンプレートと解決済み言語コードを返す。
    """
    lang = await _resolve_lang()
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
    return templates, lang


async def _load_templates() -> Dict[str, str]:
    """
    EN: Load alert notification templates matching configured application language.
    JA: アプリケーション言語設定に対応するアラート通知テンプレートを読み込む。
    """
    templates, _ = await _load_templates_with_lang()
    return templates


def describe_condition(lang: str, operator: str, threshold: Any, unit: str) -> str:
    """
    EN: Phrase the condition of a rule, such as "85% or more", in the word order of the language.
    JA: ルールの条件を「85% 以上」のように、その言語の語順で表す。
    """
    from services.i18n_helper import translate

    limit = f"{threshold}{unit}"
    key = f"alerts.limit_{operator}"
    phrase = translate(key, lang, limit=limit)
    return phrase if phrase != key else f"{operator} {limit}"


async def _local_time(iso_text: str) -> str:
    """
    EN: Write a UTC timestamp as the clock shows it in the application's time zone.
    JA: UTC の日時を、アプリケーションに設定されたタイムゾーンの時刻で表す。
    """
    from services.automation_engine.tz_utils import DEFAULT_TIMEZONE, resolve_zoneinfo

    try:
        moment = datetime.fromisoformat(iso_text)
    except ValueError:
        return iso_text
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    zone = resolve_zoneinfo(await _get_setting("timezone", DEFAULT_TIMEZONE) or DEFAULT_TIMEZONE)
    return moment.astimezone(zone).strftime("%Y-%m-%d %H:%M")


def _fmt(template: str, params: Dict[str, Any]) -> str:
    """
    EN: Format template string with parameter replacements.
    JA: パラメータ値を置換してテンプレート文字列を整形する。
    """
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
    """
    EN: Generate alert fire or resolution notification title and body from localized templates.
    JA: ローカライズテンプレートから発火または復旧通知のタイトルおよび本文を生成する。
    """
    templates, lang = await _load_templates_with_lang()
    loc = localize_alert_fields(lang, severity, metric, operator)
    params = {
        "severity": loc["severity"],
        "server": server_name,
        "metric": loc["metric"],
        "value": value if value is not None else "-",
        "unit": unit or "",
        "operator": loc["operator"],
        "threshold": threshold,
        "condition": describe_condition(lang, operator, threshold, unit or ""),
        "fired_at": await _local_time(fired_at),
        "resolved_at": await _local_time(resolved_at),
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


async def _send_web(
    channel: str,
    title: str,
    body: str,
    server_id: Optional[str],
    *,
    incident_id: Optional[str] = None,
    severity: str = "",
    kind: str = "",
) -> str:
    """
    EN: Persist notification record into Web notification center with incident and severity metadata.
    JA: インシデント ID および重要度メタデータを添えて Web 通知センターへ通知レコードを永続化する。
    """
    try:
        from database import AsyncSessionLocal

        from services.notification_service import NotificationService

        detail_obj: Dict[str, Any] = {"channel": channel}
        if incident_id:
            detail_obj["incident_id"] = incident_id
        if severity:
            detail_obj["severity"] = severity
        if kind:
            detail_obj["kind"] = kind

        async with AsyncSessionLocal() as session:
            notif = await NotificationService.create(
                session,
                type="alert",
                title=title,
                message=body,
                detail=json.dumps(detail_obj, ensure_ascii=False),
                server_id=server_id,
            )
            await NotificationService.update(session, notif.id, status="success", progress=100)
        return "ok"
    except Exception as exc:  # noqa: BLE001
        logger.warning("web notification failed: %s", exc)
        return "delivery_error"


async def _resolve_alert_discord_target(server_id: Optional[str]) -> tuple[Optional[dict[str, str]], Any]:
    """
    EN: Resolve the highest-priority Discord delivery target for alert notifications and the target server object.
        Priority: server webhook cred -> server bot cred -> server.discord_webhook_url -> global webhook -> global bot.
    JA: アラート通知用の Discord 送信先を優先順で解決する
        （サーバー Webhook 資格情報 → サーバー Bot → サーバー直設定 Webhook → グローバル Webhook → グローバル Bot）。
    """
    from database import AsyncSessionLocal
    from models import DiscordCredentialSet, MinecraftServer
    from sqlalchemy import select

    from services.discord_credentials import decrypt_secret

    async with AsyncSessionLocal() as db:
        creds = (
            await db.execute(
                select(DiscordCredentialSet).where(
                    DiscordCredentialSet.is_enabled == True  # noqa: E712
                )
            )
        ).scalars().all()
        server_obj = None
        if server_id:
            server_obj = (
                await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
            ).scalar_one_or_none()

    # 1. Server-scoped webhook cred
    if server_id:
        for cred in creds:
            if cred.kind == "webhook" and cred.scope == "server" and cred.server_id == server_id:
                url = decrypt_secret(cred)
                if url:
                    return {"mode": "webhook", "webhook_url": url}, server_obj
        # 2. Server-scoped bot cred with default_channel_id
        for cred in creds:
            ch = (cred.default_channel_id or "").strip()
            if cred.kind == "bot" and cred.scope == "server" and cred.server_id == server_id and ch:
                token = decrypt_secret(cred)
                if token:
                    return {"mode": "bot", "bot_token": token, "channel_id": ch}, server_obj
        # 3. Legacy/direct per-server webhook URL
        direct_wh = (getattr(server_obj, "discord_webhook_url", "") or "").strip() if server_obj else ""
        if direct_wh:
            return {"mode": "webhook", "webhook_url": direct_wh}, server_obj

    # 4. Global webhook cred
    for cred in creds:
        if cred.kind == "webhook" and cred.scope == "global":
            url = decrypt_secret(cred)
            if url:
                return {"mode": "webhook", "webhook_url": url}, server_obj
    # 5. Global bot cred with default_channel_id
    for cred in creds:
        ch = (cred.default_channel_id or "").strip()
        if cred.kind == "bot" and cred.scope == "global" and ch:
            token = decrypt_secret(cred)
            if token:
                return {"mode": "bot", "bot_token": token, "channel_id": ch}, server_obj

    return None, server_obj


def _format_alert_number(value: Any, unit: str) -> str:
    """
    EN: Format numeric alert readings cleanly without excessive floating-point precision artifacts.
    JA: アラート計測値・しきい値の過剰な浮動小数点桁あふれを抑えて整形する。
    """
    if value is None:
        return "-"
    try:
        num = float(value)
        if num.is_integer():
            num_str = str(int(num))
        else:
            num_str = f"{num:.2f}".rstrip("0").rstrip(".")
        return f"{num_str}{unit}"
    except (TypeError, ValueError):
        return f"{value}{unit}"


async def _send_discord(
    title: str,
    body: str,
    server_id: Optional[str],
    *,
    alert_context: Optional[Dict[str, Any]] = None,
) -> str:
    """
    EN: Deliver alert notification as a severity-colored Discord Embed (or custom admin template)
        via the shared delivery engine, supporting both Webhooks and REST Bot credentials.
    JA: 共通配信エンジンを通じて重要度別カラー Embed（または管理者カスタムテンプレート）で
        Webhook / REST Bot のいずれかへアラート通知を送信する。
    """
    from services.discord_delivery_service import (
        deliver_via_bot_rest,
        deliver_via_webhook,
        render_discord_payload,
    )
    from services.discord_placeholder_service import build_discord_placeholder_context

    try:
        target, server_obj = await _resolve_alert_discord_target(server_id)
        if not target:
            return "not_configured"

        ctx_in = alert_context or {}
        kind = str(ctx_in.get("kind") or "fire")
        severity = str(ctx_in.get("severity") or "info").lower()
        color_hex = "#57F287" if kind == "resolve" else {
            "critical": "#ED4245",
            "warning": "#FEE75C",
            "info": "#5865F2",
        }.get(severity, "#5865F2")

        raw_custom_tpl = await _get_setting("alert_discord_template_json", "")
        custom_tpl: Optional[Dict[str, Any]] = None
        if raw_custom_tpl and raw_custom_tpl.strip():
            try:
                parsed = json.loads(raw_custom_tpl)
                if isinstance(parsed, dict) and (
                    parsed.get("content") or parsed.get("embed_enabled") or parsed.get("embed_title")
                ):
                    custom_tpl = parsed
            except (json.JSONDecodeError, TypeError):
                custom_tpl = None

        values, server_icon_path = await build_discord_placeholder_context(
            server=server_obj,
            server_id=server_id or "",
            alert_severity=str(ctx_in.get("severity") or ""),
            alert_metric=str(ctx_in.get("metric") or ""),
            alert_value=str(ctx_in.get("value") if ctx_in.get("value") is not None else "-"),
            alert_threshold=str(ctx_in.get("threshold") if ctx_in.get("threshold") is not None else "-"),
            alert_rule_name=str(ctx_in.get("rule_name") or title),
            detail=body,
        )
        if ctx_in.get("server_name") and not values.get("server_name"):
            values["server_name"] = str(ctx_in["server_name"])

        if custom_tpl is not None:
            tpl_to_render = custom_tpl
        else:
            tpl_to_render = {
                "embed_enabled": True,
                "embed_title": title,
                "embed_description": body,
                "embed_color": color_hex,
                "embed_thumbnail_url": "{server_icon_url}",
                "embed_footer": "SectorTail Alerts",
                "embed_timestamp": True,
            }

        payload, attachments = render_discord_payload(
            tpl_to_render,
            values,
            server_icon_path=server_icon_path,
            context_kind="alert",
            allow_mentions=bool(tpl_to_render.get("allow_mentions")),
        )

        if target["mode"] == "webhook":
            ok, _status, msg, _detail = await deliver_via_webhook(
                target["webhook_url"],
                payload,
                attachments=attachments,
                timeout=_SEND_TIMEOUT_SECONDS,
                http_client_cls=httpx.AsyncClient,
            )
            if ok:
                return "ok"
            if msg == "discord_webhook_timeout":
                return "delivery_timeout"
            return "delivery_error"

        ok, _status, msg, _detail = await deliver_via_bot_rest(
            target["bot_token"],
            target["channel_id"],
            payload,
            attachments=attachments,
            timeout=_SEND_TIMEOUT_SECONDS,
            http_client_cls=httpx.AsyncClient,
        )
        if ok:
            return "ok"
        if msg == "discord_bot_timeout":
            return "delivery_timeout"
        return "delivery_error"
    except asyncio.TimeoutError:
        logger.warning("discord alert delivery timeout")
        return "delivery_timeout"
    except Exception as exc:  # noqa: BLE001
        logger.warning("discord send failed: %s", type(exc).__name__)
        return "delivery_error"


async def _send_generic_webhook(title: str, body: str, payload: Dict[str, Any]) -> str:
    """
    EN: Post structured JSON payload to generic webhook URL with SSRF validation.
    JA: SSRF 検証を行った上で汎用 Webhook URL へ構造化 JSON ペイロードを送信する。
    """
    url = await _get_secret_setting("alert_webhook_url")
    if not url:
        return "not_configured"
    # EN: Validate webhook URL against SSRF threats immediately before delivery.
    # JA: 送信直前に URL を再検証し、SSRF および DNS リバインディング攻撃を防止する。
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
    """
    EN: Synchronous SMTP delivery worker invoked via asyncio.to_thread.
    JA: asyncio.to_thread 経由で呼び出される同期 SMTP 送信ワーカー。
    """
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
    """
    EN: Deliver email notification asynchronously via configured SMTP settings.
    JA: 設定された SMTP 設定情報を用いてメール通知を非同期送信する。
    """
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
    incident_id: Optional[str] = None,
    rule_name: str = "",
) -> Dict[str, str]:
    """
    EN: Dispatch alert notification across all specified channels with isolated error handling.
    JA: 例外をチャネルごとに隔離しながら、指定された全チャネルへアラート通知を並行配送する。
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
        "incident_id": incident_id,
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
    web_kind = "alert_fired" if kind == "fire" else ("alert_resolved" if kind == "resolve" else kind)
    for ch in channels:
        if ch == CHANNEL_WEB:
            tasks.append(
                _send_web(
                    ch,
                    title,
                    body,
                    server_id,
                    incident_id=incident_id,
                    severity=severity,
                    kind=web_kind,
                )
            )
        elif ch == CHANNEL_DISCORD:
            tasks.append(
                _send_discord(
                    title,
                    body,
                    server_id,
                    alert_context={
                        "kind": kind,
                        "severity": severity,
                        "server_name": server_name,
                        "metric": metric,
                        "value": _format_alert_number(value, unit),
                        "threshold": _format_alert_number(threshold, unit),
                        "rule_name": rule_name or metric,
                    },
                )
            )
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


async def send_test_channel(channel: str, lang: Optional[str] = None) -> str:
    """
    EN: Send a localized test alert notification to email or generic webhook channel.
    JA: 指定されたメールまたは汎用 Webhook チャネルへローカライズ済みのテスト通知を送信する。
    """
    from datetime import datetime, timezone

    from services.i18n_helper import translate

    lang_code = lang or (await _get_setting("language", "ja_JP")) or "ja_JP"
    title = translate("alerts.test_notify_title", lang_code)
    body = translate("alerts.test_notify_body", lang_code)
    if title == "alerts.test_notify_title":
        title = "[SectorTail] Test Alert Notification"
    if body == "alerts.test_notify_body":
        body = "This is a test notification from SectorTail Alert Settings."

    if channel == CHANNEL_EMAIL:
        return await _send_email(title, body)
    if channel == CHANNEL_DISCORD:
        is_ja = lang_code.lower().startswith("ja")
        return await _send_discord(
            title,
            body,
            None,
            alert_context={
                "kind": "test",
                "severity": "info",
                "server_name": "SectorTail ホスト" if is_ja else "SectorTail Host",
                "metric": "test_metric",
                "value": "42%",
                "threshold": "80%",
                "rule_name": title,
            },
        )
    if channel == CHANNEL_WEBHOOK:
        payload = {
            "type": "sectortail.alert.test",
            "severity": "info",
            "title": title,
            "body": body,
            "sent_at": datetime.now(timezone.utc).isoformat(),
        }
        return await _send_generic_webhook(title, body, payload)
    return "unsupported"
