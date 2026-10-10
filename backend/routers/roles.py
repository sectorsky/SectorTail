"""Roles router — ロール管理 CRUD + permission key 一覧。

  GET    /api/roles/            ロール一覧 (permissions / user_count 含む)
  GET    /api/roles/{role_id}   ロール詳細
  POST   /api/roles/            ロール新規作成 (server_scope 同梱可 [今回追加])
  PATCH  /api/roles/{role_id}   ロール編集 (名称 / 説明 / permissions)
  DELETE /api/roles/{role_id}   ロール削除 (システムロールは削除禁止)
  GET    /api/roles/permissions/all  permission key マスタ一覧 (編集画面用)

すべて permission key ベースの依存関数 (require_permission) で保護される。
- role.read   -> 一覧 / 詳細 / permissions マスタ取得
- role.create -> 作成
- role.update -> 編集
- role.delete -> 削除

既存の admin ユーザー (User.role == "admin") は require_permission で常に通過する。
"""

from typing import Any, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.security import get_current_user, require_permission
from database import get_db
from models import (
    AuditLog,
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
from services import audit_service
from services import permission_service as perms
from services import security_notification_service as secnotify
from services import session_registry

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
    """[今回改修] 監査記録は services/audit_service.py に一元化。"""
    audit_service.record(db, action, actor=actor, target=target, detail=detail, request=request)


async def _revoke_role_holder_sessions(db: AsyncSession, role: Role) -> List[str]:
    """[今回追加] ロール権限変更の影響ユーザーのセッションを失効させ、ID 一覧を返す。

    影響ユーザー = ロールを直接保持するユーザー + グループ経由で保持するユーザー。
    commit は呼び出し元のトランザクションに従う。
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
    """[今回追加] ロール権限変更の影響ユーザーへ権限変更 / セッション失効通知を送る。"""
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
    db: AsyncSession = Depends(get_db),
    _=Depends(require_permission("role.read")),
):
    """permissions テーブルの全レコードを返す (key 昇順)。"""
    from models import Permission

    rows = (await db.execute(select(Permission).order_by(Permission.key.asc()))).scalars().all()
    return rows


# ────────────────────────────────────────────────────────────
# ロール一覧 / 詳細
# ────────────────────────────────────────────────────────────
# [F-101] スラッシュ有り/無しの両方で直接マッチさせ、FastAPI の 307 リダイレクト (redirect_slashes) を根絶する。
@router.get("", response_model=List[RoleOut])
@router.get("/", response_model=List[RoleOut])
async def list_roles(
    db: AsyncSession = Depends(get_db),
    _=Depends(require_permission("role.read")),
):
    """ロール一覧。system ロールを先頭に、name 昇順で並べる。"""
    roles = await perms.list_roles_with_stats(db)
    # [今回追加] 一覧にもサーバースコープを同梱する (管理画面での可視化用)。
    for _r in roles:
        _role = await perms.get_role_or_none(db, _r["id"])
        if _role is not None:
            _r["server_scope"] = await perms.role_server_scope_dict(db, _role)
    return roles


@router.get("/{role_id}", response_model=RoleOut)
async def get_role(
    role_id: str,
    db: AsyncSession = Depends(get_db),
    _=Depends(require_permission("role.read")),
):
    role = await perms.get_role_or_none(db, role_id)
    if role is None:
        raise _err(404, "roles.error_not_found")
    _d = await perms.role_to_dict(db, role)
    # [今回追加] ロールのサーバースコープを同梱する。
    _d["server_scope"] = await perms.role_server_scope_dict(db, role)
    return _d


# ────────────────────────────────────────────────────────────
# ロール作成 / 編集 / 削除
# ────────────────────────────────────────────────────────────
# [F-101] スラッシュ有り/無しの両方で直接マッチさせ、FastAPI の 307 リダイレクト (redirect_slashes) を根絶する。
@router.post("", response_model=RoleOut)
@router.post("/", response_model=RoleOut)
async def create_role(
    payload: RoleCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_permission("role.create")),
):
    # 名称重複チェック
    exists = (await db.execute(select(Role).where(Role.name == payload.name))).scalar_one_or_none()
    if exists is not None:
        raise _err(400, "roles.error_name_taken")

    # permission key 存在チェック (未登録キーは拒否)
    if key := await perms.validate_permission_keys(db, payload.permission_keys):
        raise _err(400, key)

    # [今回追加] 作成時の「アクセス可能なサーバー」(任意)。
    # 存在しないサーバー ID はロール作成前に 400 で拒否する。
    scope_ids: List[str] = []
    if payload.server_scope is not None and not payload.server_scope.allow_all:
        scope_ids = list(dict.fromkeys(payload.server_scope.server_ids or []))
        if scope_ids:
            rows = (await db.execute(select(MinecraftServer.id).where(MinecraftServer.id.in_(scope_ids)))).all()
            existing_ids = {r[0] for r in rows}
            if any(i not in existing_ids for i in scope_ids):
                raise _err(400, "roles.error_unknown_server")

    role = Role(
        name=payload.name,
        description=payload.description or "",
        is_system_role=False,  # API から作られるロールは常に非システム
    )
    db.add(role)
    await db.flush()
    await perms.replace_role_permissions(db, role, payload.permission_keys)
    # [今回追加] 「アクセス可能なサーバー」もロール作成と同一トランザクションで設定する。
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
    # [今回追加] ロールのサーバースコープを同梱する。
    _d["server_scope"] = await perms.role_server_scope_dict(db, role)
    return _d


@router.patch("/{role_id}", response_model=RoleOut)
async def update_role(
    role_id: str,
    payload: RoleUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_permission("role.update")),
):
    role = await perms.get_role_or_none(db, role_id)
    if role is None:
        raise _err(404, "roles.error_not_found")

    data = payload.model_dump(exclude_unset=True)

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

    # [今回追加] 権限セットの変更は影響ユーザーのセッションを失効させる
    affected: List[str] = []
    if "permission_keys" in data and data["permission_keys"] is not None:
        affected = await _revoke_role_holder_sessions(db, role)
    _audit(db, current_user, "role.update", role.name, request)
    await db.commit()
    await db.refresh(role)
    # [今回追加] 影響ユーザーへの権限変更通知
    await _notify_role_change(current_user, role.name, "permissions", affected)
    _d = await perms.role_to_dict(db, role)
    # [今回追加] ロールのサーバースコープを同梱する。
    _d["server_scope"] = await perms.role_server_scope_dict(db, role)
    return _d


@router.delete("/{role_id}")
async def delete_role(
    role_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_permission("role.delete")),
):
    role = await perms.get_role_or_none(db, role_id)
    if role is None:
        raise _err(404, "roles.error_not_found")

    # システムロールは削除できない (最重要制約)
    if role.is_system_role:
        raise _err(400, "roles.error_cannot_delete_system")

    # [今回追加] 削除前に影響ユーザーのセッションを失効させる
    affected = await _revoke_role_holder_sessions(db, role)
    role_name = role.name
    _audit(db, current_user, "role.delete", role_name, request)
    await db.delete(role)  # UserRole / RolePermission は CASCADE で消える
    await db.commit()
    # [今回追加] ロール削除は高危険操作として管理者へ通知 + 影響ユーザーへ権限変更通知
    await secnotify.notify_high_risk_operation(
        actor=current_user.username,
        action="role.delete",
        target=role_name,
    )
    await _notify_role_change(current_user, role_name, "deleted", affected)
    return {"message": "Deleted"}


# ────────────────────────────────────────────────────────────
# [今回追加] ロール単位サーバースコープ
# ────────────────────────────────────────────────────────────
@router.get("/{role_id}/server-scope", response_model=RoleServerScopeOut)
async def get_role_server_scope(
    role_id: str,
    db: AsyncSession = Depends(get_db),
    _=Depends(require_permission("role.read")),
):
    """ロールのサーバースコープを返す (allow_all / server_ids)。"""
    role = await perms.get_role_or_none(db, role_id)
    if role is None:
        raise _err(404, "roles.error_not_found")
    return await perms.role_server_scope_dict(db, role)


@router.put("/{role_id}/server-scope", response_model=RoleServerScopeOut)
async def set_role_server_scope(
    role_id: str,
    payload: RoleServerScopeSet,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_permission("role.update")),
):
    """ロールのサーバースコープを一括設定する。

    ・allow_all=True  : 全サーバー許可 (server_ids は無視)。
    ・allow_all=False : server_ids のみ許可。空配列 = アクセスなし。
    ・[今回改修] アクセス可能なサーバーはロール単位のみで管理する
      (ユーザー個別スコープ users.allowed_servers は廃止)。
    ・システムロールにも設定可能だが、admin 基本区分 (User.role=="admin") は
      従来通り全許可のため実効影響はない。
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
    # [今回追加] サーバースコープの変更も権限変更のため影響ユーザーのセッションを失効
    affected = await _revoke_role_holder_sessions(db, role)
    await perms.set_role_server_scope(db, role, payload.allow_all, ids)
    _audit(db, current_user, "role.server_scope.update", role.name, request)
    await db.commit()
    await _notify_role_change(current_user, role.name, "server_scope", affected)
    return await perms.role_server_scope_dict(db, role)
