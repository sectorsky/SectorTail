"""
EN: User profile self-service router for language settings, password changes, and personal data export.
JA: 言語設定、パスワード変更、および個人データエクスポートを処理するユーザー自己プロファイルルーター。
"""

import re
from typing import Optional

from core.dependencies import CurrentUser, DbSession
from core.security import hash_password, verify_password
from fastapi import APIRouter, HTTPException, Request
from models import AuditLog, User
from schemas import PasswordChangeSelf, RoleBrief, UserOut
from services import permission_service as perms
from services import session_service as sessions
from services import user_service as us
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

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
    """
    EN: Construct an HTTPException containing a standardized i18n translation key.
    JA: 国際化 (i18n) 翻訳キーを含む HTTPException を構築する。
    """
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


async def _get_self(db: AsyncSession, user_id: str) -> User:
    """
    EN: Fetch the current user attached to the active database session.
    JA: アクティブなデータベースセッションに紐付いたユーザー自身を再取得する。
    """
    result = await db.execute(select(User).where(User.id == user_id))
    me = result.scalar_one_or_none()
    if not me:
        raise _err(404, "users.error_not_found")
    return me


@me_router.patch("/me/language", response_model=UserOut)
async def update_my_language(
    *,
    body: dict,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Update the authenticated user's preferred language code.
    JA: ログイン中のユーザー自身の優先言語設定を更新する。
    """
    lang = body.get("language_preference", "")
    if lang and not re.match(r"^[a-z]{2,3}_[A-Z]{2,4}$", lang):
        # EN: Validate language code format / JA: 言語コード形式の検証
        raise _err(400, "users.error_invalid_language")
    # EN: Verify that translation dictionary file exists / JA: 翻訳辞書ファイルの存在を確認
    if lang:
        from pathlib import Path

        lang_dir = Path(__file__).resolve().parents[2] / "data" / "lang"
        if not (lang_dir / f"{lang}.json").is_file():
            raise _err(404, "users.error_language_not_found")
    # EN: Re-acquire user instance attached to active DB session / JA: アクティブDBセッションに紐付いたインスタンスを再取得して更新
    me = await _get_self(db, current_user.id)
    me.language_preference = lang
    await db.commit()
    await db.refresh(me)
    # /auth/me と同様に roles / permissions を同梱した UserOut を返す。
    roles = await perms.user_roles(db, me)
    permissions = await perms.user_permissions(db, me)
    return {
        "id": me.id,
        "username": me.username,
        "display_name": me.display_name,
        "role": me.role,
        "is_active": me.is_active,
        "language_preference": me.language_preference or "",
        "permission_level": me.permission_level,
        "created_at": me.created_at,
        "updated_at": me.updated_at,
        "last_login": me.last_login,
        "roles": [RoleBrief.model_validate(r).model_dump() for r in roles],
        "permissions": sorted(permissions),
    }


@me_router.get("/me/permission-grants")
async def list_my_permission_grants(
    *,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: List all direct permission grants assigned to the authenticated user.
    JA: ログイン中ユーザー自身に割り当てられている個別権限一覧を取得する。
    """
    return await perms.list_user_grants(db, current_user)


@me_router.get("/me/effective-permissions")
async def get_my_effective_permissions(
    *,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Retrieve effective merged permissions for the authenticated user.
    JA: ログイン中ユーザー自身の実効権限一覧を取得する。
    """
    entries = await perms.user_effective_permissions(db, current_user)
    return {"permissions": entries}


@me_router.post("/me/password")
async def change_my_password(
    *,
    payload: PasswordChangeSelf,
    request: Request,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Change authenticated user's own password and revoke active sessions.
    JA: ログイン中ユーザー自身のパスワードを変更し、既存のアクティブセッションを失効させる。
    """
    me = await _get_self(db, current_user.id)
    if not verify_password(payload.current_password, me.hashed_password):
        raise _err(400, "users.error_wrong_current_password")
    if key := us.validate_password_strength(payload.new_password):
        raise _err(400, key)
    me.hashed_password = hash_password(payload.new_password)
    await sessions.invalidate_user_sessions(db, me)
    _audit(db, me, "user.password_change", me.username, request)
    await db.commit()
    return {"message": "ok"}


@me_router.get("/me/data-export")
async def export_my_data(
    *,
    request: Request,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Export authenticated user's account metadata, roles, and grants as JSON.
    JA: ログイン中ユーザーのアカウント情報、ロール、および個別権限をJSON形式でエクスポートする。
    """
    me = await _get_self(db, current_user.id)
    roles = await perms.user_roles(db, me)
    grants = await perms.list_user_grants(db, me)
    _audit(db, me, "user.data_export", me.username, request)
    await db.commit()
    return {
        "user": {
            "id": me.id,
            "username": me.username,
            "display_name": me.display_name,
            "role": me.role,
            "is_active": me.is_active,
            "permission_level": me.permission_level,
            "language_preference": me.language_preference,
            "created_at": me.created_at.isoformat() if me.created_at else None,
            "last_login": me.last_login.isoformat() if me.last_login else None,
        },
        "roles": [{"id": r.id, "name": r.name} for r in roles],
        "permission_grants": [
            {
                "permission_key": g["permission_key"],
                "effect": g["effect"],
                "server_id": g["server_id"],
                "expires_at": g["expires_at"].isoformat() if g["expires_at"] else None,
                "reason": g["reason"],
            }
            for g in grants
        ],
    }
