# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Delegation service managing scoped administrative access and privilege delegation rules.
JA: スコープ付き管理権限および権限委任ルールを管理する委任管理サービス。
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

from models import DelegationRule, Role, User
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession


def _as_utc(value: Optional[datetime]) -> Optional[datetime]:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def is_rule_effective(rule: DelegationRule, now: Optional[datetime] = None) -> bool:
    """
    EN: Return True only when a delegation rule is active and has not passed its expiration deadline (fail-closed).
    JA: 委任ルールが有効状態であり、かつ有効期限切れでない場合のみ True を返す（fail-closed 判定）。
    """
    if not bool(getattr(rule, "is_active", True)):
        return False
    exp = _as_utc(getattr(rule, "expires_at", None))
    if exp is not None:
        ref = now if now is not None else datetime.now(timezone.utc)
        if exp <= ref:
            return False
    return True

logger = logging.getLogger(__name__)

# 委任ルールで「全サーバー許可」を表す値
SERVER_ALL = "*"


def is_admin_user(user: User) -> bool:
    """
    EN: Check whether user is a system admin exempt from delegation boundaries.
    JA: ユーザーが委任制約の対象外であるシステム管理者であるか判定する。
    """
    return getattr(user, "role", "user") == "admin"


def _parse_json_list(raw: Optional[str]) -> List[str]:
    if not raw:
        return []
    try:
        value = json.loads(raw)
        if isinstance(value, list):
            return [str(x) for x in value]
    except (json.JSONDecodeError, TypeError):
        logger.warning("Failed to parse JSON list: %r", raw)
    return []


def _parse_server_scope(raw: Optional[str]) -> List[str]:
    """
    EN: Parse raw allowed server IDs string, normalizing wildcard '*' to list.
    JA: 許可サーバーIDの生文字列をパースし、ワイルドカード '*' をリストに正規化する。
    """
    if raw is None:
        return [SERVER_ALL]
    s = str(raw).strip()
    if s == SERVER_ALL:
        return [SERVER_ALL]
    return _parse_json_list(s)


# ────────────────────────────────────────────────────────────
# 委任ルール CRUD 補助
# ────────────────────────────────────────────────────────────
async def rule_to_dict(db: AsyncSession, rule: DelegationRule) -> dict:
    """
    EN: Convert delegation rule ORM entity to API response dictionary with resolved names.
    JA: 委任ルール ORM エンティティを名前解決済みの API レスポンス辞書へ変換する。
    """
    from models import Permission  # 局所 import (循環回避)

    granter = (await db.execute(select(User).where(User.id == rule.granter_id))).scalar_one_or_none()
    delegatee = (await db.execute(select(User).where(User.id == rule.delegatee_id))).scalar_one_or_none()

    role_ids = _parse_json_list(rule.allowed_role_ids)
    roles = []
    if role_ids:
        rows = (await db.execute(select(Role).where(Role.id.in_(role_ids)))).scalars().all()
        roles = [{"id": r.id, "name": r.name, "is_system_role": r.is_system_role} for r in rows]

    perm_keys = _parse_json_list(rule.allowed_permission_keys)
    perms = []
    if perm_keys:
        rows = (await db.execute(select(Permission).where(Permission.key.in_(perm_keys)))).scalars().all()
        perm_map = {p.key: p for p in rows}
        perms = [{"key": k, "description": (perm_map[k].description if k in perm_map else "")} for k in perm_keys]

    exp = _as_utc(getattr(rule, "expires_at", None))
    is_expired = bool(exp is not None and exp <= datetime.now(timezone.utc))
    return {
        "id": rule.id,
        "granter_id": rule.granter_id,
        "delegatee_id": rule.delegatee_id,
        "granter_name": granter.username if granter else "",
        "delegatee_name": delegatee.username if delegatee else "",
        "max_permission_level": rule.max_permission_level,
        "allowed_role_ids": role_ids,
        "allowed_permission_keys": perm_keys,
        "allowed_server_ids": _parse_server_scope(rule.allowed_server_ids),
        "allowed_roles": roles,
        "allowed_permissions": perms,
        "is_active": bool(getattr(rule, "is_active", True)),
        "expires_at": rule.expires_at,
        "is_expired": is_expired,
        "created_at": rule.created_at,
        "updated_at": rule.updated_at,
    }


async def list_rules(db: AsyncSession) -> List[DelegationRule]:
    rows = (await db.execute(select(DelegationRule).order_by(DelegationRule.created_at.desc()))).scalars().all()
    return list(rows)


async def list_rules_for_delegatee(
    db: AsyncSession,
    user: User,
    *,
    include_inactive: bool = False,
) -> List[DelegationRule]:
    rows = (await db.execute(select(DelegationRule).where(DelegationRule.delegatee_id == user.id))).scalars().all()
    if include_inactive:
        return list(rows)
    now = datetime.now(timezone.utc)
    return [rule for rule in rows if is_rule_effective(rule, now)]


async def get_rule_or_none(db: AsyncSession, rule_id: str) -> Optional[DelegationRule]:
    return (await db.execute(select(DelegationRule).where(DelegationRule.id == rule_id))).scalar_one_or_none()


async def get_rule_for_delegatee(
    db: AsyncSession,
    user: User,
    rule_id: str,
) -> Optional[DelegationRule]:
    return (
        await db.execute(
            select(DelegationRule).where(
                DelegationRule.id == rule_id,
                DelegationRule.delegatee_id == user.id,
            )
        )
    ).scalar_one_or_none()


# ────────────────────────────────────────────────────────────
# 委任範囲の合成 (複数ルールの和集合 / 最大制約)
# ────────────────────────────────────────────────────────────
class DelegationLimits:
    """
    EN: Effective delegation constraints container aggregated across active delegation rules.
    JA: 有効な委任ルール群から集約された委任先の実効的な制約セット。
    """

    def __init__(self, active: bool = False):
        self.active = active
        # マージ済みルール数。0 のときは最初のルール値をそのまま採用する。
        self._rule_count: int = 0
        self.max_permission_level: int = 100
        self.allowed_role_ids: Set[str] = set()
        self.allowed_permission_keys: Set[str] = set()
        self.all_server_scope: bool = False
        self.allowed_server_ids: Set[str] = set()

    def merge_rule(self, rule: DelegationRule) -> "DelegationLimits":
        self.active = True
        level = getattr(rule, "max_permission_level", 100) or 100
        # 小さい値ほど強いため、委任先が管理できる最大レベルは「最も厳しい (大きい) 値」。
        # 初期値 100 のまま max を取ると単一ルールの値が 100 に化けるため、
        # 最初のルールはそのまま採用し、2 件目以降は max で合成する。
        if self._rule_count == 0:
            self.max_permission_level = level
        else:
            self.max_permission_level = max(self.max_permission_level, level)
        self._rule_count += 1
        self.allowed_role_ids |= set(_parse_json_list(rule.allowed_role_ids))
        self.allowed_permission_keys |= set(_parse_json_list(rule.allowed_permission_keys))
        scope = _parse_server_scope(rule.allowed_server_ids)
        if SERVER_ALL in scope:
            self.all_server_scope = True
        else:
            self.allowed_server_ids |= set(scope)
        return self


async def effective_limits(db: AsyncSession, user: User) -> DelegationLimits:
    """
    EN: Aggregate effective delegation constraints for delegatee across active rules.
    JA: 有効なルール群を横断して委任先の実効制約セットを組み立てる。
    """
    limits = DelegationLimits()
    if is_admin_user(user):
        # admin は委任制約なし (active=True だが全項目無制限として扱う)
        limits.active = True
        limits.all_server_scope = True
        # max_permission_level: 1 を返すことで「誰でも管理可能」を表現する
        limits.max_permission_level = 1
        return limits
    rules = await list_rules_for_delegatee(db, user)
    for rule in rules:
        limits.merge_rule(rule)
    return limits


def server_allowed(limits: DelegationLimits, server_id: str) -> bool:
    """
    EN: Check whether target server ID is included in effective delegation scope.
    JA: 対象のサーバーIDが実効委任スコープに含まれているか判定する。
    """
    if not limits.active:
        return False
    if limits.all_server_scope:
        return True
    if not server_id:
        return False
    return server_id in limits.allowed_server_ids


# ────────────────────────────────────────────────────────────
# バリデーション (API ルータから呼ばれる共通ガード)
# ────────────────────────────────────────────────────────────
async def can_manage_target(
    db: AsyncSession,
    actor: User,
    target: User,
) -> Tuple[bool, Optional[str]]:
    """
    EN: Check whether actor has permission to perform user management operations on target.
    JA: 実行者が対象ユーザーに対してユーザー管理操作を実行可能か判定する。
    """
    if is_admin_user(actor):
        return True, None
    limits = await effective_limits(db, actor)
    if not limits.active:
        return False, "delegation.error_not_delegated"
    if getattr(target, "role", "user") == "admin":
        return False, "delegation.error_cannot_manage_admin"
    level = getattr(target, "permission_level", None)
    if level is None:
        level = 100
    if int(level) < limits.max_permission_level:
        return False, "delegation.error_target_too_strong"
    return True, None


async def can_set_permission_level(
    db: AsyncSession,
    actor: User,
    new_level: int,
) -> Tuple[bool, Optional[str]]:
    """
    EN: Validate whether actor can assign specified permission level to a user.
    JA: 実行者が指定された権限レベルをユーザーへ割り当て可能か検証する。
    """
    if is_admin_user(actor):
        return True, None
    limits = await effective_limits(db, actor)
    if not limits.active:
        return False, "delegation.error_not_delegated"
    if int(new_level) < limits.max_permission_level:
        return False, "delegation.error_target_too_strong"
    return True, None


async def can_manage_user(
    db: AsyncSession,
    actor: User,
    target: User,
) -> Tuple[bool, Optional[str]]:
    """
    EN: Check delegation bounds plus the actor's own rank, for operations that hand authority to target.
    JA: 対象へ権限を渡す操作のために、委任範囲に加えて実行者自身の順位も検証する。
    """
    if is_admin_user(actor):
        return True, None
    ok, key = await can_manage_target(db, actor, target)
    if not ok:
        return False, key
    from services import user_service

    if not user_service.can_edit(actor, target):
        return False, "delegation.error_target_too_strong"
    return True, None


def _rule_servers(rule: DelegationRule) -> Optional[Set[str]]:
    scope = _parse_server_scope(rule.allowed_server_ids)
    return None if SERVER_ALL in scope else set(scope)


def _within_servers(allowed: Optional[Set[str]], requested: Optional[Set[str]]) -> bool:
    """
    EN: Check that requested servers fit into allowed ones, where None means every server.
    JA: 要求されたサーバー群が許可範囲に収まるかを判定する。None は全サーバーを表す。
    """
    if allowed is None:
        return True
    return requested is not None and requested <= allowed


async def _role_reach(db: AsyncSession, role_id: str) -> Tuple[Set[str], Optional[Set[str]]]:
    """
    EN: Return the keys of a role and the servers on which its server-scoped keys take effect.
    JA: ロールの権限キーと、サーバー依存キーが効力を持つサーバー群を返す。
    """
    from models import RoleServerScope

    from services import permission_service as perms

    keys = await _role_permission_keys(db, [role_id])
    if not any(perms.is_server_scoped_permission(k) for k in keys):
        return keys, set()
    links = (await db.execute(select(RoleServerScope).where(RoleServerScope.role_id == role_id))).scalars().all()
    if any(link.allow_all for link in links):
        return keys, None
    return keys, {link.server_id for link in links if link.server_id}


async def validate_role_assignment(
    db: AsyncSession,
    actor: User,
    role_ids: List[str],
    current_role_ids: Iterable[str] = (),
) -> Tuple[bool, Optional[str]]:
    """
    EN: Validate that every role being added or removed fits into a single delegation rule of the actor.
        Roles present both before and after are left out, so the actor may edit users who hold other roles.
    JA: 追加・剥奪される各ロールが、実行者の単一の委任ルールに収まるかを検証する。
        変更前後の両方にあるロールは対象外とし、他のロールを持つユーザーも編集できるようにする。
    """
    if is_admin_user(actor):
        return True, None
    rules = await list_rules_for_delegatee(db, actor)
    if not rules:
        return False, "delegation.error_not_delegated"
    changed = {str(r) for r in role_ids or []} ^ {str(r) for r in current_role_ids or []}
    if not changed:
        return True, None

    from services import permission_service as perms

    snapshot = await perms.load_permission_snapshot(db, actor)
    for role_id in sorted(changed):
        candidates = [rule for rule in rules if role_id in _parse_json_list(rule.allowed_role_ids)]
        if not candidates:
            return False, "delegation.error_role_not_allowed"
        keys, servers = await _role_reach(db, role_id)
        if not any(_within_servers(_rule_servers(rule), servers) for rule in candidates):
            return False, "delegation.error_server_not_allowed"
        if not await perms.snapshot_holds_keys(db, snapshot, keys, servers):
            return False, "delegation.error_cannot_grant_unowned"
    return True, None


async def validate_role_definition(
    db: AsyncSession,
    actor: User,
    permission_keys: Iterable[str],
    server_ids: Optional[Set[str]],
) -> Tuple[bool, Optional[str]]:
    """
    EN: Validate the resulting keys and servers of a role as one unit, since holders receive the combination.
    JA: 保持者には組み合わせとして効力が及ぶため、ロールの最終的な権限キーとサーバー群を一体で検証する。
    """
    if is_admin_user(actor):
        return True, None
    from services import permission_service as perms

    keys = {str(k) for k in permission_keys}
    servers = server_ids if any(perms.is_server_scoped_permission(k) for k in keys) else set()
    rules = await list_rules_for_delegatee(db, actor)
    if rules and not any(
        keys <= set(_parse_json_list(rule.allowed_permission_keys)) and _within_servers(_rule_servers(rule), servers)
        for rule in rules
    ):
        return False, "delegation.error_server_not_allowed"
    snapshot = await perms.load_permission_snapshot(db, actor)
    if not await perms.snapshot_holds_keys(db, snapshot, keys, servers):
        return False, "delegation.error_cannot_grant_unowned"
    return True, None


async def validate_permission_grant(
    db: AsyncSession,
    actor: User,
    permission_key: str,
    server_id: Optional[str],
) -> Tuple[bool, Optional[str]]:
    """
    EN: Validate whether a single delegation rule lets the actor grant or deny this key on this server.
    JA: 単一の委任ルールで、実行者がこのキーをこのサーバーに付与（allow/deny）できるかを検証する。
    """
    if is_admin_user(actor):
        return True, None
    rules = await list_rules_for_delegatee(db, actor)
    if not rules:
        return False, "delegation.error_not_delegated"
    candidates = [rule for rule in rules if permission_key in _parse_json_list(rule.allowed_permission_keys)]
    if not candidates:
        return False, "delegation.error_permission_not_allowed"
    from services import permission_service as perms

    if perms.is_server_scoped_permission(permission_key):
        requested = {server_id} if server_id else None
        if not any(_within_servers(_rule_servers(rule), requested) for rule in candidates):
            return False, "delegation.error_server_not_allowed"
        ok = await perms.user_has_server_permission(db, actor, permission_key, server_id)
        if not ok:
            return False, "delegation.error_cannot_grant_unowned"
    else:
        ok = await perms.user_has_permission(db, actor, permission_key)
        if not ok:
            return False, "delegation.error_cannot_grant_unowned"
    return True, None


async def _role_permission_keys(db: AsyncSession, role_ids: List[str]) -> Set[str]:
    from models import Permission, RolePermission  # 局所 import

    if not role_ids:
        return set()
    rows = (
        await db.execute(
            select(Permission.key)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .where(RolePermission.role_id.in_(role_ids))
        )
    ).all()
    return {r[0] for r in rows}


# ────────────────────────────────────────────────────────────
# レスポンス整形補助
# ────────────────────────────────────────────────────────────
async def delegatee_summary(db: AsyncSession, user: User) -> Dict[str, Any]:
    """
    EN: Return summary dictionary of delegated capabilities for active delegatee user.
    JA: ログイン中の委任先ユーザー向けに委任内容の概要サマリーを返す。
    """
    limits = await effective_limits(db, user)
    from services import permission_service as perms

    own_permissions = await perms.user_permissions(db, user)
    return {
        "active": limits.active,
        "max_permission_level": limits.max_permission_level,
        "allowed_role_ids": sorted(limits.allowed_role_ids),
        "allowed_permission_keys": sorted(limits.allowed_permission_keys),
        "allowed_server_ids": ([SERVER_ALL] if limits.all_server_scope else sorted(limits.allowed_server_ids)),
        "own_permission_count": len(own_permissions),
    }


async def validate_rule_within_granter_bounds(
    db: AsyncSession,
    granter: User,
    max_permission_level: int,
    allowed_role_ids: List[str],
    allowed_permission_keys: List[str],
    allowed_server_ids: List[str],
) -> Tuple[bool, Optional[str]]:
    """
    EN: Verify that a non-admin granter does not delegate ranks, roles, permissions, or servers exceeding their own authority.
    JA: 非管理者の委任作成・更新者が自身の権限レベル・保持権限・サーバースコープを超える委任ルールを設定できないよう検証する。
    """
    if is_admin_user(granter):
        return True, None

    from services import permission_service as perms

    limits = await effective_limits(db, granter)
    granter_rank = int(getattr(granter, "permission_level", 100) or 100)
    min_allowed_level = max(granter_rank, limits.max_permission_level) if limits.active else granter_rank
    if int(max_permission_level) < min_allowed_level:
        return False, "delegation.error_target_too_strong"

    granter_servers = await perms.allowed_server_ids(db, granter)
    if limits.active and not limits.all_server_scope:
        if granter_servers is None:
            granter_servers = set(limits.allowed_server_ids)
        else:
            granter_servers = granter_servers & limits.allowed_server_ids

    server_list = [str(x) for x in (allowed_server_ids or [])]
    if SERVER_ALL in server_list:
        if granter_servers is not None:
            return False, "delegation.error_server_not_allowed"
    else:
        for sid in server_list:
            if granter_servers is not None and sid not in granter_servers:
                return False, "delegation.error_server_not_allowed"

    specific_servers = [s for s in server_list if s != SERVER_ALL]

    async def _granter_holds_key(key: str) -> bool:
        if perms.is_server_scoped_permission(key) and specific_servers:
            for sid in specific_servers:
                if not await perms.user_has_server_permission(db, granter, key, sid):
                    return False
            return True
        if perms.is_server_scoped_permission(key) and SERVER_ALL in server_list and granter_servers is not None:
            return False
        return await perms.user_has_permission(db, granter, key)

    for key in allowed_permission_keys or []:
        if limits.active and key not in limits.allowed_permission_keys:
            return False, "delegation.error_permission_not_allowed"
        if not await _granter_holds_key(key):
            return False, "delegation.error_cannot_grant_unowned"

    role_ids = list(dict.fromkeys(str(r) for r in (allowed_role_ids or [])))
    if role_ids:
        if limits.active and not set(role_ids).issubset(limits.allowed_role_ids):
            return False, "delegation.error_role_not_allowed"
        role_perms = await _role_permission_keys(db, role_ids)
        for pk in role_perms:
            if not await _granter_holds_key(pk):
                return False, "delegation.error_cannot_grant_unowned"

    # EN: The new rule must fit into one rule of the granter, or it would combine limits that were set separately.
    # JA: 別々に設定された制限を合成しないよう、新しいルールは委任元の単一ルールに収まる必要がある。
    if limits.active:
        requested = None if SERVER_ALL in server_list else set(server_list)
        own_rules = await list_rules_for_delegatee(db, granter)
        if not any(
            set(role_ids) <= set(_parse_json_list(rule.allowed_role_ids))
            and {str(k) for k in allowed_permission_keys or []} <= set(_parse_json_list(rule.allowed_permission_keys))
            and _within_servers(_rule_servers(rule), requested)
            for rule in own_rules
        ):
            return False, "delegation.error_server_not_allowed"

    return True, None
