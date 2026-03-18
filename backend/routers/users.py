"""Users router"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List
from database import get_db
from models import User
from schemas import UserCreate, UserUpdate, UserOut
from core.security import require_admin, get_current_user, hash_password

router = APIRouter()


@router.get("/", response_model=List[UserOut])
async def list_users(db: AsyncSession = Depends(get_db), current_user=Depends(require_admin)):
    result = await db.execute(select(User))
    return result.scalars().all()


@router.post("/", response_model=UserOut)
async def create_user(payload: UserCreate, db: AsyncSession = Depends(get_db), current_user=Depends(require_admin)):
    result = await db.execute(select(User).where(User.username == payload.username))
    if result.scalar_one_or_none():
        raise HTTPException(400, detail="Username already in use")
    user = User(
        username=payload.username,
        hashed_password=hash_password(payload.password),
        display_name=payload.display_name,
        role=payload.role,
        allowed_servers=payload.allowed_servers,
        language_preference=payload.language_preference,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


@router.patch("/me/language", response_model=UserOut)
async def update_my_language(
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """ログイン中のユーザー自身の言語設定を更新する"""
    lang = body.get("language_preference", "")
    import re
    if lang and not re.match(r'^[a-zA-Z]{2,3}_[a-zA-Z]{2,3}$', lang):
        raise HTTPException(400, detail=f"Invalid language code: {lang}")
    current_user.language_preference = lang
    await db.commit()
    await db.refresh(current_user)
    return current_user


@router.patch("/{user_id}", response_model=UserOut)
async def update_user(
    user_id: str,
    payload: UserUpdate,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(404)
    data = payload.model_dump(exclude_none=True)
    if "password" in data:
        user.hashed_password = hash_password(data.pop("password"))
    for k, v in data.items():
        setattr(user, k, v)
    await db.commit()
    await db.refresh(user)
    return user


@router.delete("/{user_id}")
async def delete_user(user_id: str, db: AsyncSession = Depends(get_db), current_user=Depends(require_admin)):
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(404)
    if user.username == "admin":
        raise HTTPException(400, detail="Cannot delete admin user")
    await db.delete(user)
    await db.commit()
    return {"message": "Deleted"}
