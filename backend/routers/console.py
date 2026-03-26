"""Console router - WebSocket for real-time log streaming

[Fix①] ログ重複表示の修正:
  接続時にバックエンドから「過去ログ」と「新着ログ」を同じキューで
  送っていたため、再接続のたびに過去ログが重複表示されていた。
  → 接続時に history_only=true フラグ付きのメッセージで過去ログを
    一括送信し、フロントエンド側で初回ロード分と以降の差分を区別できるようにする。

[Fix②] 停止中サーバーへの接続時にエラーポップアップを出さない:
  サーバーが停止中でも WebSocket 接続自体は受け付け、
  type="server_stopped" を送って正常にクローズする。

[Fix WS-Disconnect] ログ（不具合①ログ.txt）でのエラー:
  send_logs() コルーチン内で WebSocket が既に切断済みの状態に
  websocket.send_text() すると ConnectionClosedError / ClientDisconnected が
  発生し ASGI エラーログに ERROR: Exception in ASGI application が出力される。
  → send_logs() の中で WebSocketDisconnect / ClientDisconnected を
    すべてキャッチして静かに終了させる。
"""
import asyncio
import json
import logging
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
logger = logging.getLogger(__name__)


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
        try:
            await websocket.send_text(json.dumps({"type": "server_stopped"}))
            await websocket.close()
        except Exception:
            pass
        return

    # [Fix①] 過去ログを history タイプで一括送信
    history = proc.log_buffer[-200:]
    if history:
        try:
            await websocket.send_text(json.dumps({
                "type": "history",
                "messages": history,
            }))
        except (WebSocketDisconnect, RuntimeError, Exception):
            # クライアントが既に切断していた場合は静かに終了
            return

    queue = proc.subscribe()
    log_task = None
    try:
        async def send_logs():
            """
            [Fix WS-Disconnect] クライアントが切断した際に
            ConnectionClosedError / ClientDisconnected が ASGI エラーログに
            出力されないよう、全ての切断関連例外をここでキャッチする。
            """
            while True:
                try:
                    line = await asyncio.wait_for(queue.get(), timeout=1.0)
                    await websocket.send_text(json.dumps({"type": "log", "message": line}))
                except asyncio.TimeoutError:
                    continue
                except WebSocketDisconnect:
                    # クライアント正常切断
                    break
                except RuntimeError as e:
                    # "WebSocket is not connected" 等
                    logger.debug(f"WebSocket RuntimeError (send_logs): {e}")
                    break
                except Exception as e:
                    # uvicorn ClientDisconnected / websockets ConnectionClosedError 等
                    err_name = type(e).__name__
                    if "Disconnect" in err_name or "Closed" in err_name or "disconnect" in err_name.lower():
                        logger.debug(f"WebSocket disconnected in send_logs: {err_name}")
                    else:
                        logger.warning(f"Unexpected error in send_logs: {e!r}")
                    break

        log_task = asyncio.create_task(send_logs())

        while True:
            try:
                data = await websocket.receive_text()
            except WebSocketDisconnect:
                break
            except RuntimeError:
                break
            except Exception as e:
                if "disconnect" in type(e).__name__.lower() or "closed" in type(e).__name__.lower():
                    break
                logger.warning(f"console_ws receive error: {e!r}")
                break

            try:
                msg = json.loads(data)
            except json.JSONDecodeError:
                continue

            if msg.get("type") == "command":
                cmd = msg.get("command", "")
                if cmd:
                    await proc.send_command(cmd)

    except WebSocketDisconnect:
        pass
    except Exception as e:
        # その他の予期しない例外はデバッグログのみ
        logger.debug(f"console_ws unexpected error: {e!r}")
    finally:
        if log_task:
            log_task.cancel()
            try:
                await log_task
            except (asyncio.CancelledError, Exception):
                pass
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
