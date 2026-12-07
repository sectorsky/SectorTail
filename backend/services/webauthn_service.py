# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Pure-Python WebAuthn / Passkeys registration and assertion verification service built on cryptography.
JA: cryptography を基盤とし Pure Python で動作する WebAuthn / Passkeys 登録・認証検証サービス。
"""

from __future__ import annotations

import base64
import hashlib
import json
import secrets
import time
import uuid
from dataclasses import dataclass
from typing import Any, Optional
from urllib.parse import urlsplit

from core.config import settings
from core.csrf import is_allowed_origin, is_trusted_proxy_request
from core.logging import get_logger
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, padding, rsa
from fastapi import Request
from models import AppSetting
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from services import cbor_minimal

logger = get_logger(__name__)

# EN: Supported COSE signature algorithms for Passkeys (ES256, EdDSA, RS256).
# JA: パスキーでサポートする COSE 署名アルゴリズム（ES256、EdDSA、RS256）。
SUPPORTED_COSE_ALGS: tuple[int, ...] = (-7, -8, -257)

CHALLENGE_TTL_SECONDS = 300
_MAX_CHALLENGES = 2000
_CHALLENGES: dict[str, dict[str, Any]] = {}

_LOCAL_DEV_HOSTS = frozenset({"localhost", "127.0.0.1", "[::1]"})

WEBAUTHN_RP_ID_KEY = "webauthn_rp_id"
WEBAUTHN_RP_NAME_KEY = "webauthn_rp_name"
WEBAUTHN_ORIGINS_KEY = "webauthn_origins"
WEBAUTHN_REQUIRE_UV_KEY = "webauthn_require_uv"


@dataclass(frozen=True)
class WebAuthnRuntimeConfig:
    """
    EN: Effective Relying Party identity and origin policy resolved for the incoming request.
    JA: リクエストごとに解決された実効 Relying Party 識別情報および許可オリジンポリシー。
    """

    rp_id: str
    rp_name: str
    allowed_origins: tuple[str, ...]
    require_uv: bool


@dataclass(frozen=True)
class VerifiedRegistration:
    """
    EN: Cryptographically verified WebAuthn credential attributes ready for persistent storage.
    JA: 暗号検証が完了しデータベース保存可能な状態の WebAuthn クレデンシャル属性。
    """

    credential_id: str
    public_key_cose: str
    cose_alg: int
    sign_count: int
    aaguid: str
    backup_eligible: bool
    backup_state: bool
    transports: list[str]


@dataclass(frozen=True)
class VerifiedAssertion:
    """
    EN: Cryptographically verified WebAuthn assertion result carrying updated signature counter.
    JA: 暗号検証が完了した WebAuthn アサーション結果および更新後の署名カウンター値。
    """

    credential_id: str
    new_sign_count: int
    backup_state: bool
    user_verified: bool


def b64url_encode(raw: bytes) -> str:
    """
    EN: Encode raw bytes to unpadded Base64URL string per WebAuthn specification.
    JA: WebAuthn 仕様に従いバイト列をパディング無しの Base64URL 文字列へエンコードする。
    """
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def b64url_decode(raw: str) -> bytes:
    """
    EN: Decode padded or unpadded Base64URL string into raw bytes, raising ValueError on malformed input.
    JA: パディング有無を問わず Base64URL 文字列をバイト列へ復号し、不正形式時は ValueError を送出する。
    """
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("Empty Base64URL payload")
    cleaned = raw.strip()
    pad_len = (-len(cleaned)) % 4
    try:
        return base64.urlsafe_b64decode(cleaned + ("=" * pad_len))
    except Exception as exc:  # noqa: BLE001
        raise ValueError("Malformed Base64URL payload") from exc


def normalize_origin(raw_origin: str) -> Optional[str]:
    """
    EN: Normalize an HTTP(S) origin string to lowercase scheme://netloc or return None if invalid.
    JA: HTTP(S) オリジン文字列を小文字の scheme://netloc 形式へ正規化し、不正な場合は None を返す。
    """
    cleaned = (raw_origin or "").strip().rstrip("/")
    if not cleaned:
        return None
    try:
        parsed = urlsplit(cleaned)
    except ValueError:
        return None
    scheme = parsed.scheme.lower()
    netloc = parsed.netloc.lower()
    if scheme not in {"http", "https"} or not netloc or parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
        return None
    return f"{scheme}://{netloc}"


def _is_secure_webauthn_origin(origin: str) -> bool:
    """
    EN: Enforce WebAuthn secure-context rules (HTTPS or loopback, or explicit debug mode).
    JA: WebAuthn セキュアコンテキスト要件（HTTPS またはループバック、あるいはデバッグモード）を検証する。
    """
    parsed = urlsplit(origin)
    scheme = parsed.scheme.lower()
    host = (parsed.hostname or "").lower()
    if not host:
        return False
    if scheme == "https":
        return True
    if host in {"localhost", "127.0.0.1", "::1"} or host.endswith(".localhost"):
        return True
    return bool(settings.APP_DEBUG)


def _host_matches_rp_id(hostname: str, rp_id: str) -> bool:
    """
    EN: Check whether origin hostname equals rp_id or is a valid subdomain of rp_id.
    JA: オリジンのホスト名が rp_id と一致またはその有効なサブドメインであるか判定する。
    """
    h = (hostname or "").strip(".").lower()
    r = (rp_id or "").strip(".").lower()
    if not h or not r:
        return False
    return h == r or h.endswith(f".{r}")


def _derive_request_origin(request: Request) -> str:
    """
    EN: Derive the canonical request origin respecting trusted reverse proxy headers and CSRF origin checks.
    JA: 信頼済みリバースプロキシヘッダーとオリジン許可判定に基づき、リクエストの正規オリジンを導出する。
    """
    header_origin = request.headers.get("origin") or ""
    norm_header = normalize_origin(header_origin)
    if norm_header and is_allowed_origin(norm_header, request):
        return norm_header

    if is_trusted_proxy_request(request):
        fwd_host = request.headers.get("x-forwarded-host", "").split(",")[0].strip().lower()
        fwd_proto = request.headers.get("x-forwarded-proto", "").split(",")[0].strip().lower()
        fwd_port = request.headers.get("x-forwarded-port", "").split(",")[0].strip()
        if fwd_host:
            eff_scheme = fwd_proto if fwd_proto in {"http", "https"} else (
                "https" if request.url.scheme.lower() == "https" else "http"
            )
            if fwd_port.isdigit() and ":" not in fwd_host:
                with_port = normalize_origin(f"{eff_scheme}://{fwd_host}:{fwd_port}")
                if with_port:
                    return with_port
            candidate = normalize_origin(f"{eff_scheme}://{fwd_host}")
            if candidate:
                return candidate

    scheme = "https" if (request.url.scheme == "https" or bool(settings.SSL_CERTFILE)) else "http"
    host = (request.headers.get("host") or request.url.netloc or "localhost").strip().lower()
    return normalize_origin(f"{scheme}://{host}") or "http://localhost"


async def get_webauthn_config(db: AsyncSession, request: Request) -> WebAuthnRuntimeConfig:
    """
    EN: Resolve effective RP ID, RP display name, allowed origins, and UV policy from DB and env settings.
    JA: DB 設定と環境変数・リクエスト情報から実効 RP ID・表示名・許可オリジン・UV 要件を解決する。
    """
    keys = (WEBAUTHN_RP_ID_KEY, WEBAUTHN_RP_NAME_KEY, WEBAUTHN_ORIGINS_KEY, WEBAUTHN_REQUIRE_UV_KEY)
    rows = (await db.execute(select(AppSetting).where(AppSetting.key.in_(keys)))).scalars().all()
    db_map = {r.key: (r.value or "").strip() for r in rows}

    rp_name = db_map.get(WEBAUTHN_RP_NAME_KEY) or settings.WEBAUTHN_RP_NAME or settings.APP_NAME
    rp_id = (db_map.get(WEBAUTHN_RP_ID_KEY) or settings.WEBAUTHN_RP_ID or "").strip().lower()
    raw_origins = db_map.get(WEBAUTHN_ORIGINS_KEY) or settings.WEBAUTHN_ORIGINS or ""
    raw_uv = (db_map.get(WEBAUTHN_REQUIRE_UV_KEY) or "true").strip().lower()
    require_uv = raw_uv not in {"0", "false", "no", "off"}

    configured_origins: list[str] = []
    for item in raw_origins.split(","):
        norm = normalize_origin(item)
        if norm and norm not in configured_origins:
            configured_origins.append(norm)

    req_origin = _derive_request_origin(request)
    if not configured_origins:
        configured_origins = [req_origin]

    if not rp_id:
        parsed_req = urlsplit(req_origin)
        rp_id = (parsed_req.hostname or "localhost").lower()

    valid_origins: list[str] = []
    for org in configured_origins:
        parsed_org = urlsplit(org)
        if _is_secure_webauthn_origin(org) and _host_matches_rp_id(parsed_org.hostname or "", rp_id):
            valid_origins.append(org)

    if not valid_origins:
        raise ValueError("i18n:api.passkeys.insecure_origin")

    return WebAuthnRuntimeConfig(
        rp_id=rp_id,
        rp_name=rp_name,
        allowed_origins=tuple(valid_origins),
        require_uv=require_uv,
    )


def clear_all_challenges() -> None:
    """
    EN: Clear all outstanding WebAuthn challenges (intended for test isolation).
    JA: 保持中の WebAuthn チャレンジを全消去する（テスト分離用）。
    """
    _CHALLENGES.clear()


def _prune_challenges(now_ts: float | None = None) -> None:
    ts = now_ts if now_ts is not None else time.time()
    expired = [k for k, v in _CHALLENGES.items() if float(v.get("expires_at", 0)) <= ts]
    for k in expired:
        _CHALLENGES.pop(k, None)
    overflow = len(_CHALLENGES) - _MAX_CHALLENGES
    if overflow > 0:
        for k in sorted(_CHALLENGES, key=lambda item: float(_CHALLENGES[item].get("expires_at", 0)))[:overflow]:
            _CHALLENGES.pop(k, None)


def create_challenge(
    flow: str,
    *,
    config: WebAuthnRuntimeConfig,
    user_id: Optional[str] = None,
) -> tuple[str, str]:
    """
    EN: Issue and store a bounded single-use WebAuthn challenge bound to flow, RP ID, and optional user_id.
    JA: フロー種別・RP ID・任意の user_id に紐付いたワンタイム WebAuthn チャレンジを発行・保存する。
    """
    _prune_challenges()
    challenge_id = secrets.token_urlsafe(24)
    challenge_b64 = b64url_encode(secrets.token_bytes(32))
    _CHALLENGES[challenge_id] = {
        "flow": flow,
        "challenge": challenge_b64,
        "user_id": user_id,
        "rp_id": config.rp_id,
        "allowed_origins": config.allowed_origins,
        "require_uv": config.require_uv,
        "expires_at": time.time() + CHALLENGE_TTL_SECONDS,
    }
    return challenge_id, challenge_b64


def consume_challenge(challenge_id: str, *, expected_flow: str) -> dict[str, Any]:
    """
    EN: Atomically consume a stored challenge record after validating existence, expiration, and flow match.
    JA: 保存済みチャレンジの存在・有効期限・フロー種別一致を検証したうえで 1 回限り消費して返す。
    """
    if not challenge_id:
        raise ValueError("i18n:api.passkeys.invalid_challenge")
    record = _CHALLENGES.pop(challenge_id, None)
    if record is None or float(record.get("expires_at", 0)) < time.time():
        raise ValueError("i18n:api.passkeys.invalid_challenge")
    if record.get("flow") != expected_flow:
        raise ValueError("i18n:api.passkeys.invalid_challenge")
    return record


def build_registration_options(
    *,
    user_id: str,
    username: str,
    display_name: str,
    existing_credential_ids: list[str],
    config: WebAuthnRuntimeConfig,
    challenge_b64: str,
) -> dict[str, Any]:
    """
    EN: Construct WebAuthn PublicKeyCredentialCreationOptions dictionary serialized with Base64URL fields.
    JA: Base64URL 形式フィールドを備えた WebAuthn クレデンシャル作成オプション辞書を構築する。
    """
    user_handle = b64url_encode(hashlib.sha256(user_id.encode("utf-8")).digest())
    return {
        "rp": {
            "id": config.rp_id,
            "name": config.rp_name,
        },
        "user": {
            "id": user_handle,
            "name": username,
            "displayName": display_name or username,
        },
        "challenge": challenge_b64,
        "pubKeyCredParams": [{"type": "public-key", "alg": alg} for alg in SUPPORTED_COSE_ALGS],
        "timeout": 60000,
        "attestation": "none",
        "excludeCredentials": [{"type": "public-key", "id": cid} for cid in existing_credential_ids if cid],
        "authenticatorSelection": {
            "residentKey": "preferred",
            "requireResidentKey": False,
            "userVerification": "required" if config.require_uv else "preferred",
        },
    }


def build_authentication_options(
    *,
    allowed_credential_ids: Optional[list[str]],
    config: WebAuthnRuntimeConfig,
    challenge_b64: str,
) -> dict[str, Any]:
    """
    EN: Construct WebAuthn PublicKeyCredentialRequestOptions dictionary for discoverable or scoped login.
    JA: パスワードレスまたは特定アカウント向けの WebAuthn 認証オプション辞書を構築する。
    """
    opts: dict[str, Any] = {
        "challenge": challenge_b64,
        "rpId": config.rp_id,
        "timeout": 60000,
        "userVerification": "required" if config.require_uv else "preferred",
    }
    if allowed_credential_ids:
        opts["allowCredentials"] = [{"type": "public-key", "id": cid} for cid in allowed_credential_ids if cid]
    return opts


def _verify_client_data(
    client_data_b64: str,
    *,
    expected_type: str,
    expected_challenge: str,
    allowed_origins: tuple[str, ...],
) -> tuple[bytes, dict[str, Any]]:
    raw = b64url_decode(client_data_b64)
    try:
        parsed = json.loads(raw.decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        raise ValueError("i18n:api.passkeys.invalid_response") from exc
    if not isinstance(parsed, dict):
        raise ValueError("i18n:api.passkeys.invalid_response")
    if parsed.get("type") != expected_type:
        raise ValueError("i18n:api.passkeys.invalid_response")
    if parsed.get("challenge") != expected_challenge:
        raise ValueError("i18n:api.passkeys.invalid_challenge")
    origin = normalize_origin(str(parsed.get("origin") or ""))
    if not origin or origin not in allowed_origins:
        raise ValueError("i18n:api.passkeys.origin_mismatch")
    if parsed.get("crossOrigin") is True:
        raise ValueError("i18n:api.passkeys.origin_mismatch")
    return raw, parsed


def _load_cose_public_key(cose_bytes: bytes) -> tuple[int, Any]:
    """
    EN: Parse a CBOR COSE_Key map and construct a verified cryptography public key instance.
    JA: CBOR COSE_Key マップを解析し cryptography 公開鍵インスタンスとアルゴリズム ID を返す。
    """
    try:
        cose_map = cbor_minimal.loads(cose_bytes)
    except ValueError as exc:
        raise ValueError("i18n:api.passkeys.unsupported_key") from exc
    if not isinstance(cose_map, dict):
        raise ValueError("i18n:api.passkeys.unsupported_key")

    kty = cose_map.get(1)
    alg = cose_map.get(3)
    if not isinstance(alg, int) or alg not in SUPPORTED_COSE_ALGS:
        raise ValueError("i18n:api.passkeys.unsupported_algorithm")

    if alg == -7:
        if kty != 2 or cose_map.get(-1) != 1:
            raise ValueError("i18n:api.passkeys.unsupported_key")
        x = cose_map.get(-2)
        y = cose_map.get(-3)
        if not isinstance(x, bytes) or not isinstance(y, bytes) or len(x) != 32 or len(y) != 32:
            raise ValueError("i18n:api.passkeys.unsupported_key")
        try:
            pub = ec.EllipticCurvePublicNumbers(
                int.from_bytes(x, "big"),
                int.from_bytes(y, "big"),
                ec.SECP256R1(),
            ).public_key()
            return alg, pub
        except ValueError as exc:
            raise ValueError("i18n:api.passkeys.unsupported_key") from exc

    if alg == -8:
        if kty != 1 or cose_map.get(-1) != 6:
            raise ValueError("i18n:api.passkeys.unsupported_key")
        x = cose_map.get(-2)
        if not isinstance(x, bytes) or len(x) != 32:
            raise ValueError("i18n:api.passkeys.unsupported_key")
        try:
            return alg, ed25519.Ed25519PublicKey.from_public_bytes(x)
        except ValueError as exc:
            raise ValueError("i18n:api.passkeys.unsupported_key") from exc

    if alg == -257:
        if kty != 3:
            raise ValueError("i18n:api.passkeys.unsupported_key")
        n = cose_map.get(-1)
        e = cose_map.get(-2)
        if not isinstance(n, bytes) or not isinstance(e, bytes) or len(n) < 256:
            raise ValueError("i18n:api.passkeys.unsupported_key")
        try:
            pub = rsa.RSAPublicNumbers(int.from_bytes(e, "big"), int.from_bytes(n, "big")).public_key()
            return alg, pub
        except ValueError as exc:
            raise ValueError("i18n:api.passkeys.unsupported_key") from exc

    raise ValueError("i18n:api.passkeys.unsupported_algorithm")


def _parse_auth_data_header(auth_data: bytes, *, rp_id: str, require_uv: bool) -> dict[str, Any]:
    if len(auth_data) < 37:
        raise ValueError("i18n:api.passkeys.invalid_response")
    rp_id_hash = auth_data[:32]
    expected_hash = hashlib.sha256(rp_id.encode("utf-8")).digest()
    if not secrets.compare_digest(rp_id_hash, expected_hash):
        raise ValueError("i18n:api.passkeys.rp_id_mismatch")
    flags = auth_data[32]
    user_present = bool(flags & 0x01)
    user_verified = bool(flags & 0x04)
    backup_eligible = bool(flags & 0x08)
    backup_state = bool(flags & 0x10)
    attested_data = bool(flags & 0x40)
    if not user_present:
        raise ValueError("i18n:api.passkeys.user_presence_required")
    if require_uv and not user_verified:
        raise ValueError("i18n:api.passkeys.user_verification_required")
    sign_count = int.from_bytes(auth_data[33:37], "big")
    return {
        "flags": flags,
        "user_verified": user_verified,
        "backup_eligible": backup_eligible,
        "backup_state": backup_state,
        "attested_data": attested_data,
        "sign_count": sign_count,
    }


def verify_registration_response(
    *,
    credential_id: str,
    client_data_json_b64: str,
    attestation_object_b64: str,
    transports: Optional[list[str]],
    expected_challenge: str,
    rp_id: str,
    allowed_origins: tuple[str, ...],
    require_uv: bool,
) -> VerifiedRegistration:
    """
    EN: Verify WebAuthn navigator.credentials.create() payload and extract COSE public key attributes.
    JA: WebAuthn のクレデンシャル作成レスポンスを検証し、保存用の公開鍵・メタデータを抽出する。
    """
    _verify_client_data(
        client_data_json_b64,
        expected_type="webauthn.create",
        expected_challenge=expected_challenge,
        allowed_origins=allowed_origins,
    )
    att_raw = b64url_decode(attestation_object_b64)
    try:
        att_obj = cbor_minimal.loads(att_raw)
    except ValueError as exc:
        raise ValueError("i18n:api.passkeys.invalid_response") from exc
    if not isinstance(att_obj, dict) or not isinstance(att_obj.get("authData"), bytes):
        raise ValueError("i18n:api.passkeys.invalid_response")

    auth_data: bytes = att_obj["authData"]
    header = _parse_auth_data_header(auth_data, rp_id=rp_id, require_uv=require_uv)
    if not header["attested_data"] or len(auth_data) < 55:
        raise ValueError("i18n:api.passkeys.invalid_response")

    aaguid_bytes = auth_data[37:53]
    aaguid_str = str(uuid.UUID(bytes=aaguid_bytes))
    cred_len = int.from_bytes(auth_data[53:55], "big")
    if cred_len <= 0 or cred_len > 1023 or len(auth_data) < 55 + cred_len:
        raise ValueError("i18n:api.passkeys.invalid_response")

    cred_id_bytes = auth_data[55 : 55 + cred_len]
    derived_cred_id = b64url_encode(cred_id_bytes)
    if credential_id and derived_cred_id != credential_id.strip():
        raise ValueError("i18n:api.passkeys.invalid_response")

    cose_slice = auth_data[55 + cred_len :]
    try:
        _, consumed = cbor_minimal.loads_prefix(cose_slice)
    except ValueError as exc:
        raise ValueError("i18n:api.passkeys.unsupported_key") from exc
    cose_key_bytes = cose_slice[:consumed]
    cose_alg, _ = _load_cose_public_key(cose_key_bytes)

    clean_transports = [
        str(t).strip()[:32] for t in (transports or []) if isinstance(t, str) and str(t).strip()
    ][:10]

    return VerifiedRegistration(
        credential_id=derived_cred_id,
        public_key_cose=b64url_encode(cose_key_bytes),
        cose_alg=cose_alg,
        sign_count=header["sign_count"],
        aaguid=aaguid_str,
        backup_eligible=header["backup_eligible"],
        backup_state=header["backup_state"],
        transports=clean_transports,
    )


def verify_assertion_response(
    *,
    credential_id: str,
    client_data_json_b64: str,
    authenticator_data_b64: str,
    signature_b64: str,
    stored_public_key_cose_b64: str,
    stored_sign_count: int,
    expected_challenge: str,
    rp_id: str,
    allowed_origins: tuple[str, ...],
    require_uv: bool,
) -> VerifiedAssertion:
    """
    EN: Verify WebAuthn navigator.credentials.get() signature, origin, RP hash, UV, and signCount monotonicity.
    JA: WebAuthn アサーション署名・オリジン・RP ハッシュ・UV フラグ・署名カウンター単調性を検証する。
    """
    client_data_raw, _ = _verify_client_data(
        client_data_json_b64,
        expected_type="webauthn.get",
        expected_challenge=expected_challenge,
        allowed_origins=allowed_origins,
    )
    auth_data = b64url_decode(authenticator_data_b64)
    header = _parse_auth_data_header(auth_data, rp_id=rp_id, require_uv=require_uv)

    new_count = header["sign_count"]
    # EN: Enforce signature counter progression when authenticators emit non-zero counters (prevents cloned keys).
    # JA: 認証器が非ゼロの署名カウンターを用いる場合に単調増加を検証しクローン鍵を検知する。
    if stored_sign_count > 0 and new_count <= stored_sign_count:
        raise ValueError("i18n:api.passkeys.sign_count_invalid")

    signature = b64url_decode(signature_b64)
    cose_bytes = b64url_decode(stored_public_key_cose_b64)
    alg, public_key = _load_cose_public_key(cose_bytes)
    signed_data = auth_data + hashlib.sha256(client_data_raw).digest()

    try:
        if alg == -7:
            public_key.verify(signature, signed_data, ec.ECDSA(hashes.SHA256()))
        elif alg == -8:
            public_key.verify(signature, signed_data)
        elif alg == -257:
            public_key.verify(signature, signed_data, padding.PKCS1v15(), hashes.SHA256())
        else:
            raise ValueError("i18n:api.passkeys.unsupported_algorithm")
    except InvalidSignature as exc:
        raise ValueError("i18n:api.passkeys.invalid_signature") from exc

    return VerifiedAssertion(
        credential_id=credential_id,
        new_sign_count=new_count,
        backup_state=header["backup_state"],
        user_verified=header["user_verified"],
    )
