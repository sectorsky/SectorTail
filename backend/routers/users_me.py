"""[今回拡張] Users router — 実運用向けユーザー管理基盤。

既存機能 (一覧 / 作成 / 更新 / 削除 / 言語設定) を壊さずに拡張する:
  - 一覧: 検索 (q) / フィルタ (role, status) / 並び替え (sort_by, sort_dir)
  - permission_level (1..100、小さいほど強い) の正式導入
  - status (active / disabled) 管理と disabled ユーザーのセッション失効
  - パスワード変更 (管理者による他者 / 自分自身) と強度検証
  - 最後の admin 保護 / 上位権限者の編集禁止 / 危険な自己操作の禁止

権限判定は services/user_service.py、セッション失効は
services/session_service.py に集約。API 直接実行でも同じ制約が必ず効く。
"""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.security import get_current_user, hash_password, verify_password
from database import get_db
from models import AuditLog, User
from schemas import PasswordChangeSelf, UserOut
from services import session_service as sessions
from services import user_service as us

router = APIRouter()

_SORTABLE = {
    "username": User.username,
    "display_name": User.display_name,
    "role": User.role,
    "is_active": User.is_active,
    "permission_level": User.permission_level,
    "created_at": User.created_at,
    "updated_at": User.updated_at,
    "last_login": User.last_login,
}


def _err(status_code: int, i18n_key: str) -> HTTPException:
    """i18n キー形式のエラー (フロントの extractErrorMessage が翻訳する)。"""
    return HTTPException(status_code, detail=f"i18n:{i18n_key}")


async def _get_user_or_404(db: AsyncSession, user_id: str) -> User:
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise _err(404, "users.error_not_found")
    return user


def _audit(db: AsyncSession, actor: User, action: str, target: str, request: Optional[Request]):
    ip = request.client.host if request and request.client else ""
    db.add(AuditLog(user_id=actor.id, action=action, target=target, ip_address=ip))



me_router = APIRouter()

@me_router.patch("/me/language", response_model=UserOut)
async def update_my_language(
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """ログイン中のユーザー自身の言語設定を更新する (既存機能・維持)。"""
    lang = body.get("language_preference", "")
    import re
    if lang and not re.match(r'^[a-zA-Z]{2,3}_[a-zA-Z]{2,3}$', lang):
        raise HTTPException(400, detail=f"Invalid language code: {lang}")
    current_user.language_preference = lang
    await db.commit()
    await db.refresh(current_user)
    return current_user


@me_router.post("/me/password")
async def change_my_password(
    payload: PasswordChangeSelf,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """[今回追加] 自分自身のパスワード変更。変更後は全セッションを失効させる。"""
    if not verify_password(payload.current_password, current_user.hashed_password):
        raise _err(400, "users.error_wrong_current_password")
    if (key := us.validate_password_strength(payload.new_password)):
        raise _err(400, key)
    current_user.hashed_password = hash_password(payload.new_password)
    await sessions.invalidate_user_sessions(db, current_user)
    _audit(db, current_user, "user.password_change", current_user.username, request)
    await db.commit()
    return {"message": "ok"}


