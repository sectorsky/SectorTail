# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Permission delegation router for scoped administrative rules and intermediary management.
JA: 中間管理者向けの限定権限委任ルールおよび管理範囲を制御する委任管理ルーター。
"""

import json
from typing import Annotated, Any, List, Optional

from core.dependencies import CurrentUser, DbSession
from core.security import require_permission
from fastapi import APIRouter, Depends, HTTPException, Request
from models import DelegationRule, User
from schemas import DelegationRuleCreate, DelegationRuleOut, DelegationRuleUpdate
from services import audit_service, session_registry
from services import delegation_service as deleg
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
    EN: Record delegation administration events to the centralized audit service.
    JA: 委任管理イベントを一元化された監査サービスへ記録する。
    """
    audit_service.record(db, action, actor=actor, target=target, detail=detail, request=request)


async def _get_rule_or_404(db: AsyncSession, rule_id: str) -> DelegationRule:
    rule = await deleg.get_rule_or_none(db, rule_id)
    if rule is None:
        raise _err(404, "delegation.error_not_found")
    return rule


async def _ensure_can_modify_rule(db: AsyncSession, current_user: User, rule: DelegationRule) -> None:
    if deleg.is_admin_user(current_user):
        return
    if rule.delegatee_id == current_user.id:
        raise _err(403, "delegation.error_self_delegation")
    if rule.granter_id != current_user.id:
        raise _err(403, "delegation.error_not_rule_owner")
    current_delegatee = await _get_user_or_404(db, rule.delegatee_id)
    ok_cur, key_cur = await deleg.can_manage_user(db, current_user, current_delegatee)
    if not ok_cur:
        raise _err(403, key_cur or "delegation.error_target_too_strong")


async def _get_user_or_404(db: AsyncSession, user_id: str) -> User:
    user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if not user:
        raise _err(404, "delegation.error_delegatee_not_found")
    return user


# 委任ルールのフィールド検証
def _validate_rule_fields(
    max_permission_level: int,
    allowed_role_ids: List[str],
    allowed_permission_keys: List[str],
    allowed_server_ids: List[str],
) -> None:
    if not 1 <= max_permission_level <= 100:
        raise _err(400, "delegation.error_invalid_level")
    ids = [str(x) for x in allowed_role_ids or []]
    if len(ids) != len(set(ids)):
        raise _err(400, "delegation.error_duplicate_entries")
    keys = [str(x) for x in allowed_permission_keys or []]
    if len(keys) != len(set(keys)):
        raise _err(400, "delegation.error_duplicate_entries")
    servers = [str(x) for x in allowed_server_ids or []]
    if len(servers) != len(set(servers)):
        raise _err(400, "delegation.error_duplicate_entries")
    if "*" in servers and len(servers) > 1:
        raise _err(400, "delegation.error_star_must_be_alone")


async def _validate_rule_references(
    db: AsyncSession,
    role_ids: List[str],
    permission_keys: List[str],
    server_ids: List[str],
) -> None:
    """
    EN: Verify the existence of referenced roles, permission keys, and server instances.
    JA: 委任ルールで参照されているロール、権限キー、およびサーバーインスタンスの実在性を検証する。
    """
    from models import MinecraftServer, Permission, Role  # 局所 import

    role_list = [str(x) for x in role_ids or []]
    if role_list:
        rows = (await db.execute(select(Role.id).where(Role.id.in_(role_list)))).all()
        existing = {r[0] for r in rows}
        missing = [i for i in role_list if i not in existing]
        if missing:
            raise _err(400, "delegation.error_unknown_role")

    perm_list = [str(x) for x in permission_keys or []]
    if perm_list:
        rows = (await db.execute(select(Permission.key).where(Permission.key.in_(perm_list)))).all()
        existing = {r[0] for r in rows}
        missing = [i for i in perm_list if i not in existing]
        if missing:
            raise _err(400, "delegation.error_unknown_permission")

    # サーバー範囲の存在チェック (\"*\" はスキップ)
    server_list = [str(x) for x in server_ids or [] if str(x) != deleg.SERVER_ALL]
    if server_list:
        rows = (await db.execute(select(MinecraftServer.id).where(MinecraftServer.id.in_(server_list)))).all()
        existing = {r[0] for r in rows}
        missing = [i for i in server_list if i not in existing]
        if missing:
            raise _err(400, "delegation.error_unknown_server")


# ────────────────────────────────────────────────────────────
# 委任ルール CRUD
# ────────────────────────────────────────────────────────────
# EN: Support both with and without trailing slashes to avoid 307 redirects.
# JA: 307リダイレクトを防止するため末尾スラッシュの有無両方に対応。
@router.get("/rules", response_model=List[DelegationRuleOut])
@router.get("/rules/", response_model=List[DelegationRuleOut])
async def list_rules(
    *,
    db: DbSession,
    _: Annotated[Any, Depends(require_permission("delegation.read"))],
):
    """
    EN: List all delegation rules expanded with granter, delegatee, and scoped constraint details.
    JA: 付与者、委任先、および制限内容を展開した委任ルール一覧を取得する。
    """
    rules = await deleg.list_rules(db)
    return [await deleg.rule_to_dict(db, r) for r in rules]


# EN: Support both with and without trailing slashes to avoid 307 redirects.
# JA: 307リダイレクトを防止するため末尾スラッシュの有無両方に対応。
@router.post("/rules", response_model=DelegationRuleOut)
@router.post("/rules/", response_model=DelegationRuleOut)
async def create_rule(
    *,
    payload: DelegationRuleCreate,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("delegation.create"))],
):
    """
    EN: Create a new delegation rule defining administrative boundaries for an intermediary user.
    JA: 中間管理者向けの管理境界および権限範囲を定めた新規委任ルールを作成する。
    """
    if payload.delegatee_id == current_user.id:
        raise _err(400, "delegation.error_self_delegation")
    delegatee = await _get_user_or_404(db, payload.delegatee_id)
    if getattr(delegatee, "role", "user") == "admin":
        raise _err(400, "delegation.error_delegatee_admin")
    ok_target, key_target = await deleg.can_manage_user(db, current_user, delegatee)
    if not ok_target:
        raise _err(403, key_target or "delegation.error_target_too_strong")

    _validate_rule_fields(
        payload.max_permission_level,
        payload.allowed_role_ids,
        payload.allowed_permission_keys,
        payload.allowed_server_ids,
    )
    await _validate_rule_references(
        db,
        payload.allowed_role_ids,
        payload.allowed_permission_keys,
        payload.allowed_server_ids,
    )
    ok, key = await deleg.validate_rule_within_granter_bounds(
        db,
        current_user,
        payload.max_permission_level,
        payload.allowed_role_ids,
        payload.allowed_permission_keys,
        payload.allowed_server_ids,
    )
    if not ok:
        raise _err(403, key)

    exists = (
        await db.execute(
            select(DelegationRule).where(
                DelegationRule.granter_id == current_user.id,
                DelegationRule.delegatee_id == payload.delegatee_id,
            )
        )
    ).scalar_one_or_none()
    if exists is not None:
        raise _err(400, "delegation.error_already_exists")

    rule = DelegationRule(
        granter_id=current_user.id,
        delegatee_id=delegatee.id,
        max_permission_level=payload.max_permission_level,
        allowed_role_ids=json.dumps(list(payload.allowed_role_ids or [])),
        allowed_permission_keys=json.dumps(list(payload.allowed_permission_keys or [])),
        allowed_server_ids=(
            deleg.SERVER_ALL
            if "*" in (payload.allowed_server_ids or [])
            else json.dumps([str(x) for x in payload.allowed_server_ids or []])
        ),
        is_active=bool(payload.is_active),
        expires_at=payload.expires_at,
    )
    db.add(rule)
    await db.flush()
    # EN: Revoke delegatee's active sessions immediately upon granting new delegation authority.
    # JA: 委任ルール作成時に委任先ユーザーのセッションを即時失効させ新規権限を反映する。
    await session_registry.revoke_all_sessions(db, delegatee.id)
    _audit(db, current_user, "delegation.create", f"{current_user.username}->{delegatee.username}", request)
    await db.commit()
    await db.refresh(rule)
    # EN: Emit high-risk admin alert and notify delegatee of updated permissions.
    # JA: 高危険操作として管理者へ通知し、委任先へ権限変更を通知する。
    await secnotify.notify_high_risk_operation(
        actor=current_user.username,
        action="delegation.create",
        target=f"{current_user.username}->{delegatee.username}",
    )
    await secnotify.notify_permission_changed(
        delegatee.id,
        actor=current_user.username,
        change="delegation",
        detail="",
    )
    return await deleg.rule_to_dict(db, rule)


@router.patch("/rules/{rule_id}", response_model=DelegationRuleOut)
async def update_rule(
    *,
    rule_id: str,
    payload: DelegationRuleUpdate,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("delegation.update"))],
):
    """
    EN: Update an existing delegation rule and revoke sessions for affected delegatees.
    JA: 既存の委任ルールを更新し、対象の委任先ユーザーのセッションを失効させる。
    """
    rule = await _get_rule_or_404(db, rule_id)
    await _ensure_can_modify_rule(db, current_user, rule)

    data = payload.model_dump(exclude_unset=True)

    # 委任先 (delegatee) の変更に対応。
    #   ・存在する非 admin ユーザーであること
    #   ・granter 自身への委任は禁止 (作成時と同じルール)
    #   ・同一 granter × delegatee のルールが他に存在する場合は禁止
    new_delegatee_id = data.get("delegatee_id")
    if new_delegatee_id is not None:
        if new_delegatee_id == rule.delegatee_id:
            raise _err(400, "delegation.error_delegatee_unchanged")
        if new_delegatee_id == current_user.id:
            raise _err(400, "delegation.error_self_delegation")
        delegatee = await _get_user_or_404(db, new_delegatee_id)
        if getattr(delegatee, "role", "user") == "admin":
            raise _err(400, "delegation.error_delegatee_admin")
        ok_new, key_new = await deleg.can_manage_user(db, current_user, delegatee)
        if not ok_new:
            raise _err(403, key_new or "delegation.error_target_too_strong")
        dup = (
            await db.execute(
                select(DelegationRule).where(
                    DelegationRule.granter_id == rule.granter_id,
                    DelegationRule.delegatee_id == new_delegatee_id,
                    DelegationRule.id != rule.id,
                )
            )
        ).scalar_one_or_none()
        if dup is not None:
            raise _err(400, "delegation.error_delegatee_taken")
        rule.delegatee_id = new_delegatee_id

    new_level = data.get("max_permission_level")
    if new_level is not None:
        if not 1 <= new_level <= 100:
            raise _err(400, "delegation.error_invalid_level")
        rule.max_permission_level = new_level

    new_roles = data.get("allowed_role_ids")
    if new_roles is not None:
        if len(set(new_roles)) != len(new_roles):
            raise _err(400, "delegation.error_duplicate_entries")
        await _validate_rule_references(db, new_roles, [], [])
        rule.allowed_role_ids = json.dumps([str(x) for x in new_roles])

    new_perms = data.get("allowed_permission_keys")
    if new_perms is not None:
        if len(set(new_perms)) != len(new_perms):
            raise _err(400, "delegation.error_duplicate_entries")
        await _validate_rule_references(db, [], new_perms, [])
        rule.allowed_permission_keys = json.dumps([str(x) for x in new_perms])

    new_servers = data.get("allowed_server_ids")
    if new_servers is not None:
        servers = [str(x) for x in new_servers]
        if len(set(servers)) != len(servers):
            raise _err(400, "delegation.error_duplicate_entries")
        if "*" in servers and len(servers) > 1:
            raise _err(400, "delegation.error_star_must_be_alone")
        await _validate_rule_references(db, [], [], servers)
        rule.allowed_server_ids = deleg.SERVER_ALL if "*" in servers else json.dumps(servers)

    if "is_active" in data and data["is_active"] is not None:
        rule.is_active = bool(data["is_active"])
    if "expires_at" in data:
        rule.expires_at = data["expires_at"]

    eff_roles = json.loads(rule.allowed_role_ids or "[]")
    eff_perms = json.loads(rule.allowed_permission_keys or "[]")
    eff_servers = (
        [deleg.SERVER_ALL]
        if rule.allowed_server_ids == deleg.SERVER_ALL
        else json.loads(rule.allowed_server_ids or "[]")
    )
    ok, key = await deleg.validate_rule_within_granter_bounds(
        db,
        current_user,
        rule.max_permission_level,
        eff_roles,
        eff_perms,
        eff_servers,
    )
    if not ok:
        raise _err(403, key)

    # EN: Revoke delegatee's active sessions whenever delegation scope rules are modified.
    # JA: 委任内容の変更は委任先の有効権限に影響するため対象セッションを失効させる。
    await session_registry.revoke_all_sessions(db, rule.delegatee_id)
    _audit(db, current_user, "delegation.update", f"{current_user.username}->{rule.delegatee_id}", request)
    await db.commit()
    await db.refresh(rule)
    await secnotify.notify_high_risk_operation(
        actor=current_user.username,
        action="delegation.update",
        target=f"{current_user.username}->{rule.delegatee_id}",
    )
    await secnotify.notify_permission_changed(
        rule.delegatee_id,
        actor=current_user.username,
        change="delegation",
        detail="",
    )
    return await deleg.rule_to_dict(db, rule)


@router.delete("/rules/{rule_id}")
async def delete_rule(
    *,
    rule_id: str,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("delegation.delete"))],
):
    """
    EN: Delete a delegation rule and revoke active sessions for the delegatee.
    JA: 委任ルールを削除し、対象の委任先ユーザーのセッションを失効させる。
    """
    rule = await _get_rule_or_404(db, rule_id)
    await _ensure_can_modify_rule(db, current_user, rule)
    # EN: Revoke delegatee's sessions when deleting delegation rule so stripped authority ends immediately.
    # JA: 委任削除に伴う権限剥奪を即時有効化するため対象セッションを失効させる。
    await session_registry.revoke_all_sessions(db, rule.delegatee_id)
    delegatee_id = rule.delegatee_id
    _audit(db, current_user, "delegation.delete", rule.id, request)
    await db.delete(rule)
    await db.commit()
    await secnotify.notify_high_risk_operation(
        actor=current_user.username,
        action="delegation.delete",
        target=delegatee_id,
    )
    await secnotify.notify_permission_changed(
        delegatee_id,
        actor=current_user.username,
        change="delegation:revoked",
        detail="",
    )
    return {"message": "Deleted"}


# ────────────────────────────────────────────────────────────
# 委任内容の本人確認
# ────────────────────────────────────────────────────────────
@router.get("/rules/mine")
async def get_my_delegation(
    *,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Retrieve effective merged delegation constraints and scopes for the authenticated user.
    JA: ログイン中ユーザーに委任されている制約内容および管理可能範囲の合成結果を取得する。
    """
    summary = await deleg.delegatee_summary(db, current_user)
    return summary
