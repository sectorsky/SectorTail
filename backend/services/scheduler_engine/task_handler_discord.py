# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Scheduler task handler executing Discord webhook notifications and bot message dispatches via REST API.
JA: Discord Webhook 通知および REST API 経由の Bot メッセージ送信を実行するスケジューラタスクハンドラ。
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any, Optional

import httpx
from core.config import APP_VERSION
from core.crypto import decrypt_str
from models import DiscordCredentialSet
from sqlalchemy import select

from services.discord_credentials import SNOWFLAKE_RE, normalize_bot_token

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
) -> tuple[Optional[int], Optional[str], Optional[str]]:
    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as client:
            resp = await client.post(url, json=payload)
        text = resp.text or ""
        if len(text) > 2000:
            text = text[:2000] + "...(truncated)"
        return int(resp.status_code), text, None
    except httpx.TimeoutException as exc:
        return None, None, f"timeout:{str(exc)}"
    except httpx.HTTPError as exc:
        return None, None, f"http_error:{str(exc)}"
    except Exception as exc:  # noqa: BLE001
        return None, None, f"error:{str(exc)}"


# ---------------------------------------------------------------------------
# Bot REST API 送信 (Gateway 接続を行わず POST /channels/{id}/messages を直接実行)
# ---------------------------------------------------------------------------
async def _send_bot_rest(
    token: str,
    channel_id: str,
    payload: dict[str, Any],
    timeout: float = 15.0,
) -> tuple[bool, str, dict[str, Any]]:
    """
    EN: Send a message as a Discord bot using Discord REST API v10 with normalized Authorization header.
    JA: Discord REST API v10 を直接呼び出し、正規化された Authorization ヘッダを用いて Bot メッセージを送信する。
    """
    clean_token = normalize_bot_token(token)
    if not clean_token:
        return False, "bot_token_empty", {}

    clean_channel = str(channel_id or "").strip()
    if not SNOWFLAKE_RE.match(clean_channel):
        return False, "channel_id_invalid", {"channel_id": clean_channel}

    endpoint = f"{_DISCORD_API_BASE}/channels/{clean_channel}/messages"
    headers = {
        "Authorization": f"Bot {clean_token}",
        "Content-Type": "application/json",
        "User-Agent": _discord_user_agent(),
    }

    try:
        async with httpx.AsyncClient(timeout=max(1.0, float(timeout)), follow_redirects=False) as client:
            resp = await client.post(endpoint, headers=headers, json=payload)
    except httpx.TimeoutException as exc:
        return False, "discord_bot_timeout", {"channel_id": clean_channel, "error": str(exc)[:300]}
    except httpx.HTTPError as exc:
        return False, "discord_bot_network_error", {"channel_id": clean_channel, "error": str(exc)[:300]}
    except Exception as exc:  # noqa: BLE001
        return False, "discord_bot_network_error", {"channel_id": clean_channel, "error": str(exc)[:300]}

    status = int(resp.status_code)
    text = resp.text or ""
    discord_code, err_msg = _parse_discord_error_body(text)

    if 200 <= status < 300:
        msg_id = None
        try:
            body_obj = json.loads(text) if text else {}
            if isinstance(body_obj, dict):
                msg_id = body_obj.get("id")
        except (json.JSONDecodeError, TypeError):
            pass
        detail: dict[str, Any] = {"status_code": status, "channel_id": clean_channel}
        if msg_id:
            detail["message_id"] = str(msg_id)
        return True, "sent", detail

    fail_detail: dict[str, Any] = {
        "status_code": status,
        "channel_id": clean_channel,
    }
    if discord_code is not None:
        fail_detail["discord_code"] = discord_code
    if err_msg:
        fail_detail["error"] = err_msg

    if status == 401:
        return False, "discord_bot_unauthorized", fail_detail
    if status == 403:
        if discord_code == 50001:
            return False, "discord_bot_missing_access", fail_detail
        if discord_code == 50013:
            return False, "discord_bot_missing_permissions", fail_detail
        return False, "discord_bot_forbidden", fail_detail
    if status == 404:
        return False, "discord_bot_channel_not_found", fail_detail
    if status == 400:
        return False, "discord_bot_bad_request", fail_detail
    if status == 429:
        try:
            parsed_429 = json.loads(text) if text else {}
            if isinstance(parsed_429, dict) and parsed_429.get("retry_after") is not None:
                fail_detail["retry_after"] = parsed_429.get("retry_after")
        except (json.JSONDecodeError, TypeError):
            pass
        return False, "discord_bot_rate_limited", fail_detail
    if status >= 500:
        return False, "discord_bot_server_error", fail_detail
    return False, f"discord_bot_http_{status}", fail_detail


async def _send_via_bot(
    ctx: Optional[TaskExecContext],
    token: str,
    channel_id: str,
    payload: dict[str, Any],
    *,
    timeout: float = 15.0,
) -> tuple[bool, str, dict[str, Any]]:
    """
    EN: Dispatch scheduled Discord bot message strictly using credential token over REST API.
    JA: スケジューラ資格情報のトークンを使用して Discord REST API 経由で確実に Bot メッセージを送信する。
    """
    _ = ctx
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
@register("discord_send")
async def _h_discord_send(ctx: TaskExecContext) -> TaskExecResult:
    params = ctx.params
    mode = str(params.get("mode") or "webhook").lower().strip()
    timeout = max(1, int(params.get("timeout_seconds") or 15))
    payload = _build_payload(params)
    if not payload:
        return TaskExecResult(ok=False, message="discord_payload_empty")

    if mode == "webhook":
        return await _exec_webhook(ctx, payload, timeout)
    if mode == "bot":
        return await _exec_bot(ctx, payload, timeout)
    return TaskExecResult(ok=False, message=f"unknown_mode:{mode}")


async def _exec_webhook(
    ctx: TaskExecContext,
    payload: dict[str, Any],
    timeout: int,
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

    ok, msg, rest_detail = await _send_via_bot(ctx, token, channel_id, payload, timeout=float(timeout))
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
