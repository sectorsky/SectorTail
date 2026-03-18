"""Auth router"""
from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from datetime import datetime, timezone
from database import get_db
from models import User, AuditLog
from schemas import LoginRequest, TokenResponse
from core.security import verify_password, create_access_token, get_current_user

router = APIRouter()


@router.post("/login", response_model=TokenResponse)
async def login(request: Request, form: OAuth2PasswordRequestForm = Depends(), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.username == form.username))
    user = result.scalar_one_or_none()
    if not user or not verify_password(form.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled")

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
    return {
        "id": current_user.id,
        "username": current_user.username,
        "display_name": current_user.display_name,
        "role": current_user.role,
        "language_preference": current_user.language_preference or "",
    }


@router.post("/logout")
async def logout():
    return {"message": "Logged out"}
