"""Security utilities: JWT, password hashing, RBAC

[Fix①] bcrypt / passlib 互換性パッチ:
  passlib 1.7.4 は bcrypt の内部属性 bcrypt.__about__.__version__ を参照するが、
  bcrypt 4.x 系ではこの属性が削除されたため AttributeError が発生する。
  起動時に warnings として表示されるが機能自体は動作する。
  根本修正は requirements.txt で bcrypt==4.0.1 に固定することだが、
  既存環境への対応として __about__ を持たない場合にダミー属性を注入するパッチを追加。
"""
import types
import warnings

# ── bcrypt.__about__ 互換性パッチ ──────────────────────────────────────
# passlib 1.7.4 が参照する bcrypt.__about__.__version__ を安全に注入する。
# これにより "AttributeError: module 'bcrypt' has no attribute '__about__'"
# の WARNING/ERROR が起動ログに出力されなくなる。
try:
    import bcrypt as _bcrypt
    if not hasattr(_bcrypt, '__about__'):
        _about = types.ModuleType('bcrypt.__about__')
        _about.__version__ = getattr(_bcrypt, '__version__', '4.0.1')
        _bcrypt.__about__ = _about  # type: ignore[attr-defined]
except ImportError:
    pass
# ──────────────────────────────────────────────────────────────────────

from datetime import datetime, timedelta, timezone
from typing import Optional
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession
from core.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.JWT_EXPIRE_MINUTES)
    )
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


async def get_current_user(
    token: str = Depends(oauth2_scheme),
):
    from database import get_db
    from models import User
    from sqlalchemy import select

    async for db in get_db():
        credentials_exception = HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="認証情報が無効です",
            headers={"WWW-Authenticate": "Bearer"},
        )
        try:
            payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
            username: str = payload.get("sub")
            if username is None:
                raise credentials_exception
        except JWTError:
            raise credentials_exception

        result = await db.execute(select(User).where(User.username == username))
        user = result.scalar_one_or_none()
        if user is None or not user.is_active:
            raise credentials_exception
        return user


async def require_admin(current_user=Depends(get_current_user)):
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="管理者権限が必要です"
        )
    return current_user
