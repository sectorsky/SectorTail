# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Automation task handler executing Discord webhook notifications and bot message dispatches via REST API.
JA: Discord Webhook 通知および REST API 経由の Bot メッセージ送信を実行するオートメーションタスクハンドラ。
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any, Optional

import httpx
from core.config import APP_VERSION
from core.crypto import decrypt_str
from models import DiscordCredentialSet, MinecraftServer
from sqlalchemy import select

from services.discord_credentials import normalize_bot_token
from services.discord_delivery_service import (
    deliver_via_bot_rest,
    deliver_via_webhook,
    render_discord_payload,
)
from services.discord_placeholder_service import build_discord_placeholder_context

from .state_tracker import AutomationStateTracker
from .task_handlers import TaskExecContext, TaskExecResult, register

logger = logging.getLogger(__name__)


_MASK = "********"
_DISCORD_API_BASE = "https://discord.com/api/v10"


def _discord_user_agent() -> str:
    """
    EN: Build compliant Discord REST User-Agent string derived from SectorTail version metadata.
    JA: SectorTail バージョンメタデータから Discord REST API 準拠の User-Agent ヘッダ文字列を生成する。
    """
    return f"DiscordBot (https://github.com/sectorsky/SectorTail, {APP_VERSION})"


# ---------------------------------------------------------------------------
# 資格情報セット解決
# ---------------------------------------------------------------------------
async def _resolve_credential(
    db: Any,
    credential_id: str,
    kind_expected: str,
    *,
    profile_server_id: Optional[str] = None,
) -> Optional[DiscordCredentialSet]:
    """
    EN: Resolve DiscordCredentialSet from database by ID verifying credential type, active flag, and server boundary.
    JA: 認証情報 ID から DB 上の DiscordCredentialSet を解決し、種別・有効性・サーバー所属境界を検証する。
    """
    if not credential_id:
        return None
    res = await db.execute(select(DiscordCredentialSet).where(DiscordCredentialSet.id == credential_id))
    cred = res.scalar_one_or_none()
    if not cred:
        return None
    if cred.kind != kind_expected:
        return None
    if not cred.is_enabled:
        return None
    if profile_server_id and cred.scope == "server" and cred.server_id != profile_server_id:
        return None
    return cred


def _decrypt_secret(cred: DiscordCredentialSet) -> str:
    """
    EN: Decrypt credential secret at execution time and normalize bot tokens or trim URLs safely.
    JA: 実行時にのみ資格情報の暗号化シークレットを復号し、Bot トークン正規化または URL トリムを行う。
    """
    if not cred or not cred.secret_value:
        return ""
    try:
        plain = decrypt_str(cred.secret_value) or ""
        if getattr(cred, "kind", "") == "bot":
            return normalize_bot_token(plain)
        return plain.strip()
    except Exception:  # noqa: BLE001
        logger.warning("discord credential decrypt failed (id=%s)", cred.id)
        return ""


# ---------------------------------------------------------------------------
# Embed payload 構築
# ---------------------------------------------------------------------------
def _hex_to_int(hex_str: Any) -> Optional[int]:
    if not isinstance(hex_str, str):
        return None
    s = hex_str.strip().lstrip("#")
    if not s:
        return None
    try:
        return int(s, 16)
    except ValueError:
        return None


def _build_embed(params: dict[str, Any]) -> Optional[dict[str, Any]]:
    """params から Discord Embed dict を構築。空なら None。"""
    if not params.get("embed_enabled"):
        return None
    embed: dict[str, Any] = {}
    title = (params.get("embed_title") or "").strip() if isinstance(params.get("embed_title"), str) else ""
    desc = (params.get("embed_description") or "").strip() if isinstance(params.get("embed_description"), str) else ""
    if title:
        embed["title"] = title[:256]
    if desc:
        embed["description"] = desc[:4096]
    color = _hex_to_int(params.get("embed_color"))
    if color is not None:
        embed["color"] = color
    footer = (params.get("embed_footer") or "").strip() if isinstance(params.get("embed_footer"), str) else ""
    if footer:
        embed["footer"] = {"text": footer[:2048]}
    if params.get("embed_timestamp"):
        embed["timestamp"] = datetime.now(timezone.utc).isoformat()
    thumb = (
        (params.get("embed_thumbnail_url") or "").strip() if isinstance(params.get("embed_thumbnail_url"), str) else ""
    )
    if thumb:
        embed["thumbnail"] = {"url": thumb}
    image = (params.get("embed_image_url") or "").strip() if isinstance(params.get("embed_image_url"), str) else ""
    if image:
        embed["image"] = {"url": image}

    raw_fields = params.get("embed_fields")
    if isinstance(raw_fields, list) and raw_fields:
        fields_out: list[dict[str, Any]] = []
        for f in raw_fields[:25]:  # Discord 上限 25
            if not isinstance(f, dict):
                continue
            name = str(f.get("name") or "").strip()
            value = str(f.get("value") or "").strip()
            if not name or not value:
                continue
            fields_out.append(
                {
                    "name": name[:256],
                    "value": value[:1024],
                    "inline": bool(f.get("inline")),
                }
            )
        if fields_out:
            embed["fields"] = fields_out

    return embed or None


def _build_payload(params: dict[str, Any]) -> dict[str, Any]:
    """Webhook / Bot 共通の最終 JSON payload を構築。"""
    payload: dict[str, Any] = {}
    content = params.get("content")
    if isinstance(content, str) and content.strip():
        payload["content"] = content.strip()[:2000]
    embed = _build_embed(params)
    if embed:
        payload["embeds"] = [embed]

    # raw JSON 上書き (上級者向け)
    raw = params.get("raw_payload_json")
    if isinstance(raw, str) and raw.strip():
        try:
            raw_obj = json.loads(raw)
            if isinstance(raw_obj, dict):
                # raw_obj を最後にマージして優先させる
                payload = {**payload, **raw_obj}
        except Exception:  # noqa: BLE001
            logger.info("discord_send: raw_payload_json invalid; ignored")

    return payload


def _parse_discord_error_body(text: str) -> tuple[Optional[int], str]:
    """
    EN: Safely extract Discord API numeric error code and sanitized message string without secrets.
    JA: Discord API 応答 JSON から秘密情報を含まないエラーコードと簡易エラーメッセージを抽出する。
    """
    if not text:
        return None, ""
    try:
        parsed = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return None, text[:300]
    if not isinstance(parsed, dict):
        return None, text[:300]
    code_raw = parsed.get("code")
    code: Optional[int] = int(code_raw) if isinstance(code_raw, int) else None
    msg = str(parsed.get("message") or "")[:300]
    return code, msg


# ---------------------------------------------------------------------------
# Webhook 送信
# ---------------------------------------------------------------------------
async def _send_webhook(
    url: str,
    payload: dict[str, Any],
    timeout: float,
    *,
    attachments: tuple[tuple[str, bytes, str], ...] | list[tuple[str, bytes, str]] = (),
) -> tuple[Optional[int], Optional[str], Optional[str]]:
    ok, status, msg, detail = await deliver_via_webhook(
        url,
        payload,
        attachments=attachments,
        timeout=timeout,
        http_client_cls=httpx.AsyncClient,
    )
    if status:
        return status, str(detail.get("error") or ""), None if ok or status < 400 else None
    if msg == "discord_webhook_timeout":
        return None, None, f"timeout:{detail.get('error', '')}"
    return None, None, str(detail.get("error") or msg)


# ---------------------------------------------------------------------------
# Bot REST API 送信 (Gateway 接続を行わず POST /channels/{id}/messages を直接実行)
# ---------------------------------------------------------------------------
async def _send_bot_rest(
    token: str,
    channel_id: str,
    payload: dict[str, Any],
    timeout: float = 15.0,
    *,
    attachments: tuple[tuple[str, bytes, str], ...] | list[tuple[str, bytes, str]] = (),
) -> tuple[bool, str, dict[str, Any]]:
    """
    EN: Send a message as a Discord bot using Discord REST API v10 via the shared delivery engine.
    JA: 共通配信エンジンを通じて Discord REST API v10 経由の Bot メッセージを送信する。
    """
    ok, _status, msg, detail = await deliver_via_bot_rest(
        token,
        channel_id,
        payload,
        attachments=attachments,
        timeout=timeout,
        http_client_cls=httpx.AsyncClient,
    )
    return ok, msg, detail


async def _send_via_bot(
    ctx: Optional[TaskExecContext],
    token: str,
    channel_id: str,
    payload: dict[str, Any],
    *,
    timeout: float = 15.0,
    attachments: tuple[tuple[str, bytes, str], ...] | list[tuple[str, bytes, str]] = (),
) -> tuple[bool, str, dict[str, Any]]:
    """
    EN: Dispatch scheduled Discord bot message strictly using credential token over REST API.
    JA: オートメーション資格情報のトークンを使用して Discord REST API 経由で確実に Bot メッセージを送信する。
    """
    _ = ctx
    if attachments:
        return await _send_bot_rest(token, channel_id, payload, timeout=timeout, attachments=attachments)
    return await _send_bot_rest(token, channel_id, payload, timeout=timeout)


async def test_discord_credential(
    cred: DiscordCredentialSet,
    *,
    channel_id_override: Optional[str] = None,
    timeout: float = 10.0,
) -> dict[str, Any]:
    """
    EN: Verify a saved DiscordCredentialSet (Bot REST or SSRF-checked Webhook) by sending a test message.
    JA: 保存済み Discord 資格情報セット（Bot REST または SSRF 検証済み Webhook）へテストメッセージを送信して疎通確認する。
    """
    secret = _decrypt_secret(cred)
    if not secret:
        return {"ok": False, "message": "secret_empty", "status_code": None}

    embed_payload: dict[str, Any] = {
        "embeds": [
            {
                "title": "SectorTail Discord Test",
                "description": f"Credential: {cred.name}",
                "color": 0x57F287,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        ]
    }

    if cred.kind == "bot":
        eff_channel = str(channel_id_override or "").strip() or (cred.default_channel_id or "").strip()
        if not eff_channel:
            return {"ok": False, "message": "bot_channel_id_required", "status_code": None}
        ok, msg, detail = await _send_bot_rest(secret, eff_channel, embed_payload, timeout=timeout)
        return {
            "ok": ok,
            "message": msg,
            "status_code": detail.get("status_code"),
            "discord_code": detail.get("discord_code"),
            "error": detail.get("error"),
            "channel_id": detail.get("channel_id") or eff_channel,
        }

    from services.webhook_guard import validate_webhook_url

    is_safe, reason = await validate_webhook_url(secret, resolve_dns=True)
    if not is_safe:
        return {"ok": False, "message": f"discord_webhook_blocked:{reason}", "status_code": None, "error": reason}

    status, resp_text, error = await _send_webhook(secret, embed_payload, timeout=timeout)
    if error:
        return {"ok": False, "message": f"discord_webhook_failed:{error}", "status_code": status, "error": error}
    if status is None:
        return {"ok": False, "message": "discord_no_response", "status_code": None}
    ok = status < 400
    _code, err_msg = _parse_discord_error_body(resp_text or "")
    return {
        "ok": ok,
        "message": "sent" if ok else f"discord_webhook_{status}",
        "status_code": status,
        "error": err_msg if not ok else None,
    }


# ---------------------------------------------------------------------------
# discord_send ハンドラ
# ---------------------------------------------------------------------------
async def _resolve_target_server(ctx: TaskExecContext) -> Any:
    sid = ctx.server_id
    if not sid or ctx.db is None:
        return None
    try:
        return (await ctx.db.execute(select(MinecraftServer).where(MinecraftServer.id == str(sid)))).scalar_one_or_none()
    except Exception:  # noqa: BLE001
        return None


def _extract_player_context(server_id: str, trigger_meta: dict[str, Any]) -> tuple[str, str, str, str]:
    """
    EN: Extract player identity fields strictly from trigger_meta, enriching missing attributes from the volatile identity cache.
    JA: trigger_meta からプレイヤー識別子を取り出し、不足項目のみ揮発性識別子キャッシュから補完する。
    """
    player_name = str(trigger_meta.get("player") or "").strip()
    xuid = str(trigger_meta.get("xuid") or "").strip()
    player_uuid = str(trigger_meta.get("uuid") or "").strip()
    edition = str(trigger_meta.get("edition") or "").strip()
    if player_name and server_id:
        try:
            ident = AutomationStateTracker.instance().get_player_identity(server_id, player_name)
            if not xuid:
                xuid = str(ident.get("xuid") or "").strip()
            if not player_uuid:
                player_uuid = str(ident.get("uuid") or "").strip()
            if not edition:
                edition = str(ident.get("edition") or "").strip()
        except Exception:  # noqa: BLE001
            pass
    return player_name, xuid, player_uuid, edition


@register("discord_send")
async def _h_discord_send(ctx: TaskExecContext) -> TaskExecResult:
    params = ctx.params
    mode = str(params.get("mode") or "webhook").lower().strip()
    timeout = max(1, int(params.get("timeout_seconds") or 15))
    server = await _resolve_target_server(ctx)
    eff_sid = str(getattr(server, "id", "") or ctx.server_id or "").strip()
    tmeta = getattr(ctx, "trigger_meta", None) or {}
    svars = getattr(ctx, "shared_vars", None) or {}
    player_name, player_xuid, player_uuid, player_edition = _extract_player_context(eff_sid, tmeta)
    task_label = str((ctx.task or {}).get("label") or "").strip() or str(ctx.task_type or "discord_send")
    event_kind = str(tmeta.get("event_kind") or "").strip()
    event_detail = str(tmeta.get("detail") or "").strip()

    values, server_icon_path = await build_discord_placeholder_context(
        server=server,
        server_id=eff_sid,
        player_name=player_name,
        player_xuid=player_xuid,
        player_uuid=player_uuid,
        player_edition=player_edition,
        event=event_kind,
        event_label=event_kind,
        detail=event_detail,
        profile_name=str(getattr(ctx.profile, "name", "") or ""),
        task_name=task_label,
        trigger_reason=str(tmeta.get("trigger_reason") or ctx.run_mode or ""),
        backup_filename=str(svars.get("backup_filename") or tmeta.get("backup_filename") or ""),
        backup_size=str(svars.get("backup_size") or tmeta.get("backup_size") or ""),
        db=ctx.db,
    )
    payload, attachments = render_discord_payload(
        params,
        values,
        server_icon_path=server_icon_path,
        context_kind="automation",
        allow_mentions=bool(params.get("allow_mentions")),
        raw_payload_json=str(params.get("raw_payload_json") or ""),
    )
    if not payload.get("content") and not payload.get("embeds") and not attachments:
        return TaskExecResult(ok=False, message="discord_payload_empty")

    if mode == "webhook":
        return await _exec_webhook(ctx, payload, timeout, attachments=attachments)
    if mode == "bot":
        return await _exec_bot(ctx, payload, timeout, attachments=attachments)
    return TaskExecResult(ok=False, message=f"unknown_mode:{mode}")


async def _exec_webhook(
    ctx: TaskExecContext,
    payload: dict[str, Any],
    timeout: int,
    *,
    attachments: list[tuple[str, bytes, str]] | tuple[tuple[str, bytes, str], ...] = (),
) -> TaskExecResult:
    params = ctx.params
    cred_id = str(params.get("webhook_credential_id") or "").strip()
    direct_url = str(params.get("webhook_url") or "").strip()

    url = ""
    profile_server_id = getattr(ctx.profile, "server_id", None)
    if cred_id:
        cred = await _resolve_credential(
            ctx.db,
            cred_id,
            "webhook",
            profile_server_id=profile_server_id,
        )
        if not cred:
            return TaskExecResult(ok=False, message="webhook_credential_not_found")
        url = _decrypt_secret(cred)
    if not url and direct_url:
        url = direct_url
    if not url:
        return TaskExecResult(ok=False, message="webhook_url_required")

    from services.webhook_guard import validate_webhook_url

    is_safe, reason = await validate_webhook_url(url, resolve_dns=True)
    if not is_safe:
        return TaskExecResult(
            ok=False,
            message=f"discord_webhook_blocked:{reason}",
            detail={
                "mode": "webhook",
                "status_code": None,
                "url": _MASK,
                "credential_id": cred_id or None,
                "error": reason,
            },
        )

    if attachments:
        status, response_text, error = await _send_webhook(url, payload, float(timeout), attachments=attachments)
    else:
        status, response_text, error = await _send_webhook(url, payload, float(timeout))
    detail: dict[str, Any] = {
        "mode": "webhook",
        "status_code": status,
        # URL は決して平文で残さない
        "url": _MASK,
        "credential_id": cred_id or None,
    }
    if response_text is not None:
        detail["response_preview"] = response_text
    if error:
        detail["error"] = error
        return TaskExecResult(ok=False, message=f"discord_webhook_failed:{error}", detail=detail)
    if status is None:
        return TaskExecResult(ok=False, message="discord_no_response", detail=detail)
    ok = status < 400
    return TaskExecResult(
        ok=ok,
        message=f"discord_webhook_{status}",
        detail=detail,
    )


async def _exec_bot(
    ctx: TaskExecContext,
    payload: dict[str, Any],
    timeout: int,
    *,
    attachments: list[tuple[str, bytes, str]] | tuple[tuple[str, bytes, str], ...] = (),
) -> TaskExecResult:
    params = ctx.params
    cred_id = str(params.get("bot_credential_id") or "").strip()
    if not cred_id:
        return TaskExecResult(ok=False, message="bot_credential_required")
    profile_server_id = getattr(ctx.profile, "server_id", None)
    cred = await _resolve_credential(
        ctx.db,
        cred_id,
        "bot",
        profile_server_id=profile_server_id,
    )
    if not cred:
        return TaskExecResult(ok=False, message="bot_credential_not_found")
    token = _decrypt_secret(cred)
    if not token:
        return TaskExecResult(ok=False, message="bot_token_empty")
    # EN: Prefer task-level channel_id override when provided, falling back to credential's default_channel_id.
    # JA: タスク側でチャンネル ID が指定されていれば優先し、空欄時は資格情報セットの既定チャンネル ID を使用する。
    channel_id = str(params.get("channel_id") or "").strip()
    if not channel_id:
        channel_id = (cred.default_channel_id or "").strip()
    if not channel_id:
        return TaskExecResult(
            ok=False,
            message="bot_channel_id_required",
            detail={"mode": "bot", "credential_id": cred_id, "token": _MASK},
        )

    ok, msg, rest_detail = await _send_via_bot(
        ctx, token, channel_id, payload, timeout=float(timeout), attachments=attachments
    )
    detail: dict[str, Any] = {
        "mode": "bot",
        "credential_id": cred_id,
        "channel_id": channel_id,
        "token": _MASK,
        **rest_detail,
    }
    return TaskExecResult(
        ok=ok,
        message=f"discord_bot:{msg}",
        detail=detail,
    )
