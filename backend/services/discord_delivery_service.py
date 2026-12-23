# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Shared Discord payload renderer and multipart-capable delivery engine for Webhooks, REST Bot v10, and Gateway bots.
JA: Webhook・REST Bot v10・Gateway Bot 共通の Discord ペイロード描画および multipart 添付対応送信エンジン。
"""

from __future__ import annotations

import io
import json
import os
import re
from datetime import datetime, timezone
from typing import Any, Optional, Sequence
from urllib.parse import urlparse

import httpx
from core.config import APP_VERSION
from core.logging import get_logger

from services.discord_credentials import SNOWFLAKE_RE, normalize_bot_token
from services.discord_placeholder_service import (
    SERVER_ICON_ATTACHMENT_NAME,
    expand_discord_placeholders,
)

logger = get_logger(__name__)

_DISCORD_API_BASE = "https://discord.com/api/v10"
_CONTROL_CHAR_RE = re.compile(r"[\x00-\x1f\x7f]")
_MAX_ICON_BYTES = 8 * 1024 * 1024
_RESERVED_USERNAME_RE = re.compile(r"(discord|clyde)", re.IGNORECASE)
_PLACEHOLDER_TOKEN_RE = re.compile(r"\{[a-zA-Z0-9_]+\}")
_MARKDOWN_DECORATION_RE = re.compile(r"[`*_~\s]+")


def _is_effectively_empty_field_value(raw_template: str, expanded: str) -> bool:
    """
    EN: Treat fields that contain placeholders and collapse to only Markdown wrappers (e.g. ``) as empty.
    JA: プレースホルダー展開後に Markdown 装飾記号（`` 等）しか残らない Embed フィールドを空と判定する。
    """
    if not expanded.strip():
        return True
    if not _PLACEHOLDER_TOKEN_RE.search(raw_template):
        return False
    static_part = _MARKDOWN_DECORATION_RE.sub("", _PLACEHOLDER_TOKEN_RE.sub("", raw_template))
    expanded_part = _MARKDOWN_DECORATION_RE.sub("", expanded)
    return static_part == "" and expanded_part == ""


def _discord_user_agent() -> str:
    return f"DiscordBot (https://github.com/sectorsky/SectorTail, {APP_VERSION})"


def sanitize_webhook_username(raw: str) -> str:
    """
    EN: Clean webhook display usernames to comply with Discord length and reserved-word constraints.
    JA: Discord の長さ上限および予約語制約（discord / clyde）に適合するよう Webhook 表示名を無害化する。
    """
    cleaned = _CONTROL_CHAR_RE.sub(" ", str(raw or "")).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    if not cleaned:
        return ""
    cleaned = _RESERVED_USERNAME_RE.sub(lambda m: m.group(0)[0] + "\u200b" + m.group(0)[1:], cleaned)
    return cleaned[:80]


def _hex_to_int(hex_str: Any) -> Optional[int]:
    if isinstance(hex_str, int):
        return hex_str if 0 <= hex_str <= 0xFFFFFF else None
    if not isinstance(hex_str, str):
        return None
    s = hex_str.strip().lstrip("#")
    if not s or len(s) != 6:
        return None
    try:
        val = int(s, 16)
        return val if 0 <= val <= 0xFFFFFF else None
    except ValueError:
        return None


def _is_valid_discord_media_url(url: str, *, allow_attachment: bool) -> bool:
    cand = (url or "").strip()
    if not cand or any(ch.isspace() for ch in cand):
        return False
    if allow_attachment and cand == f"attachment://{SERVER_ICON_ATTACHMENT_NAME}":
        return True
    parsed = urlparse(cand)
    return parsed.scheme in ("https", "http") and bool(parsed.netloc)


def _template_to_dict(template: Any) -> dict[str, Any]:
    if template is None:
        return {}
    if isinstance(template, dict):
        return dict(template)
    if hasattr(template, "model_dump"):
        return template.model_dump()
    return {}


def _load_server_icon_bytes(icon_path: Optional[str]) -> Optional[bytes]:
    if not icon_path or not os.path.isfile(icon_path):
        return None
    try:
        size = os.path.getsize(icon_path)
        if size <= 0 or size > _MAX_ICON_BYTES:
            return None
        with open(icon_path, "rb") as fh:
            return fh.read()
    except OSError as exc:
        logger.debug("Failed to read server icon %s: %s", icon_path, str(exc))
        return None


def _expand_raw_json_values(obj: Any, values: dict[str, str]) -> Any:
    if isinstance(obj, str):
        out, _ = expand_discord_placeholders(obj, values, is_url=False, allow_attachment_sentinel=False)
        return out
    if isinstance(obj, list):
        return [_expand_raw_json_values(item, values) for item in obj]
    if isinstance(obj, dict):
        return {k: _expand_raw_json_values(v, values) for k, v in obj.items()}
    return obj


def _strip_attachment_urls_from_embed(embed: dict[str, Any]) -> None:
    target = f"attachment://{SERVER_ICON_ATTACHMENT_NAME}"
    for key in ("thumbnail", "image"):
        block = embed.get(key)
        if isinstance(block, dict) and block.get("url") == target:
            embed.pop(key, None)
    for key in ("author", "footer"):
        block = embed.get(key)
        if isinstance(block, dict) and block.get("icon_url") == target:
            block.pop("icon_url", None)


def render_discord_payload(
    template: Any,
    values: dict[str, str],
    *,
    server_icon_path: Optional[str] = None,
    context_kind: str = "automation",
    allow_mentions: Optional[bool] = None,
    raw_payload_json: str = "",
) -> tuple[dict[str, Any], list[tuple[str, bytes, str]]]:
    """
    EN: Render a Discord JSON payload and optional multipart attachments from a template and context dict.
        Strips empty or invalid media URLs and enforces safe allowed_mentions rules.
    JA: テンプレートとプレースホルダー辞書から Discord ペイロードおよび添付ファイル一覧を構築する。
        空・無効な画像 URL を安全に除去し、用途に応じた allowed_mentions 制御を適用する。
    """
    tpl = _template_to_dict(template)
    payload: dict[str, Any] = {}
    uses_server_icon = False

    content_raw = str(tpl.get("content") or "")
    if content_raw.strip():
        expanded_content, _ = expand_discord_placeholders(content_raw, values)
        if expanded_content.strip():
            payload["content"] = expanded_content.strip()[:2000]

    wh_user_raw = str(tpl.get("webhook_username") or "")
    if wh_user_raw.strip():
        expanded_user, _ = expand_discord_placeholders(wh_user_raw, values)
        safe_user = sanitize_webhook_username(expanded_user)
        if safe_user:
            payload["username"] = safe_user

    # EN: Discord rejects attachment:// URIs on webhook top-level avatar_url, so disallow the sentinel here.
    # JA: Webhook の avatar_url では attachment:// が受理されないため、ここではセンチネルを許可しない。
    wh_avatar_raw = str(tpl.get("webhook_avatar_url") or "")
    if wh_avatar_raw.strip():
        expanded_avatar, _ = expand_discord_placeholders(
            wh_avatar_raw,
            values,
            is_url=True,
            allow_attachment_sentinel=False,
        )
        if _is_valid_discord_media_url(expanded_avatar, allow_attachment=False):
            payload["avatar_url"] = expanded_avatar

    if tpl.get("embed_enabled"):
        embed: dict[str, Any] = {}
        title_raw = str(tpl.get("embed_title") or "")
        if title_raw.strip():
            title, _ = expand_discord_placeholders(title_raw, values)
            if title.strip():
                embed["title"] = title.strip()[:256]

        desc_raw = str(tpl.get("embed_description") or "")
        if desc_raw.strip():
            desc, _ = expand_discord_placeholders(desc_raw, values)
            if desc.strip():
                embed["description"] = desc.strip()[:4096]

        color = _hex_to_int(tpl.get("embed_color"))
        if color is not None:
            embed["color"] = color

        author_name_raw = str(tpl.get("embed_author_name") or "")
        author_icon_raw = str(tpl.get("embed_author_icon_url") or "")
        author_obj: dict[str, str] = {}
        if author_name_raw.strip():
            aname, _ = expand_discord_placeholders(author_name_raw, values)
            if aname.strip():
                author_obj["name"] = aname.strip()[:256]
        if author_icon_raw.strip():
            aicon, used_icon = expand_discord_placeholders(
                author_icon_raw, values, is_url=True, allow_attachment_sentinel=True
            )
            if _is_valid_discord_media_url(aicon, allow_attachment=True):
                author_obj["icon_url"] = aicon
                uses_server_icon = uses_server_icon or used_icon
        if author_obj.get("name"):
            embed["author"] = author_obj

        footer_text_raw = str(tpl.get("embed_footer") or "")
        footer_icon_raw = str(tpl.get("embed_footer_icon_url") or "")
        footer_obj: dict[str, str] = {}
        if footer_text_raw.strip():
            ftext, _ = expand_discord_placeholders(footer_text_raw, values)
            if ftext.strip():
                footer_obj["text"] = ftext.strip()[:2048]
        if footer_icon_raw.strip():
            ficon, used_icon = expand_discord_placeholders(
                footer_icon_raw, values, is_url=True, allow_attachment_sentinel=True
            )
            if _is_valid_discord_media_url(ficon, allow_attachment=True):
                footer_obj["icon_url"] = ficon
                uses_server_icon = uses_server_icon or used_icon
        if footer_obj.get("text"):
            embed["footer"] = footer_obj

        for raw_key, embed_key in (("embed_thumbnail_url", "thumbnail"), ("embed_image_url", "image")):
            media_raw = str(tpl.get(raw_key) or "")
            if media_raw.strip():
                media_url, used_icon = expand_discord_placeholders(
                    media_raw, values, is_url=True, allow_attachment_sentinel=True
                )
                if _is_valid_discord_media_url(media_url, allow_attachment=True):
                    embed[embed_key] = {"url": media_url}
                    uses_server_icon = uses_server_icon or used_icon

        raw_fields = tpl.get("embed_fields")
        if isinstance(raw_fields, list) and raw_fields:
            fields_out: list[dict[str, Any]] = []
            for entry in raw_fields[:25]:
                if not isinstance(entry, dict):
                    continue
                raw_fname = str(entry.get("name") or "")
                raw_fval = str(entry.get("value") or "")
                fname, _ = expand_discord_placeholders(raw_fname, values)
                fval, _ = expand_discord_placeholders(raw_fval, values)
                if (
                    fname.strip()
                    and not _is_effectively_empty_field_value(raw_fval, fval)
                ):
                    fields_out.append(
                        {
                            "name": fname.strip()[:256],
                            "value": fval.strip()[:1024],
                            "inline": bool(entry.get("inline")),
                        }
                    )
            if fields_out:
                embed["fields"] = fields_out

        if tpl.get("embed_timestamp"):
            embed["timestamp"] = datetime.now(timezone.utc).isoformat()

        if embed:
            payload["embeds"] = [embed]

    attachments: list[tuple[str, bytes, str]] = []
    if uses_server_icon:
        icon_bytes = _load_server_icon_bytes(server_icon_path)
        if icon_bytes is not None:
            attachments.append((SERVER_ICON_ATTACHMENT_NAME, icon_bytes, "image/png"))
        elif payload.get("embeds"):
            _strip_attachment_urls_from_embed(payload["embeds"][0])

    raw_override_had_mentions = False
    if isinstance(raw_payload_json, str) and raw_payload_json.strip():
        try:
            raw_obj = json.loads(raw_payload_json)
            if isinstance(raw_obj, dict):
                expanded_raw = _expand_raw_json_values(raw_obj, values)
                raw_override_had_mentions = "allowed_mentions" in expanded_raw
                payload = {**payload, **expanded_raw}
        except (json.JSONDecodeError, TypeError):
            logger.info("discord_delivery: raw_payload_json invalid; ignored")

    if context_kind == "chat_relay":
        # EN: Always suppress mentions on relayed Minecraft chat to prevent abuse by players.
        # JA: プレイヤー発言経由のメンション悪用を防ぐため、チャット中継では常に全メンションを抑止する。
        payload["allowed_mentions"] = {"parse": []}
    elif not raw_override_had_mentions:
        eff_allow = bool(tpl.get("allow_mentions") if allow_mentions is None else allow_mentions)
        payload["allowed_mentions"] = {"parse": ["users", "roles"]} if eff_allow else {"parse": []}

    return payload, attachments


def _parse_discord_error_body(text: str) -> tuple[Optional[int], str]:
    if not text:
        return None, ""
    try:
        parsed = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return None, text[:300]
    if not isinstance(parsed, dict):
        return None, text[:300]
    code_raw = parsed.get("code")
    code = int(code_raw) if isinstance(code_raw, int) else None
    msg = str(parsed.get("message") or "").strip()[:300]
    return code, msg


def _strip_webhook_only_keys(payload: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in payload.items() if k not in ("username", "avatar_url")}


async def _post_discord_request(
    client: Any,
    url: str,
    payload: dict[str, Any],
    *,
    headers: Optional[dict[str, str]] = None,
    attachments: Sequence[tuple[str, bytes, str]] = (),
) -> Any:
    req_headers = dict(headers or {})
    if attachments:
        req_headers.pop("Content-Type", None)
        files = {
            f"files[{idx}]": (fname, data, mime)
            for idx, (fname, data, mime) in enumerate(attachments)
        }
        return await client.post(
            url,
            headers=req_headers,
            data={"payload_json": json.dumps(payload, ensure_ascii=False)},
            files=files,
        )
    req_headers.setdefault("Content-Type", "application/json")
    return await client.post(url, headers=req_headers, json=payload)


async def deliver_via_webhook(
    webhook_url: str,
    payload: dict[str, Any],
    *,
    attachments: Sequence[tuple[str, bytes, str]] = (),
    timeout: float = 15.0,
    strip_webhook_fields: bool = False,
    client: Optional[httpx.AsyncClient] = None,
    http_client_cls: Any = None,
) -> tuple[bool, int, str, dict[str, Any]]:
    """
    EN: SSRF-validate and post a JSON or multipart payload to a Discord Webhook URL without redirects.
    JA: SSRF 検証の上でリダイレクト追跡なしに Discord Webhook URL へ JSON または multipart 送信する。
    """
    if not webhook_url:
        return False, 0, "webhook_url_empty", {}
    from services import webhook_guard

    ok, reason = await webhook_guard.validate_webhook_url(webhook_url, resolve_dns=True)
    if not ok:
        logger.warning("Discord webhook blocked by SSRF guard: %s", reason)
        return False, 0, f"discord_webhook_blocked:{reason}", {"reason": reason}

    body = _strip_webhook_only_keys(payload) if strip_webhook_fields else payload
    eff_timeout = max(1.0, float(timeout))
    client_factory = http_client_cls or httpx.AsyncClient
    try:
        if client is not None:
            resp = await _post_discord_request(client, webhook_url, body, attachments=attachments)
        else:
            async with client_factory(timeout=eff_timeout, follow_redirects=False) as owned:
                resp = await _post_discord_request(owned, webhook_url, body, attachments=attachments)
    except httpx.TimeoutException as exc:
        return False, 0, "discord_webhook_timeout", {"error": str(exc)[:300]}
    except Exception as exc:  # noqa: BLE001
        return False, 0, "discord_webhook_failed", {"error": str(exc)[:300]}

    status = int(resp.status_code)
    if status in (200, 204):
        return True, status, "sent", {"status_code": status}

    discord_code, err_msg = _parse_discord_error_body(resp.text or "")
    detail: dict[str, Any] = {"status_code": status}
    if discord_code is not None:
        detail["discord_code"] = discord_code
    if err_msg:
        detail["error"] = err_msg
    logger.warning("Discord webhook returned HTTP %s: %s", status, err_msg or "error")
    return False, status, f"discord_webhook_failed:http_{status}", detail


async def deliver_via_bot_rest(
    bot_token: str,
    channel_id: str,
    payload: dict[str, Any],
    *,
    attachments: Sequence[tuple[str, bytes, str]] = (),
    timeout: float = 15.0,
    client: Optional[httpx.AsyncClient] = None,
    http_client_cls: Any = None,
) -> tuple[bool, int, str, dict[str, Any]]:
    """
    EN: Deliver a JSON or multipart message through Discord REST API v10 using a normalized Bot token.
    JA: 正規化済み Bot トークンを用いて Discord REST API v10 経由で JSON または multipart 送信を行う。
    """
    clean_token = normalize_bot_token(bot_token)
    if not clean_token:
        return False, 0, "bot_token_empty", {}
    clean_channel = str(channel_id or "").strip()
    if not SNOWFLAKE_RE.match(clean_channel):
        return False, 0, "channel_id_invalid", {"channel_id": clean_channel}

    endpoint = f"{_DISCORD_API_BASE}/channels/{clean_channel}/messages"
    headers = {
        "Authorization": f"Bot {clean_token}",
        "User-Agent": _discord_user_agent(),
    }
    body = _strip_webhook_only_keys(payload)
    eff_timeout = max(1.0, float(timeout))
    client_factory = http_client_cls or httpx.AsyncClient
    try:
        if client is not None:
            resp = await _post_discord_request(
                client, endpoint, body, headers=headers, attachments=attachments
            )
        else:
            async with client_factory(timeout=eff_timeout, follow_redirects=False) as owned:
                resp = await _post_discord_request(
                    owned, endpoint, body, headers=headers, attachments=attachments
                )
    except httpx.TimeoutException as exc:
        return False, 0, "discord_bot_timeout", {"channel_id": clean_channel, "error": str(exc)[:300]}
    except Exception as exc:  # noqa: BLE001
        return False, 0, "discord_bot_network_error", {"channel_id": clean_channel, "error": str(exc)[:300]}

    status = int(resp.status_code)
    text = resp.text or ""
    discord_code, err_msg = _parse_discord_error_body(text)

    if 200 <= status < 300:
        detail: dict[str, Any] = {"status_code": status, "channel_id": clean_channel}
        try:
            parsed = json.loads(text) if text else {}
            if isinstance(parsed, dict) and parsed.get("id"):
                detail["message_id"] = str(parsed["id"])
        except (json.JSONDecodeError, TypeError):
            pass
        return True, status, "sent", detail

    fail_detail: dict[str, Any] = {"status_code": status, "channel_id": clean_channel}
    if discord_code is not None:
        fail_detail["discord_code"] = discord_code
    if err_msg:
        fail_detail["error"] = err_msg

    if status == 401:
        return False, status, "discord_bot_unauthorized", fail_detail
    if status == 403:
        if discord_code == 50001:
            return False, status, "discord_bot_missing_access", fail_detail
        if discord_code == 50013:
            return False, status, "discord_bot_missing_permissions", fail_detail
        return False, status, "discord_bot_forbidden", fail_detail
    if status == 404:
        return False, status, "discord_bot_channel_not_found", fail_detail
    if status == 400:
        return False, status, "discord_bot_bad_request", fail_detail
    if status == 429:
        try:
            parsed_429 = json.loads(text) if text else {}
            if isinstance(parsed_429, dict) and parsed_429.get("retry_after") is not None:
                fail_detail["retry_after"] = parsed_429.get("retry_after")
        except (json.JSONDecodeError, TypeError):
            pass
        return False, status, "discord_bot_rate_limited", fail_detail
    if status >= 500:
        return False, status, "discord_bot_server_error", fail_detail
    return False, status, f"discord_bot_http_{status}", fail_detail


async def deliver_via_bot_gateway(
    channel: Any,
    payload: dict[str, Any],
    *,
    attachments: Sequence[tuple[str, bytes, str]] = (),
) -> bool:
    """
    EN: Dispatch a rendered payload and optional attachments through an active discord.py channel object.
    JA: 稼働中の discord.py チャンネルオブジェクト経由でペイロードおよび添付ファイルを送信する。
    """
    if channel is None:
        return False
    try:
        import discord as _discord  # type: ignore[import-untyped]
    except ImportError:
        _discord = None

    kwargs: dict[str, Any] = {}
    if payload.get("content"):
        kwargs["content"] = str(payload["content"])
    embeds = payload.get("embeds")
    if isinstance(embeds, list) and embeds:
        if _discord is not None and hasattr(_discord, "Embed"):
            kwargs["embed"] = _discord.Embed.from_dict(embeds[0])
        elif not kwargs.get("content"):
            first = embeds[0]
            kwargs["content"] = "\n".join(p for p in (first.get("title"), first.get("description")) if p)
    if attachments and _discord is not None and hasattr(_discord, "File"):
        kwargs["files"] = [_discord.File(io.BytesIO(data), filename=fname) for fname, data, _ in attachments]
    if _discord is not None and hasattr(_discord, "AllowedMentions"):
        allowed = payload.get("allowed_mentions") or {"parse": []}
        parse = set(allowed.get("parse") or [])
        kwargs["allowed_mentions"] = _discord.AllowedMentions(
            everyone="everyone" in parse,
            users="users" in parse,
            roles="roles" in parse,
        )
    if not kwargs.get("content") and "embed" not in kwargs and "files" not in kwargs:
        return False
    await channel.send(**kwargs)
    return True
