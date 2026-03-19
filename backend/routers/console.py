"""Console router - WebSocket for real-time log streaming

[Fix①] ログ重複表示の修正:
  接続時にバックエンドから「過去ログ」と「新着ログ」を同じキューで
  送っていたため、再接続のたびに過去ログが重複表示されていた。
  → 接続時に history_only=true フラグ付きのメッセージで過去ログを
    一括送信し、フロントエンド側で初回ロード分と以降の差分を区別できるようにする。

[Fix②] 停止中サーバーへの接続時にエラーポップアップを出さない:
  サーバーが停止中でも WebSocket 接続自体は受け付け、
  type="server_stopped" を送って正常にクローズする。
  フロントエンドがこれを受け取り、エラートーストを出さずに
  「停止中」の表示に切り替えられるようにする。
"""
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
    """
    WebSocket接続でリアルタイムログを配信し、コマンドを受信する。

    プロトコル:
      Server → Client:
        {"type": "history", "messages": [...]}   # 接続時の過去ログ一括送信
        {"type": "log", "message": "..."}         # リアルタイムログ
        {"type": "server_stopped"}                # サーバーが停止中
        {"type": "error", "message": "..."}       # 認証エラー等

      Client → Server:
        {"type": "command", "command": "..."}     # コマンド送信
    """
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
        # [Fix②] サーバーが存在しない場合はエラーではなく stopped 状態として通知
        await websocket.send_text(json.dumps({"type": "server_stopped"}))
        await websocket.close()
        return

    # [Fix①] 過去ログを history タイプで一括送信
    # フロントエンドは初回マウント時のみ history を受け取りバッファに設定する。
    # 再接続時も同じ処理だが、フロントエンド側で "history 受信済み" フラグで
    # 重複追記を防ぐ。
    history = proc.log_buffer[-200:]
    if history:
        await websocket.send_text(json.dumps({
            "type": "history",
            "messages": history,
        }))

    # 新着ログ用のキューをサブスクライブ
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
        raise HTTPException(404, detail="Process not found")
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
