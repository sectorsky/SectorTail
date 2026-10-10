"""ロール・権限管理サービス。

責務:
  - 初期 permission (INITIAL_PERMISSIONS) の DB シード投入。
  - システムロール ("admin" / "user") の初期作成 と、既存 admin ユーザーへの
    自動割り当て。
  - ユーザーに割り当てられたロールから permission key 集合を集計する。
  - 「未設定なら拒否」ポリシーで user_has_permission() を判定する。
  - ロール CRUD の共通バリデーション (システムロール保護 / 名前重複 / 権限キー
    存在チェック / 最後のシステム admin 保護)。
  - [今回改修] サーバー依存権限の「ロール × サーバー」単位評価
    (user_has_server_permission)。
  - [今回改修] ユーザー単位個別権限 (UserPermissionGrant) の合成。
    ロール由来 + 個別由来 (allow / deny) を合成して実効権限を計算する
    (user_effective_permission)。

権限判定の全体像 [今回改修]:
  is_superuser_admin(user) == True (自動作成される初期 admin) のときは
    permission key の登録有無に関わらず全ての権限を無条件で許可する
    (特別ユーザー。未登録キーさえも拒否しない唯一の例外)。
  is_admin(user)  == True (User.role == "admin") のときはショートカットで全許可。
    → 既存の require_admin 依存 API との後方互換を維持するため。
  優先順位ルール [今回追加]:
    1. disabled ユーザー (is_active == False) は最優先で全拒否。
       (認証段階で既に拒否されるが、判定関数単体でも fail-safe とする。)
    2. User.role == "admin" (基本区分) は全許可 (既存挙動の維持)。
    3. 個別権限 (UserPermissionGrant) の deny はあらゆる allow より優先。
       サーバー依存キーでは「対象サーバー限定 deny > グローバル deny」とし、
       グローバル deny は全サーバーに効く。
    4. 個別権限の allow はロール由来の allow と OR 合成される
       (ロールに無い権限を直接付与できる)。
    5. 上記のいずれでも許可されなければ拒否 (未設定なら拒否 / fail-safe)。
    ※ 個別権限は expires_at が未来のもの (または NULL = 無期限) のみ評価対象。
  サーバー非依存の権限 (menu.* / user.* / role.* など):
    従来通り、ユーザーに付与されたロールのいずれか 1 つでも許可していれば
    利用可能 (user_has_permission のロール間 OR 評価) + 個別権限の合成。
  サーバー依存の権限 (SERVER_SCOPED_PERMISSION_KEYS):
    ロールごとの「アクセス可能なサーバー」(RoleServerScope) を考慮し、
    「権限を許可し、かつ対象サーバーをスコープに含むロール」が 1 つ以上
    ある場合のみ許可する (user_has_server_permission) + 個別権限の合成。
  アクセス可能なサーバーはロール単位のみで管理する
    (ユーザー個別スコープ users.allowed_servers は廃止)。
  未登録キーはすべて拒否 (fail-safe)。
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

from models import (
    GroupMember,
    GroupPermissionGrant,
    GroupRole,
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
    # [今回追加: MFA 管理権限] MFA 関連権限は 2 権限に分離する。
    ("mfa.policy.change", "MFA 運用区分 (必須 / 任意 / 不要) の変更"),
    ("mfa.force_reset", "他ユーザーの MFA 強制解除"),
    # ロール
    ("role.read", "ロール情報の閲覧"),
    ("role.create", "ロールの新規作成"),
    ("role.update", "ロールの編集"),
    ("role.delete", "ロールの削除"),
    # [今回追加] サーバー / サーバーライフサイクル権限
    ("server.read", "サーバーの閲覧"),
    ("server.create", "サーバーの新規作成・インポート"),
    ("server.update", "サーバー設定の更新"),
    ("server.delete", "サーバーの削除"),
    ("server.lifecycle.read", "サーバー稼働状態の参照"),
    ("server.lifecycle.start", "サーバーの起動"),
    ("server.lifecycle.stop", "サーバーの停止"),
    ("server.lifecycle.restart", "サーバーの再起動"),
    ("server.lifecycle.force_stop", "サーバーの強制停止"),
    # [今回追加] サーバー機能単位の詳細権限 (console / file / backup / scheduler /
    # player / settings)。resource.action 形式を維持する。
    ("server.console.read", "コンソール (ログ) の閲覧"),
    ("server.console.write", "コンソールへのコマンド送信 / ログクリア"),
    ("server.file.read", "ファイルの閲覧 / ダウンロード"),
    ("server.file.write", "ファイルの作成 / 編集 / アップロード / 移動 / コピー / 圧縮 / 展開"),
    ("server.file.delete", "ファイルの削除"),
    ("server.backup.read", "バックアップ履歴の閲覧 / ダウンロード"),
    ("server.backup.create", "バックアップの実行 / プロファイル管理 / アップロード"),
    ("server.backup.delete", "バックアップ / プロファイルの削除"),
    ("server.backup.restore", "バックアップのリストア"),
    ("server.scheduler.read", "スケジューラの閲覧"),
    ("server.scheduler.write", "スケジューラの作成 / 編集 / 削除 / 有効切替"),
    ("server.scheduler.execute", "スケジューラの即時実行"),
    ("server.player.read", "プレイヤー情報 (オンライン / ホワイトリスト / BAN リスト) の閲覧"),
    ("server.player.kick", "プレイヤーのキック"),
    ("server.player.ban", "プレイヤーの BAN / BAN 解除"),
    ("server.player.op", "OP 権限の付与 / 剥奪"),
    ("server.player.whitelist", "ホワイトリストの編集"),
    ("server.settings.read", "サーバー設定の閲覧"),
    ("server.settings.write", "サーバー設定の変更"),
    # [今回追加: 監査 改修10] メトリクス閲覧を設定閲覧と分離するための専用権限。
    ("server.metrics.read", "サーバーのメトリクス (分析) 閲覧"),
    ("server.metrics.compare", "サーバーのメトリクス比較"),
    # [第5回追加: 監査 Phase4] エクスポート / 変更イベント / 保存済みビュー共有の権限。
    ("server.metrics.export", "サーバーのメトリクスのエクスポート (CSV/JSON)"),
    ("server.metrics.write", "メトリクス変更イベント (グラフマーカー) の登録"),
    ("metrics.view.share", "分析画面の保存済みビューの共有"),
    # [F-009] サーバー単位の Discord Bot 連携設定 / テスト送信権限。
    # 全体設定 (システムの Bot Token 等) は従来通り管理者専用とし、
    # サーバー個別の連携操作を委任ユーザーに開放するためのキー。
    ("server.discord.manage", "サーバー単位の Discord Bot 連携の設定 / テスト送信"),
    # [第4回追加: 監査 Phase2] アラート / インシデント運用の権限。
    # alert.action.execute はサーバー依存権限として「ロール × サーバー」単位で評価する
    # (SERVER_SCOPED_PERMISSION_KEYS にも登録済み)。
    ("menu.alerts.read", "アラート運用画面の表示"),
    ("alert.rule.read", "アラートルールの閲覧"),
    ("alert.rule.write", "アラートルールの作成 / 編集 / 有効化 / 無効化"),
    ("alert.incident.read", "アラートインシデント履歴の閲覧"),
    ("alert.incident.update", "アラートインシデントの状態更新 / コメント"),
    ("alert.action.execute", "アラートの承認済み自動対応の実行 (再起動を含む)"),
    ("alert.action.approve", "アラート自動対応の承認"),
    # [今回追加] メニュー (画面) 単位の表示権限。UI 非表示に加えて、
    # 対応 API でも require_permission / require_server_permission により拒否される。
    ("menu.dashboard.read", "ダッシュボード画面の表示"),
    ("menu.servers.read", "サーバー一覧画面の表示"),
    ("menu.metrics.read", "メトリクス (分析) 画面の表示"),
    ("menu.mods.read", "MOD / プラグイン画面の表示"),
    # [今回改修⑦] "menu.plugins.read" (プラグイン管理画面の表示) は
    # 対応する画面が存在しないため廃止。INITIAL_PERMISSIONS / 既定ロールから除外し、
    # 既存 DB からは seed_initial_permissions 内のクリーンアップで削除する
    # (RolePermission / UserPermissionGrant 上の参照もカスケードで除去)。
    ("menu.files.read", "ファイル管理画面 (全サーバー共通) の表示"),
    # [今回改修] "menu.transfer.read" (サーバー間転送画面の表示) は
    # サーバー間転送のファイル管理機能への統合 (画面廃止) に伴い廃止。
    # DEPRECATED_PERMISSION_KEYS で既存 DB からも削除される。
    ("menu.notifications.read", "通知センター画面の表示"),
    ("menu.audit.read", "監査ログ画面の表示"),
    ("menu.scheduler.read", "スケジューラ管理画面の表示"),
    ("menu.settings.read", "全体設定画面の表示"),
    ("menu.settings.write", "全体設定の変更"),
    # [今回追加: グループ管理] グループ機能の操作権限。
    # グループ由来権限の合成ロジックは services/permission_service.py に集約。
    ("group.read", "グループ情報の閲覧"),
    ("group.create", "グループの新規作成"),
    ("group.update", "グループの編集 (名称 / 説明)"),
    ("group.delete", "グループの削除"),
    ("group.manage_members", "グループメンバーの追加・削除"),
    ("group.grant", "グループへの個別権限付与"),
    # [今回追加: 委任管理] 中間管理者への限定委任。
    ("delegation.read", "委任ルールの閲覧"),
    ("delegation.create", "委任ルールの作成"),
    ("delegation.update", "委任ルールの編集"),
    ("delegation.delete", "委任ルールの削除"),
]

# [今回追加] 機能系 permission キーのプレフィックス一覧。
# システム admin ロールへの補充シード (seed_feature_permissions) で使用する。
FEATURE_PERMISSION_PREFIXES: Tuple[str, ...] = (
    "server.console.",
    "server.file.",
    "server.backup.",
    "server.scheduler.",
    "server.player.",
    "server.settings.",
    "menu.",
    # [今回追加] グループ管理 / 委任管理の権限キー。
    # seed_feature_permissions が不足分をシステム admin ロールへ補充付与するため、
    # 既存 DB をアップグレードしても admin の全権限が自動維持される。
    "group.",
    "delegation.",
    # [今回追加] MFA 管理権限 (mfa.policy.change / mfa.force_reset)。
    # seed_feature_permissions が不足分をシステム admin ロールへ補充付与する。
    "mfa.",
    # [第4回追加: 監査 Phase2] アラート運用権限 (alert.* / menu.alerts.read は
    # menu. プレフィックスで既にカバー済み)。
    "alert.",
)

# [今回追加] サーバー依存 permission key 一覧。
# これらのキーは「ロール × サーバー」単位で評価され、ロールごとの
# 「アクセス可能なサーバー」(RoleServerScope) の範囲内でのみ有効となる
# (user_has_server_permission)。それ以外のキー (menu.* / user.* / role.* /
# server.create 等) はサーバー非依存として従来通りロール間 OR で評価する。
# フロントエンド frontend/src/lib/permissions.ts の
# SERVER_SCOPED_PERMISSION_KEYS と 1:1 で対応させること。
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
        "server.scheduler.read",
        "server.scheduler.write",
        "server.scheduler.execute",
        "server.player.read",
        "server.player.kick",
        "server.player.ban",
        "server.player.op",
        "server.player.whitelist",
        "server.settings.read",
        "server.settings.write",
        "server.metrics.read",
        # [第5回追加: 監査 Phase4] サーバー単位評価の権限。
        "server.metrics.export",
        "server.metrics.write",
        # [F-009] サーバー依存権限として「ロール × サーバー」単位で評価する。
        # frontend/src/lib/permissions.ts の SERVER_SCOPED_PERMISSION_KEYS と 1:1 対応。
        "server.discord.manage",
        # [第4回追加: 監査 Phase2] 承認済み自動対応の実行は対象サーバー単位で評価する。
        "alert.action.execute",
    }
)


def is_server_scoped_permission(key: str) -> bool:
    """[今回追加] 指定 permission key がサーバー依存 (スコープ評価対象) か。"""
    return key in SERVER_SCOPED_PERMISSION_KEYS


# システムロール名 (定数化して他モジュールから参照)
SYSTEM_ROLE_ADMIN = "admin"
SYSTEM_ROLE_USER = "user"

# 既存の「一般ユーザー (role == 'user')」相当が最低限持つ permission。
# 「自分の情報を見られる程度」の閲覧権限のみを想定。
DEFAULT_USER_ROLE_PERMISSIONS: List[str] = [
    "user.read",
    "role.read",
    # [今回追加] 旧バージョンではログインユーザー全員がサーバー一覧と稼働状態を
    # 参照できたため、後方互換のため一般ロールの既定に read 系のみ付与する。
    # 起動/停止/削除などの操作権限は既定では付与しない (fail-safe)。
    "server.read",
    "server.lifecycle.read",
    # [今回追加] 後方互換: 旧バージョンではログインユーザー全員が各画面を
    # 閲覧できたため、メニュー表示権限 (read 系) のみ既定で付与する。
    # 各画面内の操作 (書き込み / 実行系) は別途明示的な付与が必要 (fail-safe)。
    "menu.dashboard.read",
    "menu.servers.read",
    "menu.metrics.read",
    "menu.mods.read",
    "menu.files.read",
    # [今回改修] menu.transfer.read は画面廃止に伴い既定ロールからも除外。
    "menu.notifications.read",
    "menu.scheduler.read",
]


# ────────────────────────────────────────────────────────────
# シード投入 (起動時)
# ────────────────────────────────────────────────────────────
# [今回改修⑦] 廃止された permission key。起動時シードで DB から削除する。
# (画面が存在しない「プラグイン管理画面の表示」など)
DEPRECATED_PERMISSION_KEYS: Tuple[str, ...] = (
    "menu.plugins.read",
    # [今回改修] サーバー間転送画面の廃止 (ファイル管理への統合) に伴う廃止キー。
    # 起動時シードで Permission / RolePermission / UserPermissionGrant から除去される。
    "menu.transfer.read",
)


async def seed_initial_permissions(db: AsyncSession) -> None:
    """INITIAL_PERMISSIONS を DB へ upsert する。既存キーは触らない。

    あわせて DEPRECATED_PERMISSION_KEYS に列挙した廃止キーを DB から削除する
    (ロール権限 / ユーザー個別権限からの参照は FK カスケードで除去される)。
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
    """システムロール "admin" / "user" を作成 (存在しなければ)。

    - admin: 全 permission を保持する。
    - user:  DEFAULT_USER_ROLE_PERMISSIONS のみ保持する。
    既存レコードの permission 割り当ては尊重し、上書きしない
    (運用者が権限を追加/削除した後にサーバー再起動しても壊れないため)。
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
    """[今回追加] ロール由来のみの permission key 集合を返す (個別権限は含まない)。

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
    """[今回追加] グループ由来のみの permission key 集合を返す (個別権限は含まない)。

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
    """[今回改修] 初期 admin (スーパーユーザー) 判定の局所ラッパー。

    user_service を import すると循環参照になるため、ここでは属性のみで判定する
    (user_service.SUPERUSER_USERNAME と同一値)。
    """
    return getattr(user, "username", "") == "admin" and getattr(user, "role", "user") == "admin"


async def user_permissions(db: AsyncSession, user: User) -> Set[str]:
    """ユーザーの実効 permission key 集合を返す (ロール由来 + グループ由来 + 個別権限の合成)。

    合成ルール [今回改修]:
      ・User.role == "admin" は従来通り「全 permission」を返す (fail-safe な包含)。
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

    [今回改修] 判定順序 (サーバー非依存キー用):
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
        return False  # [今回追加] disabled ユーザーは最優先拒否 (fail-safe)
    if _is_superuser_admin(user):
        return True  # [今回改修] 初期 admin は全ての権限を無条件に持つ
        # (未登録キーを含め一切拒否しない唯一の例外)
    if getattr(user, "role", "user") == "admin":
        return True  # 既存の admin 特権 (require_admin 相当) を維持
    # [今回追加] 個別権限: deny 優先 → allow 合成 (グローバル grant のみ)
    grants = await list_active_grants(db, user)
    for g in grants:
        if g["permission_key"] == key and g["server_id"] is None:
            if g["effect"] == "deny":
                return False
    # [改修⑦] ユーザー個別 allow (グローバル) をグループ個別 deny より先に評価する。
    # 優先順位: ユーザー個別 deny > ユーザー個別 allow > グループ個別 deny >
    # グループ個別 allow > ユーザー直結ロール > グループロール由来 > 拒否。
    if any(g["permission_key"] == key and g["server_id"] is None and g["effect"] == "allow" for g in grants):
        return True
    # [今回追加] グループ個別権限: ユーザー個別 allow より弱く、ロール由来より強い
    group_grants = await list_active_group_grants(db, user)
    for gg in group_grants:
        if gg["permission_key"] == key and gg["server_id"] is None:
            if gg["effect"] == "deny":
                return False
    # [今回追加] グループ個別 allow
    if any(gg["permission_key"] == key and gg["server_id"] is None and gg["effect"] == "allow" for gg in group_grants):
        return True
    role_allowed = await _role_has_permission_key(db, user, key)
    if role_allowed:
        return True
    # [今回追加] グループに付与されたロール由来 (グループロール由来)
    if await _group_role_has_permission_key(db, user, key):
        return True
    return False


async def _role_has_permission_key(db: AsyncSession, user: User, key: str) -> bool:
    """[今回追加] ロール由来のみで permission key を持つか (個別権限は含まない)。"""
    stmt = (
        select(func.count())
        .select_from(RolePermission)
        .join(UserRole, UserRole.role_id == RolePermission.role_id)
        .join(Permission, Permission.id == RolePermission.permission_id)
        .where(UserRole.user_id == user.id, Permission.key == key)
    )
    return int((await db.execute(stmt)).scalar_one()) > 0


async def _group_role_has_permission_key(db: AsyncSession, user: User, key: str) -> bool:
    """[今回追加] グループに付与されたロール由来で permission key を持つか。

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
    """ユーザーの Role 実体一覧 (RoleBrief 用)。"""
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
    """一覧用に (Role, permissions, user_count) を組み立てて返す。"""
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
    """指定キーが全て permissions テーブルに存在するか。不足があれば i18n キーを返す。"""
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
    """ロールに紐付く permission を「与えられた key の集合」に置き換える。"""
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
    """user が「システム admin ロール保持者の最後の 1 人」かどうか。

    Fail-safe: システムロール admin を持つユーザーが 0 人になる操作を防ぐ。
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
    """ユーザーのロール群が持つスコープの和。None=全サーバー許可 (いずれかのロールが allow_all)。

    [今回改修] 旧来のユーザー個別スコープ (users.allowed_servers) との和集合評価は
    廃止し、アクセス可能なサーバーはロール単位のみで管理する。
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
    """[今回追加] グループに付与されたロールのスコープの和。None=全サーバー許可。

    ユーザーが所属するグループに付与されたロール (GroupRole) の
    RoleServerScope を集計する。いずれかのグループロールが allow_all なら
    全サーバー許可 (None) を返す。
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
    """[今回追加] 二つのスコープ集合を和集合合成する。None = 全サーバー許可。"""
    if a is None or b is None:
        return None
    return a | b


async def allowed_server_ids(db: AsyncSession, user: User) -> Optional[Set[str]]:
    """ユーザーがアクセス可能なサーバー ID 集合を返す。None=全サーバー許可。

    評価規則 [今回改修]:
      ・User.role == "admin" は従来通り全許可 (None)。
      ・それ以外はロール単位スコープ + グループロール単位スコープの和集合で評価する
        (ユーザー個別スコープ users.allowed_servers は廃止)。
      ・どちらか一方でも allow_all なら全許可、両方スコープが無ければ「アクセスなし」。
    """
    if getattr(user, "role", "user") == "admin":
        return None
    role_scope = await role_allowed_server_ids(db, user)
    group_scope = await group_allowed_server_ids(db, user)
    return _merge_server_scopes(role_scope, group_scope)


def server_scope_allows(allowed: Optional[Set[str]], server_id: str) -> bool:
    """スコープ評価結果 (allowed_server_ids) に server_id が含まれるか。"""
    return allowed is None or server_id in allowed


async def user_has_server_permission(
    db: AsyncSession,
    user: User,
    key: str,
    server_id: str,
) -> bool:
    """[今回追加] サーバー依存 permission を「ロール × サーバー」単位で評価する。

    ユーザーに付与されたロールのうち、
      ・対象 permission key を許可しており、かつ
      ・そのロールの「アクセス可能なサーバー」(RoleServerScope) が
        対象 server_id を含む (allow_all または個別列挙)
    ものが 1 つ以上存在する場合のみ True を返す。

    [今回改修] 権限を優先順位 (1 → 10) どおりに合成する:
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
    サーバー非依存の権限は従来通り user_has_permission() を使用すること。
    未登録キー / server_id 未指定は常に False (fail-safe)。
    """
    if not key or not server_id:
        return False
    if not getattr(user, "is_active", True):
        return False  # [今回追加] disabled ユーザーは最優先拒否 (fail-safe)
    if _is_superuser_admin(user):
        return True  # [今回改修] 初期 admin は全ての権限を無条件に持つ
    if getattr(user, "role", "user") == "admin":
        return True  # 既存の admin 特権 (require_admin 相当) を維持
    # [今回追加] 個別権限: 対象サーバーにマッチする grant (サーバー限定優先 → グローバル)。
    grants = await list_active_grants(db, user)
    matched = [g for g in grants if g["permission_key"] == key]

    # 優先順位 3: ユーザー個別 deny (グローバル / サーバー限定) は一切の allow より優先。
    for g in matched:
        if g["effect"] == "deny" and (g["server_id"] == server_id or g["server_id"] is None):
            return False

    # 優先順位 4: ユーザー個別 allow (サーバー限定 → グローバル)。
    # [本修正] グループ個別 deny より先に評価する。これにより「ユーザー個別 allow あり +
    # グループ個別 deny あり」のとき、ユーザー個別 allow が正しく優先される (優先順位 4 > 5)。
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
    # [今回追加] グループに付与されたロール × サーバースコープ評価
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
    """ロールのサーバースコープを置き換える (冪等)。全削除後に再登録する。"""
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
    """[今回追加] システムロールの「アクセス可能なサーバー」初期化 (冪等)。

    ユーザー個別スコープ (users.allowed_servers) 廃止に伴い、従来
    既定 "*" (全サーバー許可) だった一般ユーザー・管理者の挙動を維持するため、
    システムロール "admin" / "user" にスコープ未設定の場合のみ
    全サーバー許可 (allow_all=True) を 1 行追加する。
    既に何らかのスコープが設定されているロールは尊重し、上書きしない
    (運用者がスコープを絞った後にサーバー再起動しても壊れないため)。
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
    """[今回追加] サーバー系 permission の追加シードとシステム admin ロールへの付与 (冪等)。

    既存 DB をアップグレードした場合、permissions テーブルへの INSERT は
    seed_initial_permissions が冪等に行うが、既存のシステム admin ロールへの
    紐付けは自動では増えないため、ここで不足分だけを補充する。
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
    """[今回追加] 機能単位 / メニュー系 permission の追加シードとシステム admin ロールへの付与 (冪等)。

    seed_server_permissions と同じ方針で、既存 DB をアップグレードした場合に
    新設した server.console.* / server.file.* / server.backup.* /
    server.scheduler.* / server.player.* / server.settings.* / menu.* の
    permission をシステム admin ロールへ不足分だけ補充付与する。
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
# [今回追加] ユーザー単位個別権限 (UserPermissionGrant)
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
    """expires_at を考慮し、grant が現在有効かを返す (期限切れは fail-safe で無効)。"""
    expires = _as_utc(grant.expires_at)
    if expires is None:
        return True  # 無期限
    return expires > (now or datetime.now(timezone.utc))


async def list_active_grants(db: AsyncSession, user: User) -> List[Dict[str, Any]]:
    """ユーザーの「現在有効な」個別権限の軽量リストを返す (権限判定用)。

    返却要素: { permission_key, effect, server_id, expires_at }
    期限切れの grant は含まない (fail-safe)。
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
    """[今回追加] ユーザーが所属するグループ由来の「現在有効な」個別権限を返す。

    返却要素: { group_id, permission_key, effect, server_id, expires_at }
    期限切れの grant は含まない (fail-safe)。同一キーでユーザー個別 grant と
    グループ grant が存在する場合は各評価関数側の優先順位に従う。

    [改修➇] 返却要素に group_id を追加。
      従来は group_id が含まれていなかったため、routers/auth.py の /me が
      g["group_id"] を参照した際に KeyError となり、グループに個別権限を
      持つユーザーがログイン直後の /api/auth/me で 500 になっていた。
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
                # [改修➇] group_id を同梱 (routers/auth.py /me が参照する)
                "group_id": grant.group_id,
                "permission_key": key,
                "effect": grant.effect,
                "server_id": grant.server_id,
                "expires_at": grant.expires_at,
            }
        )
    return result


async def list_user_grants(db: AsyncSession, user: User) -> List[Dict[str, Any]]:
    """ユーザーの個別権限の一覧を返す (管理 UI 用。期限切れも含む)。"""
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
    """個別権限を作成または更新する (冪等)。

    同一ユーザー / permission / server_id の組み合わせは 1 レコードのみ保持する
    (SQLite は UNIQUE 制約で NULL を区別しないため、存在確認はアプリ側で行う)。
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
    await db.flush()
    return grant


async def user_effective_permissions(db: AsyncSession, user: User) -> List[Dict[str, Any]]:
    """[今回追加] 実効権限一覧を返す (ロール由来 + 個別由来の合成結果と由来情報)。

    各エントリ:
      key / description / is_server_scoped / allowed (実効結果) /
      source (admin / disabled / role / grant_allow / grant_deny / none) /
      role_allowed (個別権限適用前のロール由来評価) /
      grant (個別権限の内訳: global_effect / allow_server_ids / deny_server_ids)

    優先順位ルール:
      1. disabled ユーザーは全拒否 (source=disabled)。
      2. User.role == "admin" は全許可 (source=admin)。
      3. 個別 deny (グローバル) はロール由来 allow より優先 (source=grant_deny)。
      4. 個別 allow (グローバル) はロールに無い権限も許可 (source=grant_allow)。
      5. ロール由来の許可 (source=role)。
      6. サーバー限定の個別 allow のみ存在する場合も allowed=True とし、
         適用サーバーは grant.allow_server_ids で示す (source=grant_allow)。
      7. いずれにも該当しなければ拒否 (source=none / fail-safe)。
    """
    all_perms = (await db.execute(select(Permission).order_by(Permission.key.asc()))).scalars().all()
    is_admin = getattr(user, "role", "user") == "admin"
    # [今回改修] 初期 admin (スーパーユーザー) は実効権限一覧でも
    # 全て allowed=True (source=admin) として表示する。
    is_super = _is_superuser_admin(user)
    is_active = getattr(user, "is_active", True)
    role_keys = await role_permission_keys(db, user)
    grants = await list_active_grants(db, user)
    # [今回追加] グループ由来 (ロール + 個別権限) も合成に加える。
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
            # [今回改修] 初期 admin は全ての権限を無条件に持つ (表示も同様)。
            allowed, source = True, "admin"
        elif is_admin:
            allowed, source = True, "admin"
        elif global_deny:
            allowed, source = False, "grant_deny"
        elif global_allow:
            allowed, source = True, "grant_allow"
        elif g_global_deny:
            # [改修⑦] グループ個別 deny はユーザー個別 allow より弱い (表示側も同順序に統一)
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
    """[今回追加: 監査 改修10] メトリクス閲覧権限の後方互換シード。

    従来はメトリクス閲覧が server.settings.read に含まれていたため、既存ユーザーが
    突然閲覧できなくならないよう「server.settings.read または menu.metrics.read を
    保持するロール」に対し、server.metrics.read が未紐付けなら自動で付与する (冪等)。
    新規デプロイでも同一処理で自然に付与される。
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
    """[第5回追加: 監査 Phase4] メトリクス拡張権限の後方互換シード (冪等)。

    従来のメトリクス閲覧権限 (server.metrics.read) を持つロールに対し、
    読み取り系の拡張 (server.metrics.export) を自動付与し、既存運用者が
    エクスポートを利用できなくなる事態を防ぐ。
    書き込み系 (server.metrics.write) と共有 (metrics.view.share) は
    自動付与しない (安全側: 明示的な付与のみ)。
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
    """[第4回追加: 監査 Phase2] アラート運用権限の後方互換シード (冪等)。

    従来メトリクス閲覧権限 (server.metrics.read / menu.metrics.read) を持つロールに
    アラート「閲覧系」権限 (menu.alerts.read / alert.rule.read / alert.incident.read)
    が未紐付けなら自動付与し、既存運用者が画面を見失わないようにする。
    書き込み系 (alert.rule.write / alert.incident.update / alert.action.*) は
    自動付与しない (安全側: 明示的な付与のみ)。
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
