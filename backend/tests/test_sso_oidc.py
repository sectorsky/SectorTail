# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Integration and security tests for user-login OIDC/OAuth2 SSO, PKCE, JWKS verification,
    explicit linking isolation, JIT provisioning, and cloud backup OAuth non-interference.
JA: ユーザーログイン用 OIDC/OAuth2 SSO・PKCE・JWKS 署名検証・明示連携分離・JIT プロビジョニング、
    およびクラウドバックアップ OAuth 非干渉の統合・セキュリティテスト。
"""

from __future__ import annotations

import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import database as db_mod
import httpx
import pytest
from core.csrf import ACCESS_COOKIE_NAME, CSRF_COOKIE_NAME, CSRF_HEADER_NAME
from core.rate_limiter import limiter
from core.security import create_access_token, decode_access_token, hash_password
from cryptography.hazmat.primitives.asymmetric import rsa
from database import Base, get_db
from httpx import ASGITransport, AsyncClient
from joserfc import jwk, jwt
from main import app
from models import OAuthClientSecret, Role, SsoProvider, User
from services import mfa_service, oauth_client_store, session_registry, sso_service
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


@pytest.fixture(autouse=True)
def _reset_sso_state():
    limiter.reset()
    sso_service.clear_all_states()
    yield
    limiter.reset()
    sso_service.clear_all_states()


async def _make_isolated_db(tmp_path: Path, name: str = "sso.db"):
    db_path = tmp_path / name
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    return engine, async_sessionmaker(engine, expire_on_commit=False)


@asynccontextmanager
async def _cookie_client(session_factory, monkeypatch):
    async def _test_get_db():
        async with session_factory() as session:
            yield session

    monkeypatch.setattr(db_mod, "get_db", _test_get_db)
    monkeypatch.setattr(db_mod, "AsyncSessionLocal", session_factory)
    app.dependency_overrides[get_db] = _test_get_db
    try:
        transport = ASGITransport(app=app, client=("127.0.0.1", 51003))
        async with AsyncClient(transport=transport, base_url="http://localhost") as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_db, None)


def _generate_idp_rsa_key():
    priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    rsa_jwk = jwk.RSAKey.import_key(priv, parameters={"kid": "idp-key-1", "use": "sig", "alg": "RS256"})
    pub_jwks = {"keys": [rsa_jwk.as_dict(private=False)]}
    return rsa_jwk, pub_jwks


@pytest.mark.asyncio
async def test_sso_ssrf_and_admin_crud_isolated_from_backup_oauth(tmp_path: Path, monkeypatch):
    engine, session_factory = await _make_isolated_db(tmp_path, "sso_admin.db")
    async with session_factory() as session:
        admin = User(
            username="sso_admin",
            hashed_password=hash_password("AdminPass123!"),
            role="admin",
            is_active=True,
        )
        session.add(admin)
        await oauth_client_store.upsert_client(session, "google_drive", "backup-drive-id", "backup-drive-secret")
        await session.commit()

    # SSRF validation blocks metadata & private IPs unless opt-in is explicitly set.
    with pytest.raises(ValueError, match="forbidden_idp_host"):
        await sso_service.validate_idp_url("https://169.254.169.254/latest", allow_private_hosts=True, resolve_dns=False)
    with pytest.raises(ValueError, match="forbidden_idp_host"):
        await sso_service.validate_idp_url("https://10.0.0.5/oidc", allow_private_hosts=False, resolve_dns=False)
    ok_lan = await sso_service.validate_idp_url("https://10.0.0.5/oidc", allow_private_hosts=True, resolve_dns=False)
    assert ok_lan == "https://10.0.0.5/oidc"

    tok = create_access_token({"sub": "sso_admin"})
    jti = decode_access_token(tok)["jti"]
    async with session_factory() as session:
        db_admin = (await session.execute(select(User).where(User.username == "sso_admin"))).scalar_one()
        await session_registry.register_session(session, db_admin, jti)
        await session.commit()

    async with _cookie_client(session_factory, monkeypatch) as client:
        client.cookies.set(ACCESS_COOKIE_NAME, tok)
        client.cookies.set(CSRF_COOKIE_NAME, "csrf-sso-1")
        reauth_tok, _ = mfa_service.create_reauth_token("sso_admin")
        headers = {CSRF_HEADER_NAME: "csrf-sso-1", "Origin": "http://localhost", "X-Reauth-Token": reauth_tok}

        # Mock DNS check on external IdP hostname inside unit test.
        monkeypatch.setattr(sso_service, "resolve_host_ips", lambda host: _async_list(["93.184.216.34"]))

        r_create = await client.post(
            "/api/admin/sso/providers",
            json={
                "slug": "corp-oidc",
                "display_name": "Corp IdP",
                "preset": "oidc",
                "enabled": True,
                "issuer_url": "https://idp.example.com",
                "authorization_endpoint": "https://idp.example.com/auth",
                "token_endpoint": "https://idp.example.com/token",
                "userinfo_endpoint": "https://idp.example.com/userinfo",
                "jwks_uri": "https://idp.example.com/jwks",
                "client_id": "sectortail-client",
                "client_secret": "super-secret-value",
            },
            headers=headers,
        )
        assert r_create.status_code == 201
        created = r_create.json()
        assert created["has_client_secret"] is True
        assert "super-secret-value" not in r_create.text

        # Public listing never leaks secrets.
        r_pub = await client.get("/api/auth/sso/providers")
        assert r_pub.status_code == 200
        assert r_pub.json() == [{"slug": "corp-oidc", "display_name": "Corp IdP", "preset": "oidc"}]

        # Backup OAuth store remains completely untouched.
        async with session_factory() as session:
            backup_rows = (await session.execute(select(OAuthClientSecret))).scalars().all()
            assert len(backup_rows) == 1
            assert backup_rows[0].provider == "google_drive"
            assert await oauth_client_store.get_secret(session, "google_drive", "backup-drive-id") == "backup-drive-secret"

    await engine.dispose()


async def _async_list(items: list[str]) -> list[str]:
    return items


@pytest.mark.asyncio
async def test_sso_oidc_pkce_nonce_no_email_automerge_jit_and_mfa(tmp_path: Path, monkeypatch):
    engine, session_factory = await _make_isolated_db(tmp_path, "sso_flow.db")
    rsa_jwk, pub_jwks = _generate_idp_rsa_key()

    async with session_factory() as session:
        viewer_role = Role(name="viewer", description="Viewer role", is_system_role=True)
        existing_user = User(
            username="alice",
            hashed_password=hash_password("AlicePass123!"),
            role="user",
            is_active=True,
            mfa_enabled=True,
            mfa_secret="dummy-encrypted",
            mfa_policy="required",
        )
        prov = SsoProvider(
            slug="idp-one",
            display_name="IdP One",
            preset="oidc",
            enabled=True,
            issuer_url="https://idp.example.com",
            authorization_endpoint="https://idp.example.com/auth",
            token_endpoint="https://idp.example.com/token",
            userinfo_endpoint="https://idp.example.com/userinfo",
            jwks_uri="https://idp.example.com/jwks",
            client_id="client-123",
            client_secret_encrypted="",
            scopes="openid profile email",
            pkce_required=True,
            jit_enabled=False,
            jit_default_role="viewer",
            trust_idp_mfa=False,
        )
        session.add_all([viewer_role, existing_user, prov])
        await session.commit()

    monkeypatch.setattr(sso_service, "resolve_host_ips", lambda host: _async_list(["93.184.216.34"]))

    next_nonce_holder: dict[str, Any] = {"nonce": "", "sub": "sub-alice-001", "email": "alice@example.com"}

    class _MockAsyncClient:
        def __init__(self, **_kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def get(self, url: str, **_kwargs):
            if url.endswith("/jwks"):
                return httpx.Response(200, json=pub_jwks)
            if url.endswith("/userinfo"):
                return httpx.Response(200, json={"sub": next_nonce_holder["sub"], "email": next_nonce_holder["email"]})
            return httpx.Response(404)

        async def post(self, url: str, data: dict[str, str] | None = None, **_kwargs):
            # Verify PKCE code_verifier was sent cleanly.
            assert data is not None and len(data.get("code_verifier", "")) >= 16
            now = int(time.time())
            id_token = jwt.encode(
                {"alg": "RS256", "kid": "idp-key-1"},
                {
                    "iss": "https://idp.example.com",
                    "aud": "client-123",
                    "sub": next_nonce_holder["sub"],
                    "email": next_nonce_holder["email"],
                    "preferred_username": "alice_sso",
                    "nonce": next_nonce_holder["nonce"],
                    "iat": now,
                    "exp": now + 300,
                },
                rsa_jwk,
            )
            return httpx.Response(200, json={"access_token": "acc-tok", "id_token": id_token})

    def _mock_factory(**kwargs):
        return _MockAsyncClient(**kwargs)

    orig_exchange = sso_service.exchange_code_for_identity

    async def _wrapped_exchange(provider, code, state_record, **kwargs):
        kwargs["client_factory"] = _mock_factory
        return await orig_exchange(provider, code, state_record, **kwargs)

    monkeypatch.setattr(sso_service, "exchange_code_for_identity", _wrapped_exchange)

    async with _cookie_client(session_factory, monkeypatch) as client:
        # 1. Start SSO login with matching email "alice@example.com" when unlinked and JIT=False -> MUST NOT auto-merge!
        r_auth = await client.post(
            "/api/auth/sso/idp-one/authorize",
            json={"redirect_uri": "http://localhost/auth/sso/callback", "mode": "login"},
            headers={"Origin": "http://localhost"},
        )
        assert r_auth.status_code == 200
        state_val = r_auth.json()["state"]
        # Capture nonce from URL query for valid IdP ID token issuance.
        from urllib.parse import parse_qs, urlsplit

        qs = parse_qs(urlsplit(r_auth.json()["authorize_url"]).query)
        assert qs["code_challenge_method"] == ["S256"]
        next_nonce_holder["nonce"] = qs["nonce"][0]

        r_unlinked = await client.post(
            "/api/auth/sso/exchange",
            json={"code": "auth-code-1", "state": state_val},
            headers={"Origin": "http://localhost"},
        )
        assert r_unlinked.status_code == 403
        assert r_unlinked.json()["detail"] == "i18n:api.sso.account_not_linked"

        # State replay must fail.
        r_replay = await client.post(
            "/api/auth/sso/exchange",
            json={"code": "auth-code-1", "state": state_val},
            headers={"Origin": "http://localhost"},
        )
        assert r_replay.status_code == 400

        # Nonce mismatch must be rejected as 401.
        r_auth_n = await client.post(
            "/api/auth/sso/idp-one/authorize",
            json={"redirect_uri": "http://localhost/auth/sso/callback", "mode": "login"},
            headers={"Origin": "http://localhost"},
        )
        next_nonce_holder["nonce"] = "wrong-nonce-value"
        r_bad_nonce = await client.post(
            "/api/auth/sso/exchange",
            json={"code": "code-bad-nonce", "state": r_auth_n.json()["state"]},
            headers={"Origin": "http://localhost"},
        )
        assert r_bad_nonce.status_code == 401

        # Explicitly link alice via authenticated session.
        alice_tok = create_access_token({"sub": "alice"})
        alice_jti = decode_access_token(alice_tok)["jti"]
        async with session_factory() as session:
            db_alice = (await session.execute(select(User).where(User.username == "alice"))).scalar_one()
            await session_registry.register_session(session, db_alice, alice_jti)
            await session.commit()

        client.cookies.set(ACCESS_COOKIE_NAME, alice_tok)
        client.cookies.set(CSRF_COOKIE_NAME, "csrf-alice")
        csrf_hdr = {CSRF_HEADER_NAME: "csrf-alice", "Origin": "http://localhost"}

        r_link_auth = await client.post(
            "/api/auth/sso/idp-one/authorize",
            json={"redirect_uri": "http://localhost/auth/sso/callback", "mode": "link"},
            headers=csrf_hdr,
        )
        assert r_link_auth.status_code == 200
        next_nonce_holder["nonce"] = parse_qs(urlsplit(r_link_auth.json()["authorize_url"]).query)["nonce"][0]

        r_link_ex = await client.post(
            "/api/auth/sso/exchange",
            json={"code": "link-code", "state": r_link_auth.json()["state"]},
            headers=csrf_hdr,
        )
        assert r_link_ex.status_code == 200
        assert r_link_ex.json()["linked"] is True

        # SSO login now finds alice, respects local MFA (trust_idp_mfa=False), and returns mfa_required.
        client.cookies.clear()
        r_sso_login = await client.post(
            "/api/auth/sso/idp-one/authorize",
            json={"redirect_uri": "http://localhost/auth/sso/callback", "mode": "login"},
            headers={"Origin": "http://localhost"},
        )
        next_nonce_holder["nonce"] = parse_qs(urlsplit(r_sso_login.json()["authorize_url"]).query)["nonce"][0]
        r_sso_ex = await client.post(
            "/api/auth/sso/exchange",
            json={"code": "login-code", "state": r_sso_login.json()["state"]},
            headers={"Origin": "http://localhost"},
        )
        assert r_sso_ex.status_code == 200
        assert r_sso_ex.json()["mfa_required"] is True

        # Enable trust_idp_mfa and JIT provisioning for a brand new subject -> direct login!
        async with session_factory() as session:
            prov_db = (await session.execute(select(SsoProvider).where(SsoProvider.slug == "idp-one"))).scalar_one()
            prov_db.trust_idp_mfa = True
            prov_db.jit_enabled = True
            await session.commit()

        next_nonce_holder["sub"] = "sub-bob-999"
        next_nonce_holder["email"] = "bob@example.com"
        r_jit_auth = await client.post(
            "/api/auth/sso/idp-one/authorize",
            json={"redirect_uri": "http://localhost/auth/sso/callback", "mode": "login"},
            headers={"Origin": "http://localhost"},
        )
        next_nonce_holder["nonce"] = parse_qs(urlsplit(r_jit_auth.json()["authorize_url"]).query)["nonce"][0]
        r_jit_ex = await client.post(
            "/api/auth/sso/exchange",
            json={"code": "jit-code", "state": r_jit_auth.json()["state"]},
            headers={"Origin": "http://localhost"},
        )
        assert r_jit_ex.status_code == 200
        assert r_jit_ex.json()["access_token"]
        assert ACCESS_COOKIE_NAME in client.cookies

        # JIT with jit_require_approval=True creates disabled account and blocks immediate login with 403.
        client.cookies.clear()
        async with session_factory() as session:
            prov_db = (await session.execute(select(SsoProvider).where(SsoProvider.slug == "idp-one"))).scalar_one()
            prov_db.jit_require_approval = True
            await session.commit()

        next_nonce_holder["sub"] = "sub-carol-888"
        next_nonce_holder["email"] = "carol@example.com"
        r_pend_auth = await client.post(
            "/api/auth/sso/idp-one/authorize",
            json={"redirect_uri": "http://localhost/auth/sso/callback", "mode": "login"},
            headers={"Origin": "http://localhost"},
        )
        next_nonce_holder["nonce"] = parse_qs(urlsplit(r_pend_auth.json()["authorize_url"]).query)["nonce"][0]
        r_pend_ex = await client.post(
            "/api/auth/sso/exchange",
            json={"code": "pend-code", "state": r_pend_auth.json()["state"]},
            headers={"Origin": "http://localhost"},
        )
        assert r_pend_ex.status_code == 403
        assert r_pend_ex.json()["detail"] == "i18n:api.sso.pending_approval"

        # Redirect URI carrying query params must be rejected.
        r_bad_redir = await client.post(
            "/api/auth/sso/idp-one/authorize",
            json={"redirect_uri": "http://localhost/auth/sso/callback?evil=1", "mode": "login"},
            headers={"Origin": "http://localhost"},
        )
        assert r_bad_redir.status_code == 400

        # Disabled provider with an existing link still appears in /api/security/sso/links so user can unlink it.
        client.cookies.set(ACCESS_COOKIE_NAME, alice_tok)
        client.cookies.set(CSRF_COOKIE_NAME, "csrf-alice")
        async with session_factory() as session:
            prov_db = (await session.execute(select(SsoProvider).where(SsoProvider.slug == "idp-one"))).scalar_one()
            prov_db.enabled = False
            await session.commit()

        r_my_links = await client.get("/api/security/sso/links")
        assert r_my_links.status_code == 200
        links_list = r_my_links.json()["links"]
        assert len(links_list) == 1
        assert any(p["slug"] == "idp-one" and p["linked"] is True for p in r_my_links.json()["providers"])
        link_id = links_list[0]["id"]

        r_unlink_no_reauth = await client.delete(f"/api/security/sso/links/{link_id}", headers=csrf_hdr)
        assert r_unlink_no_reauth.status_code == 403
        alice_reauth, _ = mfa_service.create_reauth_token("alice")
        r_unlink_ok = await client.delete(
            f"/api/security/sso/links/{link_id}",
            headers={**csrf_hdr, "X-Reauth-Token": alice_reauth},
        )
        assert r_unlink_ok.status_code == 200

    await engine.dispose()


@pytest.mark.asyncio
async def test_sso_github_preset_userinfo_exchange(tmp_path: Path, monkeypatch):
    engine, session_factory = await _make_isolated_db(tmp_path, "sso_github.db")
    async with session_factory() as session:
        gh_prov = SsoProvider(
            slug="gh",
            display_name="GitHub",
            preset="github",
            enabled=True,
            issuer_url="https://github.com",
            authorization_endpoint="https://github.com/login/oauth/authorize",
            token_endpoint="https://github.com/login/oauth/access_token",
            userinfo_endpoint="https://api.github.com/user",
            jwks_uri="",
            client_id="gh-client-id",
            client_secret_encrypted="",
            scopes="read:user user:email",
            pkce_required=True,
            jit_enabled=True,
            trust_idp_mfa=True,
        )
        session.add(gh_prov)
        await session.commit()

    monkeypatch.setattr(sso_service, "resolve_host_ips", lambda host: _async_list(["140.82.121.6"]))

    class _MockGhClient:
        def __init__(self, **_kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def post(self, _url: str, **_kwargs):
            return httpx.Response(200, json={"access_token": "gh-acc-tok", "token_type": "bearer"})

        async def get(self, _url: str, **_kwargs):
            return httpx.Response(200, json={"id": 424242, "login": "octocat", "name": "Octo Cat"})

    orig_exchange = sso_service.exchange_code_for_identity

    async def _wrapped(provider, code, state_record, **kwargs):
        kwargs["client_factory"] = lambda **kw: _MockGhClient(**kw)
        return await orig_exchange(provider, code, state_record, **kwargs)

    monkeypatch.setattr(sso_service, "exchange_code_for_identity", _wrapped)

    async with _cookie_client(session_factory, monkeypatch) as client:
        r_auth = await client.post(
            "/api/auth/sso/gh/authorize",
            json={"redirect_uri": "http://localhost/auth/sso/callback", "mode": "login"},
            headers={"Origin": "http://localhost"},
        )
        assert r_auth.status_code == 200
        r_ex = await client.post(
            "/api/auth/sso/exchange",
            json={"code": "gh-code-1", "state": r_auth.json()["state"]},
            headers={"Origin": "http://localhost"},
        )
        assert r_ex.status_code == 200
        assert r_ex.json()["access_token"]
        assert ACCESS_COOKIE_NAME in client.cookies

    await engine.dispose()
