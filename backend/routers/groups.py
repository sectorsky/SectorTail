# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: User group management router for CRUD operations, member management, and group permission grants.
JA: グループのCRUD操作、所属メンバー設定、およびグループ権限付与を処理するユーザーグループ管理ルーター。
"""

from typing import Annotated, Any, List, Optional

from core.dependencies import DbSession
from core.security import require_permission
from fastapi import APIRouter, Depends, HTTPException, Request
from models import (
    GroupMember,
    GroupPermissionGrant,
    GroupRole,
    MinecraftServer,
    Permission,
    Role,
    RolePermission,
    User,
    Usergroup,
)
from schemas import (
    GroupCreate,
    GroupMembersSet,
    GroupOut,
    GroupPermissionGrantSet,
    GroupRolesSet,
    GroupUpdate,
)
from services import audit_service, session_registry
from services import delegation_service as deleg
from services import permission_service as perms
from services import security_notification_service as secnotify
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

router = APIRouter()


def _err(status_code: int, i18n_key: str) -> HTTPException:
    return HTTPException(status_code, detail=f"i18n:{i18n_key}")


def _audit(
    db: AsyncSession,
    actor: User,
    action: str,
    target: str,
    request: Optional[Request],
    detail: Any = None,
):
    """
    EN: Record group administration events to the centralized audit service.
    JA: グループ管理イベントを一元化された監査サービスへ記録する。
    """
    audit_service.record(db, action, actor=actor, target=target, detail=detail, request=request)


async def _revoke_member_sessions(db: AsyncSession, user_ids: List[str]) -> List[str]:
    """
    EN: Invalidate active sessions for all users belonging to the specified group.
    JA: 指定グループに所属する全ユーザーのアクティブセッションを失効させる。
    """
    unique_ids = list(dict.fromkeys(user_ids or []))
    for uid in unique_ids:
        await session_registry.revoke_all_sessions(db, uid)
    return unique_ids


async def _notify_members(
    actor: User,
    group_name: str,
    change: str,
    user_ids: List[str],
) -> None:
    """
    EN: Dispatch notifications regarding permission changes and session revocations to group members.
    JA: グループメンバーに対して権限変更およびセッション失効通知を配信する。
    """
    for uid in user_ids:
        await secnotify.notify_permission_changed(
            uid,
            actor=actor.username,
            change=f"group:{group_name}",
            detail=change,
        )
        await secnotify.notify_sessions_revoked(uid, reason="permission_change")


async def _get_group_or_404(db: AsyncSession, group_id: str) -> Usergroup:
    result = await db.execute(
        select(Usergroup)
        .options(
            selectinload(Usergroup.member_links),
            selectinload(Usergroup.role_links),
        )
        .where(Usergroup.id == group_id)
    )
    group = result.scalar_one_or_none()
    if not group:
        raise _err(404, "groups.error_not_found")
    return group


async def _serialize_group(db: AsyncSession, group: Usergroup) -> dict:
    members = (
        (
            await db.execute(
                select(User)
                .join(GroupMember, GroupMember.user_id == User.id)
                .where(GroupMember.group_id == group.id)
                .order_by(User.username.asc())
            )
        )
        .scalars()
        .all()
    )
    roles = (
        (
            await db.execute(
                select(Role)
                .join(GroupRole, GroupRole.role_id == Role.id)
                .where(GroupRole.group_id == group.id)
                .order_by(Role.name.asc())
            )
        )
        .scalars()
        .all()
    )

    member_ids = [m.id for m in members]
    member_briefs = [
        {
            "id": m.id,
            "username": m.username,
            "display_name": m.display_name or "",
            "is_active": m.is_active,
            "permission_level": m.permission_level,
        }
        for m in members
    ]
    role_briefs = [{"id": r.id, "name": r.name, "is_system_role": r.is_system_role} for r in roles]

    # グループ由来の permission key (ロール由来部分)
    role_permission_keys = sorted({pk for r in roles for pk in await _role_keys(db, r.id)})

    # グループ個別権限
    # メンバー所属の有無にかかわらずグループに定義された個別権限を返却する。
    grants = []
    if True:
        rows = (
            await db.execute(
                select(GroupPermissionGrant, Permission.key, MinecraftServer.name)
                .join(Permission, Permission.id == GroupPermissionGrant.permission_id)
                .outerjoin(MinecraftServer, MinecraftServer.id == GroupPermissionGrant.server_id)
                .where(GroupPermissionGrant.group_id == group.id)
                .order_by(Permission.key.asc())
            )
        ).all()
        for g, key, sname in rows:
            grants.append(
                {
                    "id": g.id,
                    "group_id": g.group_id,
                    "permission_key": key,
                    "effect": g.effect,
                    "server_id": g.server_id,
                    "server_name": sname,
                    "expires_at": g.expires_at,
                    "reason": g.reason or "",
                    "is_active": perms._is_grant_active(g),
                    "is_expired": bool(getattr(g, "is_expired", False)),
                    "expired_at": getattr(g, "expired_at", None),
                    "created_at": g.created_at,
                    "updated_at": g.updated_at,
                }
            )

    return {
        "id": group.id,
        "name": group.name,
        "description": group.description or "",
        "created_at": group.created_at,
        "updated_at": group.updated_at,
        "member_count": len(member_ids),
        "role_count": len(role_briefs),
        "members": member_briefs,
        "roles": role_briefs,
        "role_permission_keys": role_permission_keys,
        "permission_grants": grants,
    }


async def _role_keys(db: AsyncSession, role_id: str) -> List[str]:
    """
    EN: Retrieve list of permission keys granted to a specific role.
    JA: 指定ロールが保持する権限キー一覧を取得する。
    """
    rows = (
        await db.execute(
            select(Permission.key)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .where(RolePermission.role_id == role_id)
        )
    ).all()
    return [r[0] for r in rows]


async def _validate_member_ids(db: AsyncSession, user_ids: List[str]) -> None:
    ids = list(dict.fromkeys(user_ids or []))
    if not ids:
        return
    rows = (await db.execute(select(User.id).where(User.id.in_(ids)))).all()
    existing = {r[0] for r in rows}
    missing = [i for i in ids if i not in existing]
    if missing:
        raise _err(400, "groups.error_unknown_user")


async def _validate_role_ids(db: AsyncSession, role_ids: List[str]) -> None:
    ids = list(dict.fromkeys(role_ids or []))
    if not ids:
        return
    rows = (await db.execute(select(Role).where(Role.id.in_(ids)))).all()
    existing = {r.id for r in rows}
    missing = [i for i in ids if i not in existing]
    if missing:
        raise _err(400, "groups.error_unknown_role")
    # システム admin ロールのグループ付与を禁止
    admin_role = (await db.execute(select(Role).where(Role.name == perms.SYSTEM_ROLE_ADMIN))).scalar_one_or_none()
    if admin_role is not None and admin_role.id in existing:
        raise _err(400, "groups.error_cannot_grant_system_admin")


async def _ensure_non_admin_users_manageable(
    db: AsyncSession,
    current_user: User,
    user_ids: List[str],
) -> None:
    """
    EN: Ensure non-admin group operators cannot add or remove themselves, admins, or out-of-rank users.
    JA: 非管理者が自分自身、管理者、または管理順位上位のユーザーをグループメンバー操作に含められないよう検証する。
    """
    if deleg.is_admin_user(current_user):
        return
    ids = list(dict.fromkeys(user_ids or []))
    if not ids:
        return
    if current_user.id in ids:
        raise _err(403, "groups.error_cannot_manage_self")
    users = (await db.execute(select(User).where(User.id.in_(ids)))).scalars().all()
    for target_user in users:
        ok, key = await deleg.can_manage_user(db, current_user, target_user)
        if not ok:
            raise _err(403, key or "delegation.error_not_delegated")


async def _ensure_non_admin_group_manageable(
    db: AsyncSession,
    current_user: User,
    group: Usergroup,
) -> None:
    """
    EN: Verify non-admin operator does not belong to target group and is permitted to manage all existing group members.
    JA: 非管理者が操作対象グループ自身に所属しておらず、既存全メンバーを管理可能であることを検証する。
    """
    if deleg.is_admin_user(current_user):
        return
    member_rows = (
        await db.execute(select(GroupMember.user_id).where(GroupMember.group_id == group.id))
    ).scalars().all()
    member_ids = [str(uid) for uid in member_rows]
    if member_ids:
        await _ensure_non_admin_users_manageable(db, current_user, member_ids)


async def _ensure_group_authority_delegable(db: AsyncSession, current_user: User, group: Usergroup) -> None:
    """
    EN: Require the group's roles and grants to be delegable, because membership changes hand them to users.
    JA: メンバーの増減でグループの権限がユーザーへ移るため、グループのロールと個別権限が委任可能であることを求める。
    """
    if deleg.is_admin_user(current_user):
        return
    role_ids = (await db.execute(select(GroupRole.role_id).where(GroupRole.group_id == group.id))).scalars().all()
    ok, key = await deleg.validate_role_assignment(db, current_user, list(role_ids))
    if not ok:
        raise _err(403, key or "delegation.error_role_not_allowed")
    grants = (
        await db.execute(
            select(GroupPermissionGrant.server_id, Permission.key)
            .join(Permission, Permission.id == GroupPermissionGrant.permission_id)
            .where(GroupPermissionGrant.group_id == group.id)
        )
    ).all()
    for server_id, permission_key in grants:
        ok, key = await deleg.validate_permission_grant(db, current_user, permission_key, server_id or None)
        if not ok:
            raise _err(403, key or "delegation.error_permission_not_allowed")


# ────────────────────────────────────────────────────────────
# グループ一覧 / 詳細
# ────────────────────────────────────────────────────────────
# EN: Support both with and without trailing slashes to avoid 307 redirects.
# JA: 307リダイレクトを防止するため末尾スラッシュの有無両方に対応。
@router.get("", response_model=List[GroupOut])
@router.get("/", response_model=List[GroupOut])
async def list_groups(
    *,
    db: DbSession,
    _: Annotated[Any, Depends(require_permission("group.read"))],
):
    """
    EN: List all user groups with aggregate member and role counts.
    JA: メンバー数およびロール数の集計情報を含んだユーザーグループ一覧を取得する。
    """
    groups = (await db.execute(select(Usergroup).order_by(Usergroup.name.asc()))).scalars().all()
    result = []
    for g in groups:
        d = await _serialize_group(db, g)
        # 一覧ではメンバー詳細 / grants は省いて軽量化する
        d.pop("members", None)
        d.pop("permission_grants", None)
        result.append(d)
    return result


@router.get("/{group_id}", response_model=GroupOut)
async def get_group(
    *,
    group_id: str,
    db: DbSession,
    _: Annotated[Any, Depends(require_permission("group.read"))],
):
    group = await _get_group_or_404(db, group_id)
    return await _serialize_group(db, group)


# ────────────────────────────────────────────────────────────
# グループ作成 / 編集 / 削除
# ────────────────────────────────────────────────────────────
# EN: Support both with and without trailing slashes to avoid 307 redirects.
# JA: 307リダイレクトを防止するため末尾スラッシュの有無両方に対応。
@router.post("", response_model=GroupOut)
@router.post("/", response_model=GroupOut)
async def create_group(
    *,
    payload: GroupCreate,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("group.create"))],
):
    # 名称重複チェック
    exists = (await db.execute(select(Usergroup).where(Usergroup.name == payload.name))).scalar_one_or_none()
    if exists is not None:
        raise _err(400, "groups.error_name_taken")

    # メンバー / ロール検証
    await _validate_member_ids(db, payload.member_ids)
    await _validate_role_ids(db, payload.role_ids)
    await _ensure_non_admin_users_manageable(db, current_user, payload.member_ids)
    ok_roles, err_key = await deleg.validate_role_assignment(db, current_user, payload.role_ids)
    if not ok_roles:
        raise _err(403, err_key or "delegation.error_role_not_allowed")

    group = Usergroup(name=payload.name, description=payload.description or "")
    db.add(group)
    await db.flush()

    for uid in dict.fromkeys(payload.member_ids or []):
        db.add(GroupMember(group_id=group.id, user_id=uid))
    for rid in dict.fromkeys(payload.role_ids or []):
        db.add(GroupRole(group_id=group.id, role_id=rid))

    # EN: Revoke initial members' active sessions so newly inherited group permissions take effect immediately.
    # JA: 初期メンバーへ付与されたグループ由来の権限を即座に反映するため既存セッションを失効させる。
    affected = await _revoke_member_sessions(db, payload.member_ids)
    _audit(db, current_user, "group.create", group.name, request)
    await db.commit()
    await db.refresh(group)
    await _notify_members(current_user, group.name, "created", affected)
    return await _serialize_group(db, group)


@router.patch("/{group_id}", response_model=GroupOut)
async def update_group(
    *,
    group_id: str,
    payload: GroupUpdate,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("group.update"))],
):
    group = await _get_group_or_404(db, group_id)
    await _ensure_non_admin_group_manageable(db, current_user, group)
    data = payload.model_dump(exclude_unset=True)

    new_name = data.get("name")
    if new_name is not None and new_name != group.name:
        dup = (
            await db.execute(select(Usergroup).where(Usergroup.name == new_name, Usergroup.id != group.id))
        ).scalar_one_or_none()
        if dup is not None:
            raise _err(400, "groups.error_name_taken")
        group.name = new_name
    if "description" in data and data["description"] is not None:
        group.description = data["description"]

    _audit(db, current_user, "group.update", group.name, request)
    await db.commit()
    await db.refresh(group)
    return await _serialize_group(db, group)


@router.delete("/{group_id}")
async def delete_group(
    *,
    group_id: str,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("group.delete"))],
):
    group = await _get_group_or_404(db, group_id)
    await _ensure_non_admin_group_manageable(db, current_user, group)
    await _ensure_group_authority_delegable(db, current_user, group)
    # EN: Revoke members' sessions before deletion so dropped group permissions apply immediately.
    # JA: 削除時の権限喪失を即時反映するため対象メンバーのセッションを事前に失効させる。
    affected = await _revoke_member_sessions(db, [m.user_id for m in group.member_links])
    group_name = group.name
    _audit(db, current_user, "group.delete", group_name, request)
    await db.delete(group)  # GroupMember / GroupRole / GroupPermissionGrant は CASCADE
    await db.commit()
    await _notify_members(current_user, group_name, "deleted", affected)
    return {"message": "Deleted"}


# ────────────────────────────────────────────────────────────
# メンバー管理
# ────────────────────────────────────────────────────────────
@router.put("/{group_id}/members", response_model=GroupOut)
async def set_group_members(
    *,
    group_id: str,
    payload: GroupMembersSet,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("group.manage_members"))],
):
    group = await _get_group_or_404(db, group_id)
    await _validate_member_ids(db, payload.user_ids)

    new_ids = set(dict.fromkeys(payload.user_ids or []))
    current = (await db.execute(select(GroupMember).where(GroupMember.group_id == group.id))).scalars().all()
    current_by_user = {m.user_id: m for m in current}
    changed_ids = list(new_ids ^ set(current_by_user.keys()))
    await _ensure_non_admin_users_manageable(db, current_user, changed_ids)
    if changed_ids:
        await _ensure_group_authority_delegable(db, current_user, group)
    for uid, link in current_by_user.items():
        if uid not in new_ids:
            await db.delete(link)
    for uid in new_ids:
        if uid not in current_by_user:
            db.add(GroupMember(group_id=group.id, user_id=uid))

    # EN: Membership edits affect permissions for both added and removed users, so revoke all impacted sessions.
    # JA: 追加・離脱双方のユーザー権限に影響するため旧・新全対象メンバーのセッションを失効させる。
    affected = await _revoke_member_sessions(
        db,
        list(new_ids) + list(current_by_user.keys()),
    )
    _audit(db, current_user, "group.members.update", group.name, request)
    await db.commit()
    await db.refresh(group)
    await _notify_members(current_user, group.name, "members", affected)
    return await _serialize_group(db, group)


# ────────────────────────────────────────────────────────────
# ロール付与 (グループへのロール付与 = グループ由来権限)
# ────────────────────────────────────────────────────────────
@router.put("/{group_id}/roles", response_model=GroupOut)
async def set_group_roles(
    *,
    group_id: str,
    payload: GroupRolesSet,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("group.grant"))],
):
    group = await _get_group_or_404(db, group_id)
    await _validate_role_ids(db, payload.role_ids)
    await _ensure_non_admin_group_manageable(db, current_user, group)
    # EN: Enforce delegation bounds so non-admin actors cannot assign roles or permissions they lack.
    # JA: 委任ルール制約として、自身が保持・委任許可されていないロールの付与を禁止する。
    current = (await db.execute(select(GroupRole).where(GroupRole.group_id == group.id))).scalars().all()
    ok, key = await deleg.validate_role_assignment(
        db, current_user, payload.role_ids, [link.role_id for link in current]
    )
    if not ok:
        raise _err(403, key)

    new_ids = set(dict.fromkeys(payload.role_ids or []))
    current_by_role = {r.role_id: r for r in current}
    for rid, link in current_by_role.items():
        if rid not in new_ids:
            await db.delete(link)
    for rid in new_ids:
        if rid not in current_by_role:
            db.add(GroupRole(group_id=group.id, role_id=rid))

    # EN: Role assignments affect all current group members, requiring session revocation.
    # JA: ロール付与変更は全メンバーの権限に影響するため対象全員のセッションを失効させる。
    affected = await _revoke_member_sessions(db, [m.user_id for m in group.member_links])
    _audit(db, current_user, "group.roles.update", group.name, request)
    await db.commit()
    await db.refresh(group)
    await _notify_members(current_user, group.name, "roles", affected)
    return await _serialize_group(db, group)


# ────────────────────────────────────────────────────────────
# グループ個別権限 (permission grant)
# ────────────────────────────────────────────────────────────
@router.get("/{group_id}/permission-grants")
async def list_group_permission_grants(
    *,
    group_id: str,
    db: DbSession,
    _: Annotated[Any, Depends(require_permission("group.read"))],
):
    group = await _get_group_or_404(db, group_id)
    return (await _serialize_group(db, group))["permission_grants"]


@router.post("/{group_id}/permission-grants")
async def upsert_group_permission_grant(
    *,
    group_id: str,
    payload: GroupPermissionGrantSet,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("group.grant"))],
):
    """
    EN: Upsert an individual permission grant or denial for a user group.
    JA: ユーザーグループに対して個別権限の付与または拒否設定を登録・更新する。
    """
    group = await _get_group_or_404(db, group_id)
    await _ensure_non_admin_group_manageable(db, current_user, group)
    perm = (await db.execute(select(Permission).where(Permission.key == payload.permission_key))).scalar_one_or_none()
    if perm is None:
        raise _err(400, "groups.error_unknown_permission")
    if payload.server_id:
        if not perms.is_server_scoped_permission(payload.permission_key):
            raise _err(400, "groups.error_grant_scope_not_allowed")
        srv = (
            await db.execute(select(MinecraftServer.id).where(MinecraftServer.id == payload.server_id))
        ).scalar_one_or_none()
        if srv is None:
            raise _err(400, "groups.error_unknown_server")
    # EN: Validate delegation policy constraints before granting permission.
    # JA: 個別権限付与前に委任制約を検証する。
    ok, key = await deleg.validate_permission_grant(
        db,
        current_user,
        payload.permission_key,
        payload.server_id or None,
    )
    if not ok:
        raise _err(403, key)

    grant = await upsert_group_grant(
        db,
        group,
        perm,
        payload.effect,
        payload.server_id or None,
        payload.expires_at,
        payload.reason,
    )
    # EN: Revoke sessions of all group members whenever group grants change.
    # JA: グループ個別権限の付与・更新は全メンバーの有効権限に影響するためセッションを失効させる。
    affected = await _revoke_member_sessions(db, [m.user_id for m in group.member_links])
    _audit(db, current_user, "group.permission_grant.upsert", f"{group.name}:{payload.permission_key}", request)
    await db.commit()
    await _notify_members(
        current_user,
        group.name,
        f"grant:{payload.permission_key}",
        affected,
    )
    grants = (await _serialize_group(db, group))["permission_grants"]
    return next(g for g in grants if g["id"] == grant.id)


@router.delete("/{group_id}/permission-grants/{grant_id}")
async def delete_group_permission_grant(
    *,
    group_id: str,
    grant_id: str,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("group.grant"))],
):
    group = await _get_group_or_404(db, group_id)
    grant = (
        await db.execute(
            select(GroupPermissionGrant).where(
                GroupPermissionGrant.id == grant_id,
                GroupPermissionGrant.group_id == group.id,
            )
        )
    ).scalar_one_or_none()
    if grant is None:
        raise _err(404, "groups.error_grant_not_found")
    await _ensure_non_admin_group_manageable(db, current_user, group)
    if not deleg.is_admin_user(current_user):
        perm_obj = (await db.execute(select(Permission).where(Permission.id == grant.permission_id))).scalar_one_or_none()
        if perm_obj is not None:
            ok, err_key = await deleg.validate_permission_grant(
                db, current_user, perm_obj.key, grant.server_id or None
            )
            if not ok:
                raise _err(403, err_key or "delegation.error_permission_not_allowed")
    # EN: Revoke sessions of all group members when removing a permission grant.
    # JA: グループ個別権限の剥奪に伴い影響メンバー全員のセッションを失効させる。
    affected = await _revoke_member_sessions(db, [m.user_id for m in group.member_links])
    _audit(db, current_user, "group.permission_grant.delete", group.name, request)
    await db.delete(grant)
    await db.commit()
    await _notify_members(current_user, group.name, "grant:revoked", affected)
    return {"message": "Deleted"}


async def upsert_group_grant(
    db: AsyncSession,
    group: Usergroup,
    permission: Permission,
    effect: str,
    server_id: Optional[str],
    expires_at,
    reason: str,
) -> GroupPermissionGrant:
    """
    EN: Idempotently insert or update an individual permission grant for a group.
    JA: グループ向けの個別権限レコードを冪等に作成または更新する。
    """
    stmt = select(GroupPermissionGrant).where(
        GroupPermissionGrant.group_id == group.id,
        GroupPermissionGrant.permission_id == permission.id,
    )
    if server_id is None:
        stmt = stmt.where(GroupPermissionGrant.server_id.is_(None))
    else:
        stmt = stmt.where(GroupPermissionGrant.server_id == server_id)
    grant = (await db.execute(stmt)).scalar_one_or_none()
    if grant is None:
        grant = GroupPermissionGrant(
            group_id=group.id,
            permission_id=permission.id,
            effect=effect,
            server_id=server_id,
            expires_at=expires_at,
            reason=reason or "",
        )
        db.add(grant)
    else:
        grant.effect = effect
        grant.expires_at = expires_at
        grant.reason = reason or ""
        # EN: Clear soft-expiration fields on re-grant so the refreshed permission activates.
        # JA: 再付与時に論理失効フラグおよび失効時刻を初期化して再度有効化する。
        grant.is_expired = False
        grant.expired_at = None
        grant.notified_expiry_at = None
    await db.flush()
    return grant
