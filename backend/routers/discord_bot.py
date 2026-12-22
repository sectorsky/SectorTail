# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Discord bot router for server-scoped bot lifecycle control, notifications, and webhook testing.
JA: サーバー単位のDiscord Botライフサイクル制御、通知送信、およびWebhookテストを提供するルーター。
"""

from typing import Annotated

from core.dependencies import DbSession
from core.security import require_server_permission
from fastapi import APIRouter, Depends, HTTPException, Request
from models import AppSetting, MinecraftServer, User
from services import audit_service, i18n_helper
from services.discord_credentials import resolve_server_bot_auth
from services.discord_service import get_discord_service
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()


async def _app_language(db: AsyncSession) -> str:
    """
    EN: Retrieve configured application language from database or fallback to ja_JP.
    JA: データベースから設定されたアプリケーション表示言語を取得し、未設定時は ja_JP を返す。
    """
    row = (await db.execute(select(AppSetting).where(AppSetting.key == "language"))).scalar_one_or_none()
    return row.value if row and row.value else "ja_JP"


@router.post("/{server_id}/start")
async def start_discord_bot(
    *,
    server_id: str,
    request: Request,
    db: DbSession,
    # EN: Require server.discord.manage permission to control server-scoped Discord bot.
    # JA: サーバー単位の Discord Bot 制御には server.discord.manage 権限を要求する。
    current_user: Annotated[User, Depends(require_server_permission("server.discord.manage"))],
):
    """
    EN: Start Discord bot instance associated with specified Minecraft server.
    JA: 指定された Minecraft サーバーに紐づく Discord Bot インスタンスを起動する。
    """
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        return {"error": "i18n:api.discord.token_not_configured"}
    auth = await resolve_server_bot_auth(db, server)
    if not auth["token"]:
        return {"error": auth["error_i18n"] or "i18n:api.discord.token_not_configured"}
    discord_svc = getattr(request.app.state, "discord", None) or get_discord_service()
    started = await discord_svc.start_bot(
        server_id,
        auth["token"],
        auth["channel_id"],
        chat_relay_enabled=bool(getattr(server, "discord_chat_relay_enabled", True)),
        allowed_role_ids=getattr(server, "discord_allowed_role_ids", "") or "",
        token_is_plain=True,
    )
    audit_service.record(
        db,
        action="discord.bot_start",
        actor=current_user,
        target=f"server:{server_id}",
        detail={"started": bool(started)},
        request=request,
        server_id=server_id,
    )
    await db.commit()
    return {"message": "i18n:api.discord.bot_started"}


@router.post("/{server_id}/stop")
async def stop_discord_bot(
    *,
    server_id: str,
    request: Request,
    db: DbSession,
    # EN: Require server.discord.manage permission to stop server-scoped Discord bot.
    # JA: サーバー単位の Discord Bot 停止には server.discord.manage 権限を要求する。
    current_user: Annotated[User, Depends(require_server_permission("server.discord.manage"))],
):
    """
    EN: Stop running Discord bot instance for specified Minecraft server.
    JA: 指定された Minecraft サーバーの実行中 Discord Bot インスタンスを停止する。
    """
    discord_svc = getattr(request.app.state, "discord", None) or get_discord_service()
    await discord_svc.stop_bot(server_id)
    audit_service.record(
        db,
        action="discord.bot_stop",
        actor=current_user,
        target=f"server:{server_id}",
        request=request,
        server_id=server_id,
    )
    await db.commit()
    return {"message": "i18n:api.discord.bot_stopped"}


@router.post("/{server_id}/notify")
async def send_notification(
    *,
    server_id: str,
    body: dict,
    request: Request,
    db: DbSession,
    # EN: Require server.discord.manage permission to send messages via Discord bot.
    # JA: Discord Bot 経由でのメッセージ送信には server.discord.manage 権限を要求する。
    current_user: Annotated[User, Depends(require_server_permission("server.discord.manage"))],
):
    """
    EN: Send notification message through server's configured Discord bot channel.
    JA: サーバーに設定された Discord チャンネルへ Bot 経由で通知メッセージを送信する。
    """
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        return {"error": "i18n:api.discord.server_not_found"}
    discord_svc = getattr(request.app.state, "discord", None) or get_discord_service()
    auth = await resolve_server_bot_auth(db, server)
    eff_channel = auth["channel_id"]
    await discord_svc.send_notification(server_id, eff_channel, str(body.get("message", "")))
    audit_service.record(
        db,
        action="discord.bot_notify",
        actor=current_user,
        target=f"server:{server_id}",
        detail={"channel_id": eff_channel},
        request=request,
        server_id=server_id,
    )
    await db.commit()
    return {"message": "i18n:api.discord.notification_sent"}


@router.post("/{server_id}/webhook-test")
async def test_webhook(
    *,
    server_id: str,
    body: dict,
    request: Request,
    db: DbSession,
    # EN: Require server.discord.manage permission to test webhook transmission.
    # JA: Webhook 送信テストには server.discord.manage 権限を要求する。
    current_user: Annotated[User, Depends(require_server_permission("server.discord.manage"))],
):
    """
    EN: Send localized test embed message to verify Discord webhook URL reachability.
    JA: Discord Webhook URL の到達性を確認するため、ローカライズされたテスト埋め込みメッセージを送信する。
    """
    webhook_url = (body.get("webhook_url") or "").strip()
    if not webhook_url:
        result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
        server = result.scalar_one_or_none()
        webhook_url = (getattr(server, "discord_webhook_url", "") or "").strip() if server else ""
    if not webhook_url:
        raise HTTPException(400, detail="i18n:api.discord.webhook_url_required")
    from services import webhook_guard

    ok, _reason = await webhook_guard.validate_webhook_url(webhook_url, resolve_dns=True)
    if not ok:
        raise HTTPException(400, detail="i18n:api.settings.invalid_webhook_url")
    lang = await _app_language(db)
    discord_svc = getattr(request.app.state, "discord", None) or get_discord_service()
    await discord_svc.send_webhook(
        webhook_url,
        embed={
            # EN: Resolve localized embed strings from dictionary based on application language.
            # JA: アプリケーション設定言語に基づいて言語辞書からローカライズ埋め込み文言を解決する。
            "title": i18n_helper.translate("api.discord.webhook_test_title", lang),
            "description": i18n_helper.translate("api.discord.webhook_test_description", lang),
            "color": 0x57F287,
        },
    )
    audit_service.record(
        db,
        action="discord.webhook_test",
        actor=current_user,
        target=f"server:{server_id}",
        request=request,
        server_id=server_id,
    )
    await db.commit()
    return {"message": "i18n:api.discord.webhook_test_sent"}


@router.get("/{server_id}/status")
async def discord_status(
    server_id: str,
    request: Request,
    db: DbSession,
    # EN: Require server.settings.read permission for inspecting Discord bot status.
    # JA: Discord Bot の稼働状態閲覧には server.settings.read 権限を要求する。
    current_user: Annotated[User, Depends(require_server_permission("server.settings.read"))],
):
    """
    EN: Return Discord bot runtime status, error details, username, guild count, and relay configuration.
    JA: Discord Bot の稼働状態、エラー詳細、Bot ユーザー名、参加ギルド数、および自動起動・中継設定を返す。
    """
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    discord_svc = getattr(request.app.state, "discord", None) or get_discord_service()
    payload = discord_svc.get_bot_status(server_id, server_row=server)
    if server is not None:
        auth = await resolve_server_bot_auth(db, server)
        payload["token_source"] = auth["source"]
        payload["credential_id"] = auth["credential_id"]
        payload["credential_name"] = auth["credential_name"]
        payload["credential_enabled"] = auth["credential_enabled"]
        payload["effective_channel_id"] = auth["channel_id"]
    return payload
