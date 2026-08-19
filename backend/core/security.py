"""Security utilities: JWT, password hashing, RBAC."""
from datetime import datetime, timedelta, timezone
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from joserfc import jwt
from joserfc.errors import ClaimError, DecodeError, InvalidPayloadError
from joserfc.jwk import import_key
from joserfc.jwt import JWTClaimsRegistry
from core.config import settings

password_hasher = PasswordHasher()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def _get_jwt_key():
    return import_key(settings.SECRET_KEY, key_type="oct")


def decode_access_token(token: str) -> dict[str, Any]:
    token_obj = jwt.decode(token, _get_jwt_key())
    claims = dict(token_obj.claims)
    JWTClaimsRegistry(
        sub={"essential": True},
        exp={"essential": True},
    ).validate(claims)
    return claims


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return password_hasher.verify(hashed, plain)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def create_access_token(data: dict[str, Any], expires_delta: timedelta | None = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.JWT_EXPIRE_MINUTES)
    )
    to_encode.update({
        "iat": int(datetime.now(timezone.utc).timestamp()),
        "exp": int(expire.timestamp()),
    })
    return jwt.encode({"alg": settings.JWT_ALGORITHM}, to_encode, _get_jwt_key())


async def get_current_user(
    token: str = Depends(oauth2_scheme),
):
    from database import get_db
    from models import User
    from sqlalchemy import select

    async for db in get_db():
        # [i18n 化] ハードコードされていた日本語メッセージを i18n キー形式に変更。
        # フロントの extractErrorMessage() が 'i18n:' プレフィックスを検出して翻訳する。
        credentials_exception = HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="i18n:auth.invalid_credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
        try:
            claims = decode_access_token(token)
            username = claims.get("sub")
            if not username:
                raise credentials_exception
        except (DecodeError, ClaimError, InvalidPayloadError):
            raise credentials_exception

        result = await db.execute(select(User).where(User.username == username))
        user = result.scalar_one_or_none()
        # disabled ユーザーはログイン後も既存トークンでアクセスできない。
        if user is None or not user.is_active:
            raise credentials_exception
        # [今回追加] セッション失効判定。disabled 化 / パスワード変更で
        # token_invalid_before が更新されると、それより前に発行された JWT は拒否される。
        from services import session_service
        if session_service.is_token_revoked(claims, user):
            raise credentials_exception
        return user


async def require_admin(current_user=Depends(get_current_user)):
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="i18n:auth.admin_required"
        )
    return current_user
