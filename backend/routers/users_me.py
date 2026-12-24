# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: User profile self-service router for language settings, password changes, and personal data export.
JA: 言語設定、パスワード変更、および個人データエクスポートを処理するユーザー自己プロファイルルーター。
"""

import re
from typing import Optional

from core.dependencies import CurrentUser, DbSession, OauthToken
from core.rate_limiter import limiter
from core.security import decode_access_token, hash_password, verify_password
from database import remove_admin_recovery_password_file, remove_initial_admin_password_file
from fastapi import APIRouter, HTTPException, Request
from models import User
from schemas import PasswordChangeSelf, RoleBrief, UserOut
from services import audit_service, mfa_service, session_registry
from services import permission_service as perms
from services import user_service as us
from services.ui_preferences_service import UiPreferences, UiPreferencesUpdate, merge_ui_preferences
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession


def _err(status_code: int, i18n_key: str) -> HTTPException:
    """
    EN: Construct an HTTPException containing a standardized i18n translation key.
    JA: 国際化 (i18n) 翻訳キーを含む HTTPException を構築する。
    """
    return HTTPException(status_code, detail=f"i18n:{i18n_key}")


def _audit(db: AsyncSession, actor: User, action: str, target: str, request: Optional[Request], detail=None):
    """
    EN: Record self-service profile operation to the centralized audit service.
    JA: 自己プロファイル操作イベントを一元監査ログサービスへ記録する。
    """
    audit_service.record(db, action, actor=actor, target=target, detail=detail, request=request)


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
        "mfa_enabled": bool(getattr(me, "mfa_enabled", False)),
        "mfa_policy": getattr(me, "mfa_policy", "") or "optional",
        "mfa_recovery_codes_remaining": mfa_service.count_remaining_recovery_codes(
            getattr(me, "mfa_recovery_codes_json", "[]") or "[]"
        ),
        "must_change_password": bool(getattr(me, "must_change_password", False)),
        "created_at": me.created_at,
        "updated_at": me.updated_at,
        "last_login": me.last_login,
        "roles": [RoleBrief.model_validate(r).model_dump() for r in roles],
        "permissions": sorted(permissions),
    }


@me_router.patch("/me/ui-preferences", response_model=UiPreferences)
async def update_my_ui_preferences(
    *,
    body: UiPreferencesUpdate,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Update the authenticated user's display preferences and return the merged result.
    JA: ログイン中のユーザー自身の表示設定を更新し、反映後の設定を返す。
    """
    me = await _get_self(db, current_user.id)
    preferences = merge_ui_preferences(me.ui_preferences_json, body)
    # EN: Display preferences are not profile changes, so keep the timestamp shown in user management.
    # JA: 表示設定はプロフィールの変更ではないため、ユーザー管理に表示する更新日時は変えない。
    await db.execute(
        update(User)
        .where(User.id == me.id)
        .values(ui_preferences_json=preferences.model_dump_json(), updated_at=User.updated_at)
    )
    await db.commit()
    return preferences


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
@limiter.limit("10/minute")
async def change_my_password(
    *,
    payload: PasswordChangeSelf,
    request: Request,
    token: OauthToken,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Change authenticated user's own password, clear mandatory rotation flag, and revoke other sessions.
    JA: ログイン中ユーザー自身のパスワードを変更し、強制変更フラグを解除した上で他端末セッションを失効させる。
    """
    me = await _get_self(db, current_user.id)
    if not verify_password(payload.current_password, me.hashed_password):
        raise _err(400, "users.error_wrong_current_password")
    if key := us.validate_password_strength(payload.new_password):
        raise _err(400, key)
    me.hashed_password = hash_password(payload.new_password)
    me.must_change_password = False
    me.recovery_password_expires_at = None
    current_jti = ""
    try:
        current_jti = decode_access_token(token).get("jti", "")
    except Exception:  # noqa: BLE001
        current_jti = ""
    revoked = await session_registry.revoke_other_sessions(db, me, current_jti)
    _audit(
        db,
        me,
        audit_service.AuditAction.USER_PASSWORD_CHANGE,
        me.username,
        request,
        {"revoked_others": revoked},
    )
    await db.commit()
    if me.username == us.SUPERUSER_USERNAME:
        remove_initial_admin_password_file()
    if getattr(me, "role", "user") == "admin":
        remove_admin_recovery_password_file()
    return {"message": "ok", "revoked_others": revoked}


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
