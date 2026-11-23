"""
EN: Core security utilities including JWT verification, password hashing, and role-based access control (RBAC).
JA: JWT検証、パスワードハッシュ化、およびロール基準アクセス制御 (RBAC) を含むコアセキュリティユーティリティ。
"""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import Depends, Header, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from joserfc import jwt
from joserfc.errors import ClaimError, DecodeError, InvalidPayloadError
from joserfc.jwk import import_key
from joserfc.jwt import JWTClaimsRegistry

from core.config import settings

password_hasher = PasswordHasher()
# EN: auto_error=False ensures missing tokens raise customized i18n 401 exceptions instead of default English errors.
# JA: auto_error=False によりトークン欠落時にFastAPI既定の英語エラーではなくi18nキー付き401を独自に発生させる。
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)
# EN: Optional authentication scheme for dual-mode endpoints (e.g. download tickets or Bearer headers).
# JA: ダウンロードチケット等の二重認証方式に対応したオプショナル認証スキーム。未提示時はNoneを返す。
oauth2_scheme_optional = OAuth2PasswordBearer(
    tokenUrl="/api/auth/login",
    auto_error=False,
)


def _get_jwt_key():
    """
    EN: Import the application secret key as an octet sequence for HMAC signing.
    JA: HMAC署名検証用にアプリケーションのシークレットキーをインポートする。
    """
    return import_key(settings.SECRET_KEY, key_type="oct")


def decode_access_token(token: str) -> dict[str, Any]:
    """
    EN: Decode and validate claims of a signed JWT access token.
    JA: 署名済みJWTアクセストークンのクレームをデコードおよび検証する。
    """
    token_obj = jwt.decode(token, _get_jwt_key(), algorithms=[settings.JWT_ALGORITHM])
    claims = dict(token_obj.claims)
    JWTClaimsRegistry(
        sub={"essential": True},
        exp={"essential": True},
    ).validate(claims)
    return claims


def hash_password(password: str) -> str:
    """
    EN: Hash a plaintext password using the Argon2id password hashing algorithm.
    JA: Argon2id アルゴリズムを使用して平文パスワードを安全にハッシュ化する。
    """
    return password_hasher.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    """
    EN: Verify a plaintext candidate password against an Argon2 password hash.
    JA: 平文の候補パスワードをArgon2ハッシュと照合・検証する。
    """
    try:
        return password_hasher.verify(hashed, plain)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def create_access_token(data: dict[str, Any], expires_delta: timedelta | None = None) -> str:
    """
    EN: Generate a cryptographically signed JWT access token containing a unique jti and expiration.
    JA: 一意のjtiおよび有効期限を含む暗号署名付きJWTアクセストークンを生成する。
    """
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(minutes=settings.JWT_EXPIRE_MINUTES))
    to_encode.update(
        {
            "iat": int(datetime.now(timezone.utc).timestamp()),
            "exp": int(expire.timestamp()),
            # EN: Unique JWT ID for tracking sessions within the session registry.
            # JA: セッションレジストリで発行済みトークンを一意追跡するためのJWT ID。
            "jti": uuid.uuid4().hex,
        }
    )
    return jwt.encode({"alg": settings.JWT_ALGORITHM}, to_encode, _get_jwt_key())


async def authenticate_token(db, token: str):
    """
    EN: Authenticate and resolve an active User instance from a raw JWT access token string.
    JA: 生のJWTアクセストークン文字列を検証し、有効なUserインスタンスを解決する共通本体。
    """
    from models import User
    from sqlalchemy import select

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="i18n:auth.invalid_credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        claims = decode_access_token(token)
        username = claims.get("sub")
        if not username:
            raise credentials_exception from None
    except (DecodeError, ClaimError, InvalidPayloadError):
        raise credentials_exception from None

    # EN: Scope-bound tokens (e.g. MFA pending or reauth) are rejected on regular APIs.
    # JA: スコープ付きトークン (MFA入力待ちや再認証トークン) は通常APIでは拒否する。
    if claims.get("scope"):
        raise credentials_exception from None
    result = await db.execute(select(User).where(User.username == username))
    user = result.scalar_one_or_none()

    # EN: Disabled or inactive accounts cannot access APIs with existing tokens.
    # JA: 無効化されたアカウントは既存トークンであってもアクセスできない。
    if user is None or not user.is_active:
        raise credentials_exception from None

    # EN: Check password change revocation timestamps.
    # JA: パスワード変更等に伴うセッション失効タイムスタンプを判定する。
    from services import session_service

    if session_service.is_token_revoked(claims, user):
        raise credentials_exception from None

    # EN: Check active session registry for token validity.
    # JA: セッションレジストリを用いてトークンの有効状態を確認する。
    from services import session_registry

    jti = claims.get("jti")
    if jti and not await session_registry.is_session_active(db, user, jti):
        raise credentials_exception from None
    return user


async def get_current_user(
    token: str | None = Depends(oauth2_scheme),
):
    """
    EN: FastAPI dependency resolving the currently authenticated user from Bearer header.
    JA: Bearerヘッダーから現在認証されているユーザーを解決するFastAPI依存関数。
    """
    from database import get_db

    if not token:
        # EN: Raise i18n-keyed 401 response for unauthenticated requests.
        # JA: 未認証リクエストに対してi18nキー付きの401例外を発生させる。
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="i18n:auth.not_authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    async for db in get_db():
        return await authenticate_token(db, token)


async def require_admin(current_user=Depends(get_current_user)):  # noqa: B008
    """
    EN: FastAPI dependency restricting endpoint access to administrative users only.
    JA: 管理者ロールを持つユーザーのみにアクセスを制限するFastAPI依存関数。
    """
    if current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="i18n:auth.admin_required")
    return current_user


# ────────────────────────────────────────────────────────────
# EN: Permission key based dependency functions
# JA: 権限キーに基づくFastAPI依存関数
# ────────────────────────────────────────────────────────────
def require_permission(key: str) -> Callable:
    """
    EN: Factory returning a FastAPI dependency that verifies whether the user possesses the required permission key.
    JA: ユーザーが指定された権限キーを保持しているかを検証するFastAPI依存関数を生成して返す。
    """

    async def _dep(current_user=Depends(get_current_user)):  # noqa: B008
        if getattr(current_user, "role", "user") == "admin":
            return current_user
        from database import get_db
        from services import permission_service as perms

        async for db in get_db():
            ok = await perms.user_has_permission(db, current_user, key)
            if not ok:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"i18n:auth.permission_required?key={key}",
                )
            return current_user
        raise HTTPException(status_code=500, detail="i18n:common.internal_error")

    return _dep


def require_any_permission(*keys: str) -> Callable:
    """
    EN: Factory returning a FastAPI dependency requiring the user to hold at least one global permission key.
    JA: 指定されたグローバル権限キーのいずれか 1 つ以上を保持していることを検証する FastAPI 依存関数を返す。
    """

    async def _dep(current_user=Depends(get_current_user)):  # noqa: B008
        if getattr(current_user, "role", "user") == "admin":
            return current_user
        from database import get_db
        from services import permission_service as perms

        async for db in get_db():
            for key in keys:
                if await perms.user_has_permission(db, current_user, key):
                    return current_user
            joined = ",".join(keys)
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"i18n:auth.permission_required?key={joined}",
            )
        raise HTTPException(status_code=500, detail="i18n:common.internal_error")

    return _dep


# ────────────────────────────────────────────────────────────
# EN: Server-scoped permissions and step-up reauthentication dependencies
# JA: サーバー単位権限およびステップアップ再認証依存関数
# ────────────────────────────────────────────────────────────
async def require_reauth(
    current_user=Depends(get_current_user),  # noqa: B008
    x_reauth_token: str | None = Header(default=None, alias="X-Reauth-Token"),
):
    """
    EN: FastAPI dependency enforcing step-up reauthentication via X-Reauth-Token for sensitive operations.
    JA: 機密性の高い破壊的操作に対してX-Reauth-Tokenによるステップアップ再認証を強制するFastAPI依存関数。
    """
    from services import session_service
    from services.mfa_service import REAUTH_SCOPE

    if not x_reauth_token:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="i18n:auth.reauth_required",
        )
    try:
        claims = decode_access_token(x_reauth_token)
    except (DecodeError, ClaimError, InvalidPayloadError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="i18n:auth.invalid_reauth_token",
        ) from None
    if claims.get("scope") != REAUTH_SCOPE or claims.get("sub") != current_user.username:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="i18n:auth.invalid_reauth_token",
        )
    if session_service.is_token_revoked(claims, current_user):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="i18n:auth.invalid_reauth_token",
        )
    return current_user


def require_server_permission(key: str) -> Callable:
    """
    EN: Factory returning a FastAPI dependency that verifies permissions scoped to a specific server instance.
    JA: 特定のサーバーインスタンスにスコープされた権限をロールおよびサーバースコープから検証する依存関数を返す。
    """

    async def _dep(server_id: str, current_user=Depends(get_current_user)):  # noqa: B008
        if getattr(current_user, "role", "user") == "admin":
            return current_user
        from database import get_db
        from services import permission_service as perms

        async for db in get_db():
            # EN: Evaluate server-scoped permission considering direct grants, group grants, and role scopes.
            # JA: 個別付与/拒否、グループ権限、およびロールサーバースコープを総合評価する。
            ok = await perms.user_has_server_permission(db, current_user, key, server_id)
            if not ok:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"i18n:api.servers.forbidden_scope?key={key}",
                )
            return current_user
        raise HTTPException(status_code=500, detail="i18n:common.internal_error")

    return _dep
