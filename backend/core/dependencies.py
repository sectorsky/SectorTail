"""
EN: FastAPI dependency injection type aliases for database sessions, authentication, and security scopes.
JA: データベースセッション、認証、およびセキュリティスコープのためのFastAPI依存性注入型エイリアス。
"""

from typing import Annotated, Any, Optional

from database import get_db
from fastapi import Depends
from models import User
from sqlalchemy.ext.asyncio import AsyncSession

from core.security import (
    get_current_user,
    oauth2_scheme,
    oauth2_scheme_optional,
    require_admin,
    require_reauth,
)

DbSession = Annotated[AsyncSession, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]
AdminUser = Annotated[User, Depends(require_admin)]
ReauthDep = Annotated[Any, Depends(require_reauth)]
OauthToken = Annotated[str, Depends(oauth2_scheme)]
OptionalOauthToken = Annotated[Optional[str], Depends(oauth2_scheme_optional)]
