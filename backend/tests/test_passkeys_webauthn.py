# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Integration and security tests for Passkeys / WebAuthn and the pure-Python CBOR codec.
JA: Passkeys / WebAuthn 認証および Pure Python CBOR コーデックの統合・セキュリティテスト。
"""

from __future__ import annotations

import hashlib
import json
from contextlib import asynccontextmanager
from pathlib import Path

import database as db_mod
import pytest
from core.config import settings
from core.csrf import ACCESS_COOKIE_NAME, CSRF_COOKIE_NAME, CSRF_HEADER_NAME
from core.rate_limiter import limiter
from core.security import hash_password
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, ed25519
from database import Base, get_db
from httpx import ASGITransport, AsyncClient
from main import app
from models import User
from services import cbor_minimal, webauthn_service
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


@pytest.fixture(autouse=True)
def _reset_transient_security_state():
    limiter.reset()
    webauthn_service.clear_all_challenges()
    yield
    limiter.reset()
    webauthn_service.clear_all_challenges()


async def _make_isolated_db(tmp_path: Path, name: str = "passkeys.db"):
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
        transport = ASGITransport(app=app, client=("127.0.0.1", 51001))
        async with AsyncClient(transport=transport, base_url="http://localhost") as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_db, None)


def _cose_es256_bytes(pub_key: ec.EllipticCurvePublicKey) -> bytes:
    nums = pub_key.public_numbers()
    cose_map = {
        1: 2,
        3: -7,
        -1: 1,
        -2: nums.x.to_bytes(32, "big"),
        -3: nums.y.to_bytes(32, "big"),
    }
    return cbor_minimal.dumps(cose_map)


def _cose_ed25519_bytes(pub_key: ed25519.Ed25519PublicKey) -> bytes:
    raw = pub_key.public_bytes_raw()
    cose_map = {
        1: 1,
        3: -8,
        -1: 6,
        -2: raw,
    }
    return cbor_minimal.dumps(cose_map)


def _build_attestation_payload(
    *,
    priv_key,
    rp_id: str,
    origin: str,
    challenge_b64: str,
    cred_id_raw: bytes,
    sign_count: int = 0,
    uv: bool = True,
) -> dict:
    if isinstance(priv_key, ec.EllipticCurvePrivateKey):
        cose_bytes = _cose_es256_bytes(priv_key.public_key())
    else:
        cose_bytes = _cose_ed25519_bytes(priv_key.public_key())

    flags = 0x01 | 0x40 | (0x04 if uv else 0x00)
    rp_hash = hashlib.sha256(rp_id.encode("utf-8")).digest()
    aaguid = b"\x00" * 16
    auth_data = (
        rp_hash
        + bytes([flags])
        + sign_count.to_bytes(4, "big")
        + aaguid
        + len(cred_id_raw).to_bytes(2, "big")
        + cred_id_raw
        + cose_bytes
    )
    att_obj = cbor_minimal.dumps({"fmt": "none", "attStmt": {}, "authData": auth_data})
    client_data = json.dumps(
        {
            "type": "webauthn.create",
            "challenge": challenge_b64,
            "origin": origin,
            "crossOrigin": False,
        }
    ).encode("utf-8")
    return {
        "id": webauthn_service.b64url_encode(cred_id_raw),
        "clientDataJSON": webauthn_service.b64url_encode(client_data),
        "attestationObject": webauthn_service.b64url_encode(att_obj),
        "transports": ["internal"],
    }


def _build_assertion_payload(
    *,
    priv_key,
    rp_id: str,
    origin: str,
    challenge_b64: str,
    cred_id_raw: bytes,
    sign_count: int,
    uv: bool = True,
) -> dict:
    flags = 0x01 | (0x04 if uv else 0x00)
    rp_hash = hashlib.sha256(rp_id.encode("utf-8")).digest()
    auth_data = rp_hash + bytes([flags]) + sign_count.to_bytes(4, "big")
    client_data = json.dumps(
        {
            "type": "webauthn.get",
            "challenge": challenge_b64,
            "origin": origin,
            "crossOrigin": False,
        }
    ).encode("utf-8")
    signed_data = auth_data + hashlib.sha256(client_data).digest()
    if isinstance(priv_key, ec.EllipticCurvePrivateKey):
        signature = priv_key.sign(signed_data, ec.ECDSA(hashes.SHA256()))
    else:
        signature = priv_key.sign(signed_data)

    cred_id = webauthn_service.b64url_encode(cred_id_raw)
    return {
        "id": cred_id,
        "rawId": cred_id,
        "clientDataJSON": webauthn_service.b64url_encode(client_data),
        "authenticatorData": webauthn_service.b64url_encode(auth_data),
        "signature": webauthn_service.b64url_encode(signature),
        "userHandle": None,
    }


def test_cbor_minimal_roundtrip_and_safety_limits():
    payload = {1: 2, 3: -7, -2: b"\x01\x02", "ok": [True, False, None, "hello"]}
    encoded = cbor_minimal.dumps(payload)
    assert cbor_minimal.loads(encoded) == payload

    with pytest.raises(cbor_minimal.CborDecodeError):
        cbor_minimal.loads(encoded + b"\x00")
    with pytest.raises(cbor_minimal.CborDecodeError):
        cbor_minimal.loads(b"\xbf\xff")
    with pytest.raises(cbor_minimal.CborDecodeError):
        deep = b"\x81" * 20 + b"\x00"
        cbor_minimal.loads(deep, max_depth=8)


@pytest.mark.asyncio
async def test_passkey_es256_eddsa_full_lifecycle_login_mfa_and_reauth(tmp_path: Path, monkeypatch):
    engine, session_factory = await _make_isolated_db(tmp_path)
    async with session_factory() as session:
        user = User(
            username="pk_user",
            hashed_password=hash_password("StrongPass123!"),
            role="admin",
            is_active=True,
            mfa_policy="required",
            mfa_enabled=False,
        )
        session.add(user)
        await session.commit()

    async with _cookie_client(session_factory, monkeypatch) as client:
        # Password login initially demands MFA setup until a passkey is enrolled.
        r_login = await client.post("/api/auth/login", data={"username": "pk_user", "password": "StrongPass123!"})
        assert r_login.status_code == 200
        assert r_login.json()["mfa_setup_required"] is True

        # Authenticate as pk_user directly via session cookie for enrollment test.
        from core.security import create_access_token
        from services import session_registry

        tok = create_access_token({"sub": "pk_user"})
        from core.security import decode_access_token

        claims = decode_access_token(tok)
        async with session_factory() as session:
            db_u = (await session.execute(__import__("sqlalchemy").select(User).where(User.username == "pk_user"))).scalar_one()
            await session_registry.register_session(session, db_u, claims["jti"])
            await session.commit()

        client.cookies.set(ACCESS_COOKIE_NAME, tok)
        client.cookies.set(CSRF_COOKIE_NAME, "csrf-pk-1")
        csrf_hdr = {CSRF_HEADER_NAME: "csrf-pk-1", "Origin": "http://localhost"}

        # Enroll ES256 credential.
        es_priv = ec.generate_private_key(ec.SECP256R1())
        es_cred_id = b"es256-cred-1"
        r_opts = await client.post("/api/security/passkeys/register/options", headers=csrf_hdr)
        assert r_opts.status_code == 200
        opts_data = r_opts.json()
        att = _build_attestation_payload(
            priv_key=es_priv,
            rp_id="localhost",
            origin="http://localhost",
            challenge_b64=opts_data["options"]["challenge"],
            cred_id_raw=es_cred_id,
            sign_count=1,
        )
        r_reg = await client.post(
            "/api/security/passkeys/register/verify",
            json={"challenge_id": opts_data["challenge_id"], "label": "MacBook Touch ID", **att},
            headers=csrf_hdr,
        )
        assert r_reg.status_code == 200
        es_pk_id = r_reg.json()["id"]
        assert r_reg.json()["cose_alg"] == -7

        # Enroll Ed25519 credential too.
        ed_priv = ed25519.Ed25519PrivateKey.generate()
        ed_cred_id = b"ed25519-cred-2"
        r_opts2 = await client.post("/api/security/passkeys/register/options", headers=csrf_hdr)
        opts_data2 = r_opts2.json()
        att2 = _build_attestation_payload(
            priv_key=ed_priv,
            rp_id="localhost",
            origin="http://localhost",
            challenge_b64=opts_data2["options"]["challenge"],
            cred_id_raw=ed_cred_id,
            sign_count=1,
        )
        r_reg2 = await client.post(
            "/api/security/passkeys/register/verify",
            json={"challenge_id": opts_data2["challenge_id"], "label": "YubiKey EdDSA", **att2},
            headers=csrf_hdr,
        )
        assert r_reg2.status_code == 200
        assert r_reg2.json()["cose_alg"] == -8

        # Rename passkey.
        r_ren = await client.patch(
            f"/api/security/passkeys/{es_pk_id}",
            json={"label": "Primary Touch ID"},
            headers=csrf_hdr,
        )
        assert r_ren.status_code == 200
        assert r_ren.json()["label"] == "Primary Touch ID"

        # Verify step-up reauth via passkey yields usable X-Reauth-Token.
        r_ro = await client.post("/api/security/passkeys/reauth/options", headers=csrf_hdr)
        assert r_ro.status_code == 200
        ro_data = r_ro.json()
        reauth_assert = _build_assertion_payload(
            priv_key=es_priv,
            rp_id="localhost",
            origin="http://localhost",
            challenge_b64=ro_data["options"]["challenge"],
            cred_id_raw=es_cred_id,
            sign_count=2,
        )
        r_rv = await client.post(
            "/api/security/passkeys/reauth/verify",
            json={"challenge_id": ro_data["challenge_id"], "credential": reauth_assert},
            headers=csrf_hdr,
        )
        assert r_rv.status_code == 200
        reauth_tok = r_rv.json()["reauth_token"]

        # Deleting without X-Reauth-Token is blocked; deleting one of two succeeds with X-Reauth-Token.
        r_del_no = await client.delete(f"/api/security/passkeys/{r_reg2.json()['id']}", headers=csrf_hdr)
        assert r_del_no.status_code == 403
        r_del_ok = await client.delete(
            f"/api/security/passkeys/{r_reg2.json()['id']}",
            headers={**csrf_hdr, "X-Reauth-Token": reauth_tok},
        )
        assert r_del_ok.status_code == 200

        # Deleting the final remaining passkey under required MFA without TOTP is blocked.
        r_del_last = await client.delete(
            f"/api/security/passkeys/{es_pk_id}",
            headers={**csrf_hdr, "X-Reauth-Token": reauth_tok},
        )
        assert r_del_last.status_code == 400
        assert r_del_last.json()["detail"] == "i18n:api.passkeys.cannot_delete_last_mfa"

        # Clear cookies and test 1-step Discoverable Passkey Login.
        client.cookies.clear()
        r_lo = await client.post("/api/auth/passkeys/login/options", headers={"Origin": "http://localhost"})
        assert r_lo.status_code == 200
        lo_data = r_lo.json()
        login_assert = _build_assertion_payload(
            priv_key=es_priv,
            rp_id="localhost",
            origin="http://localhost",
            challenge_b64=lo_data["options"]["challenge"],
            cred_id_raw=es_cred_id,
            sign_count=3,
        )
        r_lv = await client.post(
            "/api/auth/passkeys/login/verify",
            json={"challenge_id": lo_data["challenge_id"], "credential": login_assert},
            headers={"Origin": "http://localhost"},
        )
        assert r_lv.status_code == 200
        assert r_lv.json()["access_token"]
        assert ACCESS_COOKIE_NAME in client.cookies

        # Replay of consumed challenge must fail.
        r_replay = await client.post(
            "/api/auth/passkeys/login/verify",
            json={"challenge_id": lo_data["challenge_id"], "credential": login_assert},
            headers={"Origin": "http://localhost"},
        )
        assert r_replay.status_code == 401

        # Cloned signCount rollback (<= 3) must fail.
        r_lo2 = await client.post("/api/auth/passkeys/login/options", headers={"Origin": "http://localhost"})
        lo_data2 = r_lo2.json()
        clone_assert = _build_assertion_payload(
            priv_key=es_priv,
            rp_id="localhost",
            origin="http://localhost",
            challenge_b64=lo_data2["options"]["challenge"],
            cred_id_raw=es_cred_id,
            sign_count=2,
        )
        r_clone = await client.post(
            "/api/auth/passkeys/login/verify",
            json={"challenge_id": lo_data2["challenge_id"], "credential": clone_assert},
            headers={"Origin": "http://localhost"},
        )
        assert r_clone.status_code == 401
        assert r_clone.json()["detail"] == "i18n:api.passkeys.sign_count_invalid"

        # Password login followed by Passkey MFA second-factor challenge also succeeds.
        client.cookies.clear()
        r_pw = await client.post("/api/auth/login", data={"username": "pk_user", "password": "StrongPass123!"})
        assert r_pw.status_code == 200
        pw_json = r_pw.json()
        assert pw_json["mfa_required"] is True
        assert pw_json["has_passkeys"] is True
        mfa_tok = pw_json["mfa_token"]

        r_mo = await client.post(
            "/api/auth/passkeys/mfa/options",
            json={"token": mfa_tok},
            headers={"Origin": "http://localhost"},
        )
        assert r_mo.status_code == 200
        mo_data = r_mo.json()
        mfa_assert = _build_assertion_payload(
            priv_key=es_priv,
            rp_id="localhost",
            origin="http://localhost",
            challenge_b64=mo_data["options"]["challenge"],
            cred_id_raw=es_cred_id,
            sign_count=4,
        )
        r_mv = await client.post(
            "/api/auth/passkeys/mfa/verify",
            json={"token": mfa_tok, "challenge_id": mo_data["challenge_id"], "credential": mfa_assert},
            headers={"Origin": "http://localhost"},
        )
        assert r_mv.status_code == 200
        assert ACCESS_COOKIE_NAME in client.cookies

        # Verify WebAuthn admin RP settings endpoints enforce ReauthDep and persist overrides.
        r_ws_get = await client.get("/api/security/webauthn/settings")
        assert r_ws_get.status_code == 200
        assert r_ws_get.json()["effective_rp_id"] == "localhost"

        r_ws_no_reauth = await client.put(
            "/api/security/webauthn/settings",
            json={"rp_id": "panel.example.com", "rp_name": "SectorTail Panel", "origins": "https://panel.example.com", "require_uv": True},
            headers={"Origin": "http://localhost", CSRF_HEADER_NAME: client.cookies.get(CSRF_COOKIE_NAME, "")},
        )
        assert r_ws_no_reauth.status_code == 403

        from services import mfa_service

        admin_reauth, _ = mfa_service.create_reauth_token("pk_user")
        r_ws_put = await client.put(
            "/api/security/webauthn/settings",
            json={"rp_id": "panel.example.com", "rp_name": "SectorTail Panel", "origins": "https://panel.example.com", "require_uv": True},
            headers={
                "Origin": "http://localhost",
                CSRF_HEADER_NAME: client.cookies.get(CSRF_COOKIE_NAME, ""),
                "X-Reauth-Token": admin_reauth,
            },
        )
        assert r_ws_put.status_code == 200
        assert r_ws_put.json()["rp_id"] == "panel.example.com"
        assert r_ws_put.json()["effective_origins"] == ["https://panel.example.com"]

        r_ws_mismatch = await client.put(
            "/api/security/webauthn/settings",
            json={"rp_id": "a.example.com", "rp_name": "Bad", "origins": "https://b.example.com", "require_uv": True},
            headers={
                "Origin": "http://localhost",
                CSRF_HEADER_NAME: client.cookies.get(CSRF_COOKIE_NAME, ""),
                "X-Reauth-Token": admin_reauth,
            },
        )
        assert r_ws_mismatch.status_code == 400
        assert r_ws_mismatch.json()["detail"] == "i18n:api.passkeys.insecure_origin"

    await engine.dispose()


@pytest.mark.asyncio
async def test_passkey_security_boundaries_origin_and_must_change_password(tmp_path: Path, monkeypatch):
    engine, session_factory = await _make_isolated_db(tmp_path, "passkey_guards.db")
    async with session_factory() as session:
        u = User(
            username="rotate_user",
            hashed_password=hash_password("TempPass123!"),
            role="admin",
            is_active=True,
            must_change_password=True,
        )
        session.add(u)
        await session.commit()

    from core.security import create_access_token, decode_access_token
    from services import session_registry

    tok = create_access_token({"sub": "rotate_user"})
    claims = decode_access_token(tok)
    async with session_factory() as session:
        db_u = (await session.execute(__import__("sqlalchemy").select(User).where(User.username == "rotate_user"))).scalar_one()
        await session_registry.register_session(session, db_u, claims["jti"])
        await session.commit()

    async with _cookie_client(session_factory, monkeypatch) as client:
        client.cookies.set(ACCESS_COOKIE_NAME, tok)
        client.cookies.set(CSRF_COOKIE_NAME, "csrf-rot")
        # must_change_password blocks registration options at 403.
        r_block = await client.post(
            "/api/security/passkeys/register/options",
            headers={CSRF_HEADER_NAME: "csrf-rot", "Origin": "http://localhost"},
        )
        assert r_block.status_code == 403

    # Clear must_change_password and verify origin mismatch + insecure HTTP rejection when APP_DEBUG=False.
    async with session_factory() as session:
        db_u = (await session.execute(__import__("sqlalchemy").select(User).where(User.username == "rotate_user"))).scalar_one()
        db_u.must_change_password = False
        await session.commit()

    monkeypatch.setattr(settings, "APP_DEBUG", False)
    transport_ext = ASGITransport(app=app, client=("127.0.0.1", 51002))

    async def _test_get_db():
        async with session_factory() as session:
            yield session

    monkeypatch.setattr(db_mod, "get_db", _test_get_db)
    app.dependency_overrides[get_db] = _test_get_db
    try:
        async with AsyncClient(transport=transport_ext, base_url="http://192.168.1.50:3000") as lan_client:
            lan_client.cookies.set(ACCESS_COOKIE_NAME, tok)
            lan_client.cookies.set(CSRF_COOKIE_NAME, "csrf-rot")
            r_insec = await lan_client.post(
                "/api/security/passkeys/register/options",
                headers={CSRF_HEADER_NAME: "csrf-rot", "Origin": "http://192.168.1.50:3000"},
            )
            assert r_insec.status_code == 400
            assert r_insec.json()["detail"] == "i18n:api.passkeys.insecure_origin"

        async with _cookie_client(session_factory, monkeypatch) as ok_client:
            ok_client.cookies.set(ACCESS_COOKIE_NAME, tok)
            ok_client.cookies.set(CSRF_COOKIE_NAME, "csrf-rot")
            es_priv = ec.generate_private_key(ec.SECP256R1())
            r_opts = await ok_client.post(
                "/api/security/passkeys/register/options",
                headers={CSRF_HEADER_NAME: "csrf-rot", "Origin": "http://localhost"},
            )
            assert r_opts.status_code == 200
            opts = r_opts.json()
            bad_att = _build_attestation_payload(
                priv_key=es_priv,
                rp_id="localhost",
                origin="https://evil.example.com",
                challenge_b64=opts["options"]["challenge"],
                cred_id_raw=b"evil-cred",
            )
            r_bad_org = await ok_client.post(
                "/api/security/passkeys/register/verify",
                json={"challenge_id": opts["challenge_id"], "label": "Evil", **bad_att},
                headers={CSRF_HEADER_NAME: "csrf-rot", "Origin": "http://localhost"},
            )
            assert r_bad_org.status_code == 400
            assert r_bad_org.json()["detail"] == "i18n:api.passkeys.origin_mismatch"
    finally:
        app.dependency_overrides.pop(get_db, None)

    await engine.dispose()
