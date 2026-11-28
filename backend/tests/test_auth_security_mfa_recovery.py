# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Regression tests covering MFA recovery codes, session revocation on logout and password updates,
    RBAC guards, delegation granter bounds, grant soft-expiry, metrics compare scoping, and permission parity.
JA: MFA リカバリコード、ログアウト・パスワード変更時のセッション失効、RBAC ガード、委任上限検証、
    個別権限の論理失効、メトリクス比較権限、および前後端パーミッションキー整合性を検証するテスト。
"""

from __future__ import annotations

import json
import re
import time
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pyotp
import pytest
from core.security import create_access_token, decode_access_token, hash_password
from database import Base, get_db
from httpx import ASGITransport, AsyncClient
from main import app
from models import (
    DelegationRule,
    MinecraftServer,
    Permission,
    Role,
    RolePermission,
    RoleServerScope,
    User,
    UserPermissionGrant,
    UserRole,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


async def _make_isolated_db(tmp_path: Path, name: str = "wave2.db"):
    """
    EN: Create an isolated temporary async SQLite engine and session maker for security tests.
    JA: セキュリティテスト用の一時非同期 SQLite エンジンおよびセッションファクトリを生成する。
    """
    test_db = tmp_path / name
    engine = create_async_engine(f"sqlite+aiosqlite:///{test_db}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    return engine, session_factory


@asynccontextmanager
async def _real_jwt_client(session_factory, monkeypatch):
    """
    EN: Provide an AsyncClient using real JWT Bearer validation wired to the temporary test database.
    JA: 一時テスト DB に接続された実 JWT 認証依存関係付き AsyncClient を提供する。
    """
    import database as db_mod

    async def _test_get_db():
        async with session_factory() as session:
            yield session

    monkeypatch.setattr(db_mod, "get_db", _test_get_db)
    app.dependency_overrides[get_db] = _test_get_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_db, None)


# ===========================================================================
# 1. MFA recovery code lifecycle, consumption, regeneration, and auth endpoints
# ===========================================================================


@pytest.mark.asyncio
async def test_mfa_recovery_codes_unit_and_endpoint_lifecycle(tmp_path: Path, monkeypatch):
    """
    EN: Verify recovery code generation, normalization, single-use consumption, login fallback, and regeneration.
    JA: MFA リカバリコードの生成・正規化・1回限り消費・ログイン代替検証・再発行APIの一連の動作を検証する。
    """
    from services import mfa_service
    from services import security_notification_service as secnotify

    codes = mfa_service.generate_recovery_codes()
    assert len(codes) == mfa_service.RECOVERY_CODE_COUNT == 10
    for code in codes:
        assert re.fullmatch(r"[ABCDEFGHJKLMNPQRSTUVWXYZ23456789]{4}-[ABCDEFGHJKLMNPQRSTUVWXYZ23456789]{4}", code)

    assert mfa_service.normalize_recovery_code(f"  {codes[0].lower()} ") == codes[0].replace("-", "")

    hashed_json = mfa_service.hash_recovery_codes(codes)
    assert mfa_service.count_remaining_recovery_codes(hashed_json) == 10

    ok, after_consume = mfa_service.verify_and_consume_recovery_code(
        hashed_json,
        codes[0].lower().replace("-", " "),
    )
    assert ok is True
    assert mfa_service.count_remaining_recovery_codes(after_consume) == 9

    replay_ok, _ = mfa_service.verify_and_consume_recovery_code(after_consume, codes[0])
    assert replay_ok is False

    notified: list[tuple[str, int, str]] = []

    async def _capture_notify(user_id: str, *, remaining: int, channel: str = "web"):
        notified.append((user_id, remaining, channel))

    monkeypatch.setattr(secnotify, "notify_mfa_recovery_used", _capture_notify)

    engine, session_factory = await _make_isolated_db(tmp_path, "mfa_recovery.db")
    try:
        async with session_factory() as db:
            user = User(
                id="u-mfa-1",
                username="mfa_user",
                hashed_password=hash_password("StrongPass123!"),
                role="user",
                is_active=True,
                mfa_enabled=False,
                mfa_policy="disabled",
            )
            db.add(user)
            await db.commit()

        async with _real_jwt_client(session_factory, monkeypatch) as client:
            login_res = await client.post(
                "/api/auth/login",
                data={"username": "mfa_user", "password": "StrongPass123!"},
            )
            assert login_res.status_code == 200
            token = login_res.json()["access_token"]
            headers = {"Authorization": f"Bearer {token}"}

            setup_res = await client.post("/api/security/mfa/setup", headers=headers)
            assert setup_res.status_code == 200
            secret = setup_res.json()["secret"]
            totp_now = pyotp.TOTP(secret).now()

            confirm_res = await client.post(
                "/api/security/mfa/confirm",
                json={"code": totp_now},
                headers=headers,
            )
            assert confirm_res.status_code == 200
            issued_codes = confirm_res.json()["recovery_codes"]
            assert len(issued_codes) == 10

            me_res = await client.get("/api/auth/me", headers=headers)
            assert me_res.status_code == 200
            assert me_res.json()["mfa_recovery_codes_remaining"] == 10

            # Initial login returns mfa_pending token; second-factor check accepts recovery code once.
            step1 = await client.post(
                "/api/auth/login",
                data={"username": "mfa_user", "password": "StrongPass123!"},
            )
            assert step1.status_code == 200
            pending = step1.json()["mfa_token"]

            step2 = await client.post(
                "/api/auth/mfa/verify",
                json={"token": pending, "code": issued_codes[0]},
            )
            assert step2.status_code == 200
            fresh_token = step2.json()["access_token"]
            fresh_headers = {"Authorization": f"Bearer {fresh_token}"}
            assert len(notified) == 1
            assert notified[0] == ("u-mfa-1", 9, "web")

            # Reusing the same recovery code must fail.
            step1b = await client.post(
                "/api/auth/login",
                data={"username": "mfa_user", "password": "StrongPass123!"},
            )
            replay_res = await client.post(
                "/api/auth/mfa/verify",
                json={"token": step1b.json()["mfa_token"], "code": issued_codes[0]},
            )
            assert replay_res.status_code == 401

            status_res = await client.get("/api/security/mfa/recovery-codes/status", headers=fresh_headers)
            assert status_res.status_code == 200
            assert status_res.json()["remaining"] == 9

            # EN: Advance MFA verification time by one 30s TOTP step so replay prevention permits a fresh code.
            # JA: ワンタイム TOTP ステップ再利用防止検証に抵触しないよう、次の 30 秒ウィンドウへ時刻を進めて再発行を実行する。
            next_step_ts = int(time.time()) + 31
            monkeypatch.setattr(mfa_service, "time", SimpleNamespace(time=lambda: next_step_ts))
            regen_res = await client.post(
                "/api/security/mfa/recovery-codes/regenerate",
                json={"password": "StrongPass123!", "totp_code": pyotp.TOTP(secret).at(next_step_ts)},
                headers=fresh_headers,
            )
            assert regen_res.status_code == 200
            new_codes = regen_res.json()["recovery_codes"]
            assert len(new_codes) == 10
            assert regen_res.json()["remaining"] == 10

            # Old unused code is invalidated after regeneration.
            step1c = await client.post(
                "/api/auth/login",
                data={"username": "mfa_user", "password": "StrongPass123!"},
            )
            old_unused_res = await client.post(
                "/api/auth/mfa/verify",
                json={"token": step1c.json()["mfa_token"], "code": issued_codes[1]},
            )
            assert old_unused_res.status_code == 401
    finally:
        await engine.dispose()


# ===========================================================================
# 2. Session revocation on /auth/logout and /users/me/password
# ===========================================================================


@pytest.mark.asyncio
async def test_logout_and_password_change_session_revocation(tmp_path: Path, monkeypatch):
    """
    EN: Ensure /auth/logout revokes the caller's jti and /users/me/password revokes only other sessions.
    JA: /auth/logout が呼び出し元セッション jti を失効し、/users/me/password が他端末のみを失効することを検証する。
    """
    from services import session_registry

    engine, session_factory = await _make_isolated_db(tmp_path, "sessions.db")
    try:
        tok_a = create_access_token({"sub": "sess_user", "role": "user"})
        tok_b = create_access_token({"sub": "sess_user", "role": "user"})
        tok_c = create_access_token({"sub": "sess_user", "role": "user"})
        jti_a = decode_access_token(tok_a)["jti"]
        jti_b = decode_access_token(tok_b)["jti"]
        jti_c = decode_access_token(tok_c)["jti"]

        async with session_factory() as db:
            user = User(
                id="u-sess-1",
                username="sess_user",
                hashed_password=hash_password("InitialPass123!"),
                role="user",
                is_active=True,
            )
            db.add(user)
            await db.flush()
            await session_registry.register_session(db, user, jti_a, ip_address="127.0.0.1")
            await session_registry.register_session(db, user, jti_b, ip_address="127.0.0.2")
            await session_registry.register_session(db, user, jti_c, ip_address="127.0.0.3")
            await db.commit()

        async with _real_jwt_client(session_factory, monkeypatch) as client:
            # Changing password from session A must revoke B and C while keeping A active.
            pw_res = await client.post(
                "/api/users/me/password",
                json={"current_password": "InitialPass123!", "new_password": "RotatedPass123!"},
                headers={"Authorization": f"Bearer {tok_a}"},
            )
            assert pw_res.status_code == 200
            assert pw_res.json()["revoked_others"] == 2

            assert (await client.get("/api/auth/me", headers={"Authorization": f"Bearer {tok_a}"})).status_code == 200
            assert (await client.get("/api/auth/me", headers={"Authorization": f"Bearer {tok_b}"})).status_code == 401
            assert (await client.get("/api/auth/me", headers={"Authorization": f"Bearer {tok_c}"})).status_code == 401

            # Calling /auth/logout with session A must revoke session A immediately.
            lo_res = await client.post(
                "/api/auth/logout",
                headers={"Authorization": f"Bearer {tok_a}"},
            )
            assert lo_res.status_code == 200
            assert (await client.get("/api/auth/me", headers={"Authorization": f"Bearer {tok_a}"})).status_code == 401
    finally:
        await engine.dispose()


# ===========================================================================
# 3. User password change guard, settings/discord RBAC, delegation bounds & soft expiry
# ===========================================================================


@pytest.mark.asyncio
async def test_rbac_delegation_bounds_and_soft_expiry(tmp_path: Path, monkeypatch):
    """
    EN: Verify user.password.change guard, menu.settings.write checks, delegation granter upper bounds,
        and grant soft-expiration preservation + reset upon re-grant.
    JA: user.password.change ガード、設定系書き込み権限、委任ルール上限検証、および期限切れ権限の論理失効と再付与復旧を検証する。
    """
    from services import delegation_service as deleg
    from services import grant_expiry_service
    from services import permission_service as perms

    engine, session_factory = await _make_isolated_db(tmp_path, "rbac.db")
    try:
        async with session_factory() as db:
            await perms.seed_initial_permissions(db)
            await perms.seed_system_roles(db)

            # Build roles: subadmin role with user.update + delegation.create + delegation.read + server.read (NO user.password.change / menu.settings.write)
            role_sub = Role(id="role-sub", name="sub_manager", description="", is_system_role=False)
            role_power = Role(id="role-power", name="power_role", description="", is_system_role=False)
            srv_a = MinecraftServer(id="srv-1", name="srv-1", server_type="vanilla", directory=str(tmp_path / "srv1"))
            srv_b = MinecraftServer(id="srv-2", name="srv-2", server_type="vanilla", directory=str(tmp_path / "srv2"))
            db.add_all([role_sub, role_power, srv_a, srv_b])
            await db.flush()

            perm_map = {p.key: p for p in (await db.execute(select(Permission))).scalars().all()}
            for key in ("user.update", "delegation.create", "delegation.read", "server.read", "server.metrics.read"):
                db.add(RolePermission(role_id=role_sub.id, permission_id=perm_map[key].id))
            db.add(RolePermission(role_id=role_power.id, permission_id=perm_map["menu.settings.write"].id))
            db.add(RoleServerScope(role_id=role_sub.id, server_id="srv-1"))

            granter = User(
                id="u-granter",
                username="granter",
                hashed_password=hash_password("Passw0rd!123"),
                role="user",
                permission_level=50,
                is_active=True,
            )
            target = User(
                id="u-target",
                username="target_u",
                hashed_password=hash_password("Passw0rd!123"),
                role="user",
                permission_level=80,
                is_active=True,
            )
            db.add_all([granter, target])
            await db.flush()
            db.add(UserRole(user_id=granter.id, role_id=role_sub.id))
            # Permit granter to manage lower-ranked target via delegation rule.
            db.add(
                DelegationRule(
                    granter_id="admin",
                    delegatee_id=granter.id,
                    max_permission_level=60,
                    allowed_role_ids=json.dumps([role_power.id]),
                    allowed_permission_keys=json.dumps(["menu.settings.write", "server.read"]),
                    allowed_server_ids=json.dumps(["srv-1"]),
                )
            )
            await db.commit()

            # Delegation granter bounds unit checks:
            # 1) Too strong permission_level (30 < min_allowed 60).
            ok_lvl, err_lvl = await deleg.validate_rule_within_granter_bounds(
                db, granter, 30, [], [], ["srv-1"]
            )
            assert not ok_lvl and err_lvl == "delegation.error_target_too_strong"
            # 2) Unowned server srv-2.
            ok_srv, err_srv = await deleg.validate_rule_within_granter_bounds(
                db, granter, 70, [], [], ["srv-2"]
            )
            assert not ok_srv and err_srv == "delegation.error_server_not_allowed"
            # 3) Unowned permission menu.settings.write.
            ok_perm, err_perm = await deleg.validate_rule_within_granter_bounds(
                db, granter, 70, [], ["menu.settings.write"], ["srv-1"]
            )
            assert not ok_perm and err_perm == "delegation.error_cannot_grant_unowned"
            # 4) Role containing unowned permission.
            ok_role, err_role = await deleg.validate_rule_within_granter_bounds(
                db, granter, 70, [role_power.id], [], ["srv-1"]
            )
            assert not ok_role and err_role == "delegation.error_cannot_grant_unowned"
            # 5) Owned permission server.read on srv-1 is valid.
            ok_good, err_good = await deleg.validate_rule_within_granter_bounds(
                db, granter, 70, [], ["server.read"], ["srv-1"]
            )
            assert ok_good and err_good is None
            # 6) Empty allowed_permission_keys on rule fails closed even for owned keys.
            restricted = User(
                id="u-restricted-granter",
                username="restricted_granter",
                hashed_password=hash_password("Passw0rd!123"),
                role="user",
                permission_level=50,
                is_active=True,
            )
            db.add(restricted)
            await db.flush()
            db.add(UserRole(user_id=restricted.id, role_id=role_sub.id))
            db.add(
                DelegationRule(
                    granter_id="admin",
                    delegatee_id=restricted.id,
                    max_permission_level=60,
                    allowed_role_ids=json.dumps([]),
                    allowed_permission_keys=json.dumps([]),
                    allowed_server_ids=json.dumps(["srv-1"]),
                )
            )
            await db.commit()
            ok_empty, err_empty = await deleg.validate_rule_within_granter_bounds(
                db, restricted, 70, [], ["server.read"], ["srv-1"]
            )
            assert not ok_empty and err_empty == "delegation.error_permission_not_allowed"

            # Grant soft-expiry: add an already-expired grant and run process_expiring_grants().
            past_dt = datetime.now(timezone.utc) - timedelta(minutes=5)
            grant = await perms.upsert_user_grant(
                db,
                target,
                perm_map["server.metrics.read"],
                "allow",
                server_id="srv-1",
                expires_at=past_dt,
                reason="temp access",
            )
            await db.commit()

            monkeypatch.setattr(grant_expiry_service, "AsyncSessionLocal", session_factory)
            await grant_expiry_service.process_expiring_grants()

        async with session_factory() as db2:
            refreshed = (
                await db2.execute(select(UserPermissionGrant).where(UserPermissionGrant.id == grant.id))
            ).scalar_one_or_none()
            assert refreshed is not None  # Row preserved instead of hard deleted.
            assert refreshed.is_expired is True
            assert refreshed.expired_at is not None

            target_row = (await db2.execute(select(User).where(User.id == target.id))).scalar_one()
            assert await perms.user_has_server_permission(db2, target_row, "server.metrics.read", "srv-1") is False

            # Re-granting resets is_expired and expired_at cleanly.
            future_dt = datetime.now(timezone.utc) + timedelta(days=1)
            regranted = await perms.upsert_user_grant(
                db2,
                target_row,
                (await db2.execute(select(Permission).where(Permission.key == "server.metrics.read"))).scalar_one(),
                "allow",
                server_id="srv-1",
                expires_at=future_dt,
                reason="renewed",
            )
            await db2.commit()
            assert regranted.is_expired is False
            assert regranted.expired_at is None
            assert await perms.user_has_server_permission(db2, target_row, "server.metrics.read", "srv-1") is True

        # HTTP endpoint checks with non-admin granter missing user.password.change & menu.settings.write.
        tok_g = create_access_token({"sub": "granter", "role": "user"})
        async with session_factory() as db3:
            from services import session_registry

            g_row = (await db3.execute(select(User).where(User.id == "u-granter"))).scalar_one()
            await session_registry.register_session(db3, g_row, decode_access_token(tok_g)["jti"])
            await db3.commit()
        g_headers = {"Authorization": f"Bearer {tok_g}"}
        async with _real_jwt_client(session_factory, monkeypatch) as client:
            r_pw = await client.patch(
                f"/api/users/{target.id}",
                json={"password": "OtherUserNewPass123!"},
                headers=g_headers,
            )
            assert r_pw.status_code == 403

            r_dc = await client.post(
                "/api/discord/credentials",
                json={
                    "name": "g-hook",
                    "kind": "webhook",
                    "scope": "global",
                    "secret_value": "https://discord.com/api/webhooks/1/a",
                },
                headers=g_headers,
            )
            assert r_dc.status_code == 403

            r_oauth = await client.post(
                "/api/settings/oauth-clients",
                json={"provider": "google_drive", "client_id": "cid", "client_secret": "sec"},
                headers=g_headers,
            )
            assert r_oauth.status_code == 403
    finally:
        await engine.dispose()


# ===========================================================================
# 4. Metrics compare permission enforcement & FE/BE permission parity
# ===========================================================================


@pytest.mark.asyncio
async def test_metrics_compare_permission_and_frontend_parity(tmp_path: Path, monkeypatch):
    """
    EN: Verify /api/metrics/compare enforces server.metrics.compare and SERVER_SCOPED_PERMISSION_KEYS matches frontend 1:1.
    JA: /api/metrics/compare が server.metrics.compare 権限を強制することと、前後端の SERVER_SCOPED_PERMISSION_KEYS 完全一致を検証する。
    """
    from services import permission_service as perms

    # 1) Verify exact 1:1 parity between backend and frontend SERVER_SCOPED_PERMISSION_KEYS.
    repo_root = Path(__file__).resolve().parents[2]
    ts_text = (repo_root / "frontend" / "src" / "lib" / "permissions.ts").read_text(encoding="utf-8")
    m = re.search(r"SERVER_SCOPED_PERMISSION_KEYS\s*:\s*ReadonlySet<string>\s*=\s*new Set\(\[(.*?)\]\)", ts_text, re.S)
    assert m is not None
    fe_keys = set(re.findall(r"'([^']+)'", m.group(1)))
    assert fe_keys == set(perms.SERVER_SCOPED_PERMISSION_KEYS)
    assert "server.metrics.compare" in perms.SERVER_SCOPED_PERMISSION_KEYS
    assert "alert.action.approve" in perms.SERVER_SCOPED_PERMISSION_KEYS

    # 2) Verify /api/metrics/compare returns 403 without compare grant, and excludes ungranted servers once granted on srv-1.
    engine, session_factory = await _make_isolated_db(tmp_path, "compare.db")
    try:
        async with session_factory() as db:
            await perms.seed_initial_permissions(db)
            role_read = Role(id="role-mr", name="metrics_reader", description="", is_system_role=False)
            s1 = MinecraftServer(id="cmp-s1", name="cmp-s1", server_type="vanilla", directory=str(tmp_path / "c1"))
            s2 = MinecraftServer(id="cmp-s2", name="cmp-s2", server_type="vanilla", directory=str(tmp_path / "c2"))
            db.add_all([role_read, s1, s2])
            await db.flush()
            p_map = {p.key: p for p in (await db.execute(select(Permission))).scalars().all()}
            db.add(RolePermission(role_id=role_read.id, permission_id=p_map["server.metrics.read"].id))
            db.add(RoleServerScope(role_id=role_read.id, allow_all=True))
            u = User(
                id="u-cmp",
                username="cmp_user",
                hashed_password=hash_password("Passw0rd!123"),
                role="user",
                is_active=True,
            )
            db.add(u)
            await db.flush()
            db.add(UserRole(user_id=u.id, role_id=role_read.id))
            await db.commit()

        tok = create_access_token({"sub": "cmp_user", "role": "user"})
        async with session_factory() as db_s:
            from services import session_registry

            u_s = (await db_s.execute(select(User).where(User.id == "u-cmp"))).scalar_one()
            await session_registry.register_session(db_s, u_s, decode_access_token(tok)["jti"])
            await db_s.commit()
        headers = {"Authorization": f"Bearer {tok}"}

        async with _real_jwt_client(session_factory, monkeypatch) as client:
            r_403 = await client.get("/api/metrics/compare?server_ids=cmp-s1,cmp-s2", headers=headers)
            assert r_403.status_code == 403

            async with session_factory() as db2:
                u_row = (await db2.execute(select(User).where(User.id == "u-cmp"))).scalar_one()
                p_cmp = (await db2.execute(select(Permission).where(Permission.key == "server.metrics.compare"))).scalar_one()
                await perms.upsert_user_grant(db2, u_row, p_cmp, "allow", "cmp-s1", None, "compare test")
                await db2.commit()

            r_ok = await client.get("/api/metrics/compare?server_ids=cmp-s1,cmp-s2", headers=headers)
            assert r_ok.status_code == 200
            body = r_ok.json()
            assert [s["server_id"] for s in body["series"]] == ["cmp-s1"]
            assert body["excluded_servers"] == 1
    finally:
        await engine.dispose()
