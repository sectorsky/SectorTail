# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Role-based and granular permission management service with server scoping and grant evaluation.
JA: サーバースコープおよび個別権限付与評価を伴うロールベースおよび詳細権限管理サービス。
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

from models import (
    GroupMember,
    GroupPermissionGrant,
    GroupRole,
    MinecraftServer,
    Permission,
    Role,
    RolePermission,
    RoleServerScope,
    User,
    UserPermissionGrant,
    UserRole,
)
from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

logger = logging.getLogger(__name__)


# ── 初期 permission key 定義 ────────────────────────────────────────
# resource.action 形式で管理する。将来の resource が増えたらここに足すだけ。
# フロント側の permission チェックもこの key を参照する。
INITIAL_PERMISSIONS: List[Tuple[str, str]] = [
    # ユーザー
    ("user.read", "ユーザー情報の閲覧"),
    ("user.create", "ユーザーの新規作成"),
    ("user.update", "ユーザー情報の編集"),
    ("user.delete", "ユーザーの削除"),
    ("user.password.change", "ユーザーのパスワード変更"),
    # EN: Split MFA administration into separate policy-change and force-reset permissions.
    # JA: MFA 運用区分の変更権限と強制解除権限を個別に定義する
    ("mfa.policy.change", "MFA 運用区分 (必須 / 任意 / 不要) の変更"),
    ("mfa.force_reset", "他ユーザーの MFA 強制解除"),
    # ロール
    ("role.read", "ロール情報の閲覧"),
    ("role.create", "ロールの新規作成"),
    ("role.update", "ロールの編集"),
    ("role.delete", "ロールの削除"),
    # EN: Core server CRUD and lifecycle operation permissions.
    # JA: サーバーおよびサーバーライフサイクルの操作権限
    ("server.read", "サーバーの閲覧"),
    ("server.create", "サーバーの新規作成・インポート"),
    ("server.update", "サーバー設定の更新"),
    ("server.delete", "サーバーの削除"),
    ("server.lifecycle.read", "サーバー稼働状態の参照"),
    ("server.lifecycle.start", "サーバーの起動"),
    ("server.lifecycle.stop", "サーバーの停止"),
    ("server.lifecycle.restart", "サーバーの再起動"),
    ("server.lifecycle.force_stop", "サーバーの強制停止"),
    # EN: Fine-grained per-feature server permissions (console, file, backup, automation, player, settings) in `resource.action` format.
    # JA: サーバー機能単位の詳細権限 (console / file / backup / automation / player / settings)。resource.action 形式を維持する。
    ("server.console.read", "コンソール (ログ) の閲覧"),
    ("server.console.write", "コンソールへのコマンド送信 / ログクリア"),
    ("server.file.read", "ファイルの閲覧 / ダウンロード"),
    ("server.file.write", "ファイルの作成 / 編集 / アップロード / 移動 / コピー / 圧縮 / 展開"),
    ("server.file.delete", "ファイルの削除"),
    ("server.backup.read", "バックアップ履歴の閲覧 / ダウンロード"),
    ("server.backup.create", "バックアップの実行 / プロファイル管理 / アップロード"),
    ("server.backup.delete", "バックアップ / プロファイルの削除"),
    ("server.backup.restore", "バックアップのリストア"),
    ("server.automation.read", "オートメーションの閲覧"),
    ("server.automation.write", "オートメーションの作成 / 編集 / 削除 / 有効切替"),
    ("server.automation.execute", "オートメーションの即時実行"),
    ("server.player.read", "プレイヤー情報 (オンライン / ホワイトリスト / BAN リスト) の閲覧"),
    ("server.player.kick", "プレイヤーのキック"),
    ("server.player.ban", "プレイヤーの BAN / BAN 解除"),
    ("server.player.op", "OP 権限の付与 / 剥奪"),
    ("server.player.whitelist", "ホワイトリストの編集"),
    ("server.settings.read", "サーバー設定の閲覧"),
    ("server.settings.write", "サーバー設定の変更"),
    # EN: Dedicated permission separating server metrics viewing from server settings viewing.
    # JA: サーバーメトリクス閲覧を設定閲覧と分離するための専用権限
    ("server.metrics.read", "サーバーのメトリクス (分析) 閲覧"),
    ("server.metrics.compare", "サーバーのメトリクス比較"),
    # EN: Metrics export, change events, and shared views permissions.
    # JA: メトリクスエクスポート、変更イベント、および保存済みビュー共有の権限。
    ("server.metrics.export", "サーバーのメトリクスのエクスポート (CSV/JSON)"),
    ("server.metrics.write", "メトリクス変更イベント (グラフマーカー) の登録"),
    ("metrics.view.share", "分析画面の保存済みビューの共有"),
    # EN: Server-scoped Discord bot management permission for delegated operators.
    # JA: 委任運用者向けサーバー個別 Discord Bot 連携管理権限。
    ("server.discord.manage", "サーバー単位の Discord Bot 連携の設定 / テスト送信"),
    # EN: Alert and incident operations permissions.
    # JA: アラートおよびインシデント運用権限。
    ("menu.alerts.read", "アラート運用画面の表示"),
    ("alert.rule.read", "アラートルールの閲覧"),
    ("alert.rule.write", "アラートルールの作成 / 編集 / 有効化 / 無効化"),
    ("alert.incident.read", "アラートインシデント履歴の閲覧"),
    ("alert.incident.update", "アラートインシデントの状態更新 / コメント"),
    ("alert.action.execute", "アラートの承認済み自動対応の実行 (再起動を含む)"),
    ("alert.action.approve", "アラート自動対応の承認"),
    # EN: Per-menu view permissions enforced on both UI navigation and backend API endpoints.
    # JA: メニュー単位の表示権限 (UI 非表示に加え対応 API でも認可チェックを行う)
    ("menu.dashboard.read", "ダッシュボード画面の表示"),
    ("menu.servers.read", "サーバー一覧画面の表示"),
    ("menu.metrics.read", "メトリクス (分析) 画面の表示"),
    ("menu.mods.read", "MOD / プラグイン画面の表示"),
    # EN: Unused menu permission keys (e.g., plugins, standalone transfer) are excluded here and purged via `DEPRECATED_PERMISSION_KEYS`.
    # JA: 未使用となった画面表示キーはここには含めず、起動時クリーンアップ (`DEPRECATED_PERMISSION_KEYS`) で DB から削除する。
    ("menu.files.read", "ファイル管理画面 (全サーバー共通) の表示"),
    ("menu.notifications.read", "通知センター画面の表示"),
    ("menu.audit.read", "監査ログ画面の表示"),
    ("menu.automation.read", "オートメーション管理画面の表示"),
    ("menu.settings.read", "全体設定画面の表示"),
    ("menu.settings.write", "全体設定の変更"),
    # EN: Group management permissions; derived permission composition is handled in services/permission_service.py.
    # JA: グループ機能の操作権限。グループ由来権限の合成ロジックは services/permission_service.py に集約する。
    ("group.read", "グループ情報の閲覧"),
    ("group.create", "グループの新規作成"),
    ("group.update", "グループの編集 (名称 / 説明)"),
    ("group.delete", "グループの削除"),
    ("group.manage_members", "グループメンバーの追加・削除"),
    ("group.grant", "グループへの個別権限付与"),
    # EN: Limited delegation rules for sub-administrators.
    # JA: 中間管理者への限定委任権限。
    ("delegation.read", "委任ルールの閲覧"),
    ("delegation.create", "委任ルールの作成"),
    ("delegation.update", "委任ルールの編集"),
    ("delegation.delete", "委任ルールの削除"),
]

# EN: Prefixes of feature permission keys automatically seeded into the system admin role by `seed_feature_permissions`.
# JA: システム admin ロールへの補充シード (`seed_feature_permissions`) で参照される機能系 permission キーのプレフィックス一覧。
FEATURE_PERMISSION_PREFIXES: Tuple[str, ...] = (
    "server.console.",
    "server.file.",
    "server.backup.",
    "server.automation.",
    "server.player.",
    "server.settings.",
    "menu.",
    # EN: Group and delegation prefixes synchronized onto the system admin role by `seed_feature_permissions`.
    # JA: グループ管理 / 委任管理の権限キー (`seed_feature_permissions` で admin ロールへ自動補充される)。
    "group.",
    "delegation.",
    # EN: MFA administration keys (`mfa.policy.change` / `mfa.force_reset`).
    # JA: MFA 管理権限 (`seed_feature_permissions` で admin ロールへ自動補充される)。
    "mfa.",
    # EN: Alert operations permissions (menu.alerts.read covered by menu. prefix).
    # JA: アラート運用権限（menu.alerts.read は menu. プレフィックスで包含）。
    "alert.",
)

# EN: Server-scoped permission keys evaluated per (role, server) via RoleServerScope.
# Non-scoped keys (menu.*, user.*, role.*, server.create, etc.) are evaluated globally via OR across roles.
# Keep 1:1 parity with SERVER_SCOPED_PERMISSION_KEYS in frontend/src/lib/permissions.ts.
# JA: サーバー依存 permission key 一覧 (RoleServerScope によりロール×サーバー単位で評価)。
# それ以外のキーはサーバー非依存としてロール間 OR で評価し、フロントエンドの SERVER_SCOPED_PERMISSION_KEYS と 1:1 で対応させる。
SERVER_SCOPED_PERMISSION_KEYS: frozenset = frozenset(
    {
        "server.read",
        "server.update",
        "server.delete",
        "server.lifecycle.read",
        "server.lifecycle.start",
        "server.lifecycle.stop",
        "server.lifecycle.restart",
        "server.lifecycle.force_stop",
        "server.console.read",
        "server.console.write",
        "server.file.read",
        "server.file.write",
        "server.file.delete",
        "server.backup.read",
        "server.backup.create",
        "server.backup.delete",
        "server.backup.restore",
        "server.automation.read",
        "server.automation.write",
        "server.automation.execute",
        "server.player.read",
        "server.player.kick",
        "server.player.ban",
        "server.player.op",
        "server.player.whitelist",
        "server.settings.read",
        "server.settings.write",
        "server.metrics.read",
        # EN: Server-scoped telemetry export, change event, and compare permissions.
        # JA: サーバー単位で評価されるテレメトリエクスポート・変更イベント・比較権限。
        "server.metrics.export",
        "server.metrics.write",
        "server.metrics.compare",
        # EN: Server-scoped Discord integration management permission.
        # JA: サーバー単位で評価される Discord 連携管理権限。
        "server.discord.manage",
        # EN: Approved auto-remediation execution and approval scoped per target server.
        # JA: 対象サーバー単位で評価される承認済み自動対応の実行・承認権限。
        "alert.action.execute",
        "alert.action.approve",
    }
)


def is_server_scoped_permission(key: str) -> bool:
    """EN: Return whether the given permission key is evaluated per server scope. JA: 指定 permission key がサーバー依存 (スコープ評価対象) かを返す。"""
    return key in SERVER_SCOPED_PERMISSION_KEYS


# システムロール名 (定数化して他モジュールから参照)
SYSTEM_ROLE_ADMIN = "admin"
SYSTEM_ROLE_USER = "user"

# 既存の「一般ユーザー (role == 'user')」相当が最低限持つ permission。
# 「自分の情報を見られる程度」の閲覧権限のみを想定。
DEFAULT_USER_ROLE_PERMISSIONS: List[str] = [
    # EN: Grant baseline read-only server list/status permissions to standard roles while keeping admin-management and mutating actions explicit.
    # JA: 一般ロールの既定としてサーバー一覧・状態の閲覧権限のみを付与し、ユーザー管理・変更操作・全体オートメーション等は明示付与とする (fail-safe)。
    "server.read",
    "server.lifecycle.read",
    # EN: Grant read-only menu visibility keys by default (excluding menu.automation.read); write/execute actions require explicit assignment.
    # JA: 一般ロールの既定として基本メニュー閲覧権限のみを付与し（menu.automation.read を除く）、変更・実行権限は個別設定に委ねる (fail-safe)。
    "menu.dashboard.read",
    "menu.servers.read",
    "menu.metrics.read",
    "menu.mods.read",
    "menu.files.read",
    # EN: Exclude deprecated `menu.transfer.read` from default roles.
    # JA: 不要となった `menu.transfer.read` は既定ロールへ付与しない。
    "menu.notifications.read",
]


# ────────────────────────────────────────────────────────────
# シード投入 (起動時)
# ────────────────────────────────────────────────────────────
# EN: Deprecated permission keys purged from DB tables during startup seeding.
# JA: 起動時シード処理で DB から整理・除去される不要 permission key 一覧。
DEPRECATED_PERMISSION_KEYS: Tuple[str, ...] = (
    "menu.plugins.read",
    # EN: Removed standalone transfer menu key (consolidated into file management).
    # JA: ファイル管理へ統合されたサーバー間転送メニュー用キーのクリーンアップ対象。
    "menu.transfer.read",
)


async def seed_initial_permissions(db: AsyncSession) -> None:
    """
    EN: Upsert INITIAL_PERMISSIONS into database, preserving existing keys and seeding categories.
    JA: INITIAL_PERMISSIONS をデータベースへ投入する（既存キーは維持しカテゴリを更新）。
    """
    removed = 0
    for dep_key in DEPRECATED_PERMISSION_KEYS:
        result = await db.execute(delete(Permission).where(Permission.key == dep_key))
        removed += result.rowcount or 0
    if removed:
        await db.commit()
        logger.info("Removed %d deprecated permission key(s)", removed)
    existing = await db.execute(select(Permission.key))
    existing_keys: Set[str] = {row[0] for row in existing.all()}
    created = 0
    for key, desc in INITIAL_PERMISSIONS:
        if key in existing_keys:
            continue
        db.add(Permission(key=key, description=desc))
        created += 1
    if created:
        await db.commit()
        logger.info("Seeded %d initial permission keys", created)


async def seed_system_roles(db: AsyncSession) -> None:
    """
    EN: Seed built-in system roles (admin and user) if they do not exist.
    JA: 組み込みシステムロール（admin および user）が存在しなければシード作成する。
    """
    # admin role
    admin_role = await _get_role_by_name(db, SYSTEM_ROLE_ADMIN)
    if admin_role is None:
        admin_role = Role(
            name=SYSTEM_ROLE_ADMIN,
            description="全権限を持つシステム管理者ロール (削除不可)",
            is_system_role=True,
        )
        db.add(admin_role)
        await db.flush()
        # 全 permission を紐付け
        perms = (await db.execute(select(Permission))).scalars().all()
        for p in perms:
            db.add(RolePermission(role_id=admin_role.id, permission_id=p.id))
        logger.info("Created system role: admin (with all permissions)")

    # user role
    user_role = await _get_role_by_name(db, SYSTEM_ROLE_USER)
    if user_role is None:
        user_role = Role(
            name=SYSTEM_ROLE_USER,
            description="一般ユーザー用のシステムロール (削除不可)",
            is_system_role=True,
        )
        db.add(user_role)
        await db.flush()
        keys = DEFAULT_USER_ROLE_PERMISSIONS
        perms = (await db.execute(select(Permission).where(Permission.key.in_(keys)))).scalars().all()
        for p in perms:
            db.add(RolePermission(role_id=user_role.id, permission_id=p.id))
        logger.info("Created system role: user (with default permissions)")

    await db.commit()


_LEGACY_USER_ROLE_ADMIN_READ_KEYS: Tuple[str, ...] = (
    "user.read",
    "role.read",
    "menu.automation.read",
)
_USER_ROLE_ADMIN_CLEANUP_SETTING_KEY = "migration_user_role_admin_reads_cleaned"


async def cleanup_user_role_legacy_admin_permissions(db: AsyncSession) -> None:
    """
    EN: Run a one-time idempotent startup migration stripping legacy admin-read permissions from the built-in user role.
    JA: 既定 user ロールに残存していた管理系閲覧権限を初回起動時に一度だけ除去し、以後の管理者による明示付与を保持する。
    """
    from models import AppSetting

    marker = (
        await db.execute(select(AppSetting).where(AppSetting.key == _USER_ROLE_ADMIN_CLEANUP_SETTING_KEY))
    ).scalar_one_or_none()
    if marker is not None and marker.value == "true":
        return

    user_role = await _get_role_by_name(db, SYSTEM_ROLE_USER)
    if user_role is not None and bool(getattr(user_role, "is_system_role", False)):
        perm_ids = (
            (await db.execute(select(Permission.id).where(Permission.key.in_(_LEGACY_USER_ROLE_ADMIN_READ_KEYS))))
            .scalars()
            .all()
        )
        if perm_ids:
            res = await db.execute(
                delete(RolePermission).where(
                    RolePermission.role_id == user_role.id,
                    RolePermission.permission_id.in_(perm_ids),
                )
            )
            if res.rowcount:
                logger.info(
                    "Migrated built-in user role: removed %d legacy admin/menu read permission(s)",
                    res.rowcount,
                )

    if marker is None:
        db.add(AppSetting(key=_USER_ROLE_ADMIN_CLEANUP_SETTING_KEY, value="true"))
    else:
        marker.value = "true"
    await db.commit()


async def assign_admin_role_to_admin_users(db: AsyncSession) -> None:
    """既存の User.role == 'admin' ユーザーに system admin ロールが未付与なら付与する。

    User.role 列は既存の require_admin / ログイン導線に残置しているため、
    ここでは「基本区分 admin ⇔ system role admin」を常に同期させる。
    """
    admin_role = await _get_role_by_name(db, SYSTEM_ROLE_ADMIN)
    if admin_role is None:
        return
    admins = (await db.execute(select(User).where(User.role == "admin"))).scalars().all()
    added = 0
    for u in admins:
        existing = await db.execute(
            select(UserRole).where(
                UserRole.user_id == u.id,
                UserRole.role_id == admin_role.id,
            )
        )
        if existing.scalar_one_or_none() is None:
            db.add(UserRole(user_id=u.id, role_id=admin_role.id))
            added += 1
    if added:
        await db.commit()
        logger.info("Assigned system 'admin' role to %d existing admin user(s)", added)


# ────────────────────────────────────────────────────────────
# 権限判定
# ────────────────────────────────────────────────────────────
async def role_permission_keys(db: AsyncSession, user: User) -> Set[str]:
    """EN: Return permission keys derived strictly from assigned roles (excluding individual grants).

    JA: ロール由来のみの permission key 集合を返す (個別権限は含まない)。

    実効権限一覧で「ロール由来」の部分集合を表示するために分離した。
    """
    stmt = (
        select(Permission.key)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .join(UserRole, UserRole.role_id == RolePermission.role_id)
        .where(UserRole.user_id == user.id)
        .distinct()
    )
    rows = (await db.execute(stmt)).all()
    return {r[0] for r in rows}


async def group_permission_keys(db: AsyncSession, user: User) -> Set[str]:
    """EN: Return permission keys derived strictly from group roles (excluding individual grants).

    JA: グループ由来のみの permission key 集合を返す (個別権限は含まない)。

    ユーザーが所属するグループに付与されたロール (GroupRole → RolePermission) の
    permission key を和集合で返す。サーバー依存キーの「サーバースコープ適用」は
    group_allowed_server_ids / user_has_server_permission 側で行う。
    """
    stmt = (
        select(Permission.key)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .join(GroupRole, GroupRole.role_id == RolePermission.role_id)
        .join(GroupMember, GroupMember.group_id == GroupRole.group_id)
        .where(GroupMember.user_id == user.id)
        .distinct()
    )
    rows = (await db.execute(stmt)).all()
    return {r[0] for r in rows}


def _is_superuser_admin(user: User) -> bool:
    """
    EN: Check whether user is the initial system superuser administrator.
    JA: ユーザーがシステム初期管理者（スーパーユーザー）であるかを判定する。
    """
    return getattr(user, "username", "") == "admin" and getattr(user, "role", "user") == "admin"


async def user_permissions(db: AsyncSession, user: User) -> Set[str]:
    """ユーザーの実効 permission key 集合を返す (ロール由来 + グループ由来 + 個別権限の合成)。

    合成ルール:
      ・User.role == "admin" は全 permission を返す (fail-safe な包含)。
      ・それ以外はロール由来集合 + グループ由来集合 (GroupRole) に
        個別権限 (ユーザー個別 / グループ個別) を適用する。
        - deny (グローバル、かつスコープ一致) は集合から除去。
        - allow (グローバル、かつスコープ一致) は集合へ追加。
      優先順位: disabled > admin > ユーザー個別 (deny > allow) >
      グループ個別 (deny > allow) > ロール由来 > グループロール由来 > 拒否。
      ・サーバー依存キーに対するサーバー限定 grant は「サーバー ID が確定しない
        この集合」には反映しない (user_has_server_permission で評価する)。
    """
    if not getattr(user, "is_active", True):
        # 優先順位 1: disabled ユーザーは最優先で何も持たない (fail-safe)。
        return set()
    if getattr(user, "role", "user") == "admin":
        # 優先順位 2: 全 permission を返す (未登録キーは fail-safe で拒否のまま)。
        rows = (await db.execute(select(Permission.key))).all()
        return {r[0] for r in rows}
    # 優先順位 7 / 8: ロール由来 + グループロール由来。
    keys = await role_permission_keys(db, user)
    keys |= await group_permission_keys(db, user)
    grants = await list_active_grants(db, user)
    user_allow_keys: Set[str] = set()
    for g in grants:
        key = g["permission_key"]
        # サーバー依存キーのサーバー限定 grant はこの集合では評価しない
        if g["server_id"] is not None and is_server_scoped_permission(key):
            continue
        if g["effect"] == "deny":
            keys.discard(key)  # 優先順位 3: ユーザー個別 deny (グローバル)
        else:
            user_allow_keys.add(key)
    keys |= user_allow_keys  # 優先順位 4: ユーザー個別 allow
    group_grants = await list_active_group_grants(db, user)
    for gg in group_grants:
        key = gg["permission_key"]
        if gg["server_id"] is not None and is_server_scoped_permission(key):
            continue
        if gg["effect"] == "deny":
            # 優先順位 5: グループ個別 deny はユーザー個別 allow を上書きしない。
            if key not in user_allow_keys:
                keys.discard(key)
        else:
            keys.add(key)  # 優先順位 6: グループ個別 allow
    return keys


async def user_has_permission(db: AsyncSession, user: User, key: str) -> bool:
    """user が permission key を持つか。未登録キーは常に False。

    判定順序 (サーバー非依存キー用):
      1. disabled ユーザーは最優先で拒否。
      2. User.role == "admin" は全許可 (既存の admin 特権 / require_admin 相当)。
      3. ユーザー個別 deny (グローバル) → 拒否 (最優先)。
      4. ユーザー個別 allow (グローバル) → 許可。
      5. グループ個別 deny (グローバル) → 拒否
         (ユーザー個別 allow より弱く、ロール由来より強い)。
      6. グループ個別 allow (グローバル) → 許可。
      7. ユーザー直結ロール由来 → 許可。
      8. グループに付与されたロール由来 → 許可。
      9. いずれにも該当しなければ拒否 (fail-safe)。
      ※ サーバー限定 grant はここでは評価しない。サーバー依存キーは
        require_server_permission → user_has_server_permission で評価される。
    """
    if not key:
        return False
    if not getattr(user, "is_active", True):
        return False  # EN: Deny disabled users first (fail-safe). JA: 無効ユーザーは最優先で拒否する。
    if _is_superuser_admin(user):
        return True  # 初期 admin は全ての権限を無条件に持つ
        # (未登録キーを含め一切拒否しない唯一の例外)
    if getattr(user, "role", "user") == "admin":
        return True  # 既存の admin 特権 (require_admin 相当) を維持
    # EN: Evaluate global user grants with explicit deny overriding allow.
    # JA: 個別権限 (グローバル grant のみ) を deny 優先 → allow の順で評価する。
    grants = await list_active_grants(db, user)
    for g in grants:
        if g["permission_key"] == key and g["server_id"] is None:
            if g["effect"] == "deny":
                return False
    # ユーザー個別 allow (グローバル) をグループ個別 deny より先に評価する。
    # 優先順位: ユーザー個別 deny > ユーザー個別 allow > グループ個別 deny >
    # グループ個別 allow > ユーザー直結ロール > グループロール由来 > 拒否。
    if any(g["permission_key"] == key and g["server_id"] is None and g["effect"] == "allow" for g in grants):
        return True
    # EN: Evaluate group-level grants (precedence between user allow and role grants).
    # JA: グループ個別権限を評価する (ユーザー個別 allow より弱く、ロール由来より強い)。
    group_grants = await list_active_group_grants(db, user)
    for gg in group_grants:
        if gg["permission_key"] == key and gg["server_id"] is None:
            if gg["effect"] == "deny":
                return False
    # EN: Group-level allow grant match. JA: グループ個別 allow の判定。
    if any(gg["permission_key"] == key and gg["server_id"] is None and gg["effect"] == "allow" for gg in group_grants):
        return True
    role_allowed = await _role_has_permission_key(db, user, key)
    if role_allowed:
        return True
    # EN: Role assignments inherited via group membership. JA: グループに付与されたロール由来の権限判定。
    if await _group_role_has_permission_key(db, user, key):
        return True
    return False


async def _role_has_permission_key(db: AsyncSession, user: User, key: str) -> bool:
    """EN: Check whether the user holds the permission key via role assignments alone.

    JA: ロール由来のみで permission key を持つか (個別権限は含まない)。
    """
    stmt = (
        select(func.count())
        .select_from(RolePermission)
        .join(UserRole, UserRole.role_id == RolePermission.role_id)
        .join(Permission, Permission.id == RolePermission.permission_id)
        .where(UserRole.user_id == user.id, Permission.key == key)
    )
    return int((await db.execute(stmt)).scalar_one()) > 0


async def _group_role_has_permission_key(db: AsyncSession, user: User, key: str) -> bool:
    """EN: Check whether the user inherits the permission key through group-assigned roles.

    JA: グループに付与されたロール由来で permission key を持つか。

    ユーザーが所属するグループに付与されたロール (GroupRole) のいずれかが
    対象 permission key を許可していれば True。
    """
    stmt = (
        select(func.count())
        .select_from(GroupMember)
        .join(GroupRole, GroupRole.group_id == GroupMember.group_id)
        .join(RolePermission, RolePermission.role_id == GroupRole.role_id)
        .join(Permission, Permission.id == RolePermission.permission_id)
        .where(GroupMember.user_id == user.id, Permission.key == key)
    )
    return int((await db.execute(stmt)).scalar_one()) > 0


async def user_roles(db: AsyncSession, user: User) -> List[Role]:
    """
    EN: Return list of active Role entities assigned to specified user.
    JA: 指定されたユーザーに割り当てられている有効な Role エンティティ一覧を返す。
    """
    stmt = (
        select(Role)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(UserRole.user_id == user.id)
        .order_by(Role.name.asc())
    )
    return list((await db.execute(stmt)).scalars().all())


# ────────────────────────────────────────────────────────────
# ロール CRUD 補助
# ────────────────────────────────────────────────────────────
async def _get_role_by_name(db: AsyncSession, name: str) -> Optional[Role]:
    return (await db.execute(select(Role).where(Role.name == name))).scalar_one_or_none()


async def get_role_or_none(db: AsyncSession, role_id: str) -> Optional[Role]:
    return (await db.execute(select(Role).where(Role.id == role_id))).scalar_one_or_none()


async def list_roles_with_stats(db: AsyncSession) -> List[dict]:
    """
    EN: Return list of tuples containing Role, permission keys, and assigned user count.
    JA: ロール、権限キー一覧、および所属ユーザー数を含むタプルのリストを返す。
    """
    roles = (
        (
            await db.execute(
                select(Role)
                .options(selectinload(Role.permission_links).selectinload(RolePermission.permission))
                .order_by(Role.is_system_role.desc(), Role.name.asc())
            )
        )
        .scalars()
        .all()
    )

    # user_count を一括取得
    counts_rows = (await db.execute(select(UserRole.role_id, func.count(UserRole.id)).group_by(UserRole.role_id))).all()
    count_map = {rid: n for rid, n in counts_rows}

    result: List[dict] = []
    for r in roles:
        keys = sorted({link.permission.key for link in r.permission_links if link.permission})
        result.append(
            {
                "id": r.id,
                "name": r.name,
                "description": r.description,
                "is_system_role": r.is_system_role,
                "created_at": r.created_at,
                "updated_at": r.updated_at,
                "permissions": keys,
                "user_count": int(count_map.get(r.id, 0)),
            }
        )
    return result


async def role_to_dict(db: AsyncSession, role: Role) -> dict:
    keys_rows = (
        await db.execute(
            select(Permission.key)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .where(RolePermission.role_id == role.id)
            .order_by(Permission.key.asc())
        )
    ).all()
    user_count = int(
        (await db.execute(select(func.count()).select_from(UserRole).where(UserRole.role_id == role.id))).scalar_one()
    )
    return {
        "id": role.id,
        "name": role.name,
        "description": role.description,
        "is_system_role": role.is_system_role,
        "created_at": role.created_at,
        "updated_at": role.updated_at,
        "permissions": [r[0] for r in keys_rows],
        "user_count": user_count,
    }


async def validate_permission_keys(db: AsyncSession, keys: Iterable[str]) -> Optional[str]:
    """
    EN: Validate that all requested permission keys exist in permissions table.
    JA: 指定された全ての権限キーが permissions テーブルに存在することを検証する。
    """
    keys = list(keys or [])
    if not keys:
        return None
    rows = (await db.execute(select(Permission.key).where(Permission.key.in_(keys)))).all()
    existing = {r[0] for r in rows}
    missing = [k for k in keys if k not in existing]
    if missing:
        logger.warning("Unknown permission keys: %s", missing)
        return "roles.error_unknown_permission"
    return None


async def replace_role_permissions(db: AsyncSession, role: Role, keys: Iterable[str]) -> None:
    """
    EN: Replace permission assignments for role with specified set of permission keys.
    JA: ロールに紐付く権限の割り当てを指定されたキー集合で完全に置き換える。
    """
    # 既存リンクを全削除
    existing = (await db.execute(select(RolePermission).where(RolePermission.role_id == role.id))).scalars().all()
    for link in existing:
        await db.delete(link)
    # 新規追加
    keys = list(dict.fromkeys(keys or []))  # 重複排除しつつ順序維持
    if keys:
        perms = (await db.execute(select(Permission).where(Permission.key.in_(keys)))).scalars().all()
        for p in perms:
            db.add(RolePermission(role_id=role.id, permission_id=p.id))


async def is_last_system_admin_role_assignment(db: AsyncSession, user: User) -> bool:
    """
    EN: Determine whether user is the sole remaining assignee of the system admin role.
    JA: ユーザーがシステム admin ロール保持者の最後の1人であるかを判定する。
    """
    admin_role = await _get_role_by_name(db, SYSTEM_ROLE_ADMIN)
    if admin_role is None:
        return False
    # 対象ユーザーが admin ロール保持者でないなら「最後」判定は不要
    has = (
        await db.execute(
            select(UserRole).where(
                UserRole.user_id == user.id,
                UserRole.role_id == admin_role.id,
            )
        )
    ).scalar_one_or_none()
    if has is None:
        return False
    count = int(
        (
            await db.execute(select(func.count()).select_from(UserRole).where(UserRole.role_id == admin_role.id))
        ).scalar_one()
    )
    return count <= 1


# ────────────────────────────────────────────────────────────
# サーバー単位アクセス制御 (ロール単位の「アクセス可能なサーバー」)
# ────────────────────────────────────────────────────────────
SERVER_SCOPE_ALL = "*"


async def role_allowed_server_ids(db: AsyncSession, user: User) -> Optional[Set[str]]:
    """
    EN: Return union of server scopes across assigned roles (None represents all servers).
    JA: 所属ロール群が持つサーバースコープの和集合を返す（None は全サーバー許可を表す）。
    """
    links = (
        (
            await db.execute(
                select(RoleServerScope)
                .join(UserRole, UserRole.role_id == RoleServerScope.role_id)
                .where(UserRole.user_id == user.id)
            )
        )
        .scalars()
        .all()
    )
    if any(l.allow_all for l in links):  # noqa: E741
        return None
    return {l.server_id for l in links if l.server_id}  # noqa: E741


async def group_allowed_server_ids(db: AsyncSession, user: User) -> Optional[Set[str]]:
    """
    EN: Return union of server scopes across user groups (None represents all servers).
    JA: 所属グループ経由で付与されたサーバースコープの和集合を返す（None は全サーバー許可）。
    """
    links = (
        (
            await db.execute(
                select(RoleServerScope)
                .join(GroupRole, GroupRole.role_id == RoleServerScope.role_id)
                .join(GroupMember, GroupMember.group_id == GroupRole.group_id)
                .where(GroupMember.user_id == user.id)
            )
        )
        .scalars()
        .all()
    )
    if any(l.allow_all for l in links):  # noqa: E741
        return None
    return {l.server_id for l in links if l.server_id}  # noqa: E741


def _merge_server_scopes(
    a: Optional[Set[str]],
    b: Optional[Set[str]],
) -> Optional[Set[str]]:
    """
    EN: Compute union of two server scope sets where None represents unrestricted access.
    JA: 2つのサーバースコープ集合の和集合を算出する（None は無制限アクセスを表す）。
    """
    if a is None or b is None:
        return None
    return a | b


async def allowed_server_ids(db: AsyncSession, user: User) -> Optional[Set[str]]:
    """
    EN: Return resolved set of server IDs accessible to user across all roles and groups.
    JA: ロールおよびグループを横断してユーザーがアクセス可能なサーバーID集合を返す。
    """
    if getattr(user, "role", "user") == "admin":
        return None
    role_scope = await role_allowed_server_ids(db, user)
    group_scope = await group_allowed_server_ids(db, user)
    return _merge_server_scopes(role_scope, group_scope)


def server_scope_allows(allowed: Optional[Set[str]], server_id: str) -> bool:
    """
    EN: Check whether evaluated server scope permits access to specified server ID.
    JA: 評価済みサーバースコープが指定されたサーバーIDへのアクセスを許可するか判定する。
    """
    return allowed is None or server_id in allowed


async def user_has_server_permission(
    db: AsyncSession,
    user: User,
    key: str,
    server_id: str,
) -> bool:
    """EN: Evaluate server-scoped permissions per `(role, server)` scope.

    JA: サーバー依存 permission を「ロール × サーバー」単位で評価する。

    ユーザーに付与されたロールのうち、
      ・対象 permission key を許可しており、かつ
      ・そのロールの「アクセス可能なサーバー」(RoleServerScope) が
        対象 server_id を含む (allow_all または個別列挙)
    ものが 1 つ以上存在する場合のみ True を返す。

    権限を優先順位 (1 → 10) どおりに合成する:
      1. disabled ユーザーは最優先で拒否 (fail-safe)。
      2. User.role == "admin" は全許可 (既存挙動の維持)。
      3. ユーザー個別 deny (グローバル / サーバー限定) → 拒否 (最優先)。
      4. ユーザー個別 allow (グローバル / サーバー限定) → 許可。
      5. グループ個別 deny (グローバル / サーバー限定) → 拒否
         (ユーザー個別 allow より弱く、ロール由来より強い)。
      6. グループ個別 allow (グローバル / サーバー限定) → 許可。
      7. ユーザー直結ロール由来 (ロール × サーバースコープ) → 許可。
      8. グループに付与されたロール由来 (ロール × サーバースコープ) → 許可。
      9. サーバー限定 allow のみ → 許可 (allow_server_ids 付き)。
      10. いずれにも該当しなければ拒否 (fail-safe)。

    これにより、同一ユーザーでも「サーバー1では起動できるがサーバー2では
    起動できない」といった制御がロール単位でもユーザー個別でも実現できる。
    サーバー非依存の権限は user_has_permission() を使用すること。
    未登録キー / server_id 未指定は常に False (fail-safe)。
    """
    if not key or not server_id:
        return False
    if not getattr(user, "is_active", True):
        return False  # EN: Deny disabled users first (fail-safe). JA: 無効ユーザーは最優先で拒否する。
    if _is_superuser_admin(user):
        return True  # 初期 admin は全ての権限を無条件に持つ
    if getattr(user, "role", "user") == "admin":
        return True  # 既存の admin 特権 (require_admin 相当) を維持
    # EN: Individual grants matching the target server (server-specific takes precedence over global).
    # JA: 対象サーバーに一致する個別権限 (サーバー限定優先 → グローバル)。
    grants = await list_active_grants(db, user)
    matched = [g for g in grants if g["permission_key"] == key]

    # 優先順位 3: ユーザー個別 deny (グローバル / サーバー限定) は一切の allow より優先。
    for g in matched:
        if g["effect"] == "deny" and (g["server_id"] == server_id or g["server_id"] is None):
            return False

    # 優先順位 4: ユーザー個別 allow (サーバー限定 → グローバル)。
    # EN: Evaluate before group-level deny so explicit per-user allow overrides group-level deny (Priority 4 > 5).
    # JA: 優先順位 4 としてグループ個別 deny より先に評価し、ユーザー個別 allow をグループ個別 deny より優先する。
    if any(g["effect"] == "allow" and g["server_id"] == server_id for g in matched):
        return True
    if any(g["effect"] == "allow" and g["server_id"] is None for g in matched):
        return True

    # 優先順位 5: グループ個別 deny (ユーザー個別 allow より弱く、ロール由来より強い)。
    group_grants = await list_active_group_grants(db, user)
    matched_g = [g for g in group_grants if g["permission_key"] == key]
    for g in matched_g:
        if g["effect"] == "deny" and (g["server_id"] == server_id or g["server_id"] is None):
            return False

    # 優先順位 6: グループ個別 allow (サーバー限定 → グローバル)。
    if any(g["effect"] == "allow" and g["server_id"] == server_id for g in matched_g):
        return True
    if any(g["effect"] == "allow" and g["server_id"] is None for g in matched_g):
        return True
    stmt = (
        select(func.count())
        .select_from(UserRole)
        .join(RolePermission, RolePermission.role_id == UserRole.role_id)
        .join(Permission, Permission.id == RolePermission.permission_id)
        .join(RoleServerScope, RoleServerScope.role_id == UserRole.role_id)
        .where(
            UserRole.user_id == user.id,
            Permission.key == key,
            or_(
                RoleServerScope.allow_all.is_(True),
                RoleServerScope.server_id == server_id,
            ),
        )
    )
    if int((await db.execute(stmt)).scalar_one()) > 0:
        return True
    # EN: Evaluate group-assigned roles intersected with server scope.
    # JA: グループに付与されたロール × サーバースコープを評価する。
    stmt_g = (
        select(func.count())
        .select_from(GroupMember)
        .join(GroupRole, GroupRole.group_id == GroupMember.group_id)
        .join(RolePermission, RolePermission.role_id == GroupRole.role_id)
        .join(Permission, Permission.id == RolePermission.permission_id)
        .join(RoleServerScope, RoleServerScope.role_id == GroupRole.role_id)
        .where(
            GroupMember.user_id == user.id,
            Permission.key == key,
            or_(
                RoleServerScope.allow_all.is_(True),
                RoleServerScope.server_id == server_id,
            ),
        )
    )
    return int((await db.execute(stmt_g)).scalar_one()) > 0


@dataclass(frozen=True)
class PermissionSnapshot:
    """
    EN: Permissions of one user loaded in bulk, for checks that compare many keys across many servers.
        The precedence matches user_has_permission and user_has_server_permission.
    JA: 多数のキーとサーバーをまとめて比較するために一括で読み込んだ、1 ユーザー分の権限。
        優先順位は user_has_permission および user_has_server_permission と同じ。
    """

    is_active: bool
    is_admin: bool
    user_grants: Tuple[Tuple[str, str, Optional[str]], ...]
    group_grants: Tuple[Tuple[str, str, Optional[str]], ...]
    # EN: role ID -> permission keys, and role ID -> server IDs where None means every server.
    # JA: ロール ID ごとの権限キーと、ロール ID ごとのサーバー ID（None は全サーバー）。
    role_keys: Dict[str, Set[str]]
    role_servers: Dict[str, Optional[Set[str]]]

    def _granted(self, key: str, server_id: Optional[str]) -> Optional[bool]:
        for grants in (self.user_grants, self.group_grants):
            effects = {effect for k, effect, sid in grants if k == key and sid in (None, server_id)}
            if "deny" in effects:
                return False
            if "allow" in effects:
                return True
        return None

    def has(self, key: str) -> bool:
        """
        EN: Evaluate a key without a server, as user_has_permission does.
        JA: user_has_permission と同様に、サーバーを指定せずキーを評価する。
        """
        if not self.is_active:
            return False
        if self.is_admin:
            return True
        granted = self._granted(key, None)
        return granted if granted is not None else any(key in keys for keys in self.role_keys.values())

    def has_on_server(self, key: str, server_id: Optional[str]) -> bool:
        """
        EN: Evaluate a server-scoped key. None stands for a server no rule names, such as one created later.
        JA: サーバー依存キーを評価する。None は、後から作成されるサーバーなど個別指定のないサーバーを表す。
        """
        if not self.is_active:
            return False
        if self.is_admin:
            return True
        granted = self._granted(key, server_id)
        if granted is not None:
            return granted
        for role_id, keys in self.role_keys.items():
            servers = self.role_servers.get(role_id, set())
            if key in keys and (servers is None or (server_id is not None and server_id in servers)):
                return True
        return False

    def candidate_keys(self) -> Set[str]:
        """
        EN: Return every key the user might hold through grants or roles.
        JA: 個別権限またはロールによってユーザーが保持し得る全キーを返す。
        """
        keys = {k for k, effect, _sid in (*self.user_grants, *self.group_grants) if effect == "allow"}
        return keys.union(*self.role_keys.values()) if self.role_keys else keys


async def load_permission_snapshot(db: AsyncSession, user: User) -> PermissionSnapshot:
    """
    EN: Load grants, roles, and role server scopes of a user with a fixed number of queries.
    JA: ユーザーの個別権限・ロール・ロールのサーバースコープを、一定数のクエリで読み込む。
    """
    role_ids = set((await db.execute(select(UserRole.role_id).where(UserRole.user_id == user.id))).scalars().all())
    role_ids |= set(
        (
            await db.execute(
                select(GroupRole.role_id)
                .join(GroupMember, GroupMember.group_id == GroupRole.group_id)
                .where(GroupMember.user_id == user.id)
            )
        )
        .scalars()
        .all()
    )
    role_keys: Dict[str, Set[str]] = {rid: set() for rid in role_ids}
    role_servers: Dict[str, Optional[Set[str]]] = {rid: set() for rid in role_ids}
    if role_ids:
        key_rows = await db.execute(
            select(RolePermission.role_id, Permission.key)
            .join(Permission, Permission.id == RolePermission.permission_id)
            .where(RolePermission.role_id.in_(role_ids))
        )
        for rid, key in key_rows.all():
            role_keys[rid].add(key)
        scope_rows = await db.execute(select(RoleServerScope).where(RoleServerScope.role_id.in_(role_ids)))
        for link in scope_rows.scalars().all():
            current = role_servers[link.role_id]
            if link.allow_all:
                role_servers[link.role_id] = None
            elif current is not None and link.server_id:
                current.add(link.server_id)

    def _compact(grants: List[Dict[str, Any]]) -> Tuple[Tuple[str, str, Optional[str]], ...]:
        return tuple((g["permission_key"], g["effect"], g["server_id"]) for g in grants)

    return PermissionSnapshot(
        is_active=bool(getattr(user, "is_active", True)),
        is_admin=getattr(user, "role", "user") == "admin",
        user_grants=_compact(await list_active_grants(db, user)),
        group_grants=_compact(await list_active_group_grants(db, user)),
        role_keys=role_keys,
        role_servers=role_servers,
    )


async def snapshot_holds_keys(
    db: AsyncSession,
    snapshot: PermissionSnapshot,
    keys: Iterable[str],
    servers: Optional[Set[str]],
) -> bool:
    """
    EN: Check that every key is held on every listed server, where None means all current and future servers.
    JA: 全キーを指定サーバーすべてで保持しているかを確認する。None は現在および将来の全サーバーを表す。
    """
    if servers is None:
        known = set((await db.execute(select(MinecraftServer.id))).scalars().all())
        targets: List[Optional[str]] = [None, *known]
    else:
        targets = list(servers)
    for key in keys:
        if is_server_scoped_permission(key) and targets:
            if not all(snapshot.has_on_server(key, sid) for sid in targets):
                return False
        elif not snapshot.has(key):
            return False
    return True


async def holds_all_permissions_of(db: AsyncSession, actor: User, target: User) -> bool:
    """
    EN: Check that actor already holds everything target can do, so taking over the account gains nothing.
    JA: 対象アカウントを乗っ取っても権限が増えないよう、対象の全権限を実行者が保持しているかを確認する。
    """
    actor_perms = await load_permission_snapshot(db, actor)
    if actor_perms.is_admin and actor_perms.is_active:
        return True
    target_perms = await load_permission_snapshot(db, target)
    # EN: Judge a disabled target by what it regains when enabled again.
    # JA: 無効化中の対象は、再有効化されたときに戻る権限で判定する。
    target_perms = replace(target_perms, is_active=True)
    if target_perms.is_admin:
        return False
    servers: List[Optional[str]] = [None, *(await db.execute(select(MinecraftServer.id))).scalars().all()]
    for key in target_perms.candidate_keys():
        if is_server_scoped_permission(key):
            if any(target_perms.has_on_server(key, s) and not actor_perms.has_on_server(key, s) for s in servers):
                return False
        elif target_perms.has(key) and not actor_perms.has(key):
            return False
    return True


async def role_server_scope_dict(db: AsyncSession, role: Role) -> dict:
    links = (await db.execute(select(RoleServerScope).where(RoleServerScope.role_id == role.id))).scalars().all()
    allow_all = any(l.allow_all for l in links)  # noqa: E741
    return {
        "role_id": role.id,
        "allow_all": allow_all,
        "server_ids": sorted({l.server_id for l in links if l.server_id}),  # noqa: E741
    }


async def set_role_server_scope(
    db: AsyncSession,
    role: Role,
    allow_all: bool,
    server_ids: Iterable[str],
) -> None:
    """
    EN: Replace allowed server scopes for role idempotently with given server IDs.
    JA: 指定されたサーバーIDリストでロールのサーバースコープを冪等に置き換える。
    """
    existing = (await db.execute(select(RoleServerScope).where(RoleServerScope.role_id == role.id))).scalars().all()
    for link in existing:
        await db.delete(link)
    await db.flush()
    if allow_all:
        db.add(RoleServerScope(role_id=role.id, server_id=None, allow_all=True))
    else:
        for sid in dict.fromkeys(server_ids or []):
            db.add(RoleServerScope(role_id=role.id, server_id=sid, allow_all=False))


async def seed_role_server_scopes(db: AsyncSession) -> None:
    """
    EN: Initialize server scope mappings for built-in system roles idempotently.
    JA: 組み込みシステムロールのサーバースコープマッピングを冪等に初期化する。
    """
    for name in (SYSTEM_ROLE_ADMIN, SYSTEM_ROLE_USER):
        role = await _get_role_by_name(db, name)
        if role is None:
            continue
        existing = (
            await db.execute(
                select(func.count()).select_from(RoleServerScope).where(RoleServerScope.role_id == role.id)
            )
        ).scalar_one()
        if int(existing) == 0:
            db.add(RoleServerScope(role_id=role.id, server_id=None, allow_all=True))
            await db.commit()
            logger.info("Initialized server scope (allow_all) for system role: %s", name)


async def seed_server_permissions(db: AsyncSession) -> None:
    """
    EN: Seed server lifecycle permissions and grant them to system admin role idempotently.
    JA: サーバーライフサイクル権限をシード投入し、システム admin ロールへ冪等に付与する。
    """
    await seed_initial_permissions(db)
    admin_role = await _get_role_by_name(db, SYSTEM_ROLE_ADMIN)
    if admin_role is None:
        return
    server_perms = (await db.execute(select(Permission).where(Permission.key.like("server.%")))).scalars().all()
    existing_links = (
        (await db.execute(select(RolePermission).where(RolePermission.role_id == admin_role.id))).scalars().all()
    )
    linked = {l.permission_id for l in existing_links}  # noqa: E741
    added = 0
    for p in server_perms:
        if p.id not in linked:
            db.add(RolePermission(role_id=admin_role.id, permission_id=p.id))
            added += 1
    if added:
        await db.commit()
        logger.info("Granted %d server permissions to system 'admin' role", added)


async def seed_feature_permissions(db: AsyncSession) -> None:
    """
    EN: Seed feature and menu navigation permissions and grant them to admin role idempotently.
    JA: 機能単位およびメニュー遷移権限をシード投入し、admin ロールへ冪等に付与する。
    """
    await seed_initial_permissions(db)
    admin_role = await _get_role_by_name(db, SYSTEM_ROLE_ADMIN)
    if admin_role is None:
        return
    conditions = [Permission.key.like(f"{prefix}%") for prefix in FEATURE_PERMISSION_PREFIXES]
    feature_perms = (await db.execute(select(Permission).where(or_(*conditions)))).scalars().all()
    existing_links = (
        (await db.execute(select(RolePermission).where(RolePermission.role_id == admin_role.id))).scalars().all()
    )
    linked = {l.permission_id for l in existing_links}  # noqa: E741
    added = 0
    for p in feature_perms:
        if p.id not in linked:
            db.add(RolePermission(role_id=admin_role.id, permission_id=p.id))
            added += 1
    if added:
        await db.commit()
        logger.info("Granted %d feature permissions to system 'admin' role", added)


# ────────────────────────────────────────────────────────────
# EN: Per-user explicit permission grants (`UserPermissionGrant`).
# JA: ユーザー単位個別権限 (`UserPermissionGrant`)
# ────────────────────────────────────────────────────────────
# ロールでは表現できない例外対応として、ユーザーへ permission key を
# 直接 allow / deny する。評価ロジックは user_has_permission /
# user_has_server_permission / user_permissions に組み込み済み。
GRANT_EFFECT_ALLOW = "allow"
GRANT_EFFECT_DENY = "deny"


def _as_utc(dt: Optional[datetime]) -> Optional[datetime]:
    """SQLite は naive datetime を返すことがあるため UTC 付きに正規化する。"""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _is_grant_active(grant: UserPermissionGrant, now: Optional[datetime] = None) -> bool:
    """
    EN: Check whether permission grant is active considering expiration flag and timestamp.
    JA: 論理失効フラグおよび有効期限を考慮し、個別権限付与が現在有効であるか判定する（期限切れは無効）。
    """
    if bool(getattr(grant, "is_expired", False)):
        return False
    expires = _as_utc(grant.expires_at)
    if expires is None:
        return True  # 無期限
    return expires > (now or datetime.now(timezone.utc))


async def list_active_grants(db: AsyncSession, user: User) -> List[Dict[str, Any]]:
    """
    EN: Return lightweight list of currently active direct grants for permission checks.
    JA: 権限判定用に、現在有効なユーザー直接付与の個別権限リストを返す。
    """
    rows = (
        await db.execute(
            select(UserPermissionGrant, Permission.key)
            .join(Permission, Permission.id == UserPermissionGrant.permission_id)
            .where(UserPermissionGrant.user_id == user.id)
        )
    ).all()
    now = datetime.now(timezone.utc)
    result: List[Dict[str, Any]] = []
    for grant, key in rows:
        if not _is_grant_active(grant, now):
            continue
        result.append(
            {
                "permission_key": key,
                "effect": grant.effect,
                "server_id": grant.server_id,
                "expires_at": grant.expires_at,
            }
        )
    return result


async def list_active_group_grants(db: AsyncSession, user: User) -> List[Dict[str, Any]]:
    """
    EN: Return list of currently active permission grants inherited from user groups.
    JA: ユーザーが所属するグループ由来の現在有効な個別権限一覧を返す。
    """
    member_group_ids = select(GroupMember.group_id).where(GroupMember.user_id == user.id)
    rows = (
        await db.execute(
            select(GroupPermissionGrant, Permission.key)
            .join(Permission, Permission.id == GroupPermissionGrant.permission_id)
            .where(GroupPermissionGrant.group_id.in_(member_group_ids))
        )
    ).all()
    now = datetime.now(timezone.utc)
    result: List[Dict[str, Any]] = []
    for grant, key in rows:
        if not _is_grant_active(grant, now):
            continue
        result.append(
            {
                # group_id を同梱 (routers/auth.py /me が参照する)
                "group_id": grant.group_id,
                "permission_key": key,
                "effect": grant.effect,
                "server_id": grant.server_id,
                "expires_at": grant.expires_at,
            }
        )
    return result


async def list_user_grants(db: AsyncSession, user: User) -> List[Dict[str, Any]]:
    """
    EN: Return comprehensive list of user permission grants including expired grants for admin UI.
    JA: 管理 UI 向けに、期限切れを含むユーザーの個別権限付与一覧を返す。
    """
    from models import MinecraftServer  # 局所 import (循環回避)

    rows = (
        await db.execute(
            select(UserPermissionGrant, Permission.key, MinecraftServer.name)
            .join(Permission, Permission.id == UserPermissionGrant.permission_id)
            .outerjoin(MinecraftServer, MinecraftServer.id == UserPermissionGrant.server_id)
            .where(UserPermissionGrant.user_id == user.id)
            .order_by(Permission.key.asc())
        )
    ).all()
    now = datetime.now(timezone.utc)
    return [
        {
            "id": g.id,
            "user_id": g.user_id,
            "permission_key": key,
            "effect": g.effect,
            "server_id": g.server_id,
            "server_name": sname,
            "expires_at": g.expires_at,
            "reason": g.reason or "",
            "is_active": _is_grant_active(g, now),
            "is_expired": bool(getattr(g, "is_expired", False)),
            "expired_at": getattr(g, "expired_at", None),
            "created_at": g.created_at,
            "updated_at": g.updated_at,
        }
        for g, key, sname in rows
    ]


async def get_user_grant_or_none(
    db: AsyncSession,
    user: User,
    grant_id: str,
) -> Optional[UserPermissionGrant]:
    return (
        await db.execute(
            select(UserPermissionGrant).where(
                UserPermissionGrant.id == grant_id,
                UserPermissionGrant.user_id == user.id,
            )
        )
    ).scalar_one_or_none()


async def upsert_user_grant(
    db: AsyncSession,
    user: User,
    permission: Permission,
    effect: str,
    server_id: Optional[str],
    expires_at: Optional[datetime],
    reason: str,
) -> UserPermissionGrant:
    """
    EN: Create or update direct user permission grant idempotently.
    JA: ユーザーの個別権限付与（allow/deny）を冪等に作成または更新する。
    """
    stmt = select(UserPermissionGrant).where(
        UserPermissionGrant.user_id == user.id,
        UserPermissionGrant.permission_id == permission.id,
    )
    if server_id is None:
        stmt = stmt.where(UserPermissionGrant.server_id.is_(None))
    else:
        stmt = stmt.where(UserPermissionGrant.server_id == server_id)
    grant = (await db.execute(stmt)).scalar_one_or_none()
    if grant is None:
        grant = UserPermissionGrant(
            user_id=user.id,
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
        # EN: Reset soft-expiration state cleanly when re-granting a previously expired entry.
        # JA: 失効済みレコードを再付与した際は論理失効フラグ・通知済時刻をリセットする。
        grant.is_expired = False
        grant.expired_at = None
        grant.notified_expiry_at = None
    await db.flush()
    return grant


async def user_effective_permissions(db: AsyncSession, user: User) -> List[Dict[str, Any]]:
    """
    EN: Resolve complete effective permission list combining role, group, and direct grants.
    JA: ロール、グループ、および直接付与を合成した完全な実効権限一覧を解決する。
    """
    all_perms = (await db.execute(select(Permission).order_by(Permission.key.asc()))).scalars().all()
    is_admin = getattr(user, "role", "user") == "admin"
    # 初期 admin (スーパーユーザー) は実効権限一覧でも
    # 全て allowed=True (source=admin) として表示する。
    is_super = _is_superuser_admin(user)
    is_active = getattr(user, "is_active", True)
    role_keys = await role_permission_keys(db, user)
    grants = await list_active_grants(db, user)
    # EN: Merge group-derived permissions (roles + grants) into effective permissions.
    # JA: グループ由来の権限 (ロール + 個別権限) を合成結果に加える。
    group_role_keys = await group_permission_keys(db, user)
    group_grants = await list_active_group_grants(db, user)

    entries: List[Dict[str, Any]] = []
    for p in all_perms:
        key = p.key
        scoped = is_server_scoped_permission(key)
        role_allowed = is_admin or (key in role_keys)
        group_role_allowed = is_admin or (key in group_role_keys)
        matched = [g for g in grants if g["permission_key"] == key]
        matched_g = [g for g in group_grants if g["permission_key"] == key]
        global_deny = any(g for g in matched if g["effect"] == "deny" and g["server_id"] is None)
        global_allow = any(g for g in matched if g["effect"] == "allow" and g["server_id"] is None)
        allow_sids = sorted({g["server_id"] for g in matched if g["effect"] == "allow" and g["server_id"] is not None})
        deny_sids = sorted({g["server_id"] for g in matched if g["effect"] == "deny" and g["server_id"] is not None})
        g_global_deny = any(g for g in matched_g if g["effect"] == "deny" and g["server_id"] is None)
        g_global_allow = any(g for g in matched_g if g["effect"] == "allow" and g["server_id"] is None)
        g_allow_sids = sorted(
            {g["server_id"] for g in matched_g if g["effect"] == "allow" and g["server_id"] is not None}
        )
        g_deny_sids = sorted(
            {g["server_id"] for g in matched_g if g["effect"] == "deny" and g["server_id"] is not None}
        )
        if not is_active:
            allowed, source = False, "disabled"
        elif is_super:
            # 初期 admin は全ての権限を無条件に持つ (表示も同様)。
            allowed, source = True, "admin"
        elif is_admin:
            allowed, source = True, "admin"
        elif global_deny:
            allowed, source = False, "grant_deny"
        elif global_allow:
            allowed, source = True, "grant_allow"
        elif g_global_deny:
            # グループ個別 deny はユーザー個別 allow より弱い (表示側も同順序に統一)
            allowed, source = False, "group_grant_deny"
        elif g_global_allow:
            allowed, source = True, "group_grant_allow"
        elif role_allowed:
            allowed, source = True, "role"
        elif group_role_allowed:
            allowed, source = True, "group_role"
        elif allow_sids:
            allowed, source = True, "grant_allow"
        elif g_allow_sids:
            allowed, source = True, "group_grant_allow"
        else:
            allowed, source = False, "none"
        entries.append(
            {
                "key": key,
                "description": p.description or "",
                "is_server_scoped": scoped,
                "allowed": allowed,
                "source": source,
                "role_allowed": role_allowed,
                "group_role_allowed": group_role_allowed,
                "grant": {
                    "global_effect": ("deny" if global_deny else ("allow" if global_allow else None)),
                    "allow_server_ids": allow_sids,
                    "deny_server_ids": deny_sids,
                }
                if matched
                else None,
                "group_grant": {
                    "global_effect": ("deny" if g_global_deny else ("allow" if g_global_allow else None)),
                    "allow_server_ids": g_allow_sids,
                    "deny_server_ids": g_deny_sids,
                }
                if matched_g
                else None,
            }
        )
    return entries


async def seed_metrics_read_compatibility(db: AsyncSession) -> None:
    """
    EN: Seed metrics read permission assignments onto existing scopes idempotently at startup.
    JA: 既存ロール・スコープ構成に対してメトリクス閲覧権限の割り当てを冪等にシード投入する。
    """
    await seed_initial_permissions(db)
    metrics_perm = (
        await db.execute(select(Permission).where(Permission.key == "server.metrics.read"))
    ).scalar_one_or_none()
    if metrics_perm is None:
        return
    source_perms = (
        (await db.execute(select(Permission).where(Permission.key.in_(("server.settings.read", "menu.metrics.read")))))
        .scalars()
        .all()
    )
    source_ids = {p.id for p in source_perms}
    if not source_ids:
        return
    role_ids = {
        row[0]
        for row in (
            await db.execute(select(RolePermission.role_id).where(RolePermission.permission_id.in_(source_ids)))
        ).all()
    }
    already = {
        row[0]
        for row in (
            await db.execute(select(RolePermission.role_id).where(RolePermission.permission_id == metrics_perm.id))
        ).all()
    }
    added = 0
    for role_id in role_ids - already:
        db.add(RolePermission(role_id=role_id, permission_id=metrics_perm.id))
        added += 1
    if added:
        await db.commit()
        logger.info("Backfilled server.metrics.read on %d role(s)", added)


async def seed_metrics_export_permissions_compatibility(db: AsyncSession) -> None:
    """
    EN: Ensure roles with telemetry read rights include telemetry export permissions idempotently.
    JA: テレメトリ閲覧権限を持つロールへエクスポート権限を冪等に付与する。
    """
    await seed_initial_permissions(db)
    export_perm = (
        await db.execute(select(Permission).where(Permission.key == "server.metrics.export"))
    ).scalar_one_or_none()
    if export_perm is None:
        return
    source_perms = (await db.execute(select(Permission).where(Permission.key == "server.metrics.read"))).scalars().all()
    source_ids = {p.id for p in source_perms}
    if not source_ids:
        return
    role_ids = {
        row[0]
        for row in (
            await db.execute(select(RolePermission.role_id).where(RolePermission.permission_id.in_(source_ids)))
        ).all()
    }
    already = {
        row[0]
        for row in (
            await db.execute(select(RolePermission.role_id).where(RolePermission.permission_id == export_perm.id))
        ).all()
    }
    added = 0
    for role_id in role_ids - already:
        db.add(RolePermission(role_id=role_id, permission_id=export_perm.id))
        added += 1
    if added:
        await db.commit()
        logger.info("Backfilled server.metrics.export on %d role(s)", added)


async def seed_alert_permissions_compatibility(db: AsyncSession) -> None:
    """
    EN: Ensure roles with telemetry read rights include alert read permissions idempotently.
    JA: テレメトリ閲覧権限を持つロールへアラート閲覧系権限を冪等に付与する。
    """
    await seed_initial_permissions(db)
    read_keys = ("menu.alerts.read", "alert.rule.read", "alert.incident.read")
    read_perms = (await db.execute(select(Permission).where(Permission.key.in_(read_keys)))).scalars().all()
    if not read_perms:
        return
    source_perms = (
        (await db.execute(select(Permission).where(Permission.key.in_(("server.metrics.read", "menu.metrics.read")))))
        .scalars()
        .all()
    )
    source_ids = {p.id for p in source_perms}
    if not source_ids:
        return
    role_ids = {
        row[0]
        for row in (
            await db.execute(select(RolePermission.role_id).where(RolePermission.permission_id.in_(source_ids)))
        ).all()
    }
    read_perm_ids = {p.id for p in read_perms}
    added = 0
    for role_id in role_ids:
        existing = {
            row[0]
            for row in (
                await db.execute(select(RolePermission.permission_id).where(RolePermission.role_id == role_id))
            ).all()
        }
        for pid in read_perm_ids - existing:
            db.add(RolePermission(role_id=role_id, permission_id=pid))
            added += 1
    if added:
        await db.commit()
        logger.info("Backfilled alert read permissions on %d grant(s)", added)
