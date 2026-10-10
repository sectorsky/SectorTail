"""Console router — WebSocket コンソール / コマンド送信 / ログ取得。

[今回改修: サーバー機能単位の詳細権限制御]
  - WebSocket 接続時に server.console.read とサーバースコープを検査する。
    権限が無い場合は認証エラー (4001) と区別できるよう close code 4003 で拒否する。
  - コマンド送信 (WS の "command" メッセージ / POST /{server_id}/command) は
    server.console.write を要求する。WS は接続時に一度だけ評価し、
    権限が無い場合はコマンドを実行せずエラーフレーム (i18n キー) を返す。
  - GET    /{server_id}/logs -> server.console.read
  - DELETE /{server_id}/logs -> server.console.write
  - ハードコードされていた英語メッセージを i18n キー形式に変更した。

いずれの判定も require_server_permission / _ws_check_permission が担い、
UI の表示状態に関わらず API 直接実行は必ずここで拒否される。
"""

import asyncio
import json
import logging
from typing import Annotated

from core.security import decode_access_token, require_server_permission
from database import AsyncSessionLocal
from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from joserfc.errors import ClaimError, DecodeError, InvalidPayloadError
from models import User
from schemas import ConsoleCommand
from services import permission_service as perms
from services.minecraft import MinecraftManager
from sqlalchemy import select

router = APIRouter()
logger = logging.getLogger(__name__)

# [今回追加] 機能権限 key (permission_service.INITIAL_PERMISSIONS と 1:1 対応)
CONSOLE_READ = "server.console.read"
CONSOLE_WRITE = "server.console.write"


async def _ws_check_permission(server_id: str, username: str, key: str) -> bool:
    """WebSocket 用の permission key + サーバースコープ検査。

    WS エンドポイントは FastAPI の Depends(get_current_user) を
    利用しにくいため、トークンから復元した username を使って手動評価する。
    判定規則は core.security.require_server_permission と同一
    (admin 短絡 / 未登録キーは拒否 / スコープ外は拒否)。
    """
    try:
        async with AsyncSessionLocal() as db:
            result = await db.execute(select(User).where(User.username == username))
            user = result.scalar_one_or_none()
            if user is None or not user.is_active:
                return False
            if getattr(user, "role", "user") == "admin":
                return True
            # [改修] サーバー依存権限は user_has_server_permission 単独で評価する。
            # 旧実装は user_has_permission で先に判定していたため、サーバー限定 allow や
            # ユーザー個別 allow / グループ個別 deny の優先順位 (4 > 5) が崩れていた。
            return await perms.user_has_server_permission(db, user, key, server_id)
    except Exception as e:  # noqa: BLE001
        logger.warning(f"console_ws permission check failed: {e!r}")
        return False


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

    # [今回追加] コンソール閲覧権限 (server.console.read) + スコープ検査。
    if not await _ws_check_permission(server_id, username, CONSOLE_READ):
        await websocket.close(code=4003)
        return
    # [今回追加] コマンド送信可否 (server.console.write) を接続時に評価する。
    can_write = await _ws_check_permission(server_id, username, CONSOLE_WRITE)

    await websocket.accept()

    proc = MinecraftManager.get(server_id)
    if not proc:
        # [TSK-03] プロセス未登録 (= サーバー停止中 / 起動失敗) は WS インフラ障害では
        # ないため、アプリケーション定義の close code 4004 で明示して切断する
        # (4001=認証失敗 / 4003=権限不足 の既存体系に連番で追加。WebSocket 標準の
        #  アプリケーションコード帯 4000-4999 内で全ブラウザ共通に扱える)。
        # フロントエンドは 4004 受信時に再接続・HTTP フォールバックを行わず
        # 「サーバー停止中」表示へ遷移する。
        logger.info(f"console_ws: no managed process for server {server_id}; closing with code 4004 (server stopped)")
        try:
            await websocket.send_text(json.dumps({"type": "server_stopped"}))
            await websocket.close(code=4004)
        except Exception:  # noqa: BLE001
            pass
        return

    history = proc.log_buffer[-200:]
    if history:
        try:
            await websocket.send_text(
                json.dumps(
                    {
                        "type": "history",
                        "messages": history,
                    }
                )
            )
        except (WebSocketDisconnect, RuntimeError, Exception):  # noqa: BLE001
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
                except Exception as e:  # noqa: BLE001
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
            except Exception as e:  # noqa: BLE001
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
                    # [今回追加] server.console.write 権限が無いコマンドは拒否する。
                    if not can_write:
                        try:
                            await websocket.send_text(
                                json.dumps(
                                    {
                                        "type": "error",
                                        "message": f"i18n:auth.permission_required?key={CONSOLE_WRITE}",
                                    }
                                )
                            )
                        except Exception:  # noqa: BLE001
                            pass
                        continue
                    await proc.send_command(cmd)

    except WebSocketDisconnect:
        pass
    except Exception as e:  # noqa: BLE001
        logger.debug(f"console_ws unexpected error: {e!r}")
    finally:
        if log_task:
            log_task.cancel()
            try:
                await log_task
            except (asyncio.CancelledError, Exception):  # noqa: BLE001
                pass
        proc.unsubscribe(queue)


@router.post("/{server_id}/command")
async def send_command(
    *, server_id: str,
    payload: ConsoleCommand,
    # [今回改修] コマンド送信は server.console.write + スコープを要求。
    current_user: Annotated[User, Depends(require_server_permission(CONSOLE_WRITE))],
):
    proc = MinecraftManager.get(server_id)
    if not proc:
        # [i18n 化] ハードコードされていた英語メッセージを i18n キーに変更。
        raise HTTPException(404, detail="i18n:api.console.process_not_found")
    success = await proc.send_command(payload.command)
    return {"success": success}


@router.get("/{server_id}/logs")
async def get_logs(
    *, server_id: str,
    lines: int = 200,
    current_user: Annotated[User, Depends(require_server_permission(CONSOLE_READ))],
):
    proc = MinecraftManager.get(server_id)
    if proc:
        return {"logs": proc.log_buffer[-lines:], "source": "memory"}
    from collections import deque
    from pathlib import Path

    from models import MinecraftServer

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
        server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.servers.not_found")
    if (server.server_type or "").lower() == "bedrock":
        return {"logs": [], "source": "none", "message": "i18n:console.bedrock_no_log_file"}
    path = Path(server.directory) / "logs" / "latest.log"
    try:
        if path.is_file():
            with path.open("r", encoding="utf-8", errors="replace") as f:
                return {"logs": list(deque(f, maxlen=max(1, lines))), "source": "file"}
    except OSError:
        logger.warning("latest.log read failed", exc_info=True)
    return {"logs": [], "source": "none"}


@router.delete("/{server_id}/logs")
async def clear_logs(
    *, server_id: str,
    # [今回改修] ログクリアは書き込み操作とみなし server.console.write を要求。
    current_user: Annotated[User, Depends(require_server_permission(CONSOLE_WRITE))],
):
    proc = MinecraftManager.get(server_id)
    if proc:
        proc.log_buffer.clear()
    # [i18n 化] ハードコードされていた英語メッセージを i18n キーに変更。
    return {"message": "i18n:api.console.logs_cleared"}
