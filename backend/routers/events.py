# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Shared non-console WebSocket event bus ticket issuance and authorized streaming router.
JA: コンソール以外の共有リアルタイム通知バス用 WebSocket チケット発行および認可付き配信ルーター。
"""

from __future__ import annotations

import asyncio
import json

import database as db_mod
from core.csrf import is_allowed_origin
from core.dependencies import CurrentUser, OauthToken
from core.logging import get_logger
from core.security import authenticate_token
from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect, status
from schemas_events import EventsWsTicketOut
from services import permission_service as perms
from services import ws_ticket_service
from services.event_bus import event_bus

router = APIRouter()
logger = get_logger(__name__)

EVENTS_WS_SCOPE = "__global_events__"
HEARTBEAT_INTERVAL_SECONDS = 25.0


@router.post("/ws-ticket", response_model=EventsWsTicketOut)
async def issue_events_ws_ticket(
    current_user: CurrentUser,
    token: OauthToken,
):
    """
    EN: Issue a single-use short-lived WebSocket authentication ticket scoped strictly to /api/events/ws.
    JA: /api/events/ws 専用の短命ワンタイム WebSocket 認証チケットを発行する。
    """
    if getattr(current_user, "must_change_password", False):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail="i18n:api.events.unauthorized",
        )
    return await ws_ticket_service.create_ticket(
        user_id=str(current_user.id),
        server_id=EVENTS_WS_SCOPE,
        token=token,
    )


async def _load_ws_auth_context(token: str, expected_user_id: str) -> tuple[bool, set[str], set[str] | None]:
    """
    EN: Re-authenticate stored token against DB session revocation/activity and load current permissions.
    JA: DB セッション失効・ユーザー有効性を再検証し、最新の権限集合および許可サーバー範囲を取得する。
    """
    async with db_mod.AsyncSessionLocal() as db:
        user = await authenticate_token(db, token)
        if str(user.id) != str(expected_user_id) or not getattr(user, "is_active", True):
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="i18n:api.events.unauthorized")
        if getattr(user, "must_change_password", False):
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="i18n:api.events.unauthorized")
        is_admin = getattr(user, "role", "user") == "admin"
        user_perms = set(await perms.user_permissions(db, user)) if not is_admin else set()
        server_scope = None if is_admin else await perms.allowed_server_ids(db, user)
        return is_admin, user_perms, server_scope


@router.websocket("/ws")
async def events_ws(websocket: WebSocket, ticket: str = ""):
    """
    EN: Authenticate single-use ticket and Origin, subscribe to event_bus, and stream authorized events.
    JA: Origin 検証・ワンタイムチケット消費・定期失効検査を行い、権限範囲内のリアルタイムイベントを配信する。
    """
    origin = websocket.headers.get("origin") or ""
    if origin and not is_allowed_origin(origin, websocket):
        await websocket.close(code=4003)
        return

    record = await ws_ticket_service.consume_ticket(ticket, EVENTS_WS_SCOPE)
    if record is None:
        await websocket.close(code=4001)
        return

    token = str(record.get("token") or "")
    expected_user_id = str(record.get("user_id") or "")
    try:
        is_admin, user_perms, server_scope = await _load_ws_auth_context(token, expected_user_id)
    except HTTPException as exc:
        await websocket.close(code=4003 if exc.status_code == 403 else 4001)
        return
    except Exception as exc:  # noqa: BLE001
        logger.warning("events_ws authentication failed: %r", exc)
        await websocket.close(code=4001)
        return

    await websocket.accept()
    sub = event_bus.subscribe(
        user_id=expected_user_id,
        is_admin=is_admin,
        permissions=user_perms,
        allowed_server_ids=server_scope,
    )

    try:
        await websocket.send_json({"type": "connected", "channels": ["notifications", "server_status", "dashboard_alerts", "metrics"]})

        async def _sender_loop() -> None:
            while True:
                item = await sub.queue.get()
                if item is None:
                    await websocket.close(code=1001)
                    return
                await websocket.send_json(item)

        async def _receiver_and_heartbeat_loop() -> None:
            while True:
                try:
                    raw = await asyncio.wait_for(websocket.receive_text(), timeout=HEARTBEAT_INTERVAL_SECONDS)
                    try:
                        msg = json.loads(raw)
                        if isinstance(msg, dict) and msg.get("type") == "ping":
                            await websocket.send_json({"type": "pong"})
                    except (TypeError, ValueError):
                        pass
                except asyncio.TimeoutError:
                    # EN: Periodically re-verify session revocation, account status, and updated RBAC scopes.
                    # JA: ハートビート周期でセッション強制失効・アカウント状態・最新の RBAC スコープを再確認する。
                    try:
                        next_admin, next_perms, next_scope = await _load_ws_auth_context(token, expected_user_id)
                        event_bus.update_authorization(
                            sub.subscriber_id,
                            is_admin=next_admin,
                            permissions=next_perms,
                            allowed_server_ids=next_scope,
                        )
                        await websocket.send_json({"type": "ping"})
                    except HTTPException as exc:
                        await websocket.close(code=4003 if exc.status_code == 403 else 4001)
                        return

        sender_task = asyncio.create_task(_sender_loop())
        recv_task = asyncio.create_task(_receiver_and_heartbeat_loop())
        done, pending = await asyncio.wait(
            {sender_task, recv_task},
            return_when=asyncio.FIRST_COMPLETED,
        )
        for task in pending:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        for task in done:
            exc = task.exception()
            if exc is not None and not isinstance(exc, WebSocketDisconnect):
                raise exc
    except WebSocketDisconnect:
        pass
    except Exception as exc:  # noqa: BLE001
        logger.debug("events_ws connection ended: %r", exc)
    finally:
        event_bus.unsubscribe(sub.subscriber_id)
