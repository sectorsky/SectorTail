"""Discord bot router - FIXED & Enhanced with webhook support"""
from fastapi import APIRouter, Depends, Request, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database import get_db
from models import MinecraftServer
from core.security import require_admin, get_current_user

router = APIRouter()


@router.post("/{server_id}/start")
async def start_discord_bot(
    server_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server or not server.discord_bot_token:
        return {"error": "Discord Bot Tokenが設定されていません"}
    discord_svc = request.app.state.discord
    await discord_svc.start_bot(server_id, server.discord_bot_token, server.discord_channel_id)
    return {"message": "Discord Botを起動しました"}


@router.post("/{server_id}/stop")
async def stop_discord_bot(
    server_id: str,
    request: Request,
    current_user=Depends(require_admin),
):
    discord_svc = request.app.state.discord
    await discord_svc.stop_bot(server_id)
    return {"message": "Discord Botを停止しました"}


@router.post("/{server_id}/notify")
async def send_notification(
    server_id: str,
    body: dict,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        return {"error": "サーバーが見つかりません"}
    discord_svc = request.app.state.discord
    await discord_svc.send_notification(server_id, server.discord_channel_id, body.get("message", ""))
    return {"message": "通知を送信しました"}


@router.post("/{server_id}/webhook-test")
async def test_webhook(
    server_id: str,
    body: dict,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    """Webhook URLのテスト送信"""
    webhook_url = body.get("webhook_url", "")
    if not webhook_url:
        raise HTTPException(400, detail="webhook_url が必要です")
    discord_svc = request.app.state.discord
    await discord_svc.send_webhook(
        webhook_url,
        embed={
            "title": "✅ Sector-Tail Webhook テスト",
            "description": "Webhookの設定が正常に完了しました！",
            "color": 0x57F287,
        }
    )
    return {"message": "テスト送信しました"}


@router.get("/{server_id}/status")
async def discord_status(
    server_id: str,
    request: Request,
    current_user=Depends(get_current_user),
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
