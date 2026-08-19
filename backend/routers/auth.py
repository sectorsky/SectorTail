"""Auth router

[今回拡張]
  - /me が permission_level / status (active|disabled) / is_active も返すように拡張。
    フロントの権限制御・表示に利用する。既存フィールドは全て維持。
  - ログアウト時に監査ログを記録するようにした (トークン破棄自体は従来通り
    フロント側の Cookie 削除で行う。サーバー側方式は壊さない)。
  - エラーメッセージのハードコード日本語/英語を i18n キー形式に変更。
"""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from core.security import create_access_token, get_current_user, verify_password
from database import get_db
from models import AuditLog, User
from schemas import TokenResponse

router = APIRouter()


@router.post("/login", response_model=TokenResponse)
async def login(request: Request, form: OAuth2PasswordRequestForm = Depends(), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.username == form.username))
    user = result.scalar_one_or_none()
    if not user or not verify_password(form.password, user.hashed_password):
        # [i18n 化] フロントが 'i18n:' キーを翻訳して表示する。
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="i18n:auth.invalid_login")
    if not user.is_active:
        # disabled ユーザーはログインできない。
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="i18n:auth.account_disabled")

    token = create_access_token({"sub": user.username})

    # 最終ログイン時刻更新 (UTC で保存)
    await db.execute(update(User).where(User.id == user.id).values(last_login=datetime.now(timezone.utc)))
    # 監査ログ
    ip = request.client.host if request.client else "unknown"
    db.add(AuditLog(user_id=user.id, action="login", target=user.username, ip_address=ip))
    await db.commit()

    return TokenResponse(access_token=token)


@router.get("/me")
async def me(current_user=Depends(get_current_user)):
    """[今回拡張] 現在ログイン中ユーザーの情報。権限制御に必要な項目を追加。"""
    return {
        "id": current_user.id,
        "username": current_user.username,
        "display_name": current_user.display_name,
        "role": current_user.role,
        "is_active": current_user.is_active,
        "status": "active" if current_user.is_active else "disabled",
        "permission_level": current_user.permission_level,
        "language_preference": current_user.language_preference or "",
    }


@router.post("/logout")
async def logout(request: Request, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """[今回拡張] ログアウトを監査ログに記録する。

    トークン失効は JWT の性質上サーバー側で個別に行わず、フロントの
    Cookie 削除 + (必要に応じて token_invalid_before 更新) で担保する。
    未ログイン (無効トークン) の場合は 401 となり、従来の挙動と整合する。
    """
    ip = request.client.host if request.client else "unknown"
    db.add(AuditLog(user_id=current_user.id, action="logout", target=current_user.username, ip_address=ip))
    await db.commit()
    return {"message": "Logged out"}
