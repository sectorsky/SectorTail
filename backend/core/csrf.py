# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: HttpOnly session cookie management, double-submit CSRF protection, and Origin verification utilities.
JA: HttpOnly セッション Cookie 管理、Double-Submit CSRF 保護ミドルウェア、および Origin 検証ユーティリティ。
"""

from __future__ import annotations

import hmac
import secrets
from urllib.parse import urlsplit

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.requests import HTTPConnection

from core.config import settings

ACCESS_COOKIE_NAME = "st_access_token"
CSRF_COOKIE_NAME = "st_csrf_token"
CSRF_HEADER_NAME = "X-CSRF-Token"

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
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        max_age=max_age,
        path="/",
        httponly=False,
        samesite="lax",
        secure=secure,
    )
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


def _normalize_origin(raw_url: str) -> str | None:
    """
    EN: Extract normalized lowercase 'scheme://netloc' origin from a URL or Origin header value.
    JA: URL または Origin ヘッダー文字列から正規化された小文字の 'scheme://netloc' を抽出する。
    """
    cleaned = (raw_url or "").strip()
    if not cleaned:
        return None
    try:
        parsed = urlsplit(cleaned)
    except ValueError:
        return None
    scheme = parsed.scheme.lower()
    netloc = parsed.netloc.lower()
    if scheme not in {"http", "https"} or not netloc:
        return None
    return f"{scheme}://{netloc}"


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
    if host and candidate == f"{http_scheme}://{host}":
        return True

    trusted_hosts = {h.strip() for h in (settings.PROXY_TRUSTED_HOSTS or "").split(",") if h.strip()}
    client_host = conn.client.host if conn.client else ""
    if client_host and client_host in trusted_hosts:
        fwd_host = conn.headers.get("x-forwarded-host", "").split(",")[0].strip().lower()
        fwd_proto = conn.headers.get("x-forwarded-proto", "").split(",")[0].strip().lower()
        eff_scheme = fwd_proto if fwd_proto in {"http", "https"} else http_scheme
        if fwd_host and candidate == f"{eff_scheme}://{fwd_host}":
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
            resp = JSONResponse(status_code=403, content={"detail": "i18n:auth.csrf_invalid"})
            await resp(scope, receive, send)
            return

        csrf_cookie = request.cookies.get(CSRF_COOKIE_NAME, "")
        csrf_header = request.headers.get(CSRF_HEADER_NAME, "")
        if not csrf_cookie or not csrf_header or not hmac.compare_digest(csrf_cookie, csrf_header):
            resp = JSONResponse(status_code=403, content={"detail": "i18n:auth.csrf_invalid"})
            await resp(scope, receive, send)
            return

        await self.app(scope, receive, send)
