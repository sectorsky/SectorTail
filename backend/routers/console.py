import asyncio
import json
import logging
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database import get_db
from models import MinecraftServer
from schemas import ConsoleCommand
from core.security import decode_access_token, get_current_user
from services.minecraft import MinecraftManager
from joserfc.errors import ClaimError, DecodeError, InvalidPayloadError

router = APIRouter()
logger = logging.getLogger(__name__)


@router.websocket("/{server_id}/ws")
async def console_ws(server_id: str, websocket: WebSocket, token: str = ""):
    try:
        claims = decode_access_token(token)
        username = claims.get("sub")
        if not username:
            await websocket.close(code=4001)
            return
    except (DecodeError, ClaimError, InvalidPayloadError):
        await websocket.close(code=4001)
        return

    await websocket.accept()

    proc = MinecraftManager.get(server_id)
    if not proc:
        try:
            await websocket.send_text(json.dumps({"type": "server_stopped"}))
            await websocket.close()
        except Exception:
            pass
        return

    history = proc.log_buffer[-200:]
    if history:
        try:
            await websocket.send_text(json.dumps({
                "type": "history",
                "messages": history,
            }))
        except (WebSocketDisconnect, RuntimeError, Exception):
            return

    queue = proc.subscribe()
    log_task = None
    try:
        async def send_logs():
            while True:
                try:
                    line = await asyncio.wait_for(queue.get(), timeout=1.0)
                    await websocket.send_text(json.dumps({"type": "log", "message": line}))
                except asyncio.TimeoutError:
                    continue
                except WebSocketDisconnect:
                    break
                except RuntimeError as e:
                    logger.debug(f"WebSocket RuntimeError (send_logs): {e}")
                    break
                except Exception as e:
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

@router.delete("/{server_id}/logs")
async def clear_logs(
    server_id: str,
    current_user=Depends(get_current_user),
):
    proc = MinecraftManager.get(server_id)
    if proc:
        proc.log_buffer.clear()
    return {"message": "Logs cleared"}
