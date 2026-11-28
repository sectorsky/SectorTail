# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Scheduler task handler executing Discord webhook notifications and bot message dispatches.
JA: Discord Webhook通知およびBotメッセージ送信タスクを実行するスケジューラハンドラ。
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any, Optional

import httpx
from core.crypto import decrypt_str
from models import DiscordCredentialSet
from sqlalchemy import select

from .task_handlers import TaskExecContext, TaskExecResult, register

logger = logging.getLogger(__name__)


_MASK = "********"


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
    if not cred or not cred.secret_value:
        return ""
    try:
        return decrypt_str(cred.secret_value) or ""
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
        return None, None, f"timeout:{exc}"
    except httpx.HTTPError as exc:
        return None, None, f"http_error:{exc}"
    except Exception as exc:  # noqa: BLE001
        return None, None, f"error:{exc}"


def _build_discord_embeds(payload: dict[str, Any]) -> list[Any]:
    """
    EN: Convert normalized Discord embed dictionaries into discord.Embed objects for bot client transmission.
    JA: 正規化済み Embed 辞書配列を Bot クライアント送信用の discord.Embed オブジェクト群へ変換する。
    """
    from discord import Embed

    embeds_raw = payload.get("embeds") or []
    embeds: list[Any] = []
    for e in embeds_raw if isinstance(embeds_raw, list) else []:
        if not isinstance(e, dict):
            continue
        eb = Embed(
            title=e.get("title") or None,
            description=e.get("description") or None,
            color=e.get("color") if isinstance(e.get("color"), int) else None,
        )
        for f in e.get("fields") or []:
            if not isinstance(f, dict):
                continue
            eb.add_field(
                name=str(f.get("name") or "")[:256],
                value=str(f.get("value") or "")[:1024],
                inline=bool(f.get("inline")),
            )
        if isinstance(e.get("footer"), dict):
            eb.set_footer(text=str(e["footer"].get("text") or "")[:2048])
        if isinstance(e.get("thumbnail"), dict):
            eb.set_thumbnail(url=str(e["thumbnail"].get("url") or ""))
        if isinstance(e.get("image"), dict):
            eb.set_image(url=str(e["image"].get("url") or ""))
        embeds.append(eb)
    return embeds


# ---------------------------------------------------------------------------
# Bot 送信 (services.discord_service.DiscordService を再利用)
# ---------------------------------------------------------------------------
async def _send_via_bot(
    ctx: TaskExecContext,
    token: str,
    channel_id: str,
    payload: dict[str, Any],
) -> tuple[bool, str]:
    """
    EN: Send a message using an active managed DiscordService bot when running, otherwise fall back to an ephemeral client.
    JA: 稼働中の DiscordService 管理 Bot が存在する場合はそれを再利用して送信し、未稼働時のみ一時クライアントを起動する。
    """
    try:
        import discord
    except ImportError:
        return False, "discord_lib_unavailable"

    content = payload.get("content") or None
    embeds = _build_discord_embeds(payload)

    target_server_id = ctx.server_id or (ctx.params.get("server_id") if isinstance(ctx.params, dict) else None)
    if target_server_id:
        try:
            from services.discord_service import get_discord_service

            svc = get_discord_service()
            running_bot = svc.bots.get(str(target_server_id))
            is_closed = bool(running_bot.is_closed()) if running_bot and hasattr(running_bot, "is_closed") else False
            if running_bot is not None and not is_closed:
                try:
                    ch_id_int = int(channel_id)
                except Exception:  # noqa: BLE001
                    return False, "channel_id_invalid"
                ch = running_bot.get_channel(ch_id_int)
                if ch is None and hasattr(running_bot, "fetch_channel"):
                    ch = await running_bot.fetch_channel(ch_id_int)
                if ch is not None:
                    kwargs: dict[str, Any] = {}
                    if content:
                        kwargs["content"] = content
                    if embeds:
                        if len(embeds) == 1:
                            kwargs["embed"] = embeds[0]
                        else:
                            kwargs["embeds"] = embeds
                    await ch.send(**{k: v for k, v in kwargs.items() if v is not None})
                    return True, "sent_via_managed_bot"
        except Exception as exc:  # noqa: BLE001
            logger.debug("Managed Discord bot reuse failed; falling back to ephemeral client: %s", exc)

    intents = discord.Intents.default()
    client = discord.Client(intents=intents)
    sent_result = {"ok": False, "msg": "not_started"}

    @client.event
    async def on_ready():  # type: ignore
        try:
            try:
                ch_id_int = int(channel_id)
            except Exception:  # noqa: BLE001
                sent_result["msg"] = "channel_id_invalid"
                return
            ch = client.get_channel(ch_id_int)
            if ch is None:
                ch = await client.fetch_channel(ch_id_int)
            kwargs: dict[str, Any] = {}
            if content:
                kwargs["content"] = content
            if embeds:
                if len(embeds) == 1:
                    kwargs["embed"] = embeds[0]
                else:
                    kwargs["embeds"] = embeds
            await ch.send(**{k: v for k, v in kwargs.items() if v is not None})
            sent_result["ok"] = True
            sent_result["msg"] = "sent"
        except Exception as exc:  # noqa: BLE001
            sent_result["ok"] = False
            sent_result["msg"] = f"bot_send_failed:{exc}"
        finally:
            try:
                await client.close()
            except Exception:  # noqa: BLE001
                pass

    try:
        await client.start(token)
    except Exception as exc:  # noqa: BLE001
        return False, f"bot_login_failed:{exc}"
    finally:
        # タイムアウト / キャンセル経路で close が走らなかった場合のセーフティネット。
        try:
            if not client.is_closed():
                await client.close()
        except Exception:  # noqa: BLE001
            pass
    return bool(sent_result["ok"]), str(sent_result["msg"])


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
    import asyncio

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
    # チャンネルID: 資格情報セット側 > params 側
    channel_id = (cred.default_channel_id or "").strip()
    if not channel_id:
        channel_id = str(params.get("channel_id") or "").strip()
    if not channel_id:
        return TaskExecResult(
            ok=False,
            message="bot_channel_id_required",
            detail={"mode": "bot", "credential_id": cred_id, "token": _MASK},
        )

    try:
        ok, msg = await asyncio.wait_for(
            _send_via_bot(ctx, token, channel_id, payload),
            timeout=float(timeout),
        )
    except asyncio.TimeoutError:
        return TaskExecResult(
            ok=False,
            message="discord_bot_timeout",
            detail={
                "mode": "bot",
                "credential_id": cred_id,
                "channel_id": channel_id,
                "token": _MASK,
                "timeout_seconds": timeout,
            },
        )
    except Exception as exc:  # noqa: BLE001
        return TaskExecResult(
            ok=False,
            message=f"discord_bot_failed:{exc}",
            detail={
                "mode": "bot",
                "credential_id": cred_id,
                "channel_id": channel_id,
                "token": _MASK,
            },
        )

    return TaskExecResult(
        ok=ok,
        message=f"discord_bot:{msg}",
        detail={
            "mode": "bot",
            "credential_id": cred_id,
            "channel_id": channel_id,
            "token": _MASK,
        },
    )
