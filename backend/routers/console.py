# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Console router providing WebSocket terminal streaming, command execution, and server log archive inspection.
JA: WebSocket コンソールストリーミング、コマンド送信、およびサーバーログ・アーカイブ取得を提供するルーター。

EN: Enforces fine-grained server-scoped permissions via require_server_permission and _ws_check_permission:
  - WebSocket connection requires server.console.read and server scope (rejects with close code 4003 on lack of permission, 4001 on auth failure).
  - Command dispatch (WebSocket "command" frame / POST /{server_id}/command) requires server.console.write.
  - GET /{server_id}/logs, /{server_id}/logs/files, /{server_id}/logs/content, /{server_id}/logs/download require server.console.read.
  - DELETE /{server_id}/logs requires server.console.write.
JA: require_server_permission および _ws_check_permission によりサーバー単位の詳細権限制御を強制する:
  - WebSocket 接続時に server.console.read とサーバースコープを検査する（認証エラー 4001 と区別し 4003 で拒否）。
  - コマンド送信（WS の "command" メッセージ / POST /{server_id}/command）は server.console.write を要求する。
  - GET /{server_id}/logs, /{server_id}/logs/files, /{server_id}/logs/content, /{server_id}/logs/download は server.console.read を要求する。
  - DELETE /{server_id}/logs は server.console.write を要求する。
"""

import asyncio
import json
import logging
from typing import Annotated, Optional
from urllib.parse import quote

import database as db_mod
from core.csrf import is_allowed_origin
from core.dependencies import CurrentUser, DbSession, OauthToken
from core.security import authenticate_token, require_server_permission
from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse
from models import MinecraftServer, User
from schemas import ConsoleCommand
from services import permission_service as perms
from services import ws_ticket_service
from services.minecraft import MinecraftManager
from services.server_logs_service import (
    DEFAULT_TAIL_LINES,
    MAX_READ_LINES,
    list_server_logs,
    prepare_server_log_download,
    read_server_log,
)
from sqlalchemy import select

router = APIRouter()
logger = logging.getLogger(__name__)

# EN: Permission keys corresponding 1:1 with permission_service.INITIAL_PERMISSIONS.
# JA: 機能権限キー（permission_service.INITIAL_PERMISSIONS と 1:1 対応）。
CONSOLE_READ = "server.console.read"
CONSOLE_WRITE = "server.console.write"
CONSOLE_WS_AUTH_RECHECK_SECONDS = 25.0


async def _verify_console_ws_access(token: str, expected_user_id: str, server_id: str) -> bool:
    """
    EN: Re-validate console WebSocket authentication, revocation status, and server-scoped permissions.
    JA: コンソール WebSocket 接続の認証・セッション失効・サーバースコープ権限を再検証し書き込み可否を返す。
    """
    async with db_mod.AsyncSessionLocal() as db:
        user = await authenticate_token(db, token)
        if user.id != expected_user_id:
            raise HTTPException(status_code=401, detail="i18n:auth.invalid_credentials")
        is_admin = getattr(user, "role", "user") == "admin"
        can_read = True if is_admin else await perms.user_has_server_permission(db, user, CONSOLE_READ, server_id)
        if not can_read:
            raise HTTPException(status_code=403, detail="i18n:auth.forbidden")
        return True if is_admin else await perms.user_has_server_permission(db, user, CONSOLE_WRITE, server_id)


async def _get_server_or_404(db: DbSession, server_id: str) -> MinecraftServer:
    """
    EN: Fetch the target MinecraftServer record by ID or raise HTTP 404 if not found.
    JA: 指定された ID の MinecraftServer レコードを取得し、存在しない場合は HTTP 404 を送出する。
    """
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if server is None:
        raise HTTPException(404, detail="i18n:api.servers.not_found")
    return server


async def _ws_check_permission(server_id: str, username: str, key: str) -> bool:
    """
    EN: Verify permission key and server scope for WebSocket connections using the username decoded from JWT.
    JA: JWT から復元した username を用いて WebSocket 接続用の機能権限キーとサーバースコープを検査する。
    """
    try:
        async with db_mod.AsyncSessionLocal() as db:
            result = await db.execute(select(User).where(User.username == username))
            user = result.scalar_one_or_none()
            if user is None or not user.is_active:
                return False
            if getattr(user, "role", "user") == "admin":
                return True
            # EN: Evaluate server-scoped permissions via user_has_server_permission to respect per-server allow/deny priority.
            # JA: サーバー依存権限は user_has_server_permission 単独で評価し、サーバー限定 allow や個別 deny の優先順位を反映する。
            return await perms.user_has_server_permission(db, user, key, server_id)
    except Exception as e:  # noqa: BLE001
        logger.warning(f"console_ws permission check failed: {e!r}")
        return False


@router.post("/{server_id}/ws-ticket")
async def issue_console_ws_ticket(
    server_id: str,
    db: DbSession,
    token: OauthToken,
    current_user: CurrentUser,
    _: Annotated[object, Depends(require_server_permission(CONSOLE_READ))],
):
    """
    EN: Issue a single-use short-lived WebSocket authentication ticket for streaming a server's console.
    JA: サーバーコンソールの WebSocket 接続用ワンタイム・短命認証チケットを発行する。
    """
    await _get_server_or_404(db, server_id)
    return await ws_ticket_service.create_ticket(
        user_id=current_user.id,
        server_id=server_id,
        token=token,
    )


@router.websocket("/{server_id}/ws")
async def console_ws(server_id: str, websocket: WebSocket, ticket: str = ""):
    """
    EN: Stream live server console output and accept commands over WebSocket authenticated by single-use ticket.
    JA: ワンタイムチケット認証および Origin 検証を経てリアルタイムのコンソール出力配信・コマンド受付を行う WebSocket。
    """
    origin = websocket.headers.get("origin") or ""
    if origin and not is_allowed_origin(origin, websocket):
        await websocket.close(code=4003)
        return

    record = await ws_ticket_service.consume_ticket(ticket, server_id)
    if record is None:
        await websocket.close(code=4001)
        return

    try:
        can_write = await _verify_console_ws_access(record["token"], record["user_id"], server_id)
    except HTTPException as exc:
        await websocket.close(code=4003 if exc.status_code == 403 else 4001)
        return
    except Exception as exc:  # noqa: BLE001
        logger.warning("console_ws authentication failed: %s", str(exc))
        await websocket.close(code=4001)
        return

    await websocket.accept()

    proc = MinecraftManager.get(server_id)
    if not proc:
        # EN: Close with application code 4004 when no running process is registered so the client transitions to stopped state without retrying.
        # JA: プロセス未登録（サーバー停止中）時はアプリケーション定義の close code 4004 で明示切断し、クライアント側の不要な再接続を抑止する。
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
            nonlocal can_write
            loop = asyncio.get_running_loop()
            last_auth_check = loop.time()
            while True:
                now = loop.time()
                if (now - last_auth_check) >= CONSOLE_WS_AUTH_RECHECK_SECONDS:
                    last_auth_check = now
                    try:
                        can_write = await _verify_console_ws_access(record["token"], record["user_id"], server_id)
                    except HTTPException as exc:
                        try:
                            await websocket.close(code=4003 if exc.status_code == 403 else 4001)
                        except Exception:  # noqa: BLE001
                            pass
                        break
                    except Exception:  # noqa: BLE001
                        try:
                            await websocket.close(code=4001)
                        except Exception:  # noqa: BLE001
                            pass
                        break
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
                        logger.warning(f"Unexpected error in send_logs: {str(e)}")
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
                logger.warning(f"console_ws receive error: {str(e)}")
                break

            try:
                msg = json.loads(data)
            except json.JSONDecodeError:
                continue

            if msg.get("type") == "command":
                cmd = msg.get("command", "")
                if cmd:
                    # EN: Re-verify session validity before forwarding live server commands.
                    # JA: 外部 CLI 等による失効を即座に反映するためコマンド実行直前にセッション有効性を再検証する。
                    try:
                        can_write = await _verify_console_ws_access(record["token"], record["user_id"], server_id)
                    except HTTPException as exc:
                        await websocket.close(code=4003 if exc.status_code == 403 else 4001)
                        break
                    except Exception:  # noqa: BLE001
                        await websocket.close(code=4001)
                        break
                    # EN: Reject command execution when the user lacks server.console.write permission.
                    # JA: server.console.write 権限が無いユーザーのコマンド送信を拒否する。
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
    *,
    server_id: str,
    payload: ConsoleCommand,
    current_user: Annotated[User, Depends(require_server_permission(CONSOLE_WRITE))],
):
    """
    EN: Send a console command to a running server process (requires server.console.write).
    JA: 稼働中のサーバープロセスへコンソールコマンドを送信する（server.console.write 権限が必要）。
    """
    proc = MinecraftManager.get(server_id)
    if not proc:
        raise HTTPException(404, detail="i18n:api.console.process_not_found")
    success = await proc.send_command(payload.command)
    return {"success": success}


@router.get("/{server_id}/logs")
async def get_logs(
    *,
    server_id: str,
    lines: int = 200,
    current_user: Annotated[User, Depends(require_server_permission(CONSOLE_READ))],
):
    """
    EN: Retrieve recent console lines from memory buffer or logs/latest.log fallback.
    JA: オンメモリバッファまたは logs/latest.log から直近のコンソールログ行を取得する。
    """
    proc = MinecraftManager.get(server_id)
    if proc:
        return {"logs": proc.log_buffer[-lines:], "source": "memory"}
    from collections import deque
    from pathlib import Path

    async with db_mod.AsyncSessionLocal() as db:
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
    *,
    server_id: str,
    current_user: Annotated[User, Depends(require_server_permission(CONSOLE_WRITE))],
):
    """
    EN: Clear the in-memory console log buffer of a managed server process (requires server.console.write).
    JA: 管理対象サーバープロセスのオンメモリログバッファを消去する（server.console.write 権限が必要）。
    """
    proc = MinecraftManager.get(server_id)
    if proc:
        proc.log_buffer.clear()
    return {"message": "i18n:api.console.logs_cleared"}


@router.get("/{server_id}/logs/files")
async def get_server_log_files(
    *,
    server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission(CONSOLE_READ))],
):
    """
    EN: List available active logs, rotated log archives (.log.gz), crash reports, and memory console output for a server.
    JA: サーバーの最新稼働ログ、過去ログアーカイブ（.log.gz）、クラッシュレポート、およびオンメモリコンソール出力の一覧を取得する。
    """
    server = await _get_server_or_404(db, server_id)
    return await asyncio.to_thread(list_server_logs, server)


@router.get("/{server_id}/logs/content")
async def get_server_log_content(
    *,
    server_id: str,
    log_id: Annotated[str, Query(min_length=1, max_length=255)],
    tail_lines: Annotated[Optional[int], Query(ge=1, le=MAX_READ_LINES)] = DEFAULT_TAIL_LINES,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission(CONSOLE_READ))],
):
    """
    EN: Read, safely decompress, auto-decode, and structure lines from a specified server log or crash report.
    JA: 指定されたサーバーログまたはクラッシュレポートを読み込み、安全な展開・文字コード自動判別・行レベル構造化を行って返す。
    """
    server = await _get_server_or_404(db, server_id)
    return await asyncio.to_thread(read_server_log, server, log_id, tail_lines=tail_lines)


@router.get("/{server_id}/logs/download")
async def download_server_log_file(
    *,
    server_id: str,
    log_id: Annotated[str, Query(min_length=1, max_length=255)],
    decompress: Annotated[bool, Query()] = True,
    mask_ip: Annotated[bool, Query()] = False,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission(CONSOLE_READ))],
):
    """
    EN: Stream a server log or crash report as a downloadable attachment, optionally decompressing .gz archives and redacting IP addresses.
    JA: サーバーログまたはクラッシュレポートをダウンロード用ファイルとして配信する（オプションで .gz 展開および IP アドレスのマスクに対応）。
    """
    server = await _get_server_or_404(db, server_id)
    stream, filename, media_type = await asyncio.to_thread(
        prepare_server_log_download,
        server,
        log_id,
        decompress=decompress,
        mask_ip=mask_ip,
    )
    encoded_filename = quote(filename)
    return StreamingResponse(
        stream,
        media_type=media_type,
        headers={
            "Content-Disposition": f"attachment; filename=\"{filename}\"; filename*=UTF-8''{encoded_filename}",
            "Cache-Control": "no-store",
        },
    )
