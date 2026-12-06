# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: OIDC and OAuth2 user authentication SSO service (strictly isolated from cloud backup OAuth).
JA: パネルユーザーログイン向け OIDC / OAuth2 SSO サービス（クラウドバックアップ用 OAuth とは完全分離）。
"""

from __future__ import annotations

import base64
import hashlib
import ipaddress
import json
import re
import secrets
import time
from dataclasses import dataclass
from typing import Any, Callable, Optional
from urllib.parse import urlencode, urlparse, urlsplit

import httpx
from core.config import settings
from core.crypto import decrypt_str
from core.csrf import is_allowed_origin
from core.logging import get_logger
from core.security import hash_password
from fastapi import Request
from joserfc import jwk, jwt
from models import Role, SsoProvider, User, UserRole
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from services.webhook_guard import is_always_blocked_ip, is_private_lan_ip, resolve_host_ips

logger = get_logger(__name__)

SSO_PRESETS: dict[str, dict[str, str]] = {
    "google": {
        "issuer_url": "https://accounts.google.com",
        "authorization_endpoint": "https://accounts.google.com/o/oauth2/v2/auth",
        "token_endpoint": "https://oauth2.googleapis.com/token",
        "userinfo_endpoint": "https://openidconnect.googleapis.com/v1/userinfo",
        "jwks_uri": "https://www.googleapis.com/oauth2/v3/certs",
        "scopes": "openid profile email",
    },
    "github": {
        "issuer_url": "https://github.com",
        "authorization_endpoint": "https://github.com/login/oauth/authorize",
        "token_endpoint": "https://github.com/login/oauth/access_token",
        "userinfo_endpoint": "https://api.github.com/user",
        "jwks_uri": "",
        "scopes": "read:user user:email",
    },
    "discord": {
        "issuer_url": "https://discord.com",
        "authorization_endpoint": "https://discord.com/api/oauth2/authorize",
        "token_endpoint": "https://discord.com/api/oauth2/token",
        "userinfo_endpoint": "https://discord.com/api/users/@me",
        "jwks_uri": "",
        "scopes": "identify email",
    },
}

_SSO_STATE_TTL_SECONDS = 600
_MAX_SSO_STATES = 1000
_SSO_STATES: dict[str, dict[str, Any]] = {}

_JWKS_CACHE_TTL_SECONDS = 900
_JWKS_CACHE: dict[str, tuple[dict[str, Any], float]] = {}

_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,62}$")
_USERNAME_CLEAN_RE = re.compile(r"[^a-zA-Z0-9_.-]+")


@dataclass(frozen=True)
class SsoIdentity:
    """
    EN: Verified external identity attributes returned by an OIDC/OAuth2 provider exchange.
    JA: OIDC / OAuth2 プロバイダとのコード交換および検証後に確定した外部アイデンティティ情報。
    """

    subject: str
    username: str
    display_name: str
    email: str


def clear_all_states() -> None:
    """
    EN: Clear transient SSO states and JWKS cache entries (intended for test isolation).
    JA: 一時 SSO ステートおよび JWKS キャッシュを全消去する（テスト分離用）。
    """
    _SSO_STATES.clear()
    _JWKS_CACHE.clear()


def validate_slug(slug: str) -> str:
    """
    EN: Validate URL-safe lowercase provider slug format.
    JA: URL 安全な小文字プロバイダ識別スラッグ形式を検証する。
    """
    cleaned = (slug or "").strip().lower()
    if not _SLUG_RE.match(cleaned):
        raise ValueError("i18n:api.sso.invalid_slug")
    return cleaned


def _ip_permitted(ip: ipaddress._BaseAddress, *, allow_private_hosts: bool) -> bool:
    if ip.is_loopback:
        return bool(settings.APP_DEBUG)
    if is_always_blocked_ip(ip):
        return False
    if is_private_lan_ip(ip) and not allow_private_hosts:
        return False
    return True


async def validate_idp_url(
    url: str,
    *,
    allow_private_hosts: bool = False,
    resolve_dns: bool = True,
) -> str:
    """
    EN: Enforce HTTPS scheme and SSRF protections for IdP endpoints (permitting private LAN hosts only on explicit opt-in).
    JA: IdP エンドポイントの HTTPS 要件および SSRF 保護を検証する（プライベート LAN ホストは明示許可時のみ承認）。
    """
    raw = str(url or "").strip()
    if not raw or len(raw) > 2048 or any(ord(c) < 32 for c in raw):
        raise ValueError("i18n:api.sso.invalid_idp_url")
    try:
        parsed = urlparse(raw)
    except ValueError as exc:
        raise ValueError("i18n:api.sso.invalid_idp_url") from exc

    scheme = (parsed.scheme or "").lower()
    host = (parsed.hostname or "").strip().rstrip(".").lower()
    if not host or parsed.username or parsed.password:
        raise ValueError("i18n:api.sso.invalid_idp_url")

    is_local = host in {"localhost", "127.0.0.1", "::1"} or host.endswith(".localhost")
    if scheme == "http":
        if not (settings.APP_DEBUG and is_local):
            raise ValueError("i18n:api.sso.https_required")
    elif scheme != "https":
        raise ValueError("i18n:api.sso.https_required")

    try:
        literal_ip = ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        literal_ip = None

    if literal_ip is not None:
        if not _ip_permitted(literal_ip, allow_private_hosts=allow_private_hosts):
            raise ValueError("i18n:api.sso.forbidden_idp_host")
        return raw

    if is_local and not settings.APP_DEBUG:
        raise ValueError("i18n:api.sso.forbidden_idp_host")

    if resolve_dns and not is_local:
        ips = await resolve_host_ips(host)
        if not ips:
            raise ValueError("i18n:api.sso.idp_unreachable")
        for addr in ips:
            try:
                ip_obj = ipaddress.ip_address(str(addr).split("%", 1)[0])
            except ValueError as exc:
                raise ValueError("i18n:api.sso.forbidden_idp_host") from exc
            if not _ip_permitted(ip_obj, allow_private_hosts=allow_private_hosts):
                raise ValueError("i18n:api.sso.forbidden_idp_host")

    return raw


def _make_async_client(
    client_factory: Optional[Callable[..., httpx.AsyncClient]] = None,
    *,
    timeout: float = 15.0,
) -> httpx.AsyncClient:
    if client_factory is not None:
        return client_factory(timeout=timeout)
    return httpx.AsyncClient(timeout=timeout, follow_redirects=False)


async def discover_oidc_metadata(
    issuer_url: str,
    *,
    allow_private_hosts: bool = False,
    resolve_dns: bool = True,
    client_factory: Optional[Callable[..., httpx.AsyncClient]] = None,
) -> dict[str, str]:
    """
    EN: Fetch and validate OpenID Connect discovery document (.well-known/openid-configuration).
    JA: OpenID Connect ディスカバリー文書を取得し各エンドポイントの安全性を検証する。
    """
    base = await validate_idp_url(
        issuer_url,
        allow_private_hosts=allow_private_hosts,
        resolve_dns=resolve_dns,
    )
    discovery_url = base.rstrip("/")
    if not discovery_url.endswith("/.well-known/openid-configuration"):
        discovery_url = f"{discovery_url}/.well-known/openid-configuration"

    async with _make_async_client(client_factory) as client:
        resp = await client.get(discovery_url, headers={"Accept": "application/json"})
        if resp.status_code >= 400:
            raise ValueError("i18n:api.sso.discovery_failed")
        doc = resp.json()

    if not isinstance(doc, dict):
        raise ValueError("i18n:api.sso.discovery_failed")

    resolved_issuer = str(doc.get("issuer") or base).strip()
    auth_ep = str(doc.get("authorization_endpoint") or "").strip()
    token_ep = str(doc.get("token_endpoint") or "").strip()
    userinfo_ep = str(doc.get("userinfo_endpoint") or "").strip()
    jwks_uri = str(doc.get("jwks_uri") or "").strip()

    if not auth_ep or not token_ep or not jwks_uri:
        raise ValueError("i18n:api.sso.discovery_failed")

    for endpoint in (resolved_issuer, auth_ep, token_ep, jwks_uri):
        await validate_idp_url(endpoint, allow_private_hosts=allow_private_hosts, resolve_dns=resolve_dns)
    if userinfo_ep:
        await validate_idp_url(userinfo_ep, allow_private_hosts=allow_private_hosts, resolve_dns=resolve_dns)

    return {
        "issuer_url": resolved_issuer,
        "authorization_endpoint": auth_ep,
        "token_endpoint": token_ep,
        "userinfo_endpoint": userinfo_ep,
        "jwks_uri": jwks_uri,
    }


def _prune_states(now_ts: float | None = None) -> None:
    ts = now_ts if now_ts is not None else time.time()
    expired = [k for k, v in _SSO_STATES.items() if float(v.get("expires_at", 0)) <= ts]
    for k in expired:
        _SSO_STATES.pop(k, None)
    overflow = len(_SSO_STATES) - _MAX_SSO_STATES
    if overflow > 0:
        for k in sorted(_SSO_STATES, key=lambda item: float(_SSO_STATES[item].get("expires_at", 0)))[:overflow]:
            _SSO_STATES.pop(k, None)


def validate_sso_redirect_uri(redirect_uri: str, request: Request) -> str:
    """
    EN: Verify that redirect_uri matches an allowed SectorTail origin and points strictly to /auth/sso/callback.
    JA: リダイレクト URI が許可オリジンかつ専用の /auth/sso/callback パスであることを検証する。
    """
    raw = (redirect_uri or "").strip()
    try:
        parsed = urlsplit(raw)
    except ValueError as exc:
        raise ValueError("i18n:api.sso.invalid_redirect_uri") from exc
    origin = f"{parsed.scheme.lower()}://{parsed.netloc.lower()}" if parsed.scheme and parsed.netloc else ""
    if not origin or not is_allowed_origin(origin, request):
        raise ValueError("i18n:api.sso.invalid_redirect_uri")
    if parsed.path.rstrip("/") != "/auth/sso/callback" or parsed.query or parsed.fragment:
        raise ValueError("i18n:api.sso.invalid_redirect_uri")
    return raw


def create_auth_state(
    *,
    provider_slug: str,
    mode: str,
    redirect_uri: str,
    user_id: Optional[str] = None,
    next_path: str = "/dashboard",
) -> dict[str, Any]:
    """
    EN: Issue a short-lived single-use OAuth2/OIDC state payload carrying PKCE S256 verifier and OIDC nonce.
    JA: PKCE S256 verifier および OIDC nonce を含む短命・単回使用の OAuth2/OIDC ステートを生成・保持する。
    """
    _prune_states()
    state = secrets.token_urlsafe(32)
    nonce = secrets.token_urlsafe(24)
    code_verifier = secrets.token_urlsafe(48)
    digest = hashlib.sha256(code_verifier.encode("ascii")).digest()
    code_challenge = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
    safe_next = next_path if (next_path.startswith("/") and not next_path.startswith("//")) else "/dashboard"

    record = {
        "state": state,
        "provider_slug": provider_slug,
        "mode": mode,
        "redirect_uri": redirect_uri,
        "user_id": user_id,
        "next_path": safe_next,
        "nonce": nonce,
        "code_verifier": code_verifier,
        "code_challenge": code_challenge,
        "expires_at": time.time() + _SSO_STATE_TTL_SECONDS,
    }
    _SSO_STATES[state] = record
    return record


def consume_auth_state(state: str) -> dict[str, Any]:
    """
    EN: Atomically consume a stored SSO state entry, rejecting missing or expired tokens.
    JA: 保存済み SSO ステートを 1 回限り消費し、不在または期限切れの場合は拒否する。
    """
    if not state:
        raise ValueError("i18n:api.sso.invalid_state")
    record = _SSO_STATES.pop(state, None)
    if record is None or float(record.get("expires_at", 0)) < time.time():
        raise ValueError("i18n:api.sso.invalid_state")
    return record


def build_authorization_url(provider: SsoProvider, state_record: dict[str, Any]) -> str:
    """
    EN: Construct the external IdP authorization redirect URL with state, PKCE S256, and OIDC nonce.
    JA: state、PKCE S256、および OIDC nonce を付与した外部 IdP 認可リダイレクト URL を構築する。
    """
    params: dict[str, str] = {
        "response_type": "code",
        "client_id": provider.client_id,
        "redirect_uri": state_record["redirect_uri"],
        "scope": provider.scopes or "openid profile email",
        "state": state_record["state"],
    }
    if provider.pkce_required:
        params["code_challenge"] = state_record["code_challenge"]
        params["code_challenge_method"] = "S256"
    if provider.preset in {"oidc", "google"} or "openid" in (provider.scopes or "").split():
        params["nonce"] = state_record["nonce"]
    sep = "&" if "?" in provider.authorization_endpoint else "?"
    return f"{provider.authorization_endpoint}{sep}{urlencode(params)}"


async def _fetch_jwks(
    jwks_uri: str,
    *,
    allow_private_hosts: bool,
    resolve_dns: bool,
    client_factory: Optional[Callable[..., httpx.AsyncClient]],
    force_refresh: bool = False,
) -> dict[str, Any]:
    now = time.time()
    cached = _JWKS_CACHE.get(jwks_uri)
    if not force_refresh and cached and (now - cached[1]) < _JWKS_CACHE_TTL_SECONDS:
        return cached[0]

    await validate_idp_url(jwks_uri, allow_private_hosts=allow_private_hosts, resolve_dns=resolve_dns)
    async with _make_async_client(client_factory) as client:
        resp = await client.get(jwks_uri, headers={"Accept": "application/json"})
        if resp.status_code >= 400:
            raise ValueError("i18n:api.sso.jwks_fetch_failed")
        jwks_data = resp.json()
    if not isinstance(jwks_data, dict) or not isinstance(jwks_data.get("keys"), list):
        raise ValueError("i18n:api.sso.jwks_fetch_failed")
    _JWKS_CACHE[jwks_uri] = (jwks_data, now)
    return jwks_data


_ALLOWED_OIDC_ID_TOKEN_ALGS: tuple[str, ...] = (
    "RS256",
    "RS384",
    "RS512",
    "ES256",
    "ES384",
    "ES512",
    "PS256",
    "PS384",
    "PS512",
    "EdDSA",
)


async def verify_oidc_id_token(
    id_token: str,
    provider: SsoProvider,
    expected_nonce: str,
    *,
    resolve_dns: bool = True,
    client_factory: Optional[Callable[..., httpx.AsyncClient]] = None,
) -> dict[str, Any]:
    """
    EN: Verify an OIDC ID token signature against provider JWKS and validate iss, aud, exp, and nonce claims.
    JA: プロバイダの JWKS で OIDC ID トークンの署名を検証し、iss・aud・exp・nonce クレームを厳格照合する。
    """
    if not id_token or not provider.jwks_uri:
        raise ValueError("i18n:api.sso.invalid_id_token")

    jwks_data = await _fetch_jwks(
        provider.jwks_uri,
        allow_private_hosts=bool(provider.allow_private_idp_hosts),
        resolve_dns=resolve_dns,
        client_factory=client_factory,
    )
    decoded = None
    for attempt in range(2):
        try:
            key_set = jwk.KeySet.import_key_set(jwks_data)
            decoded = jwt.decode(id_token, key_set, algorithms=_ALLOWED_OIDC_ID_TOKEN_ALGS)
            break
        except Exception:  # noqa: BLE001
            if attempt == 0:
                jwks_data = await _fetch_jwks(
                    provider.jwks_uri,
                    allow_private_hosts=bool(provider.allow_private_idp_hosts),
                    resolve_dns=resolve_dns,
                    client_factory=client_factory,
                    force_refresh=True,
                )
                continue
            raise ValueError("i18n:api.sso.invalid_id_token") from None

    if decoded is None:
        raise ValueError("i18n:api.sso.invalid_id_token")

    claims = dict(decoded.claims)
    expected_issuer = (provider.issuer_url or "").strip().rstrip("/")
    actual_issuer = str(claims.get("iss") or "").strip().rstrip("/")
    if expected_issuer and actual_issuer != expected_issuer:
        raise ValueError("i18n:api.sso.invalid_id_token")

    aud_claim = claims.get("aud")
    if isinstance(aud_claim, list):
        if provider.client_id not in aud_claim:
            raise ValueError("i18n:api.sso.invalid_id_token")
        if len(aud_claim) > 1 and claims.get("azp") and claims.get("azp") != provider.client_id:
            raise ValueError("i18n:api.sso.invalid_id_token")
    elif aud_claim != provider.client_id:
        raise ValueError("i18n:api.sso.invalid_id_token")

    registry = jwt.JWTClaimsRegistry(leeway=60, exp={"essential": True})
    try:
        registry.validate(claims)
    except Exception as exc:  # noqa: BLE001
        raise ValueError("i18n:api.sso.invalid_id_token") from exc

    if str(claims.get("nonce") or "") != expected_nonce:
        raise ValueError("i18n:api.sso.nonce_mismatch")

    return claims


async def exchange_code_for_identity(
    provider: SsoProvider,
    code: str,
    state_record: dict[str, Any],
    *,
    resolve_dns: bool = True,
    client_factory: Optional[Callable[..., httpx.AsyncClient]] = None,
) -> SsoIdentity:
    """
    EN: Exchange authorization code for tokens and return normalized, cryptographically verified external identity.
    JA: 認可コードをトークンへ交換し、検証済みの外部アイデンティティ情報を返す。
    """
    allow_priv = bool(provider.allow_private_idp_hosts)
    await validate_idp_url(provider.token_endpoint, allow_private_hosts=allow_priv, resolve_dns=resolve_dns)

    client_secret = decrypt_str(provider.client_secret_encrypted or "")
    form_data: dict[str, str] = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": state_record["redirect_uri"],
        "client_id": provider.client_id,
    }
    if client_secret:
        form_data["client_secret"] = client_secret
    if provider.pkce_required:
        form_data["code_verifier"] = state_record["code_verifier"]

    async with _make_async_client(client_factory) as client:
        tok_resp = await client.post(
            provider.token_endpoint,
            data=form_data,
            headers={"Accept": "application/json"},
        )
        if tok_resp.status_code >= 400:
            raise ValueError("i18n:api.sso.token_exchange_failed")
        tok_json = tok_resp.json()

    if not isinstance(tok_json, dict):
        raise ValueError("i18n:api.sso.token_exchange_failed")

    access_token = str(tok_json.get("access_token") or "")
    id_token = str(tok_json.get("id_token") or "")

    claims: dict[str, Any] = {}
    if id_token and provider.jwks_uri:
        claims = await verify_oidc_id_token(
            id_token,
            provider,
            state_record["nonce"],
            resolve_dns=resolve_dns,
            client_factory=client_factory,
        )
    elif provider.preset in {"oidc", "google"}:
        raise ValueError("i18n:api.sso.invalid_id_token")

    profile: dict[str, Any] = {}
    if provider.userinfo_endpoint and access_token and (not claims.get("sub") or provider.preset in {"github", "discord"}):
        await validate_idp_url(provider.userinfo_endpoint, allow_private_hosts=allow_priv, resolve_dns=resolve_dns)
        async with _make_async_client(client_factory) as client:
            ui_resp = await client.get(
                provider.userinfo_endpoint,
                headers={"Authorization": f"Bearer {access_token}", "Accept": "application/json"},
            )
            if ui_resp.status_code >= 400:
                raise ValueError("i18n:api.sso.userinfo_failed")
            raw_profile = ui_resp.json()
            if isinstance(raw_profile, dict):
                profile = raw_profile

    subject = str(claims.get("sub") or profile.get("sub") or profile.get("id") or "").strip()
    if not subject:
        raise ValueError("i18n:api.sso.missing_subject")

    username = str(
        claims.get("preferred_username")
        or profile.get("preferred_username")
        or profile.get("login")
        or profile.get("username")
        or claims.get("name")
        or profile.get("name")
        or ""
    ).strip()
    display_name = str(claims.get("name") or profile.get("name") or profile.get("global_name") or username).strip()
    email = str(claims.get("email") or profile.get("email") or "").strip()

    return SsoIdentity(
        subject=subject,
        username=username or subject,
        display_name=display_name or username or subject,
        email=email,
    )


async def provision_jit_user(db: AsyncSession, provider: SsoProvider, identity: SsoIdentity) -> User:
    """
    EN: Create a new local User via JIT provisioning with provider-configured default role and activation policy.
    JA: JIT プロビジョニング有効時に、プロバイダ設定の既定ロールと有効化方針に基づき新規ユーザーを作成する。
    """
    base = _USERNAME_CLEAN_RE.sub("_", identity.username or "sso_user").strip("._-") or "sso_user"
    base = f"{provider.slug}_{base}"[:48]
    if len(base) < 3:
        base = f"sso_{secrets.token_hex(3)}"

    candidate = base
    suffix = 1
    while (await db.execute(select(User.id).where(User.username == candidate))).scalar_one_or_none() is not None:
        candidate = f"{base[:42]}_{suffix}"
        suffix += 1

    target_role_name = (provider.jit_default_role or "viewer").strip() or "viewer"
    role_obj = (await db.execute(select(Role).where(Role.name == target_role_name))).scalar_one_or_none()
    if role_obj is None:
        role_obj = (await db.execute(select(Role).where(Role.name == "viewer"))).scalar_one_or_none()

    user = User(
        username=candidate,
        hashed_password=hash_password(secrets.token_urlsafe(48)),
        display_name=(identity.display_name or candidate)[:64],
        role="user",
        is_active=not bool(provider.jit_require_approval),
        mfa_policy="optional",
        must_change_password=False,
    )
    db.add(user)
    await db.flush()
    if role_obj is not None:
        db.add(UserRole(user_id=user.id, role_id=role_obj.id))
        await db.flush()
    return user


def serialize_json_metadata(data: dict[str, Any]) -> str:
    return json.dumps(data, ensure_ascii=False)
