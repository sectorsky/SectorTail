"""Discord bot router - [F-009] 権限を server.discord.manage へ移設 + i18n 化

[今回改修]
  - サーバー単位の Discord Bot 操作 (start / stop / notify / webhook-test) を
    システム管理者専用 (require_admin) から、サーバー単位権限
    "server.discord.manage" を持つ委任ユーザーにも開放する。
    全体 Bot Token などのシステム設定は引き続き管理者専用 (settings / env) とする。
  - status (読み取り) は "server.settings.read" 権限に変更し、
    サーバー設定の閲覧者が Bot 稼働状態を参照できるようにする。
  - ハードコードされていた日本語メッセージを i18n キー形式に変更。
    Discord へ送信する埋め込み文面のみ最終文字列が必要なため、
    services/i18n_helper.py でアプリ設定言語の文言を解決する。
"""

from typing import Annotated

from core.dependencies import DbSession
from core.security import require_server_permission
from fastapi import APIRouter, Depends, HTTPException, Request
from models import AppSetting, MinecraftServer, User
from services import i18n_helper
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()


async def _app_language(db: AsyncSession) -> str:
    """アプリ全体設定の表示言語 (language) を返す。未設定時は ja_JP。"""
    row = (await db.execute(select(AppSetting).where(AppSetting.key == "language"))).scalar_one_or_none()
    return row.value if row and row.value else "ja_JP"


@router.post("/{server_id}/start")
async def start_discord_bot(
    *, server_id: str,
    request: Request,
    db: DbSession,
    # [F-009] require_admin → server.discord.manage (サーバー単位の委任を許可)
    current_user: Annotated[User, Depends(require_server_permission("server.discord.manage"))],
):
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server or not server.discord_bot_token:
        return {"error": "i18n:api.discord.token_not_configured"}
    discord_svc = request.app.state.discord
    await discord_svc.start_bot(server_id, server.discord_bot_token, server.discord_channel_id)
    return {"message": "i18n:api.discord.bot_started"}


@router.post("/{server_id}/stop")
async def stop_discord_bot(
    *, server_id: str,
    request: Request,
    # [F-009] require_admin → server.discord.manage
    current_user: Annotated[User, Depends(require_server_permission("server.discord.manage"))],
):
    discord_svc = request.app.state.discord
    await discord_svc.stop_bot(server_id)
    return {"message": "i18n:api.discord.bot_stopped"}


@router.post("/{server_id}/notify")
async def send_notification(
    *, server_id: str,
    body: dict,
    request: Request,
    db: DbSession,
    # [F-009] require_admin → server.discord.manage
    current_user: Annotated[User, Depends(require_server_permission("server.discord.manage"))],
):
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        return {"error": "i18n:api.discord.server_not_found"}
    discord_svc = request.app.state.discord
    await discord_svc.send_notification(server_id, server.discord_channel_id, body.get("message", ""))
    return {"message": "i18n:api.discord.notification_sent"}


@router.post("/{server_id}/webhook-test")
async def test_webhook(
    *, server_id: str,
    body: dict,
    request: Request,
    db: DbSession,
    # [F-009] require_admin → server.discord.manage
    current_user: Annotated[User, Depends(require_server_permission("server.discord.manage"))],
):
    """Webhook URLのテスト送信"""
    webhook_url = body.get("webhook_url", "")
    if not webhook_url:
        raise HTTPException(400, detail="i18n:api.discord.webhook_url_required")
    lang = await _app_language(db)
    discord_svc = request.app.state.discord
    await discord_svc.send_webhook(
        webhook_url,
        embed={
            # [i18n] ハードコード日本語を言語リソース解決に変更
            "title": i18n_helper.translate("api.discord.webhook_test_title", lang),
            "description": i18n_helper.translate("api.discord.webhook_test_description", lang),
            "color": 0x57F287,
        },
    )
    return {"message": "i18n:api.discord.webhook_test_sent"}


@router.get("/{server_id}/status")
async def discord_status(
    server_id: str,
    request: Request,
    # [F-009] 読み取り専用のため閲覧系権限 (server.settings.read) で保護
    current_user: Annotated[User, Depends(require_server_permission("server.settings.read"))],
):
    """Discord Bot の稼働状態を返す"""
    discord_svc = request.app.state.discord
    bot = discord_svc.bots.get(server_id)
    if bot:
        return {
            "running": True,
            "user": str(bot.user) if bot.user else None,
            "guild_count": len(bot.guilds),
        }
    return {"running": False}
