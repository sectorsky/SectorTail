# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Test suite covering admin global session revocation, health metadata, and role server scope creation.
JA: 管理者による全セッション一括失効、ヘルスチェック応答メタデータ、およびロール作成時のサーバースコープ永続化を検証するテスト。
"""

from __future__ import annotations

import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

import pytest
from core.security import create_access_token, decode_access_token, hash_password
from database import Base, get_db
from httpx import ASGITransport, AsyncClient
from main import app
from models import (
    AuditLog,
    MinecraftServer,
    Permission,
    Role,
    RolePermission,
    RoleServerScope,
    User,
    UserRole,
    UserSession,
)
from services import session_registry
from services.audit_service import AuditAction
from services.mfa_service import create_reauth_token
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


@asynccontextmanager
async def _isolated_db(tmp_path: Path, monkeypatch):
    """
    EN: Create an isolated temporary SQLite async database and restore dependency overrides on exit.
    JA: 一時 SQLite 非同期データベースを構築し、終了時に依存性オーバーライドを復元する。
    """
    import database as db_module

    db_file = tmp_path / f"ux_consistency_{id(tmp_path)}_{time.time_ns()}.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_maker = async_sessionmaker(engine, expire_on_commit=False)
    prev_overrides = dict(app.dependency_overrides)

    async def _override_get_db():
        async with session_maker() as s:
            yield s

    monkeypatch.setattr(db_module, "AsyncSessionLocal", session_maker)
    monkeypatch.setattr(db_module, "get_db", _override_get_db)
    app.dependency_overrides[get_db] = _override_get_db
    try:
        yield session_maker
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(prev_overrides)
        await engine.dispose()


async def _register_token(db, user: User) -> tuple[str, str]:
    """
    EN: Mint a JWT access token and register its JTI in the session registry.
    JA: アクセストークンを生成し、JTI をセッションレジストリに登録してトークンと JTI を返す。
    """
    token = create_access_token({"sub": user.username, "role": user.role, "tv": 0})
    claims = decode_access_token(token)
    jti = str(claims["jti"])
    await session_registry.register_session(db, user, jti, ip_address="127.0.0.1", user_agent="pytest-agent")
    return token, jti


@pytest.mark.asyncio
async def test_admin_revoke_all_sessions_enforces_reauth_and_preserves_caller(tmp_path: Path, monkeypatch):
    """
    EN: Verify POST /api/security/sessions/revoke-all enforces admin & reauth, revokes others, and keeps caller session.
    JA: 全セッション失効 API が管理者権限と再認証を必須とし、呼出元以外のセッションと監査ログを正しく処理することを検証。
    """
    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        admin = User(
            id="adm-sec-1",
            username="secadmin",
            display_name="Sec Admin",
            hashed_password=hash_password("StrongPass123!"),
            role="admin",
            is_active=True,
        )
        member = User(
            id="usr-sec-1",
            username="secmember",
            display_name="Sec Member",
            hashed_password=hash_password("StrongPass123!"),
            role="user",
            is_active=True,
        )
        async with session_maker() as db:
            db.add_all([admin, member])
            await db.flush()
            tok_caller, jti_caller = await _register_token(db, admin)
            _tok_adm_other, _jti_adm_other = await _register_token(db, admin)
            tok_member, _jti_member = await _register_token(db, member)
            await db.commit()

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            r_non_admin = await client.post(
                "/api/security/sessions/revoke-all",
                headers={"Authorization": f"Bearer {tok_member}"},
            )
            assert r_non_admin.status_code == 403

            r_no_reauth = await client.post(
                "/api/security/sessions/revoke-all",
                headers={"Authorization": f"Bearer {tok_caller}"},
            )
            assert r_no_reauth.status_code == 403
            assert "reauth_required" in str(r_no_reauth.json().get("detail", ""))

            reauth_tok, _ = create_reauth_token(admin.username)
            r_ok = await client.post(
                "/api/security/sessions/revoke-all",
                headers={
                    "Authorization": f"Bearer {tok_caller}",
                    "X-Reauth-Token": reauth_tok,
                },
            )
            assert r_ok.status_code == 200
            body = r_ok.json()
            assert body["message"] == "i18n:sessions.revoked_all"
            assert body["revoked"] == 2

            r_me = await client.get(
                "/api/security/sessions",
                headers={"Authorization": f"Bearer {tok_caller}"},
            )
            assert r_me.status_code == 200
            active_sessions = r_me.json()
            assert len(active_sessions) == 1
            assert active_sessions[0]["jti"] == jti_caller
            assert active_sessions[0]["current"] is True

            r_revoked_member = await client.get(
                "/api/security/sessions",
                headers={"Authorization": f"Bearer {tok_member}"},
            )
            assert r_revoked_member.status_code == 401

        async with session_maker() as db:
            active_jtis = (
                await db.execute(select(UserSession.jti).where(UserSession.revoked_at.is_(None)))
            ).scalars().all()
            assert list(active_jtis) == [jti_caller]

            audits = (
                await db.execute(
                    select(AuditLog).where(AuditLog.action == AuditAction.SESSION_INVALIDATE_ALL)
                )
            ).scalars().all()
            assert len(audits) == 1
            assert audits[0].target == "all_sessions"


@pytest.mark.asyncio
async def test_system_health_returns_version_and_ready(tmp_path: Path, monkeypatch):
    """
    EN: Verify /api/system/health reports status, non-empty version, and boolean ready fields.
    JA: ヘルスチェック API がバージョン情報と準備完了フラグを正しく返すことを検証する。
    """
    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        import routers.system as system_router

        monkeypatch.setattr(system_router, "AsyncSessionLocal", session_maker)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.get("/api/system/health")
        assert resp.status_code == 200
        payload = resp.json()
        assert isinstance(payload.get("version"), str) and payload["version"].strip() != ""
        assert isinstance(payload.get("ready"), bool)
        assert "status" in payload


@pytest.mark.asyncio
async def test_role_create_persists_explicit_server_scope(tmp_path: Path, monkeypatch):
    """
    EN: Verify POST /api/roles saves explicit restricted server_scope entries needed by presets and role cloning.
    JA: ロール作成 API がプリセットやロール複製で指定された制限サーバースコープを正確に保存することを検証する。
    """
    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        async with session_maker() as db:
            srv_a = MinecraftServer(
                id="srv-scope-a",
                name="srv-scope-a",
                display_name="Alpha",
                server_type="paper",
                mc_version="1.21.4",
                port=25565,
                max_memory="2G",
                min_memory="1G",
                directory="/tmp/srv-scope-a",
            )
            srv_b = MinecraftServer(
                id="srv-scope-b",
                name="srv-scope-b",
                display_name="Beta",
                server_type="paper",
                mc_version="1.21.4",
                port=25566,
                max_memory="2G",
                min_memory="1G",
                directory="/tmp/srv-scope-b",
            )
            db.add_all([srv_a, srv_b])

            perms = {}
            for key in ("role.create", "menu.dashboard.read", "server.read"):
                p = Permission(id=str(uuid.uuid4()), key=key, description=key)
                perms[key] = p
                db.add(p)

            creator_role = Role(id="r-creator", name="creator", description="creator", is_system_role=False)
            admin = User(
                id="adm-role-1",
                username="roleadmin",
                display_name="Role Admin",
                hashed_password=hash_password("StrongPass123!"),
                role="admin",
                is_active=True,
            )
            db.add_all([creator_role, admin])
            await db.flush()
            db.add(RolePermission(role_id=creator_role.id, permission_id=perms["role.create"].id))
            db.add(UserRole(user_id=admin.id, role_id=creator_role.id))
            tok, _ = await _register_token(db, admin)
            await db.commit()

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            res = await client.post(
                "/api/roles/",
                headers={"Authorization": f"Bearer {tok}"},
                json={
                    "name": "ViewerAlphaOnly",
                    "description": "Viewer scoped to Alpha",
                    "permission_keys": ["menu.dashboard.read", "server.read"],
                    "server_scope": {
                        "allow_all": False,
                        "server_ids": ["srv-scope-a"],
                    },
                },
            )
        assert res.status_code in (200, 201), res.text
        role_data = res.json()
        assert role_data["name"] == "ViewerAlphaOnly"
        assert role_data["server_scope"]["allow_all"] is False
        assert role_data["server_scope"]["server_ids"] == ["srv-scope-a"]

        async with session_maker() as db:
            scopes = (
                await db.execute(select(RoleServerScope).where(RoleServerScope.role_id == role_data["id"]))
            ).scalars().all()
            assert len(scopes) == 1
            assert scopes[0].allow_all is False
            assert scopes[0].server_id == "srv-scope-a"
