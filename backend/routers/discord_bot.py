"""Discord bot router"""
from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database import get_db
from models import MinecraftServer
from core.security import require_admin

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
