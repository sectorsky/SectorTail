# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: User management router for listing, creating, updating, role-assigning, and MFA administration.
JA: ユーザーの一覧取得、新規作成、プロファイル更新、ロール割り当て、およびMFA管理を担うユーザー管理ルーター。
"""

from typing import Any, List, Optional

from core.security import (
    hash_password,
    require_permission,
)
from database import remove_admin_recovery_password_file
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from models import (
    MinecraftServer,
    Permission,
    Role,
    User,
    UserRole,
)
from schemas import (
    MfaPolicySetRequest,
    MfaUserStateOut,
    PasswordChangeAdmin,
    RoleBrief,
    UserCreate,
    UserOut,
    UserPermissionGrantOut,
    UserPermissionGrantSet,
    UserRoleAssign,
    UserUpdate,
)
from services import audit_service, mfa_service, session_registry
from services import delegation_service as deleg
from services import permission_service as perms
from services import security_notification_service as secnotify
from services import session_service as sessions
from services import user_service as us
from sqlalchemy import or_, select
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
    return HTTPException(status_code, detail=f"i18n:{i18n_key}")


# EN: Validate language_preference against canonical locale format ([a-z]{2,3}_[A-Z]{2,4}) matching routers/i18n.py.
# JA: language_preference が routers/i18n.py の正規ロケール形式 ([a-z]{2,3}_[A-Z]{2,4}) に一致するかを検証する。
import re as _re  # noqa: E402
from typing import Annotated  # noqa: E402

from core.dependencies import DbSession, ReauthDep  # noqa: E402

_LANG_PREF_RE = _re.compile(r"^[a-z]{2,3}_[A-Z]{2,4}$")


def _validate_language_preference(value: Optional[str]) -> None:
    if value and not _LANG_PREF_RE.match(value):
        raise _err(400, "users.error_invalid_language")


async def _get_user_or_404(db: AsyncSession, user_id: str) -> User:
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise _err(404, "users.error_not_found")
    return user


async def _ensure_account_takeover_safe(db: AsyncSession, actor: User, target: User) -> None:
    """
    EN: Refuse to reset credentials of a user who holds permissions the actor lacks.
    JA: 実行者が持たない権限を持つユーザーの認証情報リセットを拒否する。
    """
    if not us.is_admin(actor) and not await perms.holds_all_permissions_of(db, actor, target):
        raise _err(403, "users.error_target_has_unowned_permissions")


def _audit(
    db: AsyncSession,
    actor: User,
    action: str,
    target: str,
    request: Optional[Request],
    detail: Any = None,
):
    """
    EN: Record user administration events to the centralized audit logging service.
    JA: ユーザー管理イベントを一元化された監査ログサービスへ記録する。
    """
    audit_service.record(db, action, actor=actor, target=target, detail=detail, request=request)


async def _serialize_user(db: AsyncSession, user: User) -> dict:
    roles = await perms.user_roles(db, user)
    permissions = await perms.user_permissions(db, user)
    base = {
        "id": user.id,
        "username": user.username,
        "display_name": user.display_name,
        "role": user.role,
        "is_active": user.is_active,
        # EN: Server scopes are resolved exclusively via assigned roles.
        # JA: サーバースコープは割り当てられたロール単位でのみ解決される。
        "language_preference": user.language_preference or "",
        "permission_level": user.permission_level,
        # EN: MFA status and policy configuration for administrative user views.
        # JA: 管理画面表示用のMFA有効状態・運用ポリシー区分・リカバリコード残数。
        "mfa_enabled": bool(getattr(user, "mfa_enabled", False)),
        "mfa_policy": getattr(user, "mfa_policy", "") or "optional",
        "mfa_recovery_codes_remaining": mfa_service.count_remaining_recovery_codes(
            getattr(user, "mfa_recovery_codes_json", "[]") or "[]"
        ),
        "must_change_password": bool(getattr(user, "must_change_password", False)),
        "created_at": user.created_at,
        "updated_at": user.updated_at,
        "last_login": user.last_login,
        "roles": [RoleBrief.model_validate(r).model_dump() for r in roles],
        "permissions": sorted(permissions),
    }
    return base


# EN: Support both with and without trailing slashes to avoid 307 redirects.
# JA: 307リダイレクトを防止するため末尾スラッシュの有無両方に対応。
@router.get("", response_model=List[UserOut])
@router.get("/", response_model=List[UserOut])
async def list_users(
    *,
    q: Optional[str] = None,
    role: Optional[str] = None,
    status: Annotated[Optional[str], Query()] = None,
    sort_by: str = "username",
    sort_dir: str = "asc",
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("user.read"))],
):
    """
    EN: List all users matching query filters with sorting and pagination support.
    JA: 検索条件、並び順、およびステータスに応じたユーザー一覧を取得する。
    """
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
    users = result.scalars().all()
    return [await _serialize_user(db, u) for u in users]


# EN: Support both with and without trailing slashes to avoid 307 redirects.
# JA: 307リダイレクトを防止するため末尾スラッシュの有無両方に対応。
@router.post("", response_model=UserOut)
@router.post("/", response_model=UserOut)
async def create_user(
    *,
    payload: UserCreate,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("user.create"))],
):
    """
    EN: Create a new user account with role assignment and audit logging.
    JA: 新規ユーザーアカウントを作成し、ロール割り当ておよび監査ログ記録を行う。
    """
    result = await db.execute(select(User).where(User.username == payload.username))
    if result.scalar_one_or_none():
        raise _err(400, "users.error_username_taken")
    if payload.role not in ("admin", "user"):
        raise _err(400, "users.error_invalid_role")
    if key := us.validate_password_strength(payload.password):
        raise _err(400, key)
    level = us.ADMIN_PERMISSION if payload.role == "admin" else payload.permission_level
    # EN: Enforce admin-only role assignment and delegation scope limits for non-admin creators.
    # JA: 非管理者による作成では admin ロール付与を禁止し、委任ルールの上限範囲内に制限する。
    if not us.is_admin(current_user):
        if payload.role == "admin":
            raise _err(403, "auth.admin_required")
        ok, key = await deleg.can_set_permission_level(db, current_user, level)
        if not ok:
            raise _err(403, key)
        if level < us.effective_rank(current_user):
            raise _err(403, "users.error_cannot_grant_higher_permission")
    _validate_language_preference(payload.language_preference)
    user = User(
        username=payload.username,
        hashed_password=hash_password(payload.password),
        display_name=payload.display_name,
        role=payload.role,
        # EN: Server accessibility is resolved from assigned role scopes rather than per-user lists.
        # JA: アクセス可能なサーバーは割り当てられたロールのスコープ設定から導出される。
        language_preference=payload.language_preference,
        permission_level=level,
    )
    db.add(user)
    await db.flush()

    if payload.role_ids is not None:
        await _assign_roles(db, user, payload.role_ids, current_user)
    else:
        sys_name = perms.SYSTEM_ROLE_ADMIN if payload.role == "admin" else perms.SYSTEM_ROLE_USER
        sys_role = (await db.execute(select(Role).where(Role.name == sys_name))).scalar_one_or_none()
        if sys_role is not None:
            db.add(UserRole(user_id=user.id, role_id=sys_role.id))

    _audit(db, current_user, "user.create", user.username, request)
    await db.commit()
    await db.refresh(user)
    # EN: Notify the newly created user about account provisioning and role assignment.
    # JA: 新規ユーザーにアカウント作成および初期権限付与を通知する。
    await secnotify.notify_permission_changed(
        user.id,
        actor=current_user.username,
        change="created",
        detail=f"role={user.role}",
    )
    return await _serialize_user(db, user)


@router.patch("/{user_id}", response_model=UserOut)
async def update_user(
    *,
    user_id: str,
    payload: UserUpdate,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("user.update"))],
):
    """
    EN: Update user profile details, status, or permission level.
    JA: ユーザーのプロファイル情報、アクティブ状態、または権限レベルを更新する。
    """
    target = await _get_user_or_404(db, user_id)
    if not us.can_edit(current_user, target):
        # 初期 admin (スーパーユーザー) には専用エラーを返す
        if us.is_superuser_admin(target):
            raise _err(403, "users.error_cannot_edit_superuser")
        raise _err(403, "users.error_cannot_edit_privileged")
    # EN: Restrict non-admin actors to targets permitted by their active delegation rules.
    # JA: 非管理者は委任ルールで許可された管理対象ユーザーのみ編集できる。
    if not us.is_admin(current_user):
        ok, key = await deleg.can_manage_target(db, current_user, target)
        if not ok:
            raise _err(403, key)
    data = payload.model_dump(exclude_none=True)

    # EN: Track privilege or activation state changes for auditing, notifications, and session revocation.
    # JA: 監査・通知・セッション失効のための権限およびアカウント状態変更フラグ。
    role_changed = False
    level_changed_to: Optional[int] = None
    disabled_now = False
    enabled_now = False

    new_role = data.pop("role", None)
    if new_role is not None and new_role != target.role:
        if new_role not in ("admin", "user"):
            raise _err(400, "users.error_invalid_role")
        ok, key = us.can_change_role(current_user, target, new_role)
        if not ok:
            raise _err(403, key)
        if us.is_admin(target) and new_role != "admin" and await us.is_last_active_admin(db, target):
            raise _err(400, "users.error_last_admin")
        # EN: Record base role transition and revoke all active sessions immediately.
        # JA: 基本ロール区分 (admin/user) の変更を監査記録し、対象の全セッションを即座に失効させる。
        _audit(db, current_user, "user.role_change", target.username, request, {"from": target.role, "to": new_role})
        target.role = new_role
        role_changed = True
        await session_registry.revoke_all_sessions(db, target.id)
        if new_role == "admin":
            target.permission_level = us.ADMIN_PERMISSION
            await _ensure_system_role(db, target, perms.SYSTEM_ROLE_ADMIN)

    new_level = data.pop("permission_level", None)
    if new_level is not None and target.role != "admin":
        if not us.is_admin(current_user) and new_level < us.effective_rank(current_user):
            raise _err(403, "users.error_cannot_grant_higher_permission")
        # EN: Ensure permission level does not exceed delegation rule boundaries.
        # JA: 委任ルールの max_permission_level を超える強い権限レベルを付与できないよう制限する。
        if not us.is_admin(current_user):
            ok, key = await deleg.can_set_permission_level(db, current_user, new_level)
            if not ok:
                raise _err(403, key)
        # EN: Audit effective permission level transitions.
        # JA: 権限レベル変更を監査記録する (値が変化した場合のみ)。
        if target.permission_level != new_level:
            _audit(
                db,
                current_user,
                "user.permission_level.change",
                target.username,
                request,
                {"from": target.permission_level, "to": new_level},
            )
            level_changed_to = new_level
        target.permission_level = new_level

    new_active = data.pop("is_active", None)
    if new_active is not None and new_active != target.is_active:
        if not new_active:
            ok, key = await us.can_disable(current_user, target, db)
            if not ok:
                raise _err(400, key)
            target.is_active = False
            await sessions.invalidate_user_sessions(db, target)
            # EN: Revoke all active registered sessions upon account deactivation.
            # JA: アカウント無効化時はセッションレジストリからも全セッションを失効させる。
            await session_registry.revoke_all_sessions(db, target.id)
            disabled_now = True
            _audit(db, current_user, "user.disable", target.username, request)
        else:
            target.is_active = True
            enabled_now = True
            # EN: Record account reactivation audit event.
            # JA: アカウント再有効化の監査イベントを記録する。
            _audit(db, current_user, "user.enable", target.username, request)

    new_password = data.pop("password", None)
    if new_password:
        if not await perms.user_has_permission(db, current_user, "user.password.change"):
            raise _err(403, "auth.forbidden")
        await _ensure_account_takeover_safe(db, current_user, target)
        if key := us.validate_password_strength(new_password):
            raise _err(400, key)
        target.hashed_password = hash_password(new_password)
        target.recovery_password_expires_at = None
        await sessions.invalidate_user_sessions(db, target)
        await session_registry.revoke_all_sessions(db, target.id)
        _audit(db, current_user, "user.password_reset", target.username, request)

    for k, v in data.items():
        if k in ("display_name", "language_preference"):
            if k == "language_preference":
                _validate_language_preference(v)
            setattr(target, k, v)

    _audit(db, current_user, "user.update", target.username, request)
    await db.commit()
    if new_password and getattr(target, "role", "user") == "admin":
        remove_admin_recovery_password_file()
    await db.refresh(target)
    # EN: Deliver security notifications to the target user and administrators upon privilege changes.
    # JA: 権限変更またはアカウント状態変更のセキュリティ通知を対象ユーザーと管理者へ送信する。
    if role_changed or level_changed_to is not None or disabled_now or enabled_now:
        change_desc = ",".join(
            filter(
                None,
                [
                    "role" if role_changed else "",
                    f"level={level_changed_to}" if level_changed_to is not None else "",
                    "disabled" if disabled_now else "",
                    "enabled" if enabled_now else "",
                ],
            )
        )
        await secnotify.notify_permission_changed(
            target.id,
            actor=current_user.username,
            change="updated",
            detail=change_desc,
        )
    if role_changed:
        await secnotify.notify_high_risk_operation(
            actor=current_user.username,
            action="user.role_change",
            target=target.username,
        )
        await secnotify.notify_sessions_revoked(target.id, reason="permission_change")
    if disabled_now:
        await secnotify.notify_high_risk_operation(
            actor=current_user.username,
            action="user.disable",
            target=target.username,
        )
        await secnotify.notify_sessions_revoked(target.id, reason="disabled")
    return await _serialize_user(db, target)


@router.post("/{user_id}/password")
async def admin_reset_password(
    *,
    user_id: str,
    payload: PasswordChangeAdmin,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("user.password.change"))],
):
    """
    EN: Administratively reset another user's password and revoke all active sessions.
    JA: 管理権限により他ユーザーのパスワードをリセットし、既存の全セッションを失効させる。
    """
    target = await _get_user_or_404(db, user_id)
    if not us.can_edit(current_user, target):
        raise _err(403, "users.error_cannot_edit_privileged")
    if not us.is_admin(current_user):
        ok, key = await deleg.can_manage_target(db, current_user, target)
        if not ok:
            raise _err(403, key)
        await _ensure_account_takeover_safe(db, current_user, target)
    if key := us.validate_password_strength(payload.new_password):
        raise _err(400, key)
    target.hashed_password = hash_password(payload.new_password)
    target.recovery_password_expires_at = None
    await sessions.invalidate_user_sessions(db, target)
    await session_registry.revoke_all_sessions(db, target.id)
    _audit(db, current_user, "user.password_reset", target.username, request)
    await db.commit()
    if getattr(target, "role", "user") == "admin":
        remove_admin_recovery_password_file()
    return {"message": "ok"}


@router.delete("/{user_id}")
async def delete_user(
    *,
    user_id: str,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("user.delete"))],
    # EN: Step-up reauthentication required for high-risk user deletion operation.
    # JA: 高危険操作であるユーザー削除に対する再認証 (X-Reauth-Token) の必須化。
    _reauth: ReauthDep,
):
    """
    EN: Delete a user account after anonymization and validation guards.
    JA: 事前検証および匿名化処理を経てユーザーアカウントを削除する。
    """
    target = await _get_user_or_404(db, user_id)
    # EN: Superuser admin status is centrally evaluated via is_superuser_admin.
    # JA: 初期管理者アカウントの削除可否は services/user_service.py の is_superuser_admin に集約して判定する。
    if us.is_superuser_admin(target):
        raise _err(400, "users.error_cannot_delete_admin")
    # EN: Non-admin actors can delete only target accounts within their delegation boundaries.
    # JA: 非管理者は委任ルールで許可された対象ユーザーのみ削除できる。
    if not us.is_admin(current_user):
        ok, key = await deleg.can_manage_target(db, current_user, target)
        if not ok:
            raise _err(403, key)
    ok, key = await us.can_delete(current_user, target, db)
    if not ok:
        raise _err(400, key)
    target_name = target.username
    # EN: Prior to physical deletion, anonymize personal attributes and credentials for defense-in-depth.
    # JA: 物理削除の前に表示名や認証情報を匿名化し、多層防御として個人情報が残らないようにする。
    from services import privacy_service

    await privacy_service.anonymize_user(db, target, actor_name=current_user.username)
    _audit(db, current_user, "user.anonymize", target_name, request)
    await sessions.invalidate_user_sessions(db, target)
    # EN: Invalidate all tracked session registry entries immediately upon deletion.
    # JA: アカウント削除時にセッションレジストリからも対象の全セッションを失効させる。
    await session_registry.revoke_all_sessions(db, target.id)
    _audit(db, current_user, "user.delete", target_name, request)
    await db.delete(target)
    await db.commit()
    # EN: Notify administrators of high-risk user deletion events.
    # JA: ユーザー削除は高危険操作として管理者へ通知する。
    await secnotify.notify_high_risk_operation(
        actor=current_user.username,
        action="user.delete",
        target=target_name,
    )
    return {"message": "Deleted"}


async def _ensure_system_role(db: AsyncSession, user: User, role_name: str) -> None:
    role = (await db.execute(select(Role).where(Role.name == role_name))).scalar_one_or_none()
    if role is None:
        return
    exists = (
        await db.execute(select(UserRole).where(UserRole.user_id == user.id, UserRole.role_id == role.id))
    ).scalar_one_or_none()
    if exists is None:
        db.add(UserRole(user_id=user.id, role_id=role.id))


async def _assign_roles(
    db: AsyncSession,
    target: User,
    role_ids: List[str],
    actor: User,
) -> None:
    # EN: Non-admin actors cannot assign disallowed roles or permissions they do not own.
    # JA: 非管理者は委任ルールで許可されたロールおよび自身が保持する権限の範囲内でのみ割り当て可能。
    current_links = (await db.execute(select(UserRole).where(UserRole.user_id == target.id))).scalars().all()
    if not us.is_admin(actor):
        ok, key = await deleg.validate_role_assignment(
            db, actor, role_ids or [], [link.role_id for link in current_links]
        )
        if not ok:
            raise _err(403, key)
    unique_ids = list(dict.fromkeys(role_ids or []))
    if unique_ids:
        found = (await db.execute(select(Role).where(Role.id.in_(unique_ids)))).scalars().all()
        found_ids = {r.id for r in found}
        missing = [rid for rid in unique_ids if rid not in found_ids]
        if missing:
            raise _err(400, "roles.error_not_found")
    else:
        found = []

    admin_role = (await db.execute(select(Role).where(Role.name == perms.SYSTEM_ROLE_ADMIN))).scalar_one_or_none()
    if target.role == "admin" and admin_role is not None and admin_role.id not in {r.id for r in found}:
        raise _err(400, "users.error_cannot_remove_system_admin_role")

    current_by_role = {link.role_id: link for link in current_links}
    new_role_ids = {r.id for r in found}
    for role_id, link in current_by_role.items():
        if role_id not in new_role_ids:
            await db.delete(link)
    for role_id in new_role_ids:
        if role_id not in current_by_role:
            db.add(UserRole(user_id=target.id, role_id=role_id))


@router.get("/{user_id}/roles", response_model=List[RoleBrief])
async def get_user_roles(
    *,
    user_id: str,
    db: DbSession,
    _: Annotated[Any, Depends(require_permission("user.read"))],
):
    target = await _get_user_or_404(db, user_id)
    return await perms.user_roles(db, target)


@router.put("/{user_id}/roles", response_model=UserOut)
async def set_user_roles(
    *,
    user_id: str,
    payload: UserRoleAssign,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("user.update"))],
):
    target = await _get_user_or_404(db, user_id)
    if not us.can_edit(current_user, target):
        raise _err(403, "users.error_cannot_edit_privileged")
    # EN: Enforce delegation boundary checks for non-admin actors.
    # JA: 非管理者が委任ルールの範囲外ユーザーを編集できないよう検証する。
    if not us.is_admin(current_user):
        ok, key = await deleg.can_manage_target(db, current_user, target)
        if not ok:
            raise _err(403, key)

    await _assign_roles(db, target, payload.role_ids, current_user)
    # EN: Revoke active sessions when role memberships change so permission changes take immediate effect.
    # JA: ロール割り当て変更時は権限変動を即時反映させるため全セッションを失効させる。
    await session_registry.revoke_all_sessions(db, target.id)
    _audit(db, current_user, "user.roles.update", target.username, request)
    await db.commit()
    await db.refresh(target)
    # EN: Send permission change and session revocation alerts to the affected user.
    # JA: 対象ユーザーへ権限変更およびセッション失効の通知を送信する。
    await secnotify.notify_permission_changed(
        target.id,
        actor=current_user.username,
        change="roles",
        detail="",
    )
    await secnotify.notify_sessions_revoked(target.id, reason="permission_change")
    return await _serialize_user(db, target)


# ────────────────────────────────────────────────────────────
# EN: Per-user direct permission grant endpoints (server scopes are managed at role level via /roles/{role_id}/server-scope).
# JA: ユーザー単位の個別権限 (permission grant) API。サーバースコープはロール単位 (/roles/{role_id}/server-scope) で管理する。
# ────────────────────────────────────────────────────────────
@router.get("/{user_id}/permission-grants", response_model=List[UserPermissionGrantOut])
async def list_user_permission_grants(
    *,
    user_id: str,
    db: DbSession,
    _: Annotated[Any, Depends(require_permission("user.read"))],
):
    """
    EN: List all direct permission grants assigned to a user, including expired grants.
    JA: ユーザーに付与された個別権限一覧 (期限切れ分を含む) を取得する。
    """
    target = await _get_user_or_404(db, user_id)
    return await perms.list_user_grants(db, target)


@router.post("/{user_id}/permission-grants", response_model=UserPermissionGrantOut)
async def upsert_user_permission_grant(
    *,
    user_id: str,
    payload: UserPermissionGrantSet,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("user.update"))],
):
    """
    EN: Upsert an individual permission grant or denial for a specified user.
    JA: 指定ユーザーに対して個別権限の付与または拒否設定を登録・更新する。
    """
    target = await _get_user_or_404(db, user_id)
    if not us.can_edit(current_user, target):
        raise _err(403, "users.error_cannot_edit_privileged")
    # EN: Non-admin actors may only grant permissions within their delegation scope.
    # JA: 非管理者は委任ルールで許可された対象ユーザー・権限範囲内でのみ個別権限を付与できる。
    if not us.is_admin(current_user):
        ok, key = await deleg.can_manage_target(db, current_user, target)
        if not ok:
            raise _err(403, key)
        ok, key = await deleg.validate_permission_grant(
            db,
            current_user,
            payload.permission_key,
            payload.server_id or None,
        )
        if not ok:
            raise _err(403, key)
    perm = (await db.execute(select(Permission).where(Permission.key == payload.permission_key))).scalar_one_or_none()
    if perm is None:
        raise _err(400, "roles.error_unknown_permission")
    if payload.server_id:
        if not perms.is_server_scoped_permission(payload.permission_key):
            raise _err(400, "users.error_grant_scope_not_allowed")
        srv = (
            await db.execute(select(MinecraftServer.id).where(MinecraftServer.id == payload.server_id))
        ).scalar_one_or_none()
        if srv is None:
            raise _err(400, "roles.error_unknown_server")
    grant = await perms.upsert_user_grant(
        db,
        target,
        perm,
        payload.effect,
        payload.server_id or None,
        payload.expires_at,
        payload.reason,
    )
    # EN: Revoke active sessions immediately whenever individual permission grants change.
    # JA: 個別権限の変更時は権限反映のため対象の全セッションを失効させる。
    await session_registry.revoke_all_sessions(db, target.id)
    _audit(db, current_user, "user.permission_grant.upsert", f"{target.username}:{payload.permission_key}", request)
    await db.commit()
    # EN: Deliver permission change and session revocation alerts.
    # JA: 対象ユーザーへ権限変更通知およびセッション失効通知を送信する。
    await secnotify.notify_permission_changed(
        target.id,
        actor=current_user.username,
        change=f"grant:{payload.permission_key}:{payload.effect}",
        detail=payload.reason or "",
    )
    await secnotify.notify_sessions_revoked(target.id, reason="permission_change")
    grants = await perms.list_user_grants(db, target)
    return next(g for g in grants if g["id"] == grant.id)


@router.delete("/{user_id}/permission-grants/{grant_id}")
async def delete_user_permission_grant(
    *,
    user_id: str,
    grant_id: str,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("user.update"))],
):
    """
    EN: Delete an individual permission grant assigned to a user.
    JA: ユーザーに付与されている個別権限を削除する。
    """
    target = await _get_user_or_404(db, user_id)
    if not us.can_edit(current_user, target):
        raise _err(403, "users.error_cannot_edit_privileged")
    if not us.is_admin(current_user):
        ok, key = await deleg.can_manage_target(db, current_user, target)
        if not ok:
            raise _err(403, key)
    grant = await perms.get_user_grant_or_none(db, target, grant_id)
    if grant is None:
        raise _err(404, "users.error_grant_not_found")
    if not us.is_admin(current_user):
        perm = (await db.execute(select(Permission).where(Permission.id == grant.permission_id))).scalar_one_or_none()
        if perm is not None:
            ok, key = await deleg.validate_permission_grant(
                db,
                current_user,
                perm.key,
                grant.server_id or None,
            )
            if not ok:
                raise _err(403, key)
    # EN: Revoke active sessions immediately when individual permission grants are removed.
    # JA: 個別権限の剥奪時は変更反映のため対象の全セッションを失効させる。
    await session_registry.revoke_all_sessions(db, target.id)
    _audit(db, current_user, "user.permission_grant.delete", target.username, request)
    await db.delete(grant)
    await db.commit()
    await secnotify.notify_permission_changed(
        target.id,
        actor=current_user.username,
        change="grant:revoked",
        detail="",
    )
    await secnotify.notify_sessions_revoked(target.id, reason="permission_change")
    return {"message": "Deleted"}


# ────────────────────────────────────────────────────────────
# EN: Administrative MFA management endpoints (requires lower target privilege level).
# JA: 管理対象ユーザー向けの MFA ポリシー設定および強制解除 API (自身より下位の権限レベルのユーザーのみ対象)。
# ────────────────────────────────────────────────────────────
def _mfa_state_out(target: User) -> MfaUserStateOut:
    return MfaUserStateOut(
        user_id=target.id,
        username=target.username,
        display_name=target.display_name or "",
        role=target.role,
        permission_level=target.permission_level,
        mfa_enabled=bool(getattr(target, "mfa_enabled", False)),
        mfa_policy=getattr(target, "mfa_policy", "") or "optional",
    )


@router.get("/{user_id}/mfa", response_model=MfaUserStateOut)
async def get_user_mfa_state(
    *,
    user_id: str,
    db: DbSession,
    _: Annotated[Any, Depends(require_permission("user.read"))],
):
    """
    EN: Retrieve MFA configuration status and policy requirement for a managed user.
    JA: 管理対象ユーザーのMFA設定状態および適用ポリシー区分を取得する。
    """
    target = await _get_user_or_404(db, user_id)
    return _mfa_state_out(target)


@router.put("/{user_id}/mfa/policy", response_model=MfaUserStateOut)
async def set_user_mfa_policy(
    *,
    user_id: str,
    payload: MfaPolicySetRequest,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("mfa.policy.change"))],
):
    """
    EN: Update the MFA enforcement policy (required, optional, disabled) for a user.
    JA: 指定ユーザーのMFA適用ポリシー区分 (必須・任意・不要) を変更する。
    """
    target = await _get_user_or_404(db, user_id)
    if not us.can_manage_lower_level(current_user, target):
        # 初期 admin (スーパーユーザー) の MFA 運用区分は変更不可
        if us.is_superuser_admin(target):
            raise _err(403, "users.error_cannot_edit_superuser")
        raise _err(403, "users.error_cannot_edit_privileged")
    if not us.is_admin(current_user):
        ok, key = await deleg.can_manage_target(db, current_user, target)
        if not ok:
            raise _err(403, key)
    old = getattr(target, "mfa_policy", "") or "optional"
    if old != payload.policy:
        target.mfa_policy = payload.policy
        _audit(
            db,
            current_user,
            audit_service.AuditAction.MFA_POLICY_CHANGE,
            target.username,
            request,
            {"from": old, "to": payload.policy},
        )
        await db.commit()
        await db.refresh(target)
    return _mfa_state_out(target)


@router.post("/{user_id}/mfa/force-reset")
async def force_reset_user_mfa(
    *,
    user_id: str,
    request: Request,
    db: DbSession,
    _reauth: ReauthDep,
    current_user: Annotated[User, Depends(require_permission("mfa.force_reset"))],
):
    """
    EN: Administratively reset and disable MFA enrollment for a managed user with reauthentication.
    JA: 再認証を経て管理対象ユーザーのMFA登録情報を強制リセット・無効化する。
    """
    target = await _get_user_or_404(db, user_id)
    if not us.can_manage_lower_level(current_user, target):
        # 初期 admin (スーパーユーザー) の MFA は強制解除できない
        if us.is_superuser_admin(target):
            raise _err(403, "users.error_cannot_edit_superuser")
        raise _err(403, "users.error_cannot_edit_privileged")
    if not us.is_admin(current_user):
        ok, key = await deleg.can_manage_target(db, current_user, target)
        if not ok:
            raise _err(403, key)
        await _ensure_account_takeover_safe(db, current_user, target)
    if not target.mfa_enabled and not target.mfa_secret:
        raise _err(400, "mfa.not_enabled")
    target.mfa_enabled = False
    target.mfa_secret = ""
    target.mfa_recovery_codes_json = "[]"
    target.mfa_last_used_step = None
    # 強制解除はアカウント乗っ取り疑いの切断を兼ねるため全セッションを失効させる
    await session_registry.revoke_all_sessions(db, target.id)
    _audit(db, current_user, audit_service.AuditAction.MFA_FORCE_RESET, target.username, request)
    await db.commit()
    return {"message": "i18n:mfa.force_reset_done"}


@router.get("/{user_id}/effective-permissions")
async def get_user_effective_permissions(
    *,
    user_id: str,
    db: DbSession,
    _: Annotated[Any, Depends(require_permission("user.read"))],
):
    """
    EN: Retrieve effective merged permissions combining role grants and individual overrides.
    JA: ロール由来および個別由来を合成したユーザーの実効権限一覧を取得する。
    """
    target = await _get_user_or_404(db, user_id)
    entries = await perms.user_effective_permissions(db, target)
    return {"permissions": entries}
