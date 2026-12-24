# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Discord service managing unified per-server bot lifecycle, slash commands, bidirectional chat relay, and lifecycle notifications.
JA: サーバー単位の Discord Bot ライフサイクル、スラッシュコマンド、双方向チャット中継、および稼働通知を統合管理するサービス。
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from typing import Any, Optional

import httpx
from core.crypto import decrypt_str
from schemas import ServerDiscordCustomizationConfig, ServerDiscordToMcConfig

from services.discord_credentials import normalize_bot_token, resolve_server_bot_auth
from services.discord_delivery_service import (
    deliver_via_bot_gateway,
    deliver_via_webhook,
    render_discord_payload,
)
from services.discord_placeholder_service import (
    _load_app_locale_settings,
    build_discord_placeholder_context,
)

try:
    import discord
    from discord import app_commands
    from discord.ext import commands

    DISCORD_AVAILABLE = True
except ImportError:
    discord = None  # type: ignore[assignment]
    app_commands = None  # type: ignore[assignment]
    commands = None  # type: ignore[assignment]
    DISCORD_AVAILABLE = False

logger = logging.getLogger(__name__)

# EN: Singleton instance shared between FastAPI app state and background workers.
# JA: FastAPI アプリ状態とバックグラウンドワーカー間で共有するシングルトンインスタンス。
_DISCORD_SERVICE_SINGLETON: Optional["DiscordService"] = None

# EN: Match standard Java, Paper, Forge, Fabric, and Bedrock console chat lines while excluding SectorTail banners.
# JA: SectorTail システムバナーを除外しつつ Java・Paper・Forge・Fabric・Bedrock 形式のプレイヤーチャット行を抽出する正規表現。
_MC_CHAT_LINE_RE = re.compile(
    r"^(?:\[[^\]]+\]\s*:?\s*)+<([A-Za-z0-9_.\-][A-Za-z0-9_.\- ]{0,30}[A-Za-z0-9_.\-]|[A-Za-z0-9_.\-])>\s+(.+)$"
)
_ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
_MC_COLOR_CODE_RE = re.compile(r"§[0-9a-fk-orA-FK-OR]")
_DISCORD_TO_MC_PLACEHOLDER_RE = re.compile(r"\{([a-zA-Z0-9_]+)\}")
_BEDROCK_COLOR_CODES: dict[str, str] = {
    "aqua": "§b",
    "gold": "§6",
    "green": "§a",
    "yellow": "§e",
    "light_purple": "§d",
    "red": "§c",
    "blue": "§9",
    "white": "§f",
    "gray": "§7",
    "dark_aqua": "§3",
    "dark_green": "§2",
}
_DEFAULT_EVENT_LABELS_EN: dict[str, str] = {
    "start": "Started",
    "stop": "Stopped",
    "crash": "Crashed",
    "restart": "Restarted",
    "force_kill": "Force Stopped",
    "backup": "Backup Completed",
}
_DEFAULT_EVENT_LABELS_JA: dict[str, str] = {
    "start": "起動",
    "stop": "停止",
    "crash": "クラッシュ",
    "restart": "再起動",
    "force_kill": "強制停止",
    "backup": "バックアップ完了",
}
_CONTROL_CHAR_RE = re.compile(r"[\x00-\x1f\x7f]")


def parse_server_discord_config(raw_json: str) -> ServerDiscordCustomizationConfig:
    """
    EN: Parse persisted per-server Discord customization JSON safely, returning defaults if empty or malformed.
    JA: サーバー単位 Discord カスタマイズ JSON を安全に解析し、空文字や破損時は既定設定を返す。
    """
    raw = str(raw_json or "").strip()
    if not raw:
        return ServerDiscordCustomizationConfig()
    try:
        parsed = json.loads(raw)
        if not isinstance(parsed, dict):
            return ServerDiscordCustomizationConfig()
        return ServerDiscordCustomizationConfig.model_validate(parsed)
    except Exception as exc:  # noqa: BLE001
        logger.debug("Ignoring malformed discord_config_json: %s", str(exc))
        return ServerDiscordCustomizationConfig()


def get_discord_service() -> "DiscordService":
    """
    EN: Return the active DiscordService singleton, creating one if not yet initialized.
    JA: 現在有効な DiscordService シングルトンを返却し、未初期化の場合は新規作成する。
    """
    global _DISCORD_SERVICE_SINGLETON
    if _DISCORD_SERVICE_SINGLETON is None:
        _DISCORD_SERVICE_SINGLETON = DiscordService()
    return _DISCORD_SERVICE_SINGLETON


def parse_allowed_discord_ids(raw: str) -> set[str]:
    """
    EN: Parse comma-, newline-, or whitespace-separated Discord role and user IDs into a normalized set.
    JA: カンマ・改行・空白区切りの Discord ロール ID およびユーザー ID 文字列を正規化集合へ分解する。
    """
    if not raw:
        return set()
    tokens = re.split(r"[\s,;]+", str(raw).strip())
    return {tok for tok in tokens if tok}


def is_discord_interaction_authorized(
    allowed_ids: set[str],
    user_id: Any,
    role_ids: list[Any],
) -> bool:
    """
    EN: Authorize a Discord slash command caller against allowed role/user IDs with fail-closed behavior when empty.
    JA: 許可ロール ID / ユーザー ID 集合と照合してコマンド実行権限を検証する（未設定時は安全側として拒否）。
    """
    if not allowed_ids:
        return False
    if user_id is not None and str(user_id) in allowed_ids:
        return True
    for rid in role_ids or []:
        if rid is not None and str(rid) in allowed_ids:
            return True
    return False


def sanitize_discord_to_mc_text(author: str, content: str) -> tuple[str, str]:
    """
    EN: Strip control characters and collapse whitespace from Discord author and message text prior to MC dispatch.
    JA: Discord の送信者名およびメッセージ本文から制御文字と過剰な空白を除去して安全なコンソール文字列へ整形する。
    """
    clean_author = _CONTROL_CHAR_RE.sub(" ", str(author or "Discord")).strip()
    clean_author = re.sub(r"\s+", " ", clean_author)[:48] or "Discord"
    clean_content = _CONTROL_CHAR_RE.sub(" ", str(content or "")).strip()
    clean_content = re.sub(r"\s+", " ", clean_content)[:256]
    return clean_author, clean_content


def _clean_relay_token(value: str, limit: int = 64) -> str:
    cleaned = _CONTROL_CHAR_RE.sub(" ", str(value or "")).strip()
    return re.sub(r"\s+", " ", cleaned)[:limit]


def format_discord_to_mc_command(
    server_type: str,
    author: str,
    content: str,
    *,
    display_name: str = "",
    role_name: str = "",
    channel_name: str = "",
    attachments_text: str = "",
    config: Optional[ServerDiscordToMcConfig] = None,
) -> Optional[str]:
    """
    EN: Build a safe tellraw or say console command relaying a Discord chat message into Minecraft
        with single-pass template expansion, color customization, and Bedrock tellraw/say selection.
    JA: 単一パス置換・配色設定・Bedrock tellraw/say 切替に対応した Discord → Minecraft 転送コマンドを生成する。
    """
    clean_author, clean_content = sanitize_discord_to_mc_text(author, content)
    clean_attachments = _clean_relay_token(attachments_text, 128)
    if not clean_content and not clean_attachments:
        return None

    cfg = config or ServerDiscordToMcConfig()
    clean_display = _clean_relay_token(display_name, 48) or clean_author
    clean_role = _clean_relay_token(role_name, 32)
    clean_channel = _clean_relay_token(channel_name, 48)

    eff_message = clean_content
    if clean_attachments and not eff_message:
        eff_message = clean_attachments
    elif clean_attachments and "{attachments}" not in (cfg.format_template or ""):
        eff_message = f"{eff_message} {clean_attachments}"

    values = {
        "author": clean_author,
        "display_name": clean_display,
        "role": clean_role,
        "channel": clean_channel,
        "message": eff_message,
        "attachments": clean_attachments,
    }
    tpl = (cfg.format_template or "[Discord] {display_name}: {message}").strip() or "[Discord] {display_name}: {message}"
    rendered = _DISCORD_TO_MC_PLACEHOLDER_RE.sub(
        lambda m: values[m.group(1)] if m.group(1) in values else m.group(0),
        tpl,
    )
    rendered = re.sub(r"\s+", " ", _CONTROL_CHAR_RE.sub(" ", rendered)).strip()[:320]
    if not rendered:
        return None

    eff_color = cfg.color if cfg.color in _BEDROCK_COLOR_CODES else "aqua"
    stype = (server_type or "vanilla").strip().lower()
    if stype == "bedrock":
        if cfg.bedrock_mode == "tellraw":
            code = _BEDROCK_COLOR_CODES.get(eff_color, "§b")
            payload = json.dumps({"rawtext": [{"text": f"{code}{rendered}"}]}, ensure_ascii=False)
            return f"tellraw @a {payload}"
        return f"say {rendered}"
    payload = json.dumps(
        {"text": rendered, "color": eff_color},
        ensure_ascii=False,
    )
    return f"tellraw @a {payload}"


def neutralize_discord_mentions(text: str) -> str:
    """
    EN: Insert zero-width spaces into mass and role/user mention tokens so Minecraft chat cannot trigger Discord pings.
    JA: Minecraft チャット経由で @everyone・@here・各種メンション通知が発動しないようゼロ幅スペースで無害化する。
    """
    out = _CONTROL_CHAR_RE.sub(" ", str(text or ""))
    out = re.sub(r"@everyone\b", "@\u200beveryone", out, flags=re.IGNORECASE)
    out = re.sub(r"@here\b", "@\u200bhere", out, flags=re.IGNORECASE)
    out = out.replace("<@", "<@\u200b")
    out = out.replace("@&", "@\u200b&")
    return out.strip()[:1800]


def extract_mc_chat_message(line: str, *, server_type: str = "") -> Optional[tuple[str, str]]:
    """
    EN: Extract (player_name, message) from a Minecraft server console line after stripping ANSI and § codes.
        Supports Java usernames and Bedrock spaced Gamertags while ignoring system banners.
    JA: ANSI および § カラーコード除去後にプレイヤーチャット発言 (player_name, message) を抽出する。
        Java ユーザー名と Bedrock の空白入りゲーマータグの双方に対応する。
    """
    _ = server_type
    if not line:
        return None
    stripped = _MC_COLOR_CODE_RE.sub("", _ANSI_ESCAPE_RE.sub("", line)).strip()
    if not stripped or "[SectorTail" in stripped or "[Sector-Tail" in stripped or "[i18n:" in stripped:
        return None
    match = _MC_CHAT_LINE_RE.match(stripped)
    if not match:
        return None
    player = match.group(1).strip()
    message = match.group(2).strip()
    if not player or not message or message.startswith("[Discord]"):
        return None
    return player, message


class DiscordService:
    """
    EN: Coordinates Discord bots, webhook delivery, bidirectional chat relay, and lifecycle notifications per server.
    JA: サーバー単位の Discord Bot 起動管理、Webhook 通知、双方向チャット中継、およびライフサイクルイベント通知を統括する。
    """

    def __init__(self):
        global _DISCORD_SERVICE_SINGLETON
        self.bots: dict[str, Any] = {}
        self.bot_states: dict[str, dict[str, Any]] = {}
        self._webhook_cache: dict[str, str] = {}
        _DISCORD_SERVICE_SINGLETON = self

    @classmethod
    def instance(cls) -> "DiscordService":
        """
        EN: Retrieve or initialize the shared DiscordService instance.
        JA: 共有 DiscordService インスタンスを取得または初期化する。
        """
        return get_discord_service()

    def _ensure_state(self, server_id: str) -> dict[str, Any]:
        """
        EN: Return mutable state dictionary for a server's Discord bot runtime.
        JA: 指定サーバーの Discord Bot 実行時状態辞書を取得または初期化する。
        """
        state = self.bot_states.get(server_id)
        if state is None:
            state = {
                "status": "stopped",
                "last_error": None,
                "channel_id": "",
                "chat_relay_enabled": True,
                "allowed_role_ids": "",
                "task": None,
            }
            self.bot_states[server_id] = state
        return state

    def update_runtime_config(
        self,
        server_id: str,
        *,
        channel_id: Optional[str] = None,
        chat_relay_enabled: Optional[bool] = None,
        allowed_role_ids: Optional[str] = None,
        discord_config: Optional[ServerDiscordCustomizationConfig] = None,
    ) -> None:
        """
        EN: Synchronize live runtime Discord configuration cached for active event handlers without requiring bot restart.
        JA: Bot の再起動を待たずにイベントハンドラが参照する設定値（チャンネル・チャット中継・許可ロール・カスタマイズ設定）を即時同期する。
        """
        state = self._ensure_state(server_id)
        if channel_id is not None:
            state["channel_id"] = str(channel_id).strip()
        if chat_relay_enabled is not None:
            state["chat_relay_enabled"] = bool(chat_relay_enabled)
        if allowed_role_ids is not None:
            state["allowed_role_ids"] = str(allowed_role_ids)
        if discord_config is not None:
            state["discord_config"] = discord_config

    async def _fetch_server_discord_config(self, server_id: str) -> Optional[dict[str, Any]]:
        """
        EN: Load decrypted per-server Discord settings and server-scoped webhook credential fallback from the database.
        JA: データベースから復号済み Discord 連携設定およびサーバー単位の Webhook 資格情報フォールバックを取得する。
        """
        from database import AsyncSessionLocal
        from models import DiscordCredentialSet, MinecraftServer
        from sqlalchemy import select

        async with AsyncSessionLocal() as db:
            server = (await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))).scalar_one_or_none()
            if not server:
                return None

            webhook_url = (getattr(server, "discord_webhook_url", "") or "").strip()
            if not webhook_url:
                cred = (
                    await db.execute(
                        select(DiscordCredentialSet)
                        .where(
                            DiscordCredentialSet.scope == "server",
                            DiscordCredentialSet.server_id == server_id,
                            DiscordCredentialSet.kind == "webhook",
                            DiscordCredentialSet.is_enabled,
                        )
                        .order_by(DiscordCredentialSet.created_at.asc())
                    )
                ).scalars().first()
                if cred and cred.secret_value:
                    webhook_url = decrypt_str(cred.secret_value).strip()

            auth = await resolve_server_bot_auth(db, server)
            discord_cfg = parse_server_discord_config(getattr(server, "discord_config_json", "") or "")
            return {
                "server": server,
                "server_id": server.id,
                "server_name": (server.display_name or server.name or server.id).strip(),
                "server_type": (server.server_type or "vanilla").strip().lower(),
                "token": auth["token"],
                "channel_id": auth["channel_id"],
                "webhook_url": webhook_url,
                "auto_start_mode": (getattr(server, "discord_auto_start_mode", "backend_boot") or "backend_boot").strip(),
                "chat_relay_enabled": bool(getattr(server, "discord_chat_relay_enabled", True)),
                "allowed_role_ids": (getattr(server, "discord_allowed_role_ids", "") or "").strip(),
                "discord_config": discord_cfg,
            }

    async def _handle_incoming_discord_message(
        self,
        server_id: str,
        message_channel_id: Any,
        author_name: str,
        content: str,
        *,
        is_bot: bool = False,
        display_name: str = "",
        role_name: str = "",
        channel_name: str = "",
        attachments: Optional[list[str]] = None,
    ) -> bool:
        """
        EN: Validate and relay an incoming Discord channel message into the managed Minecraft server console.
        JA: Discord チャンネルから受信したメッセージを検証し、稼働中の Minecraft サーバーコンソールへ中継する。
        """
        if is_bot:
            return False
        state = self._ensure_state(server_id)
        target_channel = str(state.get("channel_id") or "").strip()
        if not target_channel or str(message_channel_id) != target_channel:
            return False
        if not state.get("chat_relay_enabled", True):
            return False

        from services.minecraft import MinecraftManager

        proc = MinecraftManager.get(server_id)
        if not proc or proc.status != "running":
            return False

        discord_cfg = state.get("discord_config")
        if discord_cfg is None:
            fetched = await self._fetch_server_discord_config(server_id)
            if fetched is not None:
                discord_cfg = fetched.get("discord_config")
                state["discord_config"] = discord_cfg
        to_mc_cfg = getattr(discord_cfg, "discord_to_mc", None)
        att_text = " ".join(f"[Attachment: {name}]" for name in (attachments or []) if name)
        cmd = format_discord_to_mc_command(
            getattr(proc, "server_type", "vanilla"),
            author_name,
            content,
            display_name=display_name or author_name,
            role_name=role_name,
            channel_name=channel_name,
            attachments_text=att_text,
            config=to_mc_cfg,
        )
        if not cmd:
            return False
        return bool(await proc.send_command(cmd))

    async def _execute_slash_status(self, server_id: str) -> str:
        """
        EN: Build a concise Discord reply summarizing running status, CPU/RAM metrics, and live player count.
        JA: サーバーの稼働状態、CPU・メモリ使用量、および参加プレイヤー数を要約した Discord 応答文字列を生成する。
        """
        from services.metrics_service import get_cached_player_snapshot
        from services.minecraft import MinecraftManager
        from services.server_capabilities import get_server_capabilities

        proc = MinecraftManager.get(server_id)
        if not proc or proc.status != "running":
            return "🔴 **停止中 / Stopped**"
        usage = proc.get_resource_usage()
        player_count: Optional[int] = None
        caps = get_server_capabilities(getattr(proc, "server_type", "vanilla"))
        if caps.supports_player_tracking:
            snap = get_cached_player_snapshot(server_id)
            if snap is not None and snap.get("count") is not None:
                player_count = int(snap["count"])
            elif caps.supports_console_list:
                try:
                    player_count = await proc.get_online_player_count(timeout=1.5)
                except Exception:  # noqa: BLE001
                    player_count = None
        players_line = f"\n👥 プレイヤー: {player_count}" if player_count is not None else ""
        return (
            f"🟢 **稼働中 / Running**\n"
            f"CPU: {usage.get('cpu', 0):.1f}%\n"
            f"メモリ: {usage.get('memory_mb', 0):.0f} MB"
            f"{players_line}"
        )

    async def _execute_slash_players(self, server_id: str) -> str:
        """
        EN: Query online player names/count from shared cache first, falling back to process query when supported.
        JA: 共有キャッシュを優先参照し、未取得かつ対応種別時のみプロセス照会して Discord 応答文を構築する。
        """
        from services.metrics_service import get_cached_player_snapshot
        from services.minecraft import MinecraftManager
        from services.server_capabilities import get_server_capabilities

        proc = MinecraftManager.get(server_id)
        if not proc or proc.status != "running":
            return "🔴 サーバーが起動していません / Server is offline."

        caps = get_server_capabilities(getattr(proc, "server_type", "vanilla"))
        if not caps.supports_player_tracking:
            return "ℹ️ このサーバー種別はプレイヤー一覧取得に対応していません / Player list is not supported for this server type."

        snap = get_cached_player_snapshot(server_id)
        if snap is not None:
            names = list(snap.get("names") or [])
            count = snap.get("count")
            if names:
                safe_names = ", ".join(neutralize_discord_mentions(n) for n in names[:50])
                return f"👥 オンラインプレイヤー ({len(names)}): {safe_names}"
            if count == 0:
                return "👥 オンラインプレイヤー (0)"
            if count is not None:
                return f"👥 オンラインプレイヤー数: {count}"

        if caps.supports_console_list:
            names = await proc.get_online_player_names(timeout=3.0)
            if names is not None:
                if not names:
                    return "👥 オンラインプレイヤー (0)"
                safe_names = ", ".join(neutralize_discord_mentions(n) for n in names[:50])
                return f"👥 オンラインプレイヤー ({len(names)}): {safe_names}"

            count = await proc.get_online_player_count(timeout=2.0)
            if count is not None:
                return f"👥 オンラインプレイヤー数: {count}"
        return "⚠️ プレイヤー一覧を取得できませんでした / Unable to query online players."

    async def _execute_slash_server_action(
        self,
        server_id: str,
        action: str,
        discord_user_id: Any,
        discord_user_name: str,
        role_ids: list[Any],
        *,
        db: Optional[Any] = None,
    ) -> tuple[bool, str]:
        """
        EN: Authorize Discord role/user permissions, trigger server start/stop lifecycle workflow, and record an audit log.
        JA: Discord ユーザーおよびロール権限を検証し、サーバー起動・停止ワークフローと監査ログ記録を実行する。
        """
        norm_action = (action or "").strip().lower()
        if norm_action not in ("start", "stop"):
            return False, "Invalid action. Specify `start` or `stop`."

        state = self._ensure_state(server_id)
        raw_allowed = str(state.get("allowed_role_ids") or "").strip()
        if not raw_allowed:
            cfg = await self._fetch_server_discord_config(server_id)
            if cfg:
                raw_allowed = cfg.get("allowed_role_ids", "")
                state["allowed_role_ids"] = raw_allowed

        allowed_ids = parse_allowed_discord_ids(raw_allowed)
        if not is_discord_interaction_authorized(allowed_ids, discord_user_id, role_ids):
            return False, "⛔ 権限がありません。許可された Discord ロールまたはユーザー ID に登録されていません。"

        from database import AsyncSessionLocal

        from services import audit_service, lifecycle_guard
        from services.minecraft_control import perform_server_start, perform_server_stop

        async def _run_with_session(session: Any) -> tuple[bool, str]:
            if norm_action == "start":
                res = await perform_server_start(session, server_id)
            else:
                res = await perform_server_stop(session, server_id)

            audit_service.record(
                session,
                action=f"discord.slash.server_{norm_action}",
                actor=None,
                target=f"server:{server_id}",
                detail={
                    "discord_user_id": str(discord_user_id),
                    "discord_user": str(discord_user_name),
                    "action": norm_action,
                    "ok": bool(res.ok),
                    "skipped": bool(res.skipped),
                    "message": res.message,
                },
                server_id=server_id,
            )
            await session.commit()

            if res.ok and res.skipped:
                return True, (
                    "ℹ️ サーバーはすでに稼働中です。" if norm_action == "start" else "ℹ️ サーバーはすでに停止しています。"
                )
            if res.ok:
                return True, (
                    "🟢 サーバーを起動しました。" if norm_action == "start" else "🔴 サーバーを停止しました。"
                )
            if res.message == lifecycle_guard.RESULT_BUSY:
                return False, "⏳ ほかの起動・停止の操作が進行中です。少し待ってから、もう一度お試しください。"
            return False, f"⚠️ 操作に失敗しました: {res.message}"

        if db is not None:
            return await _run_with_session(db)
        async with AsyncSessionLocal() as session:
            return await _run_with_session(session)

    async def start_bot(
        self,
        server_id: str,
        token: str,
        channel_id: str = "",
        *,
        chat_relay_enabled: bool = True,
        allowed_role_ids: str = "",
        token_is_plain: bool = False,
    ) -> bool:
        """
        EN: Initialize and start a managed Discord bot task with synchronized slash commands and chat relay hooks.
        JA: スラッシュコマンド同期とチャット中継を備えたサーバー専用 Discord Bot タスクを初期化・起動する。
        """
        state = self._ensure_state(server_id)
        self.update_runtime_config(
            server_id,
            channel_id=channel_id,
            chat_relay_enabled=chat_relay_enabled,
            allowed_role_ids=allowed_role_ids,
        )

        if not DISCORD_AVAILABLE:
            state["status"] = "error"
            state["last_error"] = "discord.py is not installed"
            logger.warning("discord.py not installed; skipping bot start")
            return False

        raw_tok = (token or "").strip()
        if token_is_plain:
            plain_token = normalize_bot_token(raw_tok)
        elif raw_tok.startswith("gAAAAAB"):
            plain_token = normalize_bot_token(decrypt_str(raw_tok))
        else:
            plain_token = normalize_bot_token(raw_tok)
        if not plain_token:
            state["status"] = "error"
            state["last_error"] = "Discord bot token not configured"
            return False

        if server_id in self.bots or state.get("task"):
            await self.stop_bot(server_id)

        state["status"] = "starting"
        state["last_error"] = None

        intents = discord.Intents.default()
        intents.message_content = True
        bot = commands.Bot(command_prefix="!", intents=intents)

        @bot.event
        async def on_ready():
            state["status"] = "running"
            state["last_error"] = None
            logger.info("Discord bot ready for server %s: %s", server_id, bot.user)
            try:
                await bot.tree.sync()
            except Exception as exc:  # noqa: BLE001
                logger.warning("Failed to sync Discord slash commands for %s: %s", server_id, exc)

        @bot.event
        async def on_message(message: discord.Message):
            author_obj = getattr(message, "author", None)
            roles = getattr(author_obj, "roles", None) or []
            top_role = ""
            non_default_roles = [r for r in roles if getattr(r, "name", "") and r.name != "@everyone"]
            if non_default_roles:
                top_role = str(non_default_roles[-1].name)
            att_names = [str(getattr(a, "filename", "file")) for a in (getattr(message, "attachments", None) or [])]
            raw_content = getattr(message, "clean_content", None) or message.content or ""
            # EN: Replace custom Discord emoji markup (<:name:id>) with readable :name: tokens for in-game chat.
            # JA: カスタム絵文字タグ（<:name:id>）をゲーム内チャットで読みやすい :name: 形式へ変換する。
            clean_msg = re.sub(r"<a?:([A-Za-z0-9_]{1,64}):\d{15,22}>", r":\1:", str(raw_content))
            await self._handle_incoming_discord_message(
                server_id,
                getattr(message.channel, "id", ""),
                str(getattr(author_obj, "name", "") or str(author_obj)),
                clean_msg,
                is_bot=bool(getattr(author_obj, "bot", False)),
                display_name=str(getattr(author_obj, "display_name", "") or str(author_obj)),
                role_name=top_role,
                channel_name=str(getattr(message.channel, "name", "") or ""),
                attachments=att_names,
            )

        @bot.tree.command(name="status", description="Minecraftサーバーの状態を確認")
        async def slash_status(interaction: discord.Interaction):
            msg = await self._execute_slash_status(server_id)
            await interaction.response.send_message(msg)

        @bot.tree.command(name="players", description="オンラインプレイヤー一覧を確認")
        async def slash_players(interaction: discord.Interaction):
            await interaction.response.defer(thinking=True)
            msg = await self._execute_slash_players(server_id)
            await interaction.followup.send(msg)

        @bot.tree.command(name="server", description="Minecraftサーバーの起動・停止を実行")
        @app_commands.describe(action="実行操作 (start または stop)")
        @app_commands.choices(
            action=[
                app_commands.Choice(name="start", value="start"),
                app_commands.Choice(name="stop", value="stop"),
            ]
        )
        async def slash_server(interaction: discord.Interaction, action: app_commands.Choice[str]):
            await interaction.response.defer(thinking=True)
            member_roles = getattr(interaction.user, "roles", []) or []
            role_ids = [getattr(r, "id", r) for r in member_roles]
            ok, msg = await self._execute_slash_server_action(
                server_id,
                action.value,
                getattr(interaction.user, "id", None),
                str(interaction.user),
                role_ids,
            )
            await interaction.followup.send(msg, ephemeral=not ok)

        async def _bot_runner() -> None:
            try:
                await bot.start(plain_token)
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                state["status"] = "error"
                state["last_error"] = str(exc) or type(exc).__name__
                logger.warning("Discord bot stopped with error for server %s: %s", server_id, exc)
            finally:
                if self.bots.get(server_id) is bot:
                    self.bots.pop(server_id, None)
                if not bot.is_closed():
                    try:
                        await bot.close()
                    except Exception:  # noqa: BLE001
                        pass
                if state.get("status") != "error":
                    state["status"] = "stopped"

        self.bots[server_id] = bot
        state["task"] = asyncio.create_task(_bot_runner())
        return True

    async def stop_bot(self, server_id: str):
        """
        EN: Cleanly stop and close a running server Discord bot instance and cancel its supervisor task.
        JA: 稼働中のサーバー専用 Discord Bot を安全に停止・クローズし、監視タスクをキャンセルする。
        """
        state = self._ensure_state(server_id)
        task = state.pop("task", None)
        state["task"] = None
        bot = self.bots.pop(server_id, None)
        if bot and DISCORD_AVAILABLE:
            try:
                await bot.close()
            except Exception:  # noqa: BLE001
                pass
        if task and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            except Exception:  # noqa: BLE001
                pass
        state["status"] = "stopped"
        state["last_error"] = None

    def get_bot_status(self, server_id: str, server_row: Optional[Any] = None) -> dict[str, Any]:
        """
        EN: Return detailed status snapshot including running state, error diagnostics, guild count, and relay config.
        JA: 稼働状態、エラー詳細、参加ギルド数、および自動起動・チャット中継設定を含む詳細ステータスを返す。
        """
        state = self._ensure_state(server_id)
        bot = self.bots.get(server_id)
        is_closed = bool(bot.is_closed()) if bot and hasattr(bot, "is_closed") else True
        active = bool(bot and not is_closed)
        status = state.get("status", "stopped")
        if active and status == "stopped":
            status = "running"

        payload: dict[str, Any] = {
            "running": active or status == "running",
            "status": status,
            "last_error": state.get("last_error"),
            "user": str(bot.user) if bot and getattr(bot, "user", None) else None,
            "guild_count": len(getattr(bot, "guilds", []) or []) if bot else 0,
        }
        if server_row is not None:
            payload["auto_start_mode"] = (
                getattr(server_row, "discord_auto_start_mode", "backend_boot") or "backend_boot"
            )
            payload["chat_relay_enabled"] = bool(getattr(server_row, "discord_chat_relay_enabled", True))
        return payload

    async def _resolve_channel(self, bot: Any, channel_id: str) -> Optional[Any]:
        """
        EN: Resolve a Discord text channel by numeric string ID using cache lookup with API fetch fallback.
        JA: チャンネル ID 文字列から Discord チャンネルを解決し、キャッシュ未登録時は API 取得にフォールバックする。
        """
        if not channel_id or not str(channel_id).strip().isdigit():
            return None
        ch_int = int(str(channel_id).strip())
        ch = bot.get_channel(ch_int)
        if ch is None and hasattr(bot, "fetch_channel"):
            try:
                ch = await bot.fetch_channel(ch_int)
            except Exception:  # noqa: BLE001
                ch = None
        return ch

    async def relay_mc_chat_to_discord(self, server_id: str, player_name: str, message: str) -> bool:
        """
        EN: Forward a Minecraft player chat message to Discord supporting plain, Embed, and webhook persona modes
            with dynamic placeholders, server-icon multipart attachment, and forced mention suppression.
        JA: プレーンテキスト・Embed・Webhook なりすましモードおよび動的プレースホルダーに対応し、
            全メンション抑止を強制した上で Minecraft チャット発言を Discord へ中継する。
        """
        state = self._ensure_state(server_id)
        if not state.get("chat_relay_enabled", True):
            return False

        cfg = await self._fetch_server_discord_config(server_id)
        if not cfg or not cfg.get("chat_relay_enabled", True):
            return False

        safe_player = neutralize_discord_mentions(player_name)
        safe_msg = neutralize_discord_mentions(message)
        if not safe_player or not safe_msg:
            return False

        discord_cfg: ServerDiscordCustomizationConfig = cfg.get("discord_config") or ServerDiscordCustomizationConfig()
        state["discord_config"] = discord_cfg
        mc_cfg = discord_cfg.mc_to_discord
        avatar_token = "{player_avatar_3d_url}" if mc_cfg.avatar_style == "3d" else "{player_avatar_2d_url}"
        from services.automation_engine.state_tracker import AutomationStateTracker

        p_ident = AutomationStateTracker.instance().get_player_identity(server_id, player_name)
        values, server_icon_path = await build_discord_placeholder_context(
            server=cfg.get("server"),
            server_id=server_id,
            player_name=safe_player,
            player_xuid=p_ident.get("xuid", ""),
            player_uuid=p_ident.get("uuid", ""),
            player_edition=p_ident.get("edition", ""),
            message=safe_msg,
        )

        webhook_url = cfg.get("webhook_url") or ""
        bot = self.bots.get(server_id)
        ch_id = cfg.get("channel_id") or state.get("channel_id") or ""

        custom_tpl = mc_cfg.template.model_dump()
        eff_mode = mc_cfg.mode
        prefer_webhook = eff_mode == "webhook_persona" and bool(webhook_url)
        if eff_mode == "webhook_persona" and not webhook_url:
            # EN: Fall back gracefully to rich Embed mode when only a Bot connection is configured.
            # JA: Webhook 未設定（Bot のみ構成）の場合は自動的に Embed モードへフォールバックする。
            eff_mode = "embed"

        if eff_mode == "plain":
            tpl_to_render = {
                **custom_tpl,
                "content": (custom_tpl.get("content") or "").strip() or "**{player}**: {message}",
                "embed_enabled": False,
                "webhook_username": "",
                "webhook_avatar_url": "",
            }
        elif eff_mode == "embed":
            has_custom_embed = any(
                str(custom_tpl.get(k) or "").strip()
                for k in ("embed_title", "embed_description", "embed_author_name")
            )
            if has_custom_embed:
                tpl_to_render = {**custom_tpl, "embed_enabled": True}
            else:
                tpl_to_render = {
                    **custom_tpl,
                    "content": "",
                    "embed_enabled": True,
                    "embed_author_name": "{player}",
                    "embed_author_icon_url": avatar_token,
                    "embed_description": "{message}",
                    "embed_color": custom_tpl.get("embed_color") or "#5865F2",
                    "embed_footer": "{server_name}",
                    "embed_footer_icon_url": "{server_icon_url}",
                }
        else:
            tpl_to_render = {
                **custom_tpl,
                "content": (custom_tpl.get("content") or "").strip() or "{message}",
                "webhook_username": (custom_tpl.get("webhook_username") or "").strip() or "{player}",
                "webhook_avatar_url": (custom_tpl.get("webhook_avatar_url") or "").strip() or avatar_token,
            }

        payload, attachments = render_discord_payload(
            tpl_to_render,
            values,
            server_icon_path=server_icon_path,
            context_kind="chat_relay",
            allow_mentions=False,
        )

        if prefer_webhook and webhook_url:
            ok, _, _, _ = await deliver_via_webhook(
                webhook_url,
                payload,
                attachments=attachments,
                timeout=10.0,
                http_client_cls=httpx.AsyncClient,
            )
            if ok:
                return True

        if bot and ch_id:
            ch = await self._resolve_channel(bot, ch_id)
            if ch is not None:
                try:
                    return await deliver_via_bot_gateway(ch, payload, attachments=attachments)
                except Exception as exc:  # noqa: BLE001
                    logger.warning("Discord bot chat relay failed for %s: %s", server_id, str(exc))

        if webhook_url:
            ok, _, _, _ = await deliver_via_webhook(
                webhook_url,
                payload,
                attachments=attachments,
                timeout=10.0,
                http_client_cls=httpx.AsyncClient,
            )
            return ok
        return False

    # ── Webhook 通知 / Webhook Delivery ───────────────────────────

    async def send_webhook(
        self,
        webhook_url: str,
        content: Optional[str] = None,
        embed: Optional[dict] = None,
        allowed_mentions: Optional[dict] = None,
    ) -> bool:
        """
        EN: Validate target webhook URL against SSRF rules and post notification payload via shared delivery engine.
        JA: 共通配信エンジンを通じて SSRF 検証付きで Discord Webhook ペイロードを送信する。
        """
        if not webhook_url:
            return False
        payload: dict[str, Any] = {}
        if content:
            payload["content"] = content
        if embed:
            payload["embeds"] = [embed]
        if allowed_mentions is not None:
            payload["allowed_mentions"] = allowed_mentions
        ok, _, _, _ = await deliver_via_webhook(
            webhook_url,
            payload,
            timeout=10.0,
            http_client_cls=httpx.AsyncClient,
        )
        return ok

    async def notify_server_event(
        self,
        server_id: str,
        channel_id: Optional[str] = None,
        event: str = "start",
        server_name: str = "",
        webhook_url: Optional[str] = None,
        detail: str = "",
        backup_filename: str = "",
        backup_size: str = "",
    ) -> None:
        """
        EN: Broadcast customizable server lifecycle events (start, stop, crash, restart, force_kill, backup) to Discord.
        JA: カスタマイズ対応のサーバーライフサイクルイベント通知を Discord へ送信する。
        """
        cfg: Optional[dict[str, Any]] = None
        try:
            cfg = await self._fetch_server_discord_config(server_id)
        except Exception as exc:  # noqa: BLE001
            logger.debug("Discord config resolve skipped for %s: %s", server_id, str(exc))
            cfg = None

        discord_cfg: ServerDiscordCustomizationConfig = (
            (cfg or {}).get("discord_config") or ServerDiscordCustomizationConfig()
        )
        event_rule = discord_cfg.events.get(event)
        if event_rule is not None and not event_rule.enabled:
            return

        eff_channel = (channel_id or (cfg or {}).get("channel_id") or "").strip()
        eff_webhook = (webhook_url or (cfg or {}).get("webhook_url") or "").strip()
        if not eff_webhook and not (self.bots.get(server_id) and eff_channel):
            return

        _, lang = await _load_app_locale_settings()
        is_ja = lang.lower().startswith("ja")
        event_map = {
            "start": ("🟢", "#57F287"),
            "stop": ("🔴", "#ED4245"),
            "crash": ("⚠️", "#FEE75C"),
            "restart": ("🔄", "#5865F2"),
            "force_kill": ("⛔", "#ED4245"),
            "backup": ("💾", "#3BA55D"),
        }
        icon, color_hex = event_map.get(event, ("ℹ️", "#99AAB5"))
        label = (
            _DEFAULT_EVENT_LABELS_JA.get(event, event)
            if is_ja
            else _DEFAULT_EVENT_LABELS_EN.get(event, event)
        )

        eff_detail = str(detail or "").strip()
        if not eff_detail and event_rule is not None and event_rule.use_custom_template:
            eff_detail = f"{label}" if not is_ja else f"{label}イベントが発生しました。"

        values, server_icon_path = await build_discord_placeholder_context(
            server=(cfg or {}).get("server"),
            server_id=server_id,
            event=event,
            event_label=label,
            detail=eff_detail,
            backup_filename=backup_filename,
            backup_size=backup_size,
            lang=lang,
        )
        if server_name and not values.get("server_name"):
            values["server_name"] = server_name.strip()

        if event_rule is not None and event_rule.use_custom_template:
            tpl_to_render = event_rule.template.model_dump()
            allow_mentions = bool(event_rule.allow_mentions)
        else:
            eff_title = (
                f"{icon} {{server_name}} が {{event_label}} しました"
                if is_ja
                else f"{icon} {{server_name}} — {{event_label}}"
            )
            tpl_to_render = {
                "embed_enabled": True,
                "embed_title": eff_title,
                "embed_description": "{detail}" if detail else "",
                "embed_color": color_hex,
                "embed_thumbnail_url": "{server_icon_url}",
                "embed_fields": (
                    [
                        {"name": "File" if not is_ja else "ファイル", "value": "`{backup_filename}`", "inline": True},
                        {"name": "Size" if not is_ja else "サイズ", "value": "{backup_size}", "inline": True},
                    ]
                    if event == "backup" and (backup_filename or backup_size)
                    else []
                ),
                "embed_footer": "SectorTail",
                "embed_timestamp": True,
            }
            allow_mentions = bool(event_rule.allow_mentions) if event_rule is not None else False

        payload, attachments = render_discord_payload(
            tpl_to_render,
            values,
            server_icon_path=server_icon_path,
            context_kind="server_event",
            allow_mentions=allow_mentions,
        )

        if eff_webhook:
            await deliver_via_webhook(
                eff_webhook,
                payload,
                attachments=attachments,
                timeout=10.0,
                http_client_cls=httpx.AsyncClient,
            )

        bot = self.bots.get(server_id)
        if bot and eff_channel:
            channel = await self._resolve_channel(bot, eff_channel)
            if channel is not None:
                try:
                    await deliver_via_bot_gateway(channel, payload, attachments=attachments)
                except Exception as exc:  # noqa: BLE001
                    logger.warning("Discord bot embed send error: %s", str(exc))

    async def send_embed(self, server_id: str, channel_id: str, title: str, description: str, color: int = 0x00FF99):
        """
        EN: Send an informational embed message to the specified channel using the active server bot client.
        JA: 稼働中のサーバー専用 Bot クライアントを通じて指定チャンネルへ埋め込みメッセージを送信する。
        """
        bot = self.bots.get(server_id)
        if not bot:
            return
        channel = await self._resolve_channel(bot, channel_id)
        if channel is None:
            return
        try:
            if DISCORD_AVAILABLE and discord is not None:
                embed = discord.Embed(title=title, description=description, color=color)
                await channel.send(embed=embed)
            else:
                await channel.send(content=f"**{title}**\n{description}")
        except Exception as e:  # noqa: BLE001
            logger.warning("Discord send error: %s", e)

    async def send_notification(self, server_id: str, channel_id: str, message: str):
        """
        EN: Send a plain formatted announcement notification via the active server Discord bot.
        JA: 稼働中のサーバー Discord Bot 経由でお知らせ通知メッセージを送信する。
        """
        await self.send_embed(server_id, channel_id, "📢 SectorTail", message)

    async def auto_start_bots_on_boot(self) -> None:
        """
        EN: Start configured Discord bots for servers configured with backend_boot auto-start policy.
        JA: backend_boot 自動起動ポリシーが設定された全サーバーの Discord Bot をバックエンド起動時に自動起動する。
        """
        try:
            from database import AsyncSessionLocal
            from models import MinecraftServer
            from sqlalchemy import or_, select

            start_targets: list[tuple[str, str, str, bool, str]] = []
            async with AsyncSessionLocal() as db:
                rows = (
                    await db.execute(
                        select(MinecraftServer).where(
                            or_(
                                MinecraftServer.discord_bot_token != "",
                                MinecraftServer.discord_bot_credential_id.is_not(None),
                            )
                        )
                    )
                ).scalars().all()
                for srv in rows:
                    mode = (getattr(srv, "discord_auto_start_mode", "backend_boot") or "backend_boot").strip()
                    if mode != "backend_boot":
                        continue
                    auth = await resolve_server_bot_auth(db, srv)
                    if not auth["token"]:
                        continue
                    start_targets.append(
                        (
                            srv.id,
                            auth["token"],
                            auth["channel_id"],
                            bool(getattr(srv, "discord_chat_relay_enabled", True)),
                            getattr(srv, "discord_allowed_role_ids", "") or "",
                        )
                    )

            for sid, plain_tok, eff_ch, relay_on, allowed_roles in start_targets:
                await self.start_bot(
                    sid,
                    plain_tok,
                    eff_ch,
                    chat_relay_enabled=relay_on,
                    allowed_role_ids=allowed_roles,
                    token_is_plain=True,
                )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Discord boot auto-start pass failed: %s", str(exc))

    async def on_mc_server_started(self, server_id: str) -> None:
        """
        EN: Start server Discord bot when auto-start policy is set to server_lifecycle.
        JA: 自動起動ポリシーが server_lifecycle の場合に Minecraft サーバー起動に連動して Discord Bot を起動する。
        """
        try:
            cfg = await self._fetch_server_discord_config(server_id)
            if not cfg:
                return
            if cfg.get("auto_start_mode") == "server_lifecycle" and cfg.get("token"):
                await self.start_bot(
                    server_id,
                    cfg["token"],
                    cfg.get("channel_id", ""),
                    chat_relay_enabled=bool(cfg.get("chat_relay_enabled", True)),
                    allowed_role_ids=cfg.get("allowed_role_ids", ""),
                    token_is_plain=True,
                )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Discord lifecycle start hook failed for %s: %s", server_id, exc)

    async def on_mc_server_stopped(self, server_id: str) -> None:
        """
        EN: Stop server Discord bot when auto-start policy is set to server_lifecycle.
        JA: 自動起動ポリシーが server_lifecycle の場合に Minecraft サーバー停止に連動して Discord Bot を停止する。
        """
        try:
            cfg = await self._fetch_server_discord_config(server_id)
            if cfg and cfg.get("auto_start_mode") == "server_lifecycle":
                await self.stop_bot(server_id)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Discord lifecycle stop hook failed for %s: %s", server_id, exc)

    async def close(self):
        """
        EN: Gracefully close all active Discord bot clients and supervisor tasks during shutdown.
        JA: シャットダウン時にすべての稼働中 Discord Bot クライアントおよび監視タスクを安全に終了する。
        """
        for server_id in list(self.bots.keys()):
            await self.stop_bot(server_id)
        for server_id in list(self.bot_states.keys()):
            task = self.bot_states[server_id].get("task")
            if task and not task.done():
                await self.stop_bot(server_id)
        self.bots.clear()
