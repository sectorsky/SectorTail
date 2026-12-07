# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: HttpOnly session cookie management, double-submit CSRF protection, and Origin verification utilities.
JA: HttpOnly セッション Cookie 管理、Double-Submit CSRF 保護ミドルウェア、および Origin 検証ユーティリティ。
"""

from __future__ import annotations

import hmac
import ipaddress
import logging
import secrets
from urllib.parse import urlsplit

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.requests import HTTPConnection

from core.config import settings

logger = logging.getLogger(__name__)

ACCESS_COOKIE_NAME = "st_access_token"
CSRF_COOKIE_NAME = "st_csrf_token"
CSRF_HEADER_NAME = "X-CSRF-Token"
PEER_IP_SCOPE_KEY = "_st_peer_ip"
PEER_UPSTREAM_PROXY_VERIFIED_KEY = "_st_upstream_proxy_verified"

_SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "TRACE"})
_CSRF_EXEMPT_PATHS = frozenset(
    {
        "/api/auth/login",
        "/api/auth/mfa/verify",
        "/api/auth/mfa/bootstrap",
        "/api/auth/mfa/skip",
        "/api/auth/mfa/dismiss",
        "/api/auth/passkeys/login/options",
        "/api/auth/passkeys/login/verify",
        "/api/auth/passkeys/mfa/options",
        "/api/auth/passkeys/mfa/verify",
        "/api/system/client-logs",
    }
)


def is_https_request(request: Request) -> bool:
    """
    EN: Determine whether authentication cookies should carry the Secure attribute for this request.
    JA: 現在のリクエストおよび設定に基づき認証 Cookie に Secure 属性を付与すべきか判定する。
    """
    mode = getattr(settings, "COOKIE_SECURE_MODE", "auto").strip().lower()
    if mode == "true":
        return True
    if mode == "false":
        return False
    return request.url.scheme == "https" or bool(settings.SSL_CERTFILE)


def _set_csrf_cookie(response: Response, csrf_token: str, *, max_age: int, secure: bool) -> None:
    """
    EN: Attach the JS-readable double-submit CSRF cookie using SectorTail's standard cookie attributes.
    JA: SectorTail 標準の属性で JS 読み取り可能な Double-Submit 用 CSRF Cookie をレスポンスに設定する。
    """
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        max_age=max_age,
        path="/",
        httponly=False,
        samesite="lax",
        secure=secure,
    )


def set_auth_cookies(response: Response, request: Request, access_token: str) -> str:
    """
    EN: Set HttpOnly JWT access cookie and JS-readable CSRF token cookie on the response.
    JA: HttpOnly JWT アクセストークン Cookie と Double-Submit 用 CSRF Cookie をレスポンスに設定する。
    """
    secure = is_https_request(request)
    max_age = int(settings.JWT_EXPIRE_MINUTES) * 60
    csrf_token = secrets.token_urlsafe(32)
    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=access_token,
        max_age=max_age,
        path="/",
        httponly=True,
        samesite="lax",
        secure=secure,
    )
    _set_csrf_cookie(response, csrf_token, max_age=max_age, secure=secure)
    return csrf_token


def ensure_csrf_cookie(response: Response, request: Request) -> str:
    """
    EN: Preserve an existing CSRF token cookie or issue a fresh one when an authenticated session lacks it.
    JA: 既存の CSRF トークン Cookie を維持し、認証済みセッションに欠落している場合のみ新規発行する。
    """
    existing = request.cookies.get(CSRF_COOKIE_NAME, "").strip()
    if existing:
        return existing
    csrf_token = secrets.token_urlsafe(32)
    secure = is_https_request(request)
    max_age = int(settings.JWT_EXPIRE_MINUTES) * 60
    _set_csrf_cookie(response, csrf_token, max_age=max_age, secure=secure)
    return csrf_token


def clear_auth_cookies(response: Response, request: Request) -> None:
    """
    EN: Delete authentication and CSRF cookies cleanly on sign-out or session expiration.
    JA: ログアウトまたはセッション失効時に認証 Cookie および CSRF Cookie を確実に削除する。
    """
    secure = is_https_request(request)
    for cookie_name, is_http_only in ((ACCESS_COOKIE_NAME, True), (CSRF_COOKIE_NAME, False)):
        response.delete_cookie(
            key=cookie_name,
            path="/",
            httponly=is_http_only,
            samesite="lax",
            secure=secure,
        )


def normalize_ip(raw_ip: str | None) -> str:
    """
    EN: Normalize an IP string and unwrap IPv4-mapped IPv6 addresses (e.g. ::ffff:127.0.0.1 -> 127.0.0.1).
    JA: IP 文字列を正規化し、IPv4 射影 IPv6 アドレス（例: ::ffff:127.0.0.1）を IPv4 形式へ変換する。
    """
    cleaned = (raw_ip or "").strip()
    if not cleaned:
        return ""
    candidate = cleaned.split("%", 1)[0]
    try:
        addr = ipaddress.ip_address(candidate)
    except ValueError:
        return cleaned.lower()
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped is not None:
        return str(addr.ipv4_mapped)
    return str(addr)


def get_peer_ip(conn: HTTPConnection) -> str:
    """
    EN: Return the direct TCP peer IP captured before proxy header rewriting, falling back to conn.client.host.
    JA: プロキシヘッダー書き換え前に記録した直接接続元 IP を返し、未設定時は conn.client.host へフォールバックする。
    """
    scope = getattr(conn, "scope", None)
    if isinstance(scope, dict):
        captured = scope.get(PEER_IP_SCOPE_KEY)
        if captured:
            return normalize_ip(str(captured))
    if conn.client and conn.client.host:
        return normalize_ip(conn.client.host)
    return ""


def is_trusted_proxy_peer(peer_ip: str) -> bool:
    """
    EN: Check whether the direct TCP peer IP matches PROXY_TRUSTED_HOSTS (exact IP, CIDR, or '*').
    JA: 直接の接続元 IP が PROXY_TRUSTED_HOSTS（単一 IP、CIDR、または '*'）と一致するか判定する。
    """
    normalized_peer = normalize_ip(peer_ip)
    if not normalized_peer:
        return False

    trusted_entries = [h.strip() for h in (settings.PROXY_TRUSTED_HOSTS or "").split(",") if h.strip()]
    if "*" in trusted_entries:
        return True

    try:
        peer_addr = ipaddress.ip_address(normalized_peer)
    except ValueError:
        peer_addr = None

    for entry in trusted_entries:
        if "/" in entry:
            if peer_addr is None:
                continue
            try:
                if peer_addr in ipaddress.ip_network(entry, strict=False):
                    return True
            except ValueError:
                continue
        elif normalize_ip(entry) == normalized_peer:
            return True

    return False


def is_trusted_proxy_request(conn: HTTPConnection) -> bool:
    """
    EN: Return True when the direct TCP peer (or an outer ASGI proxy wrapper) matches trusted proxy rules.
    JA: 直接接続元 IP または外層 ASGI プロキシラッパーによって信頼済みプロキシ経由と確認された場合 True を返す。
    """
    scope = getattr(conn, "scope", None)
    if isinstance(scope, dict) and scope.get(PEER_UPSTREAM_PROXY_VERIFIED_KEY):
        return True
    peer_ip = get_peer_ip(conn)
    return bool(peer_ip and is_trusted_proxy_peer(peer_ip))


class PeerIpCaptureMiddleware:
    """
    EN: Outermost ASGI middleware recording the direct TCP peer IP before ProxyHeadersMiddleware mutates scope['client'].
    JA: ProxyHeadersMiddleware が scope['client'] を書き換える前に直接の接続元 IP を保持する最外層 ASGI ミドルウェア。
    """

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        scope_type = scope.get("type")
        if scope_type in {"http", "websocket"}:
            client = scope.get("client")
            if client and len(client) >= 1 and client[0]:
                raw_host = str(client[0])
                normalized_ip = normalize_ip(raw_host)
                scope[PEER_IP_SCOPE_KEY] = normalized_ip
                client_port = client[1] if len(client) >= 2 else None
                if normalized_ip != raw_host and client_port is not None:
                    scope["client"] = (normalized_ip, client_port)
                has_xff = any(name.lower() == b"x-forwarded-for" for name, _ in (scope.get("headers") or ()))
                scope[PEER_UPSTREAM_PROXY_VERIFIED_KEY] = bool(client_port == 0 and has_xff)
        await self.app(scope, receive, send)


def _normalize_origin(raw_url: str) -> str | None:
    """
    EN: Extract normalized lowercase 'scheme://host[:port]' origin, stripping default HTTP/HTTPS ports.
    JA: URL または Origin ヘッダー文字列から正規化された 'scheme://host[:port]' を抽出し、既定ポートを省略する。
    """
    cleaned = (raw_url or "").strip()
    if not cleaned:
        return None
    try:
        parsed = urlsplit(cleaned)
        scheme = parsed.scheme.lower()
        hostname = parsed.hostname
        port = parsed.port
    except ValueError:
        return None
    if scheme not in {"http", "https"} or not parsed.netloc or not hostname:
        return None
    host_part = f"[{hostname.lower()}]" if ":" in hostname else hostname.lower()
    if port is None or (scheme == "http" and port == 80) or (scheme == "https" and port == 443):
        return f"{scheme}://{host_part}"
    return f"{scheme}://{host_part}:{port}"


def build_forwarded_origin_candidates(conn: HTTPConnection, fallback_scheme: str) -> set[str]:
    """
    EN: Build normalized origin candidates from X-Forwarded-Host, X-Forwarded-Proto, and X-Forwarded-Port headers.
    JA: X-Forwarded-Host / X-Forwarded-Proto / X-Forwarded-Port ヘッダーから正規化済みオリジン候補集合を生成する。
    """
    fwd_host = conn.headers.get("x-forwarded-host", "").split(",")[0].strip().lower()
    if not fwd_host:
        return set()
    fwd_proto = conn.headers.get("x-forwarded-proto", "").split(",")[0].strip().lower()
    fwd_port = conn.headers.get("x-forwarded-port", "").split(",")[0].strip()
    eff_scheme = fwd_proto if fwd_proto in {"http", "https"} else fallback_scheme
    schemes = [eff_scheme, "https"] if eff_scheme == "http" else [eff_scheme]

    try:
        parsed_host = urlsplit(f"{eff_scheme}://{fwd_host}")
        has_explicit_port = parsed_host.port is not None
    except ValueError:
        has_explicit_port = True

    candidates: set[str] = set()
    for sch in schemes:
        base_origin = _normalize_origin(f"{sch}://{fwd_host}")
        if base_origin:
            candidates.add(base_origin)
        if fwd_port.isdigit() and not has_explicit_port:
            with_port = _normalize_origin(f"{sch}://{fwd_host}:{fwd_port}")
            if with_port:
                candidates.add(with_port)

    return candidates


def is_allowed_origin(origin_or_referer: str, conn: HTTPConnection) -> bool:
    """
    EN: Validate an incoming Origin/Referer header against configured CORS origins and trusted same-origin hosts.
    JA: リクエストまたは WebSocket の Origin / Referer を許可オリジン一覧および同一オリジンホストと照合する。
    """
    candidate = _normalize_origin(origin_or_referer)
    if candidate is None:
        return False

    allowed_origins = {
        norm for raw in (settings.CORS_ORIGINS or []) if (norm := _normalize_origin(raw)) is not None
    }
    if candidate in allowed_origins:
        return True

    scheme = conn.url.scheme.lower()
    http_scheme = "https" if scheme in {"https", "wss"} else "http"
    host = conn.headers.get("host", "").strip().lower()
    if host:
        host_origin = _normalize_origin(f"{http_scheme}://{host}")
        if host_origin and candidate == host_origin:
            return True

    if is_trusted_proxy_request(conn):
        if candidate in build_forwarded_origin_candidates(conn, http_scheme):
            return True

    return False


class CSRFMiddleware:
    """
    EN: Pure ASGI middleware enforcing double-submit CSRF tokens and Origin validation on cookie-authenticated mutations.
    JA: Cookie 認証を用いた状態変更リクエストに対し Double-Submit CSRF トークンと Origin 検証を強制する ASGI ミドルウェア。
    """

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        method = str(scope.get("method") or "GET").upper()
        if method in _SAFE_METHODS:
            await self.app(scope, receive, send)
            return

        request = Request(scope)
        path = request.url.path.rstrip("/") or "/"
        if path in _CSRF_EXEMPT_PATHS:
            await self.app(scope, receive, send)
            return

        # EN: Bearer-header callers are immune to ambient browser cookie CSRF and retain API compatibility.
        # JA: Authorization Bearer ヘッダーを使用する通信は CSRF の影響を受けず既存の API/テスト互換性を維持する。
        auth_header = request.headers.get("authorization", "")
        if auth_header.lower().startswith("bearer "):
            await self.app(scope, receive, send)
            return

        access_cookie = request.cookies.get(ACCESS_COOKIE_NAME)
        if not access_cookie:
            await self.app(scope, receive, send)
            return

        origin_header = request.headers.get("origin") or request.headers.get("referer") or ""
        if origin_header and not is_allowed_origin(origin_header, request):
            logger.warning(
                "CSRF rejected request: origin mismatch (path=%s, origin=%s, host=%s, forwarded_host=%s, forwarded_proto=%s, trusted_proxy=%s, peer_ip=%s)",
                path,
                origin_header,
                request.headers.get("host", ""),
                request.headers.get("x-forwarded-host", ""),
                request.headers.get("x-forwarded-proto", ""),
                is_trusted_proxy_request(request),
                get_peer_ip(request),
            )
            resp = JSONResponse(status_code=403, content={"detail": "i18n:auth.csrf_invalid"})
            await resp(scope, receive, send)
            return

        csrf_cookie = request.cookies.get(CSRF_COOKIE_NAME, "")
        csrf_header = request.headers.get(CSRF_HEADER_NAME, "")
        if not csrf_cookie or not csrf_header or not hmac.compare_digest(csrf_cookie, csrf_header):
            reason = (
                "missing_cookie"
                if not csrf_cookie
                else ("missing_header" if not csrf_header else "token_mismatch")
            )
            logger.warning(
                "CSRF rejected request: %s (path=%s, host=%s, peer_ip=%s)",
                reason,
                path,
                request.headers.get("host", ""),
                get_peer_ip(request),
            )
            resp = JSONResponse(status_code=403, content={"detail": "i18n:auth.csrf_invalid"})
            await resp(scope, receive, send)
            return

        await self.app(scope, receive, send)
