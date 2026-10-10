"""Delegation router — 中間管理者への限定委任ルール管理。

  GET    /api/delegation/rules/          委任ルール一覧 (管理画面用。全ルール表示)
  POST   /api/delegation/rules/          委任ルール新規作成
  PATCH  /api/delegation/rules/{rule_id} 委任ルール編集
  DELETE /api/delegation/rules/{rule_id} 委任ルール削除
  GET    /api/delegation/rules/mine      自分に委任されている内容 (ログイン中ユーザー)

保護:
  - 一覧 / 作成 / 編集 / 削除は delegation.read / create / update / delete。
  - /rules/mine は認証のみ (委任内容の確認は本人がいつでも可能)。

委任ルールのセマンティクス [今回追加]:
  - max_permission_level: 管理可能ユーザーの最大 permission_level。
    数値が小さいほど強いため、委任先が管理できるのは
      permission_level >= max_permission_level のユーザーのみ。
  - allowed_role_ids: 付与可能ロールの制限。空 = ロール付与禁止。
  - allowed_permission_keys: 付与可能 permission の制限。空 = 個別権限付与禁止。
  - allowed_server_ids: 管理可能サーバー範囲。[\"*\"] = 全サーバー、空 = サーバー操作なし。
  - 委任先は常に「自分が持たない権限を他者へ付与できない」制約を受ける。
実効制約の合成・チェックは services/delegation_service.py に集約する。
"""

import json
from typing import Any, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.security import get_current_user, require_permission
from database import get_db
from models import AuditLog, DelegationRule, User
from schemas import DelegationRuleCreate, DelegationRuleOut, DelegationRuleUpdate
from services import audit_service
from services import delegation_service as deleg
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


async def _get_rule_or_404(db: AsyncSession, rule_id: str) -> DelegationRule:
    rule = await deleg.get_rule_or_none(db, rule_id)
    if rule is None:
        raise _err(404, "delegation.error_not_found")
    return rule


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
    """存在チェック: ロール / permission / サーバー (admin は全操作可能のため省略可)。"""
    from models import Permission, Role, MinecraftServer  # 局所 import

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
# [F-101] スラッシュ有り/無しの両方で直接マッチさせ、FastAPI の 307 リダイレクト (redirect_slashes) を根絶する。
@router.get("/rules", response_model=List[DelegationRuleOut])
@router.get("/rules/", response_model=List[DelegationRuleOut])
async def list_rules(
    db: AsyncSession = Depends(get_db),
    _=Depends(require_permission("delegation.read")),
):
    """委任ルール一覧 (granter / delegatee の名前と、制限内容の展開込み)。"""
    rules = await deleg.list_rules(db)
    return [await deleg.rule_to_dict(db, r) for r in rules]


# [F-101] スラッシュ有り/無しの両方で直接マッチさせ、FastAPI の 307 リダイレクト (redirect_slashes) を根絶する。
@router.post("/rules", response_model=DelegationRuleOut)
@router.post("/rules/", response_model=DelegationRuleOut)
async def create_rule(
    payload: DelegationRuleCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_permission("delegation.create")),
):
    """委任ルールを新規作成する。

    ・delegatee は存在する非 admin ユーザーである必要がある。
    ・自分自身への委任は禁止。
    ・同一 granter × delegatee の重複作成は禁止。
    """
    if payload.delegatee_id == current_user.id:
        raise _err(400, "delegation.error_self_delegation")
    delegatee = await _get_user_or_404(db, payload.delegatee_id)
    if getattr(delegatee, "role", "user") == "admin":
        raise _err(400, "delegation.error_delegatee_admin")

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
    )
    db.add(rule)
    await db.flush()
    # [今回追加] 委任の作成は委任先の権限増加のためセッション失効
    await session_registry.revoke_all_sessions(db, delegatee.id)
    _audit(db, current_user, "delegation.create", f"{current_user.username}->{delegatee.username}", request)
    await db.commit()
    await db.refresh(rule)
    # [今回追加] 委任の作成は高危険操作として管理者へ通知 + 委任先へ権限変更通知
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
    rule_id: str,
    payload: DelegationRuleUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_permission("delegation.update")),
):
    """委任ルールを編集する (全フィールド任意)。"""
    rule = await _get_rule_or_404(db, rule_id)

    data = payload.model_dump(exclude_unset=True)

    # [改修⑨] 委任先 (delegatee) の変更に対応。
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

    # [今回追加] 委任内容の変更は委任先の権限に影響するためセッション失効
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
    rule_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_permission("delegation.delete")),
):
    rule = await _get_rule_or_404(db, rule_id)
    # [今回追加] 委任の削除は委任先の権限喪失のためセッション失効 + 通知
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
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """ログイン中ユーザーに委任されている内容 (実効制約の合成結果) を返す。"""
    summary = await deleg.delegatee_summary(db, current_user)
    return summary
