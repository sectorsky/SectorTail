# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Security and RBAC integration tests for /api/events/ws ticket auth, origin guard, scoped delivery, and revocation.
JA: /api/events/ws のワンタイムチケット認証・Origin 検証・サーバー権限定絞込・セッション失効を検証するテスト群。
"""

from __future__ import annotations

import asyncio
from pathlib import Path

import database as db_mod
import pytest
from core.security import create_access_token, decode_access_token, hash_password
from database import Base, get_db
from fastapi.testclient import TestClient
from main import app
from models import MinecraftServer, Permission, Role, RolePermission, RoleServerScope, User, UserRole
from routers import events as events_router
from services import session_registry, ws_ticket_service
from services.event_bus import event_bus
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool
from starlette.websockets import WebSocketDisconnect


@pytest.fixture(autouse=True)
def _clean_ws_state():
    asyncio.run(ws_ticket_service.clear_all_tickets())
    asyncio.run(event_bus.close_all())
    yield
    asyncio.run(ws_ticket_service.clear_all_tickets())
    asyncio.run(event_bus.close_all())


async def _make_events_db(tmp_path: Path, name: str = "events_ws.db"):
    db_path = tmp_path / name
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}", poolclass=NullPool)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    sf = async_sessionmaker(engine, expire_on_commit=False)
    async with sf() as db:
        admin = User(
            id="u-ev-admin",
            username="ev_admin",
            hashed_password=hash_password("EvAdminPass123!"),
            role="admin",
            is_active=True,
            must_change_password=False,
        )
        scoped_user = User(
            id="u-ev-scoped",
            username="ev_scoped",
            hashed_password=hash_password("EvScopedPass123!"),
            role="user",
            is_active=True,
            must_change_password=False,
        )
        srv_a = MinecraftServer(
            id="srv-a",
            name="server-a",
            display_name="Server A",
            server_type="vanilla",
            mc_version="1.21.4",
            port=25565,
            directory=str(tmp_path / "srv-a"),
        )
        srv_b = MinecraftServer(
            id="srv-b",
            name="server-b",
            display_name="Server B",
            server_type="vanilla",
            mc_version="1.21.4",
            port=25566,
            directory=str(tmp_path / "srv-b"),
        )
        perms_list = [
            Permission(key="server.read", description="read"),
            Permission(key="server.console.read", description="console read"),
            Permission(key="menu.dashboard.read", description="dash read"),
            Permission(key="menu.alerts.read", description="alerts read"),
            Permission(key="menu.metrics.read", description="metrics read"),
        ]
        role = Role(name="SrvAViewer", description="only srv-a")
        db.add_all([admin, scoped_user, srv_a, srv_b, *perms_list, role])
        await db.flush()
        for p in perms_list:
            db.add(RolePermission(role_id=role.id, permission_id=p.id))
        db.add(RoleServerScope(role_id=role.id, server_id="srv-a"))
        db.add(UserRole(user_id=scoped_user.id, role_id=role.id))
        await db.commit()
    return engine, sf


def _override_db(sf, monkeypatch):
    async def _get_db():
        async with sf() as s:
            yield s

    monkeypatch.setattr(db_mod, "AsyncSessionLocal", sf)
    monkeypatch.setattr(db_mod, "get_db", _get_db)
    prev = dict(app.dependency_overrides)
    app.dependency_overrides[get_db] = _get_db
    return prev


async def _issue_registered_token(sf, user_id: str, username: str) -> str:
    token = create_access_token({"sub": username})
    jti = decode_access_token(token)["jti"]
    async with sf() as db:
        user = await db.get(User, user_id)
        assert user is not None
        await session_registry.register_session(db, user, jti)
        await db.commit()
    return token


def test_events_ws_ticket_single_use_origin_and_cross_scope_rejection(tmp_path: Path, monkeypatch):
    engine, sf = asyncio.run(_make_events_db(tmp_path))
    prev = _override_db(sf, monkeypatch)
    client = TestClient(app)
    try:
        admin_tok = asyncio.run(_issue_registered_token(sf, "u-ev-admin", "ev_admin"))
        t_resp = client.post(
            "/api/events/ws-ticket",
            headers={"Authorization": f"Bearer {admin_tok}"},
        )
        assert t_resp.status_code == 200
        ticket = t_resp.json()["ticket"]

        # EN: Reject untrusted Origin headers with WebSocket close code 4003.
        # JA: 不正な Origin ヘッダーを含む WebSocket 接続要求はクローズコード 4003 で拒否する。
        with pytest.raises(WebSocketDisconnect) as exc_origin:
            with client.websocket_connect(
                f"/api/events/ws?ticket={ticket}",
                headers={"origin": "https://evil.example.com"},
            ):
                pass
        assert exc_origin.value.code == 4003

        # EN: Valid ticket succeeds once, then replay is rejected with close code 4001.
        # JA: 正規チケットは 1 回のみ接続成功し、2 回目の再利用は 4001 で拒否される。
        with client.websocket_connect(f"/api/events/ws?ticket={ticket}") as ws:
            hello = ws.receive_json()
            assert hello["type"] == "connected"
            ws.send_json({"type": "ping"})
            assert ws.receive_json()["type"] == "pong"

        with pytest.raises(WebSocketDisconnect) as exc_replay:
            with client.websocket_connect(f"/api/events/ws?ticket={ticket}"):
                pass
        assert exc_replay.value.code == 4001

        # EN: Console-scoped tickets cannot be reused against /api/events/ws.
        # JA: コンソール用の認証チケットを共有イベントバス /api/events/ws に流用できないことを検証する。
        console_t = client.post(
            "/api/console/srv-a/ws-ticket",
            headers={"Authorization": f"Bearer {admin_tok}"},
        )
        assert console_t.status_code == 200
        with pytest.raises(WebSocketDisconnect) as exc_scope:
            with client.websocket_connect(f"/api/events/ws?ticket={console_t.json()['ticket']}"):
                pass
        assert exc_scope.value.code == 4001
    finally:
        client.close()
        app.dependency_overrides.clear()
        app.dependency_overrides.update(prev)
        asyncio.run(engine.dispose())


def test_events_ws_rbac_channel_isolation_and_revocation(tmp_path: Path, monkeypatch):
    engine, sf = asyncio.run(_make_events_db(tmp_path, "events_rbac.db"))
    prev = _override_db(sf, monkeypatch)
    monkeypatch.setattr(events_router, "HEARTBEAT_INTERVAL_SECONDS", 0.2)
    client = TestClient(app)
    try:
        scoped_tok = asyncio.run(_issue_registered_token(sf, "u-ev-scoped", "ev_scoped"))
        t_resp = client.post(
            "/api/events/ws-ticket",
            headers={"Authorization": f"Bearer {scoped_tok}"},
        )
        assert t_resp.status_code == 200
        ticket = t_resp.json()["ticket"]

        with client.websocket_connect(f"/api/events/ws?ticket={ticket}") as ws:
            hello = ws.receive_json()
            assert hello["type"] == "connected"

            # EN: Emit unauthorized srv-b events + private notification first, followed by authorized srv-a events.
            # JA: 非許可サーバー srv-b 向けおよび別ユーザー宛通知の直後に許可済み srv-a 向け 4 チャネルを送出し、隔離性を検証する。
            event_bus.publish_sync("notifications", "notification.upserted", server_id="srv-b", payload={"n": 1})
            event_bus.publish_sync("notifications", "notification.upserted", target_user_id="u-ev-admin", payload={"n": 2})
            event_bus.publish_sync("server_status", "server.status_changed", server_id="srv-b", payload={"status": "running"})
            event_bus.publish_sync("dashboard_alerts", "alert.incident", server_id="srv-b", payload={"status": "open"})
            event_bus.publish_sync("metrics", "metrics.sample", server_id="srv-b", payload={"cpu_percent": 99.0})

            event_bus.publish_sync("notifications", "task.progress", server_id="srv-a", payload={"progress": 50})
            event_bus.publish_sync("server_status", "server.status_changed", server_id="srv-a", payload={"status": "running"})
            event_bus.publish_sync("dashboard_alerts", "alert.incident", server_id="srv-a", payload={"status": "open"})
            event_bus.publish_sync("metrics", "metrics.sample", server_id="srv-a", payload={"cpu_percent": 12.5})

            received = [ws.receive_json() for _ in range(4)]
            assert [m["channel"] for m in received] == [
                "notifications",
                "server_status",
                "dashboard_alerts",
                "metrics",
            ]
            assert all(m["server_id"] == "srv-a" for m in received)

            # EN: Deactivating user revokes session on next fast heartbeat and closes WS with 4001.
            # JA: ユーザー無効化時に次のハートビート再検証でセッション失効を検知し WS を 4001 で即時切断する。
            async def _deactivate():
                async with sf() as s:
                    from models import User as UModel
                    from sqlalchemy import update

                    await s.execute(update(UModel).where(UModel.id == "u-ev-scoped").values(is_active=False))
                    await s.commit()

            asyncio.run(_deactivate())
            with pytest.raises(WebSocketDisconnect) as exc_revoked:
                for _ in range(5):
                    ws.receive_json()
            assert exc_revoked.value.code == 4001
    finally:
        client.close()
        app.dependency_overrides.clear()
        app.dependency_overrides.update(prev)
        asyncio.run(engine.dispose())
