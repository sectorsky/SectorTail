# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Role management router for CRUD operations, permission mapping, and server scope assignments.
JA: ロールのCRUD操作、権限マッピング、およびサーバースコープ設定を処理するロール管理ルーター。
"""

from typing import Annotated, Any, List, Optional

from core.dependencies import DbSession
from core.security import require_permission
from fastapi import APIRouter, Depends, HTTPException, Request
from models import (
    GroupMember,
    GroupRole,
    MinecraftServer,
    Role,
    User,
    UserRole,
)
from schemas import (
    PermissionOut,
    RoleCreate,
    RoleOut,
    RoleServerScopeOut,
    RoleServerScopeSet,
    RoleUpdate,
)
from services import audit_service, session_registry
from services import delegation_service as deleg
from services import permission_service as perms
from services import security_notification_service as secnotify
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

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
    EN: Record role administration events to the centralized audit service.
    JA: ロール管理イベントを一元化された監査サービスへ記録する。
    """
    audit_service.record(db, action, actor=actor, target=target, detail=detail, request=request)


async def _revoke_role_holder_sessions(db: AsyncSession, role: Role) -> List[str]:
    """
    EN: Invalidate active sessions for all users holding the modified role directly or via groups.
    JA: 変更対象ロールを直接またはグループ経由で保持する全ユーザーのセッションを失効させID一覧を返す。
    """
    user_ids = [r[0] for r in (await db.execute(select(UserRole.user_id).where(UserRole.role_id == role.id))).all()]
    group_ids = [r[0] for r in (await db.execute(select(GroupRole.group_id).where(GroupRole.role_id == role.id))).all()]
    if group_ids:
        user_ids += [
            r[0]
            for r in (await db.execute(select(GroupMember.user_id).where(GroupMember.group_id.in_(group_ids)))).all()
        ]
    unique_ids = list(dict.fromkeys(user_ids))
    for uid in unique_ids:
        await session_registry.revoke_all_sessions(db, uid)
    return unique_ids


async def _notify_role_change(
    actor: User,
    role_name: str,
    change: str,
    user_ids: List[str],
) -> None:
    """
    EN: Dispatch notifications regarding permission changes and session revocations to affected users.
    JA: 影響を受けるユーザーに対して権限変更およびセッション失効通知を配信する。
    """
    for uid in user_ids:
        await secnotify.notify_permission_changed(
            uid,
            actor=actor.username,
            change=f"role:{role_name}",
            detail=change,
        )
        await secnotify.notify_sessions_revoked(uid, reason="permission_change")


# ────────────────────────────────────────────────────────────
# permission マスタ (ロール編集画面のチェックボックス用)
# ────────────────────────────────────────────────────────────
@router.get("/permissions/all", response_model=List[PermissionOut])
async def list_all_permissions(
    *,
    db: DbSession,
    _: Annotated[Any, Depends(require_permission("role.read"))],
):
    """
    EN: List all available permission key definitions ordered by key ascending.
    JA: 全ての利用可能な権限定義レコードをキー昇順で取得する。
    """
    from models import Permission

    rows = (await db.execute(select(Permission).order_by(Permission.key.asc()))).scalars().all()
    return rows


# ────────────────────────────────────────────────────────────
# ロール一覧 / 詳細
# ────────────────────────────────────────────────────────────
# EN: Support both with and without trailing slashes to avoid 307 redirects.
# JA: 307リダイレクトを防止するため末尾スラッシュの有無両方に対応。
@router.get("", response_model=List[RoleOut])
@router.get("/", response_model=List[RoleOut])
async def list_roles(
    *,
    db: DbSession,
    _: Annotated[Any, Depends(require_permission("role.read"))],
):
    """
    EN: List all roles with attached user counts and server scopes, system roles first.
    JA: システムロールを先頭に、所属ユーザー数およびサーバースコープを含むロール一覧を取得する。
    """
    roles = await perms.list_roles_with_stats(db)
    # EN: Include server scope summaries for management UI rendering.
    # JA: 管理画面での一覧可視化のため各ロールのサーバースコープ情報も同梱する。
    for _r in roles:
        _role = await perms.get_role_or_none(db, _r["id"])
        if _role is not None:
            _r["server_scope"] = await perms.role_server_scope_dict(db, _role)
    return roles


@router.get("/{role_id}", response_model=RoleOut)
async def get_role(
    *,
    role_id: str,
    db: DbSession,
    _: Annotated[Any, Depends(require_permission("role.read"))],
):
    """
    EN: Retrieve detailed role information including granted permissions and server scope.
    JA: 付与された権限およびサーバースコープを含むロール詳細情報を取得する。
    """
    role = await perms.get_role_or_none(db, role_id)
    if role is None:
        raise _err(404, "roles.error_not_found")
    _d = await perms.role_to_dict(db, role)
    # EN: Include role server scope settings.
    # JA: ロールのサーバースコープ設定を同梱する。
    _d["server_scope"] = await perms.role_server_scope_dict(db, role)
    return _d


# ────────────────────────────────────────────────────────────
# ロール作成 / 編集 / 削除
# ────────────────────────────────────────────────────────────
# EN: Support both with and without trailing slashes to avoid 307 redirects.
# JA: 307リダイレクトを防止するため末尾スラッシュの有無両方に対応。
async def _user_holds_role(db: AsyncSession, user_id: str, role_id: str) -> bool:
    direct = (
        await db.execute(
            select(UserRole.role_id).where(UserRole.user_id == user_id, UserRole.role_id == role_id)
        )
    ).scalar_one_or_none()
    if direct is not None:
        return True
    via_group = (
        await db.execute(
            select(GroupRole.role_id)
            .join(GroupMember, GroupMember.group_id == GroupRole.group_id)
            .where(GroupMember.user_id == user_id, GroupRole.role_id == role_id)
        )
    ).scalar_one_or_none()
    return via_group is not None


async def _ensure_non_admin_role_bounds(
    db: AsyncSession,
    current_user: User,
    *,
    role: Optional[Role] = None,
    permission_keys: Optional[List[str]] = None,
    server_scope_allow_all: Optional[bool] = None,
    server_scope_ids: Optional[List[str]] = None,
) -> None:
    """
    EN: Enforce that non-admin users cannot modify system roles, their own held roles, or grant unowned/out-of-scope permissions.
    JA: 非管理者がシステムロールや自身の保持ロールを編集・削除できず、未保持・委任外権限や範囲外サーバーを付与できないよう検証する。
    """
    if getattr(current_user, "role", "user") == "admin":
        return

    if role is not None:
        if role.is_system_role:
            raise _err(403, "roles.error_cannot_modify_system")
        if await _user_holds_role(db, current_user.id, role.id):
            raise _err(403, "roles.error_cannot_modify_own_role")

    limits = await deleg.effective_limits(db, current_user)
    if permission_keys is not None:
        for key in permission_keys:
            if limits.active and key not in limits.allowed_permission_keys:
                raise _err(403, "delegation.error_permission_not_allowed")
            if not await perms.user_has_permission(db, current_user, key):
                raise _err(403, "delegation.error_cannot_grant_unowned")

    if server_scope_allow_all is not None or server_scope_ids is not None:
        allowed_servers = await perms.allowed_server_ids(db, current_user)
        if limits.active and not limits.all_server_scope:
            if allowed_servers is None:
                allowed_servers = set(limits.allowed_server_ids)
            else:
                allowed_servers = allowed_servers & limits.allowed_server_ids
        if server_scope_allow_all and allowed_servers is not None:
            raise _err(403, "delegation.error_server_not_allowed")
        for sid in server_scope_ids or []:
            if allowed_servers is not None and sid not in allowed_servers:
                raise _err(403, "delegation.error_server_not_allowed")

    if permission_keys is None and server_scope_allow_all is None and server_scope_ids is None:
        return
    # EN: Fill the unchanged half from the stored role, since keys and servers only have meaning together.
    # JA: 権限キーとサーバーは組み合わせて初めて意味を持つため、変更しない側は保存済みロールから補う。
    final_keys = permission_keys
    if final_keys is None:
        final_keys = (await perms.role_to_dict(db, role))["permissions"] if role is not None else []
    if server_scope_allow_all is not None or server_scope_ids is not None:
        final_servers = None if server_scope_allow_all else set(server_scope_ids or [])
    elif role is not None:
        stored = await perms.role_server_scope_dict(db, role)
        final_servers = None if stored["allow_all"] else set(stored["server_ids"])
    else:
        final_servers = set()
    ok, key = await deleg.validate_role_definition(db, current_user, final_keys, final_servers)
    if not ok:
        raise _err(403, key)


@router.post("", response_model=RoleOut)
@router.post("/", response_model=RoleOut)
async def create_role(
    *,
    payload: RoleCreate,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("role.create"))],
):
    """
    EN: Create a new custom role with designated permissions and optional server scopes.
    JA: 指定された権限および任意のサーバースコープを持つ新規カスタムロールを作成する。
    """
    # 名称重複チェック
    exists = (await db.execute(select(Role).where(Role.name == payload.name))).scalar_one_or_none()
    if exists is not None:
        raise _err(400, "roles.error_name_taken")

    # permission key 存在チェック (未登録キーは拒否)
    if key := await perms.validate_permission_keys(db, payload.permission_keys):
        raise _err(400, key)

    # EN: Validate optional initial server scopes before persisting the role.
    # JA: 任意指定のアクセス可能サーバースコープを事前検証し、存在しないサーバー ID を拒否する。
    scope_ids: List[str] = []
    if payload.server_scope is not None and not payload.server_scope.allow_all:
        scope_ids = list(dict.fromkeys(payload.server_scope.server_ids or []))
        if scope_ids:
            rows = (await db.execute(select(MinecraftServer.id).where(MinecraftServer.id.in_(scope_ids)))).all()
            existing_ids = {r[0] for r in rows}
            if any(i not in existing_ids for i in scope_ids):
                raise _err(400, "roles.error_unknown_server")

    await _ensure_non_admin_role_bounds(
        db,
        current_user,
        permission_keys=payload.permission_keys,
        server_scope_allow_all=(payload.server_scope.allow_all if payload.server_scope is not None else None),
        server_scope_ids=scope_ids if payload.server_scope is not None else None,
    )

    role = Role(
        name=payload.name,
        description=payload.description or "",
        is_system_role=False,  # API から作られるロールは常に非システム
    )
    db.add(role)
    await db.flush()
    await perms.replace_role_permissions(db, role, payload.permission_keys)
    # EN: Persist role server scope within the same creation transaction.
    # JA: アクセス可能サーバースコープもロール作成と同一トランザクションで保存する。
    if payload.server_scope is not None:
        await perms.set_role_server_scope(
            db,
            role,
            payload.server_scope.allow_all,
            scope_ids,
        )
    _audit(db, current_user, "role.create", role.name, request)
    await db.commit()
    await db.refresh(role)
    _d = await perms.role_to_dict(db, role)
    # EN: Include role server scope settings.
    # JA: ロールのサーバースコープ設定を同梱する。
    _d["server_scope"] = await perms.role_server_scope_dict(db, role)
    return _d


@router.patch("/{role_id}", response_model=RoleOut)
async def update_role(
    *,
    role_id: str,
    payload: RoleUpdate,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("role.update"))],
):
    """
    EN: Update role name, description, or permissions with session revocation for holders.
    JA: ロール名、説明、または権限リストを更新し、保持ユーザーのセッションを失効させる。
    """
    role = await perms.get_role_or_none(db, role_id)
    if role is None:
        raise _err(404, "roles.error_not_found")

    data = payload.model_dump(exclude_unset=True)
    req_perms = data.get("permission_keys") if "permission_keys" in data else None
    if req_perms is not None:
        if key := await perms.validate_permission_keys(db, req_perms):
            raise _err(400, key)

    await _ensure_non_admin_role_bounds(
        db,
        current_user,
        role=role,
        permission_keys=req_perms,
    )

    # 名称変更 (システムロールは禁止)
    new_name = data.get("name")
    if new_name is not None and new_name != role.name:
        if role.is_system_role:
            raise _err(400, "roles.error_cannot_rename_system")
        dup = (await db.execute(select(Role).where(Role.name == new_name, Role.id != role.id))).scalar_one_or_none()
        if dup is not None:
            raise _err(400, "roles.error_name_taken")
        role.name = new_name

    if "description" in data and data["description"] is not None:
        role.description = data["description"]

    # permissions 差し替え (None なら据え置き)
    if "permission_keys" in data and data["permission_keys"] is not None:
        if key := await perms.validate_permission_keys(db, data["permission_keys"]):
            raise _err(400, key)
        # システム admin ロールから権限を全解除するのは危険 (自分自身の管理経路が閉じる)。
        # → システムロール admin は「必要権限が全部揃っている」ことを最低条件として要求する。
        if role.is_system_role and role.name == perms.SYSTEM_ROLE_ADMIN:
            required = {k for k, _ in perms.INITIAL_PERMISSIONS}
            if not required.issubset(set(data["permission_keys"])):
                raise _err(400, "roles.error_system_admin_needs_all_permissions")
        await perms.replace_role_permissions(db, role, data["permission_keys"])

    # EN: Revoke sessions for affected users whenever permission sets change.
    # JA: 権限セット変更時は影響を受けるユーザーのセッションを失効させる
    affected: List[str] = []
    if "permission_keys" in data and data["permission_keys"] is not None:
        affected = await _revoke_role_holder_sessions(db, role)
    _audit(db, current_user, "role.update", role.name, request)
    await db.commit()
    await db.refresh(role)
    # EN: Notify affected users asynchronously about permission changes.
    # JA: 影響を受けるユーザーへ権限変更を通知する
    await _notify_role_change(current_user, role.name, "permissions", affected)
    _d = await perms.role_to_dict(db, role)
    # EN: Include role server scope settings.
    # JA: ロールのサーバースコープ設定を同梱する。
    _d["server_scope"] = await perms.role_server_scope_dict(db, role)
    return _d


@router.delete("/{role_id}")
async def delete_role(
    *,
    role_id: str,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("role.delete"))],
):
    """
    EN: Delete a custom role after verifying it is not a protected system role.
    JA: 保護されたシステムロールではないことを検証した上でカスタムロールを削除する。
    """
    role = await perms.get_role_or_none(db, role_id)
    if role is None:
        raise _err(404, "roles.error_not_found")

    # システムロールは削除できない (最重要制約)
    if role.is_system_role:
        raise _err(400, "roles.error_cannot_delete_system")

    await _ensure_non_admin_role_bounds(db, current_user, role=role)

    # EN: Revoke active sessions of role holders prior to removing the role.
    # JA: ロール削除前に影響ユーザーのセッションを失効させる。
    affected = await _revoke_role_holder_sessions(db, role)
    role_name = role.name
    _audit(db, current_user, "role.delete", role_name, request)
    await db.delete(role)  # UserRole / RolePermission は CASCADE で消える
    await db.commit()
    # EN: Treat role deletion as a high-risk operation requiring security and affected-user alerts.
    # JA: ロール削除を高危険操作として管理者へ通知し、影響ユーザーにも権限変更を通知する。
    await secnotify.notify_high_risk_operation(
        actor=current_user.username,
        action="role.delete",
        target=role_name,
    )
    await _notify_role_change(current_user, role_name, "deleted", affected)
    return {"message": "Deleted"}


# ────────────────────────────────────────────────────────────
# EN: Per-role server scope endpoints.
# JA: ロール単位サーバースコープ設定エンドポイント。
# ────────────────────────────────────────────────────────────
@router.get("/{role_id}/server-scope", response_model=RoleServerScopeOut)
async def get_role_server_scope(
    *,
    role_id: str,
    db: DbSession,
    _: Annotated[Any, Depends(require_permission("role.read"))],
):
    """
    EN: Retrieve server scope configuration (allow_all flag and server_ids) for a role.
    JA: ロールに設定されたサーバースコープ (allow_all フラグおよび許可サーバーIDリスト) を取得する。
    """
    role = await perms.get_role_or_none(db, role_id)
    if role is None:
        raise _err(404, "roles.error_not_found")
    return await perms.role_server_scope_dict(db, role)


@router.put("/{role_id}/server-scope", response_model=RoleServerScopeOut)
async def set_role_server_scope(
    *,
    role_id: str,
    payload: RoleServerScopeSet,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("role.update"))],
):
    """
    EN: Configure accessible server scopes for a role and revoke sessions of affected users.
    JA: ロールのアクセス可能サーバースコープを一括設定し、影響ユーザーのセッションを失効させる。
    """
    role = await perms.get_role_or_none(db, role_id)
    if role is None:
        raise _err(404, "roles.error_not_found")
    ids = list(dict.fromkeys(payload.server_ids or []))
    if ids:
        rows = (await db.execute(select(MinecraftServer.id).where(MinecraftServer.id.in_(ids)))).all()
        existing = {r[0] for r in rows}
        if any(i not in existing for i in ids):
            raise _err(400, "roles.error_unknown_server")
    await _ensure_non_admin_role_bounds(
        db,
        current_user,
        role=role,
        server_scope_allow_all=payload.allow_all,
        server_scope_ids=ids,
    )
    # EN: Revoke sessions of holders when server scope rules change so effective access updates immediately.
    # JA: サーバースコープ変更時も実効権限を即時反映するため影響ユーザーのセッションを失効させる。
    affected = await _revoke_role_holder_sessions(db, role)
    await perms.set_role_server_scope(db, role, payload.allow_all, ids)
    _audit(db, current_user, "role.server_scope.update", role.name, request)
    await db.commit()
    await _notify_role_change(current_user, role.name, "server_scope", affected)
    return await perms.role_server_scope_dict(db, role)
