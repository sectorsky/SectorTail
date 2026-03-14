"""Console router - WebSocket for real-time log streaming"""
import asyncio
import json
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database import get_db
from models import MinecraftServer
from schemas import ConsoleCommand
from core.security import get_current_user
from services.minecraft import MinecraftManager
from jose import JWTError, jwt
from core.config import settings

router = APIRouter()


@router.websocket("/{server_id}/ws")
async def console_ws(server_id: str, websocket: WebSocket, token: str = ""):
    """WebSocket接続でリアルタイムログを配信し、コマンドを受信"""
    # Token認証
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
        username = payload.get("sub")
        if not username:
            await websocket.close(code=4001)
            return
    except JWTError:
        await websocket.close(code=4001)
        return

    await websocket.accept()
    proc = MinecraftManager.get(server_id)
    if not proc:
        await websocket.send_text(json.dumps({"type": "error", "message": "サーバーが見つかりません"}))
        await websocket.close()
        return

    queue = proc.subscribe()
    try:
        async def send_logs():
            while True:
                try:
                    line = await asyncio.wait_for(queue.get(), timeout=1.0)
                    await websocket.send_text(json.dumps({"type": "log", "message": line}))
                except asyncio.TimeoutError:
                    continue

        log_task = asyncio.create_task(send_logs())

        while True:
            data = await websocket.receive_text()
            msg = json.loads(data)
            if msg.get("type") == "command":
                cmd = msg.get("command", "")
                if cmd:
                    await proc.send_command(cmd)
    except WebSocketDisconnect:
        pass
    finally:
        log_task.cancel()
        proc.unsubscribe(queue)


@router.post("/{server_id}/command")
async def send_command(
    server_id: str,
    payload: ConsoleCommand,
    current_user=Depends(get_current_user),
):
    proc = MinecraftManager.get(server_id)
    if not proc:
        raise HTTPException(404, detail="プロセスが見つかりません")
    success = await proc.send_command(payload.command)
    return {"success": success}


@router.get("/{server_id}/logs")
async def get_logs(
    server_id: str,
    lines: int = 200,
    current_user=Depends(get_current_user),
):
    proc = MinecraftManager.get(server_id)
    if not proc:
        return {"logs": []}
    return {"logs": proc.log_buffer[-lines:]}
