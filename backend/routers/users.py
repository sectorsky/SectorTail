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
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.security import get_current_user, hash_password, require_admin, verify_password
from database import get_db
from models import AuditLog, User
from schemas import (
    PasswordChangeAdmin, PasswordChangeSelf, UserCreate, UserOut, UserUpdate,
)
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


@router.get("/", response_model=List[UserOut])
async def list_users(
    q: Optional[str] = None,
    role: Optional[str] = None,
    status: Optional[str] = Query(default=None),
    sort_by: str = "username",
    sort_dir: str = "asc",
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    """[拡張] ユーザー一覧。検索・フィルタ・並び替えに対応。"""
    stmt = select(User)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(User.username.like(like), User.display_name.like(like)))
    if role in ("admin", "user"):
        stmt = stmt.where(User.role == role)
    if status == "active":
        stmt = stmt.where(User.is_active.is_(True))
    elif status == "disabled":
        stmt = stmt.where(User.is_active.is_(False))
    col = _SORTABLE.get(sort_by, User.username)
    stmt = stmt.order_by(col.desc() if sort_dir == "desc" else col.asc())
    result = await db.execute(stmt)
    return result.scalars().all()


@router.post("/", response_model=UserOut)
async def create_user(
    payload: UserCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    result = await db.execute(select(User).where(User.username == payload.username))
    if result.scalar_one_or_none():
        raise _err(400, "users.error_username_taken")
    if payload.role not in ("admin", "user"):
        raise _err(400, "users.error_invalid_role")
    if (key := us.validate_password_strength(payload.password)):
        raise _err(400, key)
    # admin として作成する場合は常に最上位レベルに揃える。
    level = us.ADMIN_PERMISSION if payload.role == "admin" else payload.permission_level
    user = User(
        username=payload.username,
        hashed_password=hash_password(payload.password),
        display_name=payload.display_name,
        role=payload.role,
        allowed_servers=payload.allowed_servers,
        language_preference=payload.language_preference,
        permission_level=level,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    _audit(db, current_user, "user.create", user.username, request)
    await db.commit()
    return user


@router.patch("/{user_id}", response_model=UserOut)
async def update_user(
    user_id: str,
    payload: UserUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    """[拡張] ユーザー編集。権限階層・自己操作・最後の admin 保護を強制する。"""
    target = await _get_user_or_404(db, user_id)
    if not us.can_edit(current_user, target):
        raise _err(403, "users.error_cannot_edit_privileged")
    data = payload.model_dump(exclude_none=True)

    # ── 管理区分 (role) 変更 ──
    new_role = data.pop("role", None)
    if new_role is not None and new_role != target.role:
        if new_role not in ("admin", "user"):
            raise _err(400, "users.error_invalid_role")
        ok, key = us.can_change_role(current_user, target, new_role)
        if not ok:
            raise _err(403, key)
        if us.is_admin(target) and new_role != "admin" and await us.is_last_active_admin(db, target):
            raise _err(400, "users.error_last_admin")
        target.role = new_role
        if new_role == "admin":
            target.permission_level = us.ADMIN_PERMISSION

    # ── permission_level 変更 (admin には適用しない) ──
    new_level = data.pop("permission_level", None)
    if new_level is not None and target.role != "admin":
        if not us.is_admin(current_user) and new_level < us.effective_rank(current_user):
            # 自分より強いレベルは付与できない (将来の権限委譲でも同じ判定を再利用)。
            raise _err(403, "users.error_cannot_grant_higher_permission")
        target.permission_level = new_level

    # ── status (active / disabled) 変更 ──
    new_active = data.pop("is_active", None)
    if new_active is not None and new_active != target.is_active:
        if not new_active:
            ok, key = await us.can_disable(current_user, target, db)
            if not ok:
                raise _err(400, key)
            target.is_active = False
            # disabled 化されたユーザーの既存セッションを無効化する。
            await sessions.invalidate_user_sessions(db, target)
        else:
            target.is_active = True

    # ── パスワード変更 (管理者による他者変更、後方互換のため PATCH でも受ける) ──
    new_password = data.pop("password", None)
    if new_password:
        if (key := us.validate_password_strength(new_password)):
            raise _err(400, key)
        target.hashed_password = hash_password(new_password)
        await sessions.invalidate_user_sessions(db, target)
        _audit(db, current_user, "user.password_reset", target.username, request)

    # ── 残りの一般項目 ──
    for k, v in data.items():
        if k in ("display_name", "allowed_servers", "language_preference"):
            setattr(target, k, v)

    _audit(db, current_user, "user.update", target.username, request)
    await db.commit()
    await db.refresh(target)
    return target


@router.post("/{user_id}/password")
async def admin_reset_password(
    user_id: str,
    payload: PasswordChangeAdmin,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    """[今回追加] 管理者による他ユーザーのパスワード変更。対象セッションは失効。"""
    target = await _get_user_or_404(db, user_id)
    if not us.can_edit(current_user, target):
        raise _err(403, "users.error_cannot_edit_privileged")
    if (key := us.validate_password_strength(payload.new_password)):
        raise _err(400, key)
    target.hashed_password = hash_password(payload.new_password)
    await sessions.invalidate_user_sessions(db, target)
    _audit(db, current_user, "user.password_reset", target.username, request)
    await db.commit()
    return {"message": "ok"}


@router.delete("/{user_id}")
async def delete_user(
    user_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    target = await _get_user_or_404(db, user_id)
    # 既存挙動の維持: 初期 admin ユーザー (username == "admin") は削除不可。
    if target.username == "admin":
        raise _err(400, "users.error_cannot_delete_admin")
    ok, key = await us.can_delete(current_user, target, db)
    if not ok:
        raise _err(400, key)
    await sessions.invalidate_user_sessions(db, target)
    _audit(db, current_user, "user.delete", target.username, request)
    await db.delete(target)
    await db.commit()
    return {"message": "Deleted"}
