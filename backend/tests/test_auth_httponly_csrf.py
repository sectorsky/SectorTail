# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Comprehensive security tests for HttpOnly cookie auth, Double-Submit CSRF, bootstrap admin gating,
    (username, ip) lockout isolation, MFA replay prevention, delegation bounds, HKDF key separation,
    config hardening, and response security headers (CSP / conditional HSTS).
JA: HttpOnly Cookie 認証、Double-Submit CSRF 保護、初回管理者パスワード強制変更、IP 分離ロックアウト、
    MFA リプレイ防止、委任境界、HKDF 鍵分離、設定厳格化、およびセキュリティヘッダーの包括検証テスト。
"""

from __future__ import annotations

import base64
import hashlib
import os
import stat
import time
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace

import database as db_mod
import pyotp
import pytest
from core.config import Settings, settings
from core.crypto import decrypt_str, encrypt_str
from core.csrf import ACCESS_COOKIE_NAME, CSRF_COOKIE_NAME, CSRF_HEADER_NAME
from core.rate_limiter import limiter
from core.security import hash_password
from cryptography.fernet import Fernet, InvalidToken
from database import Base, get_db
from httpx import ASGITransport, AsyncClient
from joserfc import jwt
from joserfc.jwk import import_key
from main import app
from models import DelegationRule, Permission, Role, RolePermission, User, UserRole
from pydantic import ValidationError
from services import mfa_service
from services.sftp_service import SectorTailSSHServer
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    """
    EN: Reset shared slowapi rate-limiter counters around every test case cleanly.
    JA: 各テストケース実行前後に共有レートリミッターの状態を初期化する。
    """
    limiter.reset()
    yield
    limiter.reset()


async def _make_isolated_db(tmp_path: Path, name: str = "auth_csrf.db"):
    """
    EN: Create an isolated temporary async SQLite engine and session factory for auth tests.
    JA: 認証セキュリティテスト用の一時非同期 SQLite エンジンおよびセッションファクトリを生成する。
    """
    db_path = tmp_path / name
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    return engine, async_sessionmaker(engine, expire_on_commit=False)


@asynccontextmanager
async def _cookie_client(session_factory, monkeypatch, *, client_addr: tuple[str, int] = ("127.0.0.1", 51000)):
    """
    EN: Provide an AsyncClient wired to the isolated test DB preserving cookies across requests.
    JA: 一時テスト DB に接続し Cookie を保持した状態で HTTP リクエストを実行できる AsyncClient を提供する。
    """

    async def _test_get_db():
        async with session_factory() as session:
            yield session

    monkeypatch.setattr(db_mod, "get_db", _test_get_db)
    monkeypatch.setattr(db_mod, "AsyncSessionLocal", session_factory)
    app.dependency_overrides[get_db] = _test_get_db
    try:
        transport = ASGITransport(app=app, client=client_addr)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_db, None)


@pytest.mark.asyncio
async def test_httponly_cookie_login_csrf_enforcement_and_logout(tmp_path: Path, monkeypatch):
    """
    EN: Verify login issues HttpOnly access cookie + CSRF cookie, CSRF middleware blocks missing/mismatched tokens
        and foreign origins, allows matching double-submit tokens and Bearer headers, and clears cookies on logout.
    JA: ログイン時の HttpOnly/CSRF Cookie 発行、CSRF ヘッダー・Origin 検証、Bearer 互換性、およびログアウト時の Cookie 削除を検証する。
    """
    engine, sf = await _make_isolated_db(tmp_path)
    try:
        async with sf() as db:
            db.add(
                User(
                    id="u-cookie-1",
                    username="alice",
                    hashed_password=hash_password("ValidPassphrase123"),
                    role="user",
                    is_active=True,
                    mfa_policy="disabled",
                )
            )
            await db.commit()

        async with _cookie_client(sf, monkeypatch) as client:
            login_res = await client.post(
                "/api/auth/login",
                data={"username": "alice", "password": "ValidPassphrase123"},
            )
            assert login_res.status_code == 200
            set_cookies = login_res.headers.get_list("set-cookie")
            access_set = next(c for c in set_cookies if c.startswith(f"{ACCESS_COOKIE_NAME}="))
            csrf_set = next(c for c in set_cookies if c.startswith(f"{CSRF_COOKIE_NAME}="))
            assert "HttpOnly" in access_set
            assert "SameSite=lax" in access_set.lower() or "samesite=lax" in access_set.lower()
            assert "HttpOnly" not in csrf_set

            csrf_val = client.cookies.get(CSRF_COOKIE_NAME)
            assert csrf_val

            # GET works via HttpOnly cookie without any Bearer header.
            me_res = await client.get("/api/auth/me")
            assert me_res.status_code == 200
            assert me_res.json()["username"] == "alice"

            # Mutation via cookie without X-CSRF-Token is rejected cleanly.
            missing_csrf = await client.patch(
                "/api/users/me/language",
                json={"language_preference": "en_US"},
            )
            assert missing_csrf.status_code == 403
            assert missing_csrf.json()["detail"] == "i18n:auth.csrf_invalid"

            # Mismatched CSRF token is rejected cleanly.
            bad_csrf = await client.patch(
                "/api/users/me/language",
                json={"language_preference": "en_US"},
                headers={CSRF_HEADER_NAME: "wrong-token"},
            )
            assert bad_csrf.status_code == 403

            # Disallowed foreign Origin is rejected cleanly even with matching CSRF token.
            bad_origin = await client.patch(
                "/api/users/me/language",
                json={"language_preference": "en_US"},
                headers={CSRF_HEADER_NAME: csrf_val, "Origin": "https://evil.example"},
            )
            assert bad_origin.status_code == 403

            # Matching X-CSRF-Token + allowed same-origin succeeds.
            good_patch = await client.patch(
                "/api/users/me/language",
                json={"language_preference": "en_US"},
                headers={CSRF_HEADER_NAME: csrf_val, "Origin": "http://test"},
            )
            assert good_patch.status_code == 200
            assert good_patch.json()["language_preference"] == "en_US"

            # Bearer-header API calls remain exempt from cookie CSRF enforcement.
            bearer_token = login_res.json()["access_token"]
            async with AsyncClient(
                transport=ASGITransport(app=app, client=("127.0.0.1", 51001)),
                base_url="http://test",
            ) as bearer_client:
                bearer_patch = await bearer_client.patch(
                    "/api/users/me/language",
                    json={"language_preference": "ja_JP"},
                    headers={"Authorization": f"Bearer {bearer_token}"},
                )
                assert bearer_patch.status_code == 200

            # Logout clears both cookies and revokes session.
            logout_res = await client.post("/api/auth/logout", headers={CSRF_HEADER_NAME: csrf_val})
            assert logout_res.status_code == 200
            logout_cookies = "\n".join(logout_res.headers.get_list("set-cookie")).lower()
            assert f"{ACCESS_COOKIE_NAME}=" in logout_cookies
            assert f"{CSRF_COOKIE_NAME}=" in logout_cookies
            assert "max-age=0" in logout_cookies

            after_logout = await client.get("/api/auth/me")
            assert after_logout.status_code == 401
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_bootstrap_admin_random_password_and_must_change_gate(tmp_path: Path, monkeypatch, caplog):
    """
    EN: Verify initial admin receives a random password written with 0600 mode (never logged in plaintext),
        must_change_password blocks REST/SFTP until rotated, and changing password clears flag & deletes file.
    JA: 初回 admin へランダムパスワードが生成され 0600 ファイルへ保存（ログ出力なし）されること、
        変更完了まで REST/SFTP を遮断すること、および変更後のファイル削除とゲート解除を検証する。
    """
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True)
    monkeypatch.setattr(settings, "DATA_DIR", str(data_dir))
    engine, sf = await _make_isolated_db(tmp_path, "bootstrap.db")
    try:
        monkeypatch.setattr(db_mod, "AsyncSessionLocal", sf)
        caplog.clear()
        await db_mod.create_default_admin()

        pw_file = db_mod.initial_admin_password_path()
        assert pw_file.is_file()
        if os.name != "nt":
            assert stat.S_IMODE(os.stat(pw_file).st_mode) == 0o600
        initial_pw = pw_file.read_text(encoding="utf-8").strip()
        assert initial_pw != "admin"
        assert len(initial_pw) >= 24
        assert initial_pw not in caplog.text

        async with _cookie_client(sf, monkeypatch) as client:
            login_res = await client.post(
                "/api/auth/login",
                data={"username": "admin", "password": initial_pw},
            )
            assert login_res.status_code == 200
            csrf_val = client.cookies.get(CSRF_COOKIE_NAME) or ""

            me_res = await client.get("/api/auth/me")
            assert me_res.status_code == 200
            assert me_res.json()["must_change_password"] is True
            assert me_res.json()["default_password_active"] is True

            # Normal endpoints must be blocked until password change completes.
            blocked_res = await client.get("/api/servers")
            assert blocked_res.status_code == 403
            assert blocked_res.json()["detail"] == "i18n:auth.password_change_required"

            # SFTP auth gate must also deny must_change_password=True users.
            async def _fake_sftp_auth(_username: str, _password: str):
                return {"is_admin": True, "must_change_password": True}

            ssh = SectorTailSSHServer(_fake_sftp_auth)
            assert await ssh.validate_password("admin", initial_pw) is False

            # Short password < 12 characters must be rejected.
            short_pw = await client.post(
                "/api/users/me/password",
                json={"current_password": initial_pw, "new_password": "Short123"},
                headers={CSRF_HEADER_NAME: csrf_val},
            )
            assert short_pw.status_code == 400
            assert short_pw.json()["detail"] == "i18n:users.error_password_too_short"

            # Rotating to strong 12+ character password unlocks APIs and deletes bootstrap password file.
            ok_pw = await client.post(
                "/api/users/me/password",
                json={"current_password": initial_pw, "new_password": "StrongAdminPass123!"},
                headers={CSRF_HEADER_NAME: csrf_val},
            )
            assert ok_pw.status_code == 200
            assert not pw_file.exists()

            me_after = await client.get("/api/auth/me")
            assert me_after.status_code == 200
            assert me_after.json()["must_change_password"] is False

            unblocked = await client.get("/api/servers")
            assert unblocked.status_code == 200
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_lockout_ip_isolation_and_uniform_login_401(tmp_path: Path, monkeypatch):
    """
    EN: Verify DB lockout is scoped per (username, ip) so one IP locking cannot DoS another IP,
        and disabled vs nonexistent accounts produce identical uniform 401 responses.
    JA: ログインロックアウトが (username, ip) 単位で分離され別 IP を妨害しないこと、
        および不在アカウントと無効アカウントが一律 401 を返すことを検証する。
    """
    engine, sf = await _make_isolated_db(tmp_path, "lockout.db")
    try:
        async with sf() as db:
            db.add(
                User(
                    id="u-active",
                    username="bob",
                    hashed_password=hash_password("BobStrongPass123"),
                    role="user",
                    is_active=True,
                    mfa_policy="disabled",
                )
            )
            db.add(
                User(
                    id="u-disabled",
                    username="carol",
                    hashed_password=hash_password("CarolStrongPass123"),
                    role="user",
                    is_active=False,
                    mfa_policy="disabled",
                )
            )
            await db.commit()

        # Disabled user returns uniform 401 invalid_login (not 403 account_disabled).
        async with _cookie_client(sf, monkeypatch, client_addr=("10.0.0.10", 50001)) as c_uniform:
            r_missing = await c_uniform.post(
                "/api/auth/login",
                data={"username": "no_such_user", "password": "SomePassword123"},
            )
            r_disabled = await c_uniform.post(
                "/api/auth/login",
                data={"username": "carol", "password": "CarolStrongPass123"},
            )
            assert r_missing.status_code == 401
            assert r_disabled.status_code == 401
            assert r_missing.json() == r_disabled.json()

        # Trigger 5 failed attempts from attacker IP 10.0.0.99 against 'bob'.
        async with _cookie_client(sf, monkeypatch, client_addr=("10.0.0.99", 50002)) as c_attacker:
            for _ in range(5):
                fail_res = await c_attacker.post(
                    "/api/auth/login",
                    data={"username": "bob", "password": "WrongPassword123"},
                )
                assert fail_res.status_code == 401
            locked_res = await c_attacker.post(
                "/api/auth/login",
                data={"username": "bob", "password": "BobStrongPass123"},
            )
            assert locked_res.status_code == 429

        # Legitimate user from different IP 10.0.0.55 can still authenticate cleanly.
        async with _cookie_client(sf, monkeypatch, client_addr=("10.0.0.55", 50003)) as c_legit:
            ok_res = await c_legit.post(
                "/api/auth/login",
                data={"username": "bob", "password": "BobStrongPass123"},
            )
            assert ok_res.status_code == 200
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_mfa_pending_single_use_and_totp_step_replay_prevention(tmp_path: Path, monkeypatch):
    """
    EN: Verify mfa_pending tokens cannot be replayed after login completion and identical TOTP step codes
        cannot be reused within the drift window on /mfa/verify or /security/reauth.
    JA: mfa_pending トークンの完了後リプレイ禁止と同一 TOTP ステップコードの /mfa/verify および /reauth での再利用禁止を検証する。
    """
    secret = pyotp.random_base32()
    engine, sf = await _make_isolated_db(tmp_path, "mfa_replay.db")
    try:
        async with sf() as db:
            db.add(
                User(
                    id="u-mfa",
                    username="dave",
                    hashed_password=hash_password("DaveStrongPass123"),
                    role="user",
                    is_active=True,
                    mfa_enabled=True,
                    mfa_policy="required",
                    mfa_secret=mfa_service.encrypt_secret(secret),
                )
            )
            await db.commit()

        fixed_now = int(time.time())
        monkeypatch.setattr(mfa_service, "time", SimpleNamespace(time=lambda: fixed_now))

        async with _cookie_client(sf, monkeypatch) as client:
            step1 = await client.post(
                "/api/auth/login",
                data={"username": "dave", "password": "DaveStrongPass123"},
            )
            assert step1.status_code == 200
            mfa_pending = step1.json()["mfa_token"]
            otp_step0 = pyotp.TOTP(secret).at(fixed_now)

            # First verification succeeds.
            ok_verify = await client.post(
                "/api/auth/mfa/verify",
                json={"token": mfa_pending, "code": otp_step0},
            )
            assert ok_verify.status_code == 200
            csrf_val = client.cookies.get(CSRF_COOKIE_NAME) or ""

            # Replaying the exact same mfa_pending token is rejected even with next TOTP step.
            step1_replay = await client.post(
                "/api/auth/mfa/verify",
                json={"token": mfa_pending, "code": pyotp.TOTP(secret).at(fixed_now + 30)},
            )
            assert step1_replay.status_code == 401

            # Reusing otp_step0 in /security/reauth must fail due to mfa_last_used_step replay check.
            reauth_replay = await client.post(
                "/api/security/reauth",
                json={"password": "DaveStrongPass123", "totp_code": otp_step0},
                headers={CSRF_HEADER_NAME: csrf_val},
            )
            assert reauth_replay.status_code == 401

            # Next TOTP step succeeds cleanly on /security/reauth.
            monkeypatch.setattr(mfa_service, "time", SimpleNamespace(time=lambda: fixed_now + 30))
            reauth_ok = await client.post(
                "/api/security/reauth",
                json={"password": "DaveStrongPass123", "totp_code": pyotp.TOTP(secret).at(fixed_now + 30)},
                headers={CSRF_HEADER_NAME: csrf_val},
            )
            assert reauth_ok.status_code == 200
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_delegation_enforced_on_user_mfa_policy_and_force_reset(tmp_path: Path, monkeypatch):
    """
    EN: Verify delegated non-admin operators cannot modify MFA policy or force-reset MFA for users
        outside their explicitly permitted delegation target list.
    JA: 委任権限を持つ一般ユーザーが委任範囲外のユーザーに対して MFA ポリシー変更および強制リセットを実行できないことを検証する。
    """
    engine, sf = await _make_isolated_db(tmp_path, "deleg_mfa.db")
    try:
        async with sf() as db:
            p_policy = Permission(id="p-pol", key="mfa.policy.change")
            p_reset = Permission(id="p-rst", key="mfa.force_reset")
            role = Role(id="r-op", name="security_op")
            db.add_all([p_policy, p_reset, role])
            db.add(RolePermission(role_id="r-op", permission_id="p-pol"))
            db.add(RolePermission(role_id="r-op", permission_id="p-rst"))
            root_admin = User(
                id="u-root-admin",
                username="root_admin",
                hashed_password=hash_password("RootAdminPass123!"),
                role="admin",
                is_active=True,
                permission_level=1,
            )
            granter = User(
                id="u-mgr",
                username="manager",
                hashed_password=hash_password("ManagerPass123!"),
                role="user",
                is_active=True,
                permission_level=10,
                mfa_policy="disabled",
            )
            too_strong_target = User(
                id="u-too-strong",
                username="too_strong_u",
                hashed_password=hash_password("UserPass123456!"),
                role="user",
                is_active=True,
                permission_level=20,
                mfa_enabled=True,
                mfa_secret=mfa_service.encrypt_secret(pyotp.random_base32()),
            )
            allowed_target = User(
                id="u-allowed",
                username="allowed_u",
                hashed_password=hash_password("UserPass123456!"),
                role="user",
                is_active=True,
                permission_level=50,
                mfa_enabled=True,
                mfa_secret=mfa_service.encrypt_secret(pyotp.random_base32()),
            )
            db.add_all([root_admin, granter, too_strong_target, allowed_target])
            db.add(UserRole(user_id="u-mgr", role_id="r-op"))
            # Explicit delegation ceiling restricting manager to users at permission_level >= 40.
            db.add(
                DelegationRule(
                    granter_id="u-root-admin",
                    delegatee_id="u-mgr",
                    max_permission_level=40,
                    is_active=True,
                )
            )
            await db.commit()

        async with _cookie_client(sf, monkeypatch) as client:
            login_res = await client.post(
                "/api/auth/login",
                data={"username": "manager", "password": "ManagerPass123!"},
            )
            assert login_res.status_code == 200
            mgr_token = login_res.json()["access_token"]
            reauth_token = mfa_service.create_reauth_token("manager")[0]
            headers = {"Authorization": f"Bearer {mgr_token}", "X-Reauth-Token": reauth_token}

            denied_pol = await client.put(
                "/api/users/u-too-strong/mfa/policy",
                json={"policy": "disabled"},
                headers=headers,
            )
            assert denied_pol.status_code == 403
            assert denied_pol.json()["detail"] == "i18n:delegation.error_target_too_strong"

            denied_reset = await client.post(
                "/api/users/u-too-strong/mfa/force-reset",
                headers=headers,
            )
            assert denied_reset.status_code == 403
            assert denied_reset.json()["detail"] == "i18n:delegation.error_target_too_strong"

            ok_pol = await client.put(
                "/api/users/u-allowed/mfa/policy",
                json={"policy": "required"},
                headers=headers,
            )
            assert ok_pol.status_code == 200
            assert ok_pol.json()["mfa_policy"] == "required"

            ok_reset = await client.post(
                "/api/users/u-allowed/mfa/force-reset",
                headers=headers,
            )
            assert ok_reset.status_code == 200
            assert ok_reset.json()["message"] == "i18n:mfa.force_reset_done"
    finally:
        await engine.dispose()


def test_hkdf_crypto_separation_and_legacy_fallback(monkeypatch):
    """
    EN: Verify HKDF-separated Fernet encryption decrypts both new ciphertexts and legacy SHA-256 ciphertexts,
        while JWT validation rejects tokens signed directly with raw legacy SECRET_KEY bytes.
    JA: HKDF で分離された Fernet 暗号が新規・従来 SHA-256 暗号文の両方を復号でき、
        JWT 検証が生 SECRET_KEY 署名のレガシートークンを拒否することを検証する。
    """
    test_secret = "UniqueHighEntropySecretKeyForTestingCryptoIsolation!"
    monkeypatch.setattr(settings, "SECRET_KEY", test_secret)

    # Encrypt with legacy single SHA-256 Fernet key and confirm MultiFernet decrypts it transparently.
    legacy_key = base64.urlsafe_b64encode(hashlib.sha256(test_secret.encode("utf-8")).digest())
    legacy_token = Fernet(legacy_key).encrypt(b"legacy-secret-payload").decode("ascii")
    assert decrypt_str(legacy_token) == "legacy-secret-payload"

    # Primary HKDF encryption differs from legacy SHA-256 key (legacy key alone cannot decrypt new output).
    hkdf_token = encrypt_str("new-hkdf-secret-payload")
    assert decrypt_str(hkdf_token) == "new-hkdf-secret-payload"
    with pytest.raises(InvalidToken):
        Fernet(legacy_key).decrypt(hkdf_token.encode("ascii"))

    # Raw SECRET_KEY JWT must not pass HKDF-separated decode_access_token.
    from core.security import decode_access_token
    from joserfc.errors import BadSignatureError

    forged_legacy_jwt = jwt.encode(
        {"alg": "HS256"},
        {"sub": "admin", "exp": int(time.time()) + 600},
        import_key(test_secret, key_type="oct"),
    )
    with pytest.raises(BadSignatureError):
        decode_access_token(forged_legacy_jwt)


def test_config_hardening_validators():
    """
    EN: Verify JWT algorithm allowlist, wildcard CORS rejection, and production weak SECRET_KEY guard.
    JA: JWT アルゴリズムホワイトリスト、ワイルドカード CORS 拒否、および本番モードの弱い SECRET_KEY 拒否を検証する。
    """
    with pytest.raises(ValidationError):
        Settings(_env_file=None, JWT_ALGORITHM="none")

    with pytest.raises(ValidationError):
        Settings(_env_file=None, CORS_ORIGINS="*")

    weak_prod = Settings(_env_file=None, APP_DEBUG=False, SECRET_KEY="a" * 48)
    assert weak_prod.is_weak_secret is True
    with pytest.raises(RuntimeError):
        weak_prod.validate_runtime_security()

    strong_prod = Settings(
        _env_file=None,
        APP_DEBUG=False,
        SECRET_KEY="SectorTail-Prod-HighEntropy-Secret-Key-1234567890!",
    )
    assert strong_prod.is_weak_secret is False
    strong_prod.validate_runtime_security()


@pytest.mark.asyncio
async def test_security_headers_csp_conditional_hsts_and_docs_disabled(monkeypatch):
    """
    EN: Verify CSP is emitted on API responses, HSTS appears only when scheme resolves to HTTPS
        via trusted proxy headers, and /api/docs / /openapi.json return 404 when APP_DEBUG=False.
    JA: CSP ヘッダー付与、信頼プロキシ配下 HTTPS 時のみの条件付き HSTS 出力、
        および APP_DEBUG=False 時の Swagger/OpenAPI 無効化を検証する。
    """
    monkeypatch.setattr(settings, "APP_DEBUG", False)
    monkeypatch.setattr(settings, "SSL_CERTFILE", "")
    monkeypatch.setattr(settings, "HSTS_ENABLED", True)

    async with AsyncClient(transport=ASGITransport(app=app, client=("127.0.0.1", 52000)), base_url="http://test") as c:
        http_res = await c.get("/api/i18n/languages")
        assert http_res.status_code == 200
        assert "default-src 'none'" in http_res.headers.get("content-security-policy", "")
        assert "strict-transport-security" not in http_res.headers

        https_res = await c.get("/api/i18n/languages", headers={"X-Forwarded-Proto": "https"})
        assert https_res.status_code == 200
        assert https_res.headers.get("strict-transport-security") == f"max-age={settings.HSTS_MAX_AGE}; includeSubDomains"

        assert (await c.get("/api/docs")).status_code == 404
        assert (await c.get("/api/redoc")).status_code == 404
        assert (await c.get("/openapi.json")).status_code == 404


@pytest.mark.asyncio
async def test_optional_mfa_setup_skip_issues_cookie_clears_secret_and_prevents_replay(tmp_path: Path, monkeypatch):
    """
    EN: Verify optional MFA login flow issues HttpOnly session cookies upon /mfa/skip, preserves session
        on /auth/me and /dashboard/layout, clears unconfirmed mfa_secret, sets no-store headers, and blocks replay.
    JA: 任意 MFA 設定のログイン時に /mfa/skip で HttpOnly セッション Cookie が発行され、/auth/me と
        /dashboard/layout が維持され、未確定 mfa_secret の消去・no-store ヘッダー付与・リプレイ拒否が行われることを検証する。
    """
    from sqlalchemy import select

    engine, sf = await _make_isolated_db(tmp_path, "mfa_skip.db")
    try:
        async with sf() as db:
            db.add(
                User(
                    id="u-opt-mfa",
                    username="opt_admin",
                    hashed_password=hash_password("OptionalMfaPass123!"),
                    role="admin",
                    is_active=True,
                    mfa_enabled=False,
                    mfa_policy="optional",
                    must_change_password=False,
                )
            )
            await db.commit()

        async with _cookie_client(sf, monkeypatch) as client:
            login_res = await client.post(
                "/api/auth/login",
                data={"username": "opt_admin", "password": "OptionalMfaPass123!"},
            )
            assert login_res.status_code == 200
            assert "no-store" in login_res.headers.get("cache-control", "")
            login_body = login_res.json()
            assert login_body.get("mfa_setup_suggested") is True
            mfa_pending = login_body["mfa_token"]

            boot_res = await client.post("/api/auth/mfa/bootstrap", json={"token": mfa_pending})
            assert boot_res.status_code == 200
            assert boot_res.json().get("secret")
            async with sf() as db:
                row = (await db.execute(select(User).where(User.username == "opt_admin"))).scalar_one()
                assert row.mfa_enabled is False
                assert row.mfa_secret

            dismiss_res = await client.post("/api/auth/mfa/dismiss", json={"token": mfa_pending})
            assert dismiss_res.status_code == 200

            skip_res = await client.post("/api/auth/mfa/skip", json={"token": mfa_pending})
            assert skip_res.status_code == 200
            assert "no-store" in skip_res.headers.get("cache-control", "")
            set_cookies = skip_res.headers.get_list("set-cookie")
            access_set = next(c for c in set_cookies if c.startswith(f"{ACCESS_COOKIE_NAME}="))
            assert "HttpOnly" in access_set
            assert client.cookies.get(CSRF_COOKIE_NAME)

            me_res = await client.get("/api/auth/me")
            assert me_res.status_code == 200
            assert "no-store" in me_res.headers.get("cache-control", "")
            me_body = me_res.json()
            assert me_body["username"] == "opt_admin"
            assert me_body["mfa_enabled"] is False
            assert me_body["mfa_setup_dismissed"] is True

            layout_res = await client.get("/api/dashboard/layout")
            assert layout_res.status_code == 200

            async with sf() as db:
                row_after = (await db.execute(select(User).where(User.username == "opt_admin"))).scalar_one()
                assert row_after.mfa_enabled is False
                assert row_after.mfa_secret == ""

            replay_skip = await client.post("/api/auth/mfa/skip", json={"token": mfa_pending})
            assert replay_skip.status_code == 401
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_bootstrap_password_change_via_trusted_proxy_lan_and_https_origins(tmp_path: Path, monkeypatch):
    """
    EN: Verify initial forced password change succeeds when proxied behind Next.js/Nginx forwarding LAN/HTTPS
        origins (including IPv4-mapped IPv6 peers and X-Forwarded-Port), while rejecting spoofed external peers.
    JA: Next.js や Nginx などの信頼済みプロキシ経由（IPv4 射影 IPv6 および X-Forwarded-Port を含む）で
        初回強制パスワード変更が成功し、信頼外クライアントによるヘッダー偽装が拒否されることを検証する。
    """
    engine, sf = await _make_isolated_db(tmp_path, "bootstrap_proxy_csrf.db")
    try:
        async with sf() as db:
            db.add(
                User(
                    id="u-bootstrap-admin",
                    username="admin",
                    hashed_password=hash_password("InitialAdminPass123!"),
                    role="admin",
                    is_active=True,
                    must_change_password=True,
                    mfa_enabled=False,
                    mfa_policy="optional",
                )
            )
            await db.commit()

        lan_proxy_headers = {
            "Host": "localhost:11443",
            "X-Forwarded-For": "192.168.1.25",
            "X-Forwarded-Host": "192.168.1.10:3000",
            "Origin": "http://192.168.1.10:3000",
        }
        async with _cookie_client(sf, monkeypatch, client_addr=("127.0.0.1", 52010)) as client:
            login_res = await client.post(
                "/api/auth/login",
                data={"username": "admin", "password": "InitialAdminPass123!"},
                headers=lan_proxy_headers,
            )
            assert login_res.status_code == 200
            csrf_val = client.cookies.get(CSRF_COOKIE_NAME) or ""
            assert csrf_val

            change_res = await client.post(
                "/api/users/me/password",
                json={
                    "current_password": "InitialAdminPass123!",
                    "new_password": "RotatedAdminPass123!",
                },
                headers={**lan_proxy_headers, CSRF_HEADER_NAME: csrf_val},
            )
            assert change_res.status_code == 200

            me_res = await client.get("/api/auth/me", headers=lan_proxy_headers)
            assert me_res.status_code == 200
            assert me_res.json()["must_change_password"] is False

        async with _cookie_client(sf, monkeypatch, client_addr=("::ffff:127.0.0.1", 52011)) as mapped_client:
            login_res = await mapped_client.post(
                "/api/auth/login",
                data={"username": "admin", "password": "RotatedAdminPass123!"},
            )
            assert login_res.status_code == 200
            if "mfa_token" in login_res.json():
                skip_res = await mapped_client.post(
                    "/api/auth/mfa/skip",
                    json={"token": login_res.json()["mfa_token"]},
                )
                assert skip_res.status_code == 200
            csrf_val = mapped_client.cookies.get(CSRF_COOKIE_NAME) or ""
            assert csrf_val

            https_proxy_headers = {
                "Host": "localhost:11443",
                "X-Forwarded-For": "203.0.113.10",
                "X-Forwarded-Proto": "https",
                "X-Forwarded-Host": "panel.example.com",
                "Origin": "https://panel.example.com:443",
                CSRF_HEADER_NAME: csrf_val,
            }
            https_change = await mapped_client.post(
                "/api/users/me/password",
                json={
                    "current_password": "RotatedAdminPass123!",
                    "new_password": "RotatedAdminPass456!",
                },
                headers=https_proxy_headers,
            )
            assert https_change.status_code == 200

            split_port_headers = {
                "Host": "localhost:11443",
                "X-Forwarded-For": "192.168.1.25",
                "X-Forwarded-Host": "192.168.1.10",
                "X-Forwarded-Port": "3000",
                "Origin": "http://192.168.1.10:3000",
                CSRF_HEADER_NAME: csrf_val,
            }
            split_port_change = await mapped_client.post(
                "/api/users/me/password",
                json={
                    "current_password": "RotatedAdminPass456!",
                    "new_password": "RotatedAdminPass789!",
                },
                headers=split_port_headers,
            )
            assert split_port_change.status_code == 200

            evil_origin = await mapped_client.post(
                "/api/users/me/password",
                json={
                    "current_password": "RotatedAdminPass789!",
                    "new_password": "EvilChangePass123!",
                },
                headers={
                    "Host": "localhost:11443",
                    "X-Forwarded-For": "192.168.1.25",
                    "X-Forwarded-Host": "192.168.1.10:3000",
                    "Origin": "https://evil.example",
                    CSRF_HEADER_NAME: csrf_val,
                },
            )
            assert evil_origin.status_code == 403
            assert evil_origin.json() == {"detail": "i18n:auth.csrf_invalid"}

        async with _cookie_client(sf, monkeypatch, client_addr=("198.51.100.77", 52012)) as untrusted_client:
            login_res = await untrusted_client.post(
                "/api/auth/login",
                data={"username": "admin", "password": "RotatedAdminPass789!"},
            )
            assert login_res.status_code == 200
            if "mfa_token" in login_res.json():
                skip_res = await untrusted_client.post(
                    "/api/auth/mfa/skip",
                    json={"token": login_res.json()["mfa_token"]},
                )
                assert skip_res.status_code == 200
            csrf_val = untrusted_client.cookies.get(CSRF_COOKIE_NAME) or ""
            spoofed_res = await untrusted_client.post(
                "/api/users/me/password",
                json={
                    "current_password": "RotatedAdminPass789!",
                    "new_password": "SpoofedPass123!",
                },
                headers={
                    "Host": "localhost:11443",
                    "X-Forwarded-Host": "attacker.example",
                    "Origin": "http://attacker.example",
                    CSRF_HEADER_NAME: csrf_val,
                },
            )
            assert spoofed_res.status_code == 403
            assert spoofed_res.json() == {"detail": "i18n:auth.csrf_invalid"}
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_auth_me_heals_missing_csrf_cookie_for_forced_password_change(tmp_path: Path, monkeypatch):
    """
    EN: Verify GET /api/auth/me re-issues a missing st_csrf_token cookie for authenticated sessions so forced
        password rotation recovers without failing CSRF validation.
    JA: GET /api/auth/me が認証済みセッションで欠落した st_csrf_token Cookie を再発行し、
        強制パスワード変更が CSRF 検証失敗なく完了できることを検証する。
    """
    engine, sf = await _make_isolated_db(tmp_path, "auth_me_csrf_heal.db")
    try:
        async with sf() as db:
            db.add(
                User(
                    id="u-heal-admin",
                    username="admin",
                    hashed_password=hash_password("HealInitialPass123!"),
                    role="admin",
                    is_active=True,
                    must_change_password=True,
                    mfa_enabled=False,
                    mfa_policy="optional",
                )
            )
            await db.commit()

        async with _cookie_client(sf, monkeypatch) as client:
            login_res = await client.post(
                "/api/auth/login",
                data={"username": "admin", "password": "HealInitialPass123!"},
            )
            assert login_res.status_code == 200

            client.cookies.delete(CSRF_COOKIE_NAME)
            assert not client.cookies.get(CSRF_COOKIE_NAME)

            me_res = await client.get("/api/auth/me")
            assert me_res.status_code == 200
            healed_csrf = client.cookies.get(CSRF_COOKIE_NAME) or ""
            assert healed_csrf

            change_res = await client.post(
                "/api/users/me/password",
                json={
                    "current_password": "HealInitialPass123!",
                    "new_password": "HealRotatedPass123!",
                },
                headers={CSRF_HEADER_NAME: healed_csrf},
            )
            assert change_res.status_code == 200
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_uvicorn_outer_proxy_headers_forced_password_change_and_logout_behind_domain_proxy(
    tmp_path: Path, monkeypatch
):
    """
    EN: Verify forced password change and logout behind Next.js + HTTPS domain reverse proxy work even when
        Uvicorn wraps app with its default outer ProxyHeadersMiddleware, and also verify HTTPS scheme upgrade
        behind --no-proxy-headers while rejecting spoofed external callers and downgraded origins.
    JA: Next.js および HTTPS リバースプロキシ配下での強制パスワード変更とログアウトが、Uvicorn 外層
        ProxyHeadersMiddleware 有効時および --no-proxy-headers 時の両方で成功し、偽装送信元と
        HTTPS から HTTP へのオリジンダウングレードを 403 拒否することを検証する。
    """
    from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware as UvicornProxyHeadersMiddleware

    engine, sf = await _make_isolated_db(tmp_path, "uvicorn_outer_proxy_csrf.db")

    async def _test_get_db():
        async with sf() as session:
            yield session

    monkeypatch.setattr(db_mod, "get_db", _test_get_db)
    monkeypatch.setattr(db_mod, "AsyncSessionLocal", sf)
    app.dependency_overrides[get_db] = _test_get_db
    wrapped_app = UvicornProxyHeadersMiddleware(app, trusted_hosts="127.0.0.1")

    try:
        async with sf() as db:
            db.add(
                User(
                    id="u-domain-proxy-admin",
                    username="admin",
                    hashed_password=hash_password("InitialDomainPass123!"),
                    role="admin",
                    is_active=True,
                    must_change_password=True,
                    mfa_enabled=False,
                    mfa_policy="optional",
                )
            )
            await db.commit()

        domain_headers = {
            "Host": "localhost:11443",
            "X-Forwarded-For": "192.168.2.31",
            "X-Forwarded-Host": "test3.sectorsky.com",
            "X-Forwarded-Proto": "https",
            "Origin": "https://test3.sectorsky.com",
        }

        async with AsyncClient(
            transport=ASGITransport(app=wrapped_app, client=("127.0.0.1", 52100)),
            base_url="https://test",
        ) as wrapped_client:
            login_res = await wrapped_client.post(
                "/api/auth/login",
                data={"username": "admin", "password": "InitialDomainPass123!"},
                headers=domain_headers,
            )
            assert login_res.status_code == 200
            csrf_val = wrapped_client.cookies.get(CSRF_COOKIE_NAME) or ""
            assert csrf_val

            logout_res = await wrapped_client.post(
                "/api/auth/logout",
                headers={**domain_headers, CSRF_HEADER_NAME: csrf_val},
            )
            assert logout_res.status_code == 200
            assert not wrapped_client.cookies.get(ACCESS_COOKIE_NAME)
            me_after_logout = await wrapped_client.get("/api/auth/me", headers=domain_headers)
            assert me_after_logout.status_code == 401

            relogin_res = await wrapped_client.post(
                "/api/auth/login",
                data={"username": "admin", "password": "InitialDomainPass123!"},
                headers=domain_headers,
            )
            assert relogin_res.status_code == 200
            csrf_val = wrapped_client.cookies.get(CSRF_COOKIE_NAME) or ""
            assert csrf_val

            pw_res = await wrapped_client.post(
                "/api/users/me/password",
                json={
                    "current_password": "InitialDomainPass123!",
                    "new_password": "RotatedDomainPass123!",
                },
                headers={**domain_headers, CSRF_HEADER_NAME: csrf_val},
            )
            assert pw_res.status_code == 200

            me_res = await wrapped_client.get("/api/auth/me", headers=domain_headers)
            assert me_res.status_code == 200
            assert me_res.json()["must_change_password"] is False

        async with AsyncClient(
            transport=ASGITransport(app=wrapped_app, client=("192.168.2.31", 52101)),
            base_url="https://test",
        ) as external_client:
            ext_login = await external_client.post(
                "/api/auth/login",
                data={"username": "admin", "password": "RotatedDomainPass123!"},
            )
            assert ext_login.status_code == 200
            if "mfa_token" in ext_login.json():
                ext_skip = await external_client.post(
                    "/api/auth/mfa/skip",
                    json={"token": ext_login.json()["mfa_token"]},
                )
                assert ext_skip.status_code == 200
            ext_csrf = external_client.cookies.get(CSRF_COOKIE_NAME) or ""
            assert ext_csrf

            spoofed_headers = {
                "Host": "localhost:11443",
                "X-Forwarded-For": "10.0.0.5",
                "X-Forwarded-Host": "test3.sectorsky.com",
                "X-Forwarded-Proto": "https",
                "Origin": "https://test3.sectorsky.com",
                CSRF_HEADER_NAME: ext_csrf,
            }
            spoofed_pw = await external_client.post(
                "/api/users/me/password",
                json={
                    "current_password": "RotatedDomainPass123!",
                    "new_password": "SpoofedDomainPass123!",
                },
                headers=spoofed_headers,
            )
            assert spoofed_pw.status_code == 403
            assert spoofed_pw.json() == {"detail": "i18n:auth.csrf_invalid"}

            spoofed_logout = await external_client.post("/api/auth/logout", headers=spoofed_headers)
            assert spoofed_logout.status_code == 403
            assert spoofed_logout.json() == {"detail": "i18n:auth.csrf_invalid"}

        async with AsyncClient(
            transport=ASGITransport(app=app, client=("127.0.0.1", 52102)),
            base_url="http://test",
        ) as direct_proxy_client:
            login_http_proxy = await direct_proxy_client.post(
                "/api/auth/login",
                data={"username": "admin", "password": "RotatedDomainPass123!"},
            )
            assert login_http_proxy.status_code == 200
            if "mfa_token" in login_http_proxy.json():
                skip_http_proxy = await direct_proxy_client.post(
                    "/api/auth/mfa/skip",
                    json={"token": login_http_proxy.json()["mfa_token"]},
                )
                assert skip_http_proxy.status_code == 200
            direct_csrf = direct_proxy_client.cookies.get(CSRF_COOKIE_NAME) or ""
            assert direct_csrf

            downgraded_res = await direct_proxy_client.post(
                "/api/users/me/password",
                json={
                    "current_password": "RotatedDomainPass123!",
                    "new_password": "DowngradedPass123!",
                },
                headers={
                    "Host": "localhost:11443",
                    "X-Forwarded-For": "192.168.2.31",
                    "X-Forwarded-Host": "test3.sectorsky.com",
                    "X-Forwarded-Proto": "https",
                    "Origin": "http://test3.sectorsky.com",
                    CSRF_HEADER_NAME: direct_csrf,
                },
            )
            assert downgraded_res.status_code == 403
            assert downgraded_res.json() == {"detail": "i18n:auth.csrf_invalid"}

            upgraded_headers = {
                "Host": "localhost:11443",
                "X-Forwarded-For": "192.168.2.31",
                "X-Forwarded-Host": "test3.sectorsky.com",
                "X-Forwarded-Proto": "http",
                "Origin": "https://test3.sectorsky.com",
                CSRF_HEADER_NAME: direct_csrf,
            }
            upgraded_pw = await direct_proxy_client.post(
                "/api/users/me/password",
                json={
                    "current_password": "RotatedDomainPass123!",
                    "new_password": "FinalDomainPass123!",
                },
                headers=upgraded_headers,
            )
            assert upgraded_pw.status_code == 200

            upgraded_logout = await direct_proxy_client.post("/api/auth/logout", headers=upgraded_headers)
            assert upgraded_logout.status_code == 200
    finally:
        app.dependency_overrides.pop(get_db, None)
        await engine.dispose()
