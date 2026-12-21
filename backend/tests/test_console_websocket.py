# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Security regression tests for Console WebSocket single-use ticket authentication,
    Origin header verification, mfa_pending/revoked token rejection, and password rotation gating.
JA: コンソール WebSocket のワンタイムチケット認証、Origin ヘッダー検証、
    mfa_pending・失効トークン拒否、および初期パスワード変更強制を検証する回帰テスト。
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import database as db_mod
import pytest
from core.config import settings
from core.security import create_access_token, decode_access_token, hash_password
from database import Base, get_db
from fastapi.testclient import TestClient
from main import app
from models import MinecraftServer, Permission, Role, RolePermission, RoleServerScope, User, UserRole, UserSession
from services import mfa_service, session_registry, ws_ticket_service
from services.minecraft import MinecraftManager
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool
from starlette.websockets import WebSocketDisconnect


@pytest.fixture(autouse=True)
def _clean_ws_tickets():
    """
    EN: Reset in-memory WebSocket tickets cleanly before and after each test.
    JA: 各テスト実行前後にインメモリ WebSocket チケットストアを初期化する。
    """
    asyncio.run(ws_ticket_service.clear_all_tickets())
    yield
    asyncio.run(ws_ticket_service.clear_all_tickets())


async def _make_ws_db(tmp_path: Path, name: str = "console_ws.db"):
    """
    EN: Initialize isolated async SQLite DB seeded with admin, pending-rotation user, and servers.
    JA: 管理者、初期パスワード変更待ちユーザー、およびテスト用サーバーを備えた一時 SQLite DB を構築する。
    """
    db_path = tmp_path / name
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}", poolclass=NullPool)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    sf = async_sessionmaker(engine, expire_on_commit=False)
    async with sf() as db:
        db.add(
            User(
                id="u-ws-admin",
                username="ws_admin",
                hashed_password=hash_password("WsAdminPass123!"),
                role="admin",
                is_active=True,
                must_change_password=False,
            )
        )
        db.add(
            User(
                id="u-ws-pending",
                username="ws_pending",
                hashed_password=hash_password("WsPendingPass123!"),
                role="admin",
                is_active=True,
                must_change_password=True,
            )
        )
        db.add(
            MinecraftServer(
                id="srv-a",
                name="server-a",
                display_name="Server A",
                server_type="vanilla",
                mc_version="1.21.4",
                port=25565,
                directory=str(tmp_path / "srv-a"),
            )
        )
        db.add(
            MinecraftServer(
                id="srv-b",
                name="server-b",
                display_name="Server B",
                server_type="vanilla",
                mc_version="1.21.4",
                port=25566,
                directory=str(tmp_path / "srv-b"),
            )
        )
        await db.commit()
    return engine, sf


def _bind_sync_ws_db(session_factory, monkeypatch):
    """
    EN: Override database session providers cleanly for synchronous Starlette WebSocket TestClient calls.
    JA: 同期 Starlette WebSocket TestClient 用に DB セッションプロバイダを差し替える。
    """

    async def _test_get_db():
        async with session_factory() as session:
            yield session

    monkeypatch.setattr(db_mod, "get_db", _test_get_db)
    monkeypatch.setattr(db_mod, "AsyncSessionLocal", session_factory)
    app.dependency_overrides[get_db] = _test_get_db


async def _issue_registered_token(session_factory, user_id: str, username: str) -> str:
    """
    EN: Create an access JWT whose JTI is registered in UserSession so active-session validation succeeds.
    JA: セッション有効性検証を通過できるよう UserSession に JTI を登録済みのアクセストークンを発行する。
    """
    token = create_access_token({"sub": username})
    jti = decode_access_token(token)["jti"]
    async with session_factory() as db:
        user = await db.get(User, user_id)
        assert user is not None
        await session_registry.register_session(db, user, jti)
        await db.commit()
    return token


def test_console_ws_rejects_raw_query_token_and_allows_single_use_ticket(tmp_path: Path, monkeypatch):
    """
    EN: Verify WebSocket rejects raw ?token= without ticket (4001), allows valid single-use ticket once,
        and rejects replayed tickets or cross-server ticket reuse with close code 4001.
    JA: WebSocket が生の ?token= 接続を拒否 (4001) し、正当なワンタイムチケットで1回のみ接続でき、
        再使用や別サーバー使い回しを 4001 で拒否することを検証する。
    """
    engine, sf = asyncio.run(_make_ws_db(tmp_path))
    _bind_sync_ws_db(sf, monkeypatch)
    tc = TestClient(app)
    try:
        admin_token = asyncio.run(_issue_registered_token(sf, "u-ws-admin", "ws_admin"))
        headers = {"Authorization": f"Bearer {admin_token}"}

        # Raw ?token= query without ticket must fail cleanly (4001).
        with pytest.raises(WebSocketDisconnect) as raw_exc:
            with tc.websocket_connect(f"/api/console/srv-a/ws?token={admin_token}"):
                pass
        assert raw_exc.value.code == 4001

        # Issue ticket for srv-a via authenticated HTTP endpoint.
        ticket_res = tc.post("/api/console/srv-a/ws-ticket", headers=headers)
        assert ticket_res.status_code == 200
        ticket_a = ticket_res.json()["ticket"]

        # Using srv-a ticket against srv-b must fail and consume ticket (4001).
        with pytest.raises(WebSocketDisconnect) as cross_exc:
            with tc.websocket_connect(f"/api/console/srv-b/ws?ticket={ticket_a}"):
                pass
        assert cross_exc.value.code == 4001

        # Reusing already consumed ticket fails cleanly (4001).
        with pytest.raises(WebSocketDisconnect) as replay_cross_exc:
            with tc.websocket_connect(f"/api/console/srv-a/ws?ticket={ticket_a}"):
                pass
        assert replay_cross_exc.value.code == 4001

        # Fresh ticket for srv-a with allowed Origin succeeds (closes 4004 since no MC process running).
        ticket_res2 = tc.post("/api/console/srv-a/ws-ticket", headers=headers)
        assert ticket_res2.status_code == 200
        ticket_ok = ticket_res2.json()["ticket"]

        allowed_origin = (
            settings.CORS_ORIGINS[0]
            if isinstance(settings.CORS_ORIGINS, list) and settings.CORS_ORIGINS
            else "http://localhost:3000"
        )
        with tc.websocket_connect(
            f"/api/console/srv-a/ws?ticket={ticket_ok}",
            headers={"Origin": allowed_origin},
        ) as ws:
            msg = json.loads(ws.receive_text())
            assert msg == {"type": "server_stopped"}
            with pytest.raises(WebSocketDisconnect) as stopped_exc:
                ws.receive_text()
            assert stopped_exc.value.code == 4004

        # Replaying the valid consumed ticket is rejected cleanly (4001).
        with pytest.raises(WebSocketDisconnect) as replay_exc:
            with tc.websocket_connect(f"/api/console/srv-a/ws?ticket={ticket_ok}"):
                pass
        assert replay_exc.value.code == 4001
    finally:
        tc.close()
        app.dependency_overrides.pop(get_db, None)
        asyncio.run(engine.dispose())


def test_console_ws_origin_revoked_scoped_and_password_change_gates(tmp_path: Path, monkeypatch):
    """
    EN: Verify WebSocket enforces Origin check (4003), rejects mfa_pending/reauth/revoked JWTs,
        and enforces must_change_password on both ticket issuance (403) and handshake (4003).
    JA: WebSocket の Origin 検証拒否 (4003)、mfa_pending/reauth/失効済みセッション JWT 拒否、
        および初期パスワード変更必須ユーザーの遮断 (403 / 4003) を検証する。
    """
    engine, sf = asyncio.run(_make_ws_db(tmp_path, "ws_gates.db"))
    _bind_sync_ws_db(sf, monkeypatch)
    tc = TestClient(app)
    try:
        admin_token = asyncio.run(_issue_registered_token(sf, "u-ws-admin", "ws_admin"))
        mfa_pending_token = mfa_service.create_mfa_pending_token("ws_admin")
        reauth_token = mfa_service.create_reauth_token("ws_admin")[0]
        pending_pw_token = asyncio.run(_issue_registered_token(sf, "u-ws-pending", "ws_pending"))

        # mfa_pending and reauth tokens cannot mint console WS tickets.
        assert tc.post("/api/console/srv-a/ws-ticket", headers={"Authorization": f"Bearer {mfa_pending_token}"}).status_code == 401
        assert tc.post("/api/console/srv-a/ws-ticket", headers={"Authorization": f"Bearer {reauth_token}"}).status_code == 401

        # must_change_password=True blocks ticket issuance with 403.
        pw_res = tc.post("/api/console/srv-a/ws-ticket", headers={"Authorization": f"Bearer {pending_pw_token}"})
        assert pw_res.status_code == 403
        assert pw_res.json()["detail"] == "i18n:auth.password_change_required"

        # Direct ticket minted before password reset is also blocked with 4003 on WS connect.
        forced_ticket = asyncio.run(
            ws_ticket_service.create_ticket("u-ws-pending", "srv-a", pending_pw_token)
        )["ticket"]
        with pytest.raises(WebSocketDisconnect) as pw_ws_exc:
            with tc.websocket_connect(f"/api/console/srv-a/ws?ticket={forced_ticket}"):
                pass
        assert pw_ws_exc.value.code == 4003

        # Disallowed Origin is rejected with 4003 before consuming or accepting socket.
        valid_ticket = tc.post("/api/console/srv-a/ws-ticket", headers={"Authorization": f"Bearer {admin_token}"}).json()["ticket"]
        with pytest.raises(WebSocketDisconnect) as origin_exc:
            with tc.websocket_connect(
                f"/api/console/srv-a/ws?ticket={valid_ticket}",
                headers={"Origin": "https://evil.example"},
            ):
                pass
        assert origin_exc.value.code == 4003

        # Expired ticket closes cleanly with 4001.
        expired_ticket = asyncio.run(
            ws_ticket_service.create_ticket("u-ws-admin", "srv-a", admin_token, ttl_seconds=1)
        )["ticket"]
        # Backdate ticket expiration safely for deterministic test execution.
        ws_ticket_service._TICKETS[expired_ticket]["expires_at"] -= 10
        with pytest.raises(WebSocketDisconnect) as exp_exc:
            with tc.websocket_connect(f"/api/console/srv-a/ws?ticket={expired_ticket}"):
                pass
        assert exp_exc.value.code == 4001

        # Revoked session JWT is rejected cleanly (4001) at WS handshake even with a pre-issued ticket.
        claims = decode_access_token(admin_token)
        jti = claims["jti"]

        async def _seed_and_revoke():
            async with sf() as db:
                user = await db.get(User, "u-ws-admin")
                assert user is not None
                revoked = await session_registry.revoke_session(db, user, jti)
                assert revoked is True
                await db.commit()
                sid_row = (await db.execute(select(UserSession.id))).scalar()
                assert await db.get(UserSession, sid_row) is not None

        asyncio.run(_seed_and_revoke())
        stale_ticket = asyncio.run(
            ws_ticket_service.create_ticket("u-ws-admin", "srv-a", admin_token)
        )["ticket"]
        with pytest.raises(WebSocketDisconnect) as rev_exc:
            with tc.websocket_connect(f"/api/console/srv-a/ws?ticket={stale_ticket}"):
                pass
        assert rev_exc.value.code == 4001
    finally:
        tc.close()
        app.dependency_overrides.pop(get_db, None)
        asyncio.run(engine.dispose())


def test_console_ws_rbac_read_write_separation_and_missing_server(tmp_path: Path, monkeypatch):
    """
    EN: Verify non-admin without server.console.read receives 403 on ws-ticket,
        a read-only user can connect without executing commands (server.console.write required),
        and connecting cleanly fails with 4001/4004 when tickets are invalid or no process runs.
    JA: server.console.read 未所持ユーザーへの ws-ticket 発行 403 拒否、
        read のみ所持ユーザーのコマンド送信拒否 (server.console.write 要求)、
        および未稼働サーバー時のクリーン切断 (4004) を検証する。
    """
    engine, sf = asyncio.run(_make_ws_db(tmp_path, "ws_rbac.db"))
    _bind_sync_ws_db(sf, monkeypatch)

    async def _seed_rbac_users():
        async with sf() as db:
            no_access = User(
                id="u-ws-none",
                username="ws_none",
                hashed_password=hash_password("WsNonePass123!"),
                role="user",
                is_active=True,
                must_change_password=False,
            )
            reader_only = User(
                id="u-ws-reader",
                username="ws_reader",
                hashed_password=hash_password("WsReaderPass123!"),
                role="user",
                is_active=True,
                must_change_password=False,
            )
            db.add_all([no_access, reader_only])
            await db.flush()

            perm_read = (await db.execute(select(Permission).where(Permission.key == "server.console.read"))).scalar_one_or_none()
            if perm_read is None:
                perm_read = Permission(key="server.console.read", description="server.console.read")
                db.add(perm_read)
                await db.flush()

            role_read = Role(name="role_ws_reader", description="read-only console role", is_system_role=False)
            db.add(role_read)
            await db.flush()
            db.add(RolePermission(role_id=role_read.id, permission_id=perm_read.id))
            db.add(RoleServerScope(role_id=role_read.id, server_id="srv-a", allow_all=False))
            db.add(UserRole(user_id=reader_only.id, role_id=role_read.id))
            await db.commit()

    asyncio.run(_seed_rbac_users())
    tc = TestClient(app)
    try:
        none_token = asyncio.run(_issue_registered_token(sf, "u-ws-none", "ws_none"))
        reader_token = asyncio.run(_issue_registered_token(sf, "u-ws-reader", "ws_reader"))
        admin_token = asyncio.run(_issue_registered_token(sf, "u-ws-admin", "ws_admin"))

        # User lacking server.console.read receives 403 on ticket issuance and 404 on unknown server is gated after permission.
        denied_res = tc.post("/api/console/srv-a/ws-ticket", headers={"Authorization": f"Bearer {none_token}"})
        assert denied_res.status_code == 403
        assert "server.console.read" in denied_res.json()["detail"]

        # Admin requesting ws-ticket for unknown server receives 404.
        missing_srv = tc.post("/api/console/nonexistent-srv/ws-ticket", headers={"Authorization": f"Bearer {admin_token}"})
        assert missing_srv.status_code == 404

        # Read-only user cannot obtain ticket for out-of-scope srv-b, but succeeds for srv-a.
        out_scope_res = tc.post("/api/console/srv-b/ws-ticket", headers={"Authorization": f"Bearer {reader_token}"})
        assert out_scope_res.status_code == 403
        reader_ticket_res = tc.post("/api/console/srv-a/ws-ticket", headers={"Authorization": f"Bearer {reader_token}"})
        assert reader_ticket_res.status_code == 200
        reader_ticket = reader_ticket_res.json()["ticket"]

        sent_commands: list[str] = []

        class _DummyProc:
            log_buffer = ["[Server thread/INFO]: Done!"]

            def subscribe(self):
                return asyncio.Queue()

            def unsubscribe(self, _queue):
                return None

            async def send_command(self, cmd: str):
                sent_commands.append(cmd)

        monkeypatch.setattr(MinecraftManager, "get", staticmethod(lambda sid: _DummyProc() if sid == "srv-a" else None))

        with tc.websocket_connect(f"/api/console/srv-a/ws?ticket={reader_ticket}") as ws:
            history_msg = json.loads(ws.receive_text())
            assert history_msg == {"type": "history", "messages": ["[Server thread/INFO]: Done!"]}
            ws.send_text(json.dumps({"type": "command", "command": "say forbidden"}))
            err_msg = json.loads(ws.receive_text())
            assert err_msg["type"] == "error"
            assert err_msg["message"] == "i18n:auth.permission_required?key=server.console.write"
        assert sent_commands == []
    finally:
        tc.close()
        app.dependency_overrides.pop(get_db, None)
        asyncio.run(engine.dispose())
