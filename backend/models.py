"""
SQLAlchemy データモデル定義。

[今回追加: グループ管理 / 委任管理]
  ・Usergroup / GroupMember / GroupRole / GroupPermissionGrant の 4 モデルを新規追加。
    - Usergroup: 複数ユーザーをまとめて管理するグループ。
    - GroupMember: グループ × ユーザー (多対多)。
    - GroupRole: グループ × ロール (多対多)。グループにロールを付与すると、
      グループの全メンバーがそのロールの権限を「グループ由来」として得る。
    - GroupPermissionGrant: グループ単位の個別権限 (allow / deny)。
      server_id / expires_at / reason を持ち、ユーザー単位の
      UserPermissionGrant と同一のセマンティクスで合成される。
  ・DelegationRule を新規追加。中間管理者 (delegatee) への「限定委任」を表現する。
    - granter_id: 委任元 (通常は管理者)
    - delegatee_id: 委任先 (中間管理者)
    - max_permission_level: 管理可能ユーザーの最大権限レベル
      (数値が小さいほど強いため、指定値より小さいレベルのユーザーは管理不可)
    - allowed_role_ids: 付与可能ロールの制限 (JSON 配列文字列)
    - allowed_permission_keys: 付与可能 permission の制限 (JSON 配列文字列)
    - allowed_server_ids: 管理可能サーバー範囲の制限
      ("*" = 全サーバー、それ以外は JSON 配列文字列)
    実効権限への合成・委任範囲チェックは
    services/permission_service.py / services/delegation_service.py に集約する。

[今回修正: ロール管理基盤]
  ・Role / Permission / RolePermission / UserRole の 4 モデルを新規追加。
    - Role: 名称付きロール。description / is_system_role / created_at / updated_at を保持。
      is_system_role=True のロールは (system) 系のシステムロールで、DB 削除禁止。
    - Permission: 権限キー (resource.action 形式)。初期セット (user.read, role.read 等)。
    - RolePermission: Role × Permission の中間テーブル (多対多)。
    - UserRole: User × Role の中間テーブル (多対多。ユーザーは複数ロールを持てる)。
  ・既存の User.role (\"admin\" / \"user\") は「基本区分」として残置し、既存のログイン・
    ユーザー管理・require_admin 依存 API を壊さない。
    新しい権限判定 (permission key) は User.roles → RolePermission 経由で行う。
  ・システムロール \"admin\" は既存 admin ユーザーへ自動割り当て・削除禁止で運用する。

[今回改修: サーバー単位アクセス制御]
  ・RoleServerScope (ロール → 「アクセス可能なサーバー」) を唯一の正式仕様とする。
    ユーザー個別スコープ (User.allowed_servers) は廃止した (権限評価には参照しない)。
    ※ 既存 DB との互換のためカラム自体は残置するが、サービス層からの参照は削除済み。

[今回改修: ユーザー単位個別権限 (permission grant)]
  ・UserPermissionGrant を新規追加。ロールでは表現できない例外対応として、
    ユーザーへ permission key を直接 allow / deny できる。
    - effect: "allow" / "deny" (deny は allow より優先)
    - server_id: NULL = 全サーバー (グローバル)。サーバー依存キーに対して
      特定サーバーのみに限定した例外を表現できる。
    - expires_at: NULL = 無期限。期限切れの grant は評価対象外 (fail-safe)。
    - reason: 監査・管理上の理由メモ。
    実効権限の合成は services/permission_service.py に集約する。

[過去修正]
  ・ServerTag / DiscordCredentialSet モデル (既存維持)
  ・User.permission_level / updated_at / token_invalid_before (既存維持)
"""

import uuid
from datetime import datetime, timezone

from core.ids import new_uuid7
from database import Base
from sqlalchemy import BigInteger, Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship


def utcnow():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String)
    display_name: Mapped[str] = mapped_column(String(64), default="")
    role: Mapped[str] = mapped_column(String(16), default="user")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # [今回改修] ユーザー個別スコープは廃止。アクセス可能なサーバーは
    # ロール単位 (RoleServerScope) のみで管理する。
    # 既存 DB との互換のためカラムは残置するが、権限評価からは参照しない。
    allowed_servers: Mapped[str] = mapped_column(Text, default="*")
    language_preference: Mapped[str] = mapped_column(String(16), default="", server_default="")
    # [既存] 権限レベル。1..100 の整数で、小さいほど強い権限。
    # admin (role==\"admin\") はこの数値より上位の特権として扱う (user_service.effective_rank)。
    permission_level: Mapped[int] = mapped_column(Integer, default=100, server_default="100")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    # [既存] 更新日時。ユーザー管理画面の一覧・詳細で表示する。
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    last_login: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # [既存] セッション失効基準時刻。これより前に発行 (iat) された JWT は
    # get_current_user で拒否される。disabled 化 / パスワード変更時に更新する。
    token_invalid_before: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # [今回追加: MFA / 再認証] TOTP シークレット (Fernet 暗号化して保存) と有効フラグ。
    # 平文のシークレットは DB に保存しない (services/mfa_service.py 参照)。
    mfa_secret: Mapped[str] = mapped_column(Text, default="", server_default="")
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    # [今回追加: MFA 運用区分] "required" (必須) / "optional" (任意) / "disabled" (不要)。
    # ログイン時の MFA 強制 / 案内表示の判定に使用する (routers/auth.py 参照)。
    # 管理者の初回ログイン時の必須登録は廃止し、全ユーザーが区分に従う。
    mfa_policy: Mapped[str] = mapped_column(String(16), default="optional", server_default="optional")
    # [今回追加: MFA 案内の再表示制御] True の間はログイン時の MFA 設定案内を
    # 表示しない (ログイン画面の「次回から表示しない」チェックで設定)。
    # セキュリティ設定画面から自分で False に戻せば再び案内が表示される。
    mfa_setup_dismissed: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    audit_logs = relationship("AuditLog", back_populates="user", lazy="select")
    # [今回追加] ユーザーに割り当てられたロール群 (多対多)。
    # cascade で UserRole レコードのみ削除、Role 実体は保持する。
    role_links = relationship(
        "UserRole",
        back_populates="user",
        lazy="select",
        cascade="all, delete-orphan",
    )


class Role(Base):
    """[今回追加] ロール。ユーザーに複数割り当てられる権限グループ。

    ・is_system_role=True のロールはシステム定義。UI / API から削除できない。
      name の変更もサービス層でブロックする (システムロール名は権限判定の基盤)。
    ・description は任意説明。
    ・作成 / 更新日時は監査表示用。
    """

    __tablename__ = "roles"
    __table_args__ = (UniqueConstraint("name", name="uq_roles_name"),)
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(64), index=True)
    description: Mapped[str] = mapped_column(String(256), default="", server_default="")
    is_system_role: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    permission_links = relationship(
        "RolePermission",
        back_populates="role",
        lazy="select",
        cascade="all, delete-orphan",
    )
    user_links = relationship(
        "UserRole",
        back_populates="role",
        lazy="select",
        cascade="all, delete-orphan",
    )


class Permission(Base):
    """[今回追加] 権限キー (permission key)。

    ・resource.action 形式で保持する (例: user.read, role.update)。
    ・初期セットは services/permission_service.INITIAL_PERMISSIONS で定義。
      DB は起動時 (create_default_permissions) にシード投入する。
    ・未登録 permission は「拒否」を基本とする (permission_service.user_has_permission)。
    """

    __tablename__ = "permissions"
    __table_args__ = (UniqueConstraint("key", name="uq_permissions_key"),)
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    key: Mapped[str] = mapped_column(String(128), index=True)
    description: Mapped[str] = mapped_column(String(256), default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    role_links = relationship(
        "RolePermission",
        back_populates="permission",
        lazy="select",
        cascade="all, delete-orphan",
    )


class RolePermission(Base):
    """[今回追加] Role × Permission の中間テーブル (多対多)。"""

    __tablename__ = "role_permissions"
    __table_args__ = (UniqueConstraint("role_id", "permission_id", name="uq_role_permissions_role_perm"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    role_id: Mapped[str] = mapped_column(String, ForeignKey("roles.id", ondelete="CASCADE"), index=True)
    permission_id: Mapped[str] = mapped_column(String, ForeignKey("permissions.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    role = relationship("Role", back_populates="permission_links")
    permission = relationship("Permission", back_populates="role_links")


class UserRole(Base):
    """[今回追加] User × Role の中間テーブル (多対多)。

    ・同一ユーザーに同じロールを二重付与しないよう (user_id, role_id) にユニーク制約。
    ・User / Role どちらの削除に対しても CASCADE で紐付けを掃除する。
    """

    __tablename__ = "user_roles"
    __table_args__ = (UniqueConstraint("user_id", "role_id", name="uq_user_roles_user_role"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    role_id: Mapped[str] = mapped_column(String, ForeignKey("roles.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user = relationship("User", back_populates="role_links")
    role = relationship("Role", back_populates="user_links")


class MinecraftServer(Base):
    __tablename__ = "minecraft_servers"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(128))
    display_name: Mapped[str] = mapped_column(String(128), default="")
    # 許可される server_type (11種類):
    #   official: vanilla (後方互換のため DB 値は 'vanilla' を維持), bedrock
    #   mod     : forge, neoforge, fabric
    #   plugin  : paper, purpur, folia
    #   proxy   : velocity, bungeecord
    #   hybrid  : youer
    server_type: Mapped[str] = mapped_column(String(32), default="vanilla")
    mc_version: Mapped[str] = mapped_column(String(32), default="")
    java_version: Mapped[str | None] = mapped_column(String(32), nullable=True, default=None)
    port: Mapped[int] = mapped_column(Integer, default=25565)
    metrics_retention_days: Mapped[int | None] = mapped_column(Integer, nullable=True, default=None)
    port_secondary: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    max_memory: Mapped[str] = mapped_column(String(16), default="2G")
    min_memory: Mapped[str] = mapped_column(String(16), default="1G")
    jvm_args: Mapped[str] = mapped_column(Text, default="")
    fabric_loader_version: Mapped[str] = mapped_column(String(64), default="", server_default="")
    fabric_installer_version: Mapped[str] = mapped_column(String(64), default="", server_default="")
    jar_file: Mapped[str] = mapped_column(String(256), default="server.jar")
    launch_file: Mapped[str] = mapped_column(String(256), default="server.jar", server_default="server.jar")
    status: Mapped[str] = mapped_column(String(16), default="stopped")
    auto_restart: Mapped[bool] = mapped_column(Boolean, default=False)
    eula_accepted: Mapped[bool] = mapped_column(Boolean, default=False)
    directory: Mapped[str] = mapped_column(String(512), default="")
    motd: Mapped[str] = mapped_column(String(256), default="A Minecraft Server")
    discord_channel_id: Mapped[str] = mapped_column(String(64), default="")
    discord_bot_token: Mapped[str] = mapped_column(String(128), default="")
    dynmap_url: Mapped[str] = mapped_column(String(256), default="")
    # [TSK-06] RCON 連携設定 (Java 版のみ。Bedrock では保持のみで無視される)。
    # rcon_password は core.crypto.encrypt_str (Fernet) で暗号化して保持する
    # (平文保存禁止。discord_bot_token 等と同じ取り扱い)。
    # rcon_port: None = 未設定 (既定 25575 として同期される)。
    # [TSK-02] RCON の既定を無効 (false) に変更。新規行の既定のみに効き、
    # 既存レコードの値は変更しない (非破壊・後方互換)。
    rcon_enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    rcon_port: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rcon_password: Mapped[str] = mapped_column(String(128), default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    backups = relationship("Backup", back_populates="server", lazy="select", cascade="all, delete-orphan")
    scheduled_tasks = relationship(
        "ScheduledTask", back_populates="server", lazy="select", cascade="all, delete-orphan"
    )
    metrics = relationship("ServerMetric", back_populates="server", lazy="select", cascade="all, delete-orphan")
    backup_profiles = relationship(
        "BackupProfile", back_populates="server", lazy="select", cascade="all, delete-orphan"
    )
    scheduler_profiles = relationship(
        "SchedulerProfile", back_populates="server", lazy="select", cascade="all, delete-orphan"
    )
    tags = relationship("ServerTag", back_populates="server", lazy="select", cascade="all, delete-orphan")
    discord_credentials = relationship(
        "DiscordCredentialSet",
        back_populates="server",
        lazy="select",
        cascade="all, delete-orphan",
    )


class ServerTag(Base):
    __tablename__ = "server_tags"
    __table_args__ = (UniqueConstraint("server_id", "name", name="uq_server_tags_server_name"),)
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    server_id: Mapped[str] = mapped_column(String, ForeignKey("minecraft_servers.id"), index=True)
    name: Mapped[str] = mapped_column(String(64))
    kind: Mapped[str] = mapped_column(String(16), default="user")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    server = relationship("MinecraftServer", back_populates="tags")


class DiscordCredentialSet(Base):
    __tablename__ = "discord_credential_sets"
    __table_args__ = (UniqueConstraint("scope", "server_id", "name", name="uq_discord_cred_scope_server_name"),)
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(128))
    kind: Mapped[str] = mapped_column(String(16), default="webhook")
    scope: Mapped[str] = mapped_column(String(16), default="global")
    server_id: Mapped[str | None] = mapped_column(
        String,
        ForeignKey("minecraft_servers.id"),
        nullable=True,
        index=True,
    )
    secret_value: Mapped[str] = mapped_column(Text, default="")
    default_channel_id: Mapped[str] = mapped_column(String(64), default="")
    description: Mapped[str] = mapped_column(String(256), default="")
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    server = relationship("MinecraftServer", back_populates="discord_credentials")


# [今回改修: 残骸削除] 未使用モデル StorageConfig (storage_configs テーブル) を削除。
# バックアップ保存先は BackupProfile.storage_targets (JSON テキスト) に埋め込んで
# 管理する仕様に一本化されており、本テーブルに対する CRUD ルーターは存在しなかった。
# ・BackupProfile.storage_id は外部キー制約なしのプレーンな文字列カラムへ変更し、
#   削除済みテーブルへの dangling 参照を解消する。
# ・既存 DB 内の storage_configs テーブル自体は起動時 (database.py) に
#   DROP TABLE IF EXISTS で削除する (SQLite 互換のため)。


class BackupProfile(Base):
    __tablename__ = "backup_profiles"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    server_id: Mapped[str] = mapped_column(String, ForeignKey("minecraft_servers.id"))
    name: Mapped[str] = mapped_column(String(128))
    target_include: Mapped[str] = mapped_column(Text, default="[]")
    target_exclude: Mapped[str] = mapped_column(Text, default="[]")
    max_keep_count: Mapped[int] = mapped_column(Integer, default=0)
    max_keep_bytes: Mapped[int] = mapped_column(Integer, default=0)
    max_keep_days: Mapped[int] = mapped_column(Integer, default=0)
    format: Mapped[str] = mapped_column(String(16), default="zip")
    compression_mode: Mapped[str] = mapped_column(String(16), default="preset")
    compression_preset: Mapped[str] = mapped_column(String(16), default="medium")
    compression_level: Mapped[int] = mapped_column(Integer, default=6)
    pre_tasks: Mapped[str] = mapped_column(Text, default="[]")
    post_tasks: Mapped[str] = mapped_column(Text, default="[]")
    storage_path: Mapped[str] = mapped_column(String(512), default="")
    storage_targets: Mapped[str] = mapped_column(Text, default="[]")
    retry_limit: Mapped[int] = mapped_column(Integer, default=2)
    # [今回改修] StorageConfig モデル削除に伴い、外部キー制約なしの
    # プレーンな文字列カラムへ変更 (既存行の値はそのまま保持される)。
    storage_id: Mapped[str | None] = mapped_column(String, nullable=True)
    encryption_password: Mapped[str] = mapped_column(String(256), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    server = relationship("MinecraftServer", back_populates="backup_profiles")


class Backup(Base):
    __tablename__ = "backups"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    server_id: Mapped[str] = mapped_column(String, ForeignKey("minecraft_servers.id"))
    profile_id: Mapped[str | None] = mapped_column(String, ForeignKey("backup_profiles.id"), nullable=True)
    profile_name: Mapped[str] = mapped_column(String(128), default="")
    name: Mapped[str] = mapped_column(String(256))
    path: Mapped[str] = mapped_column(String(512))
    format: Mapped[str] = mapped_column(String(16), default="zip")
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(16), default="pending")
    checksum_md5: Mapped[str] = mapped_column(String(64), default="")
    checksum_sha256: Mapped[str] = mapped_column(String(64), default="")
    checksum_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    verification_log: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    server = relationship("MinecraftServer", back_populates="backups")


class SchedulerProfile(Base):
    __tablename__ = "scheduler_profiles"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    server_id: Mapped[str | None] = mapped_column(String, ForeignKey("minecraft_servers.id"), nullable=True)
    name: Mapped[str] = mapped_column(String(128))
    trigger_type: Mapped[str] = mapped_column(String(32), default="cron")
    trigger_config: Mapped[str] = mapped_column(Text, default="{}")
    tasks: Mapped[str] = mapped_column(Text, default="[]")
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    last_run: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    server = relationship("MinecraftServer", back_populates="scheduler_profiles")


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str | None] = mapped_column(String, ForeignKey("users.id"), nullable=True)
    server_id: Mapped[str | None] = mapped_column(String, ForeignKey("minecraft_servers.id"), nullable=True)
    type: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(32), default="running")
    title: Mapped[str] = mapped_column(String(256))
    message: Mapped[str] = mapped_column(Text, default="")
    detail: Mapped[str] = mapped_column(Text, default="{}")
    group_id: Mapped[str] = mapped_column(String(128), default="")
    progress: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ScheduledTask(Base):
    __tablename__ = "scheduled_tasks"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    server_id: Mapped[str | None] = mapped_column(String, ForeignKey("minecraft_servers.id"), nullable=True)
    name: Mapped[str] = mapped_column(String(128))
    task_type: Mapped[str] = mapped_column(String(32))
    cron_expression: Mapped[str] = mapped_column(String(64))
    payload: Mapped[str] = mapped_column(Text, default="{}")
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    last_run: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    server = relationship("MinecraftServer", back_populates="scheduled_tasks")


class ServerMetric(Base):
    """[今回改修: 監査 Phase0 / 改修1〜4] server_metrics スキーマ再設計。

    - 数値指標 (cpu_percent / memory_mb / player_count / tps / mspt / tick_lag_ms)
      は全て nullable。取得不能なら NULL とし、値 0 と欠測を区別する。
    - sampled_at (計測開始 UTC) / collected_at (保存確定 UTC) / duration_ms を
      分離保持する。旧カラム timestamp は後方互換のため保持し、sampled_at と同値を書く。
    - server_state / collection_status / error_code / error_message / tps_status
      を追加し、稼働状態・失敗理由・TPS 非対応を分析側で表現できるようにする。
    - (server_id, sampled_at) の複合一意制約で重複サンプルを防ぐ。
      timestamp と (server_id, sampled_at) にインデックスを付与する。
    """

    __tablename__ = "server_metrics"
    __table_args__ = (UniqueConstraint("server_id", "sampled_at", name="uq_server_metrics_sampled"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    server_id: Mapped[str] = mapped_column(String, ForeignKey("minecraft_servers.id"), index=True)
    # 旧カラム。sampled_at と同値を書き込む (既存クエリ互換のため残置)。
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    sampled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    collected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cpu_percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    memory_mb: Mapped[float | None] = mapped_column(Float, nullable=True)
    player_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tps: Mapped[float | None] = mapped_column(Float, nullable=True)
    mspt: Mapped[float | None] = mapped_column(Float, nullable=True)
    tick_lag_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    # [今回追加: 監査 Phase1 / ダッシュボード改修] 拡張指標。
    # 全て nullable。取得不能なら NULL + 各 *_status で理由を表現する (捏造しない)。
    player_max: Mapped[int | None] = mapped_column(Integer, nullable=True)  # C-13
    host_cpu_percent: Mapped[float | None] = mapped_column(Float, nullable=True)  # 改修3
    host_memory_percent: Mapped[float | None] = mapped_column(Float, nullable=True)  # 改修3
    disk_used_percent: Mapped[float | None] = mapped_column(Float, nullable=True)  # 改修4
    disk_free_mb: Mapped[float | None] = mapped_column(Float, nullable=True)
    disk_read_kbps: Mapped[float | None] = mapped_column(Float, nullable=True)
    disk_write_kbps: Mapped[float | None] = mapped_column(Float, nullable=True)
    net_sent_kbps: Mapped[float | None] = mapped_column(Float, nullable=True)
    net_recv_kbps: Mapped[float | None] = mapped_column(Float, nullable=True)
    io_wait_percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    entity_count: Mapped[int | None] = mapped_column(Integer, nullable=True)  # 改修5
    tile_entity_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    world_size_mb: Mapped[float | None] = mapped_column(Float, nullable=True)
    loaded_chunks_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # [第7回追加: 監査 F-14/F-16] JVM / ワールド高度指標 (JMX / RCON / プラグイン連携)。
    # 全て nullable。取得不能は NULL + jvm_status / jvm_error_code で理由を表現する。
    jvm_heap_used_mb: Mapped[float | None] = mapped_column(Float, nullable=True)
    jvm_heap_max_mb: Mapped[float | None] = mapped_column(Float, nullable=True)
    gc_time_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    world_load_time_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    jvm_status: Mapped[str] = mapped_column(String(16), default="not_measured", server_default="not_measured")
    jvm_error_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    # 各指標群の取得状態: ok/failed/not_supported/not_measured
    host_status: Mapped[str] = mapped_column(String(16), default="not_measured", server_default="not_measured")
    disk_status: Mapped[str] = mapped_column(String(16), default="not_measured", server_default="not_measured")
    io_status: Mapped[str] = mapped_column(String(16), default="not_measured", server_default="not_measured")
    net_status: Mapped[str] = mapped_column(String(16), default="not_measured", server_default="not_measured")
    iowait_status: Mapped[str] = mapped_column(String(16), default="not_measured", server_default="not_measured")
    world_probe_status: Mapped[str] = mapped_column(String(16), default="not_measured", server_default="not_measured")
    server_state: Mapped[str] = mapped_column(String(16), default="running", server_default="running")
    collection_status: Mapped[str] = mapped_column(String(16), default="ok", server_default="ok")
    error_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    error_message: Mapped[str] = mapped_column(String(255), default="", server_default="")
    tps_status: Mapped[str] = mapped_column(String(16), default="not_measured", server_default="not_measured")
    server = relationship("MinecraftServer", back_populates="metrics")


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str | None] = mapped_column(String, ForeignKey("users.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(128))
    target: Mapped[str] = mapped_column(String(256), default="")
    detail: Mapped[str] = mapped_column(Text, default="")
    ip_address: Mapped[str] = mapped_column(String(64), default="")
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    server_id: Mapped[str | None] = mapped_column(
        String,
        ForeignKey("minecraft_servers.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    user = relationship("User", back_populates="audit_logs")
    server = relationship("MinecraftServer")


class RoleServerScope(Base):
    """[今回追加] ロール単位のサーバーアクセススコープ。

    ・allow_all=True (server_id=NULL) の 1 行で「全サーバー許可」を表現する。
    ・allow_all=False の行は server_id 単位の個別許可を表す (複数行で複数サーバー)。
    ・レコードが 0 件のロールは「アクセスなし」(fail-safe: 未設定なら拒否)。
    ・[今回改修] ユーザーのアクセス可能サーバーはロールスコープの和集合のみで
      評価する (permission_service.allowed_server_ids)。
      ユーザー個別スコープ (users.allowed_servers) は廃止した。
    ・サーバー依存権限は「権限を許可し、かつ対象サーバーをスコープに含むロール」
      が 1 つ以上ある場合のみ許可される (user_has_server_permission)。
    ・Role 削除時は CASCADE で紐付けを掃除する。
    """

    __tablename__ = "role_server_scopes"
    __table_args__ = (UniqueConstraint("role_id", "server_id", name="uq_role_server_scopes_role_server"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    role_id: Mapped[str] = mapped_column(String, ForeignKey("roles.id", ondelete="CASCADE"), index=True)
    server_id: Mapped[str | None] = mapped_column(
        String,
        ForeignKey("minecraft_servers.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    allow_all: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    role = relationship("Role")


class UserPermissionGrant(Base):
    """[今回追加] ユーザー単位の個別権限 (permission grant)。

    ロールでは表現できない例外対応として、ユーザーへ permission key を
    直接 allow / deny するためのモデル。

    ・effect: "allow" / "deny"。deny は allow より優先される
      (services/permission_service.py の実効権限評価参照)。
    ・server_id: NULL = 全サーバー (グローバル) を意味する。サーバー依存の
      permission key に対し、特定サーバーのみの例外を表現できる。
      サーバー非依存キーでは UI / API ともに NULL のみ許可する (fail-safe)。
    ・expires_at: NULL = 無期限。期限切れの grant は実効権限評価から除外される。
    ・reason: 監査・運用管理のための理由メモ (任意)。
    ・同一ユーザー / キー / スコープに対して 1 レコードのみ保持する
      (uq_user_permission_grants_user_key_server)。
    ・User / MinecraftServer 削除時は CASCADE で紐付けを掃除する。
      (Permission は削除されない前提だが、万一削除された場合も CASCADE)。
    """

    __tablename__ = "user_permission_grants"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "permission_id",
            "server_id",
            name="uq_user_permission_grants_user_key_server",
        ),
    )
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    permission_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("permissions.id", ondelete="CASCADE"),
        index=True,
    )
    effect: Mapped[str] = mapped_column(String(8), default="allow", server_default="allow")
    # NULL = 全サーバー (グローバル)
    server_id: Mapped[str | None] = mapped_column(
        String,
        ForeignKey("minecraft_servers.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reason: Mapped[str] = mapped_column(String(512), default="", server_default="")
    # [今回追加] 失効前通知の送信日時 (NULL = 未通知)。二重通知防止用。
    notified_expiry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    user = relationship("User")
    permission = relationship("Permission")
    server = relationship("MinecraftServer")


class AppSetting(Base):
    __tablename__ = "app_settings"
    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class Usergroup(Base):
    """[今回追加] ユーザーグループ。

    複数ユーザーをまとめて管理するためのグループ。
    グループには「ロール」と「個別権限 (allow / deny)」を付与でき、
    そのグループに属する全ユーザーが「グループ由来」の権限を得る。
    実効権限はロール由来 + グループ由来 + 個別由来を合成して評価する
    (services/permission_service.py 参照)。
    """

    __tablename__ = "usergroups"
    __table_args__ = (UniqueConstraint("name", name="uq_usergroups_name"),)
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(64), index=True)
    description: Mapped[str] = mapped_column(String(256), default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    member_links = relationship(
        "GroupMember",
        back_populates="group",
        lazy="select",
        cascade="all, delete-orphan",
    )
    role_links = relationship(
        "GroupRole",
        back_populates="group",
        lazy="select",
        cascade="all, delete-orphan",
    )
    permission_links = relationship(
        "GroupPermissionGrant",
        back_populates="group",
        lazy="select",
        cascade="all, delete-orphan",
    )


class GroupMember(Base):
    """[今回追加] グループ × ユーザーの中間テーブル (多対多)。"""

    __tablename__ = "group_members"
    __table_args__ = (UniqueConstraint("group_id", "user_id", name="uq_group_members_group_user"),)
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    group_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("usergroups.id", ondelete="CASCADE"),
        index=True,
    )
    user_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    group = relationship("Usergroup", back_populates="member_links")
    user = relationship("User")


class GroupRole(Base):
    """[今回追加] グループ × ロールの中間テーブル (多対多)。

    グループにロールを付与すると、グループの全メンバーがそのロールが持つ
    permission を「グループ由来」として取得する。サーバー依存権限は
    そのロールの「アクセス可能なサーバー」(RoleServerScope) の範囲内でのみ有効。
    """

    __tablename__ = "group_roles"
    __table_args__ = (UniqueConstraint("group_id", "role_id", name="uq_group_roles_group_role"),)
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    group_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("usergroups.id", ondelete="CASCADE"),
        index=True,
    )
    role_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("roles.id", ondelete="CASCADE"),
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    group = relationship("Usergroup", back_populates="role_links")
    role = relationship("Role")


class GroupPermissionGrant(Base):
    """[今回追加] グループ単位の個別権限 (permission grant)。

    ロール単位では表現できない例外対応として、グループへ permission key を
    直接 allow / deny できる。ユーザー単位の UserPermissionGrant と同一ルール:
      - effect: "allow" / "deny"。deny は allow より優先される。
      - server_id: NULL = 全サーバー (グローバル)。サーバー依存キーのみ指定可。
      - expires_at: NULL = 無期限。期限切れ grant は評価対象外 (fail-safe)。
      - reason: 監査・管理上の理由メモ。
    同一グループ / キー / スコープに対して 1 レコードのみ保持する。
    """

    __tablename__ = "group_permission_grants"
    __table_args__ = (
        UniqueConstraint(
            "group_id",
            "permission_id",
            "server_id",
            name="uq_group_permission_grants_group_perm_server",
        ),
    )
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    group_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("usergroups.id", ondelete="CASCADE"),
        index=True,
    )
    permission_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("permissions.id", ondelete="CASCADE"),
        index=True,
    )
    effect: Mapped[str] = mapped_column(String(8), default="allow", server_default="allow")
    server_id: Mapped[str | None] = mapped_column(
        String,
        ForeignKey("minecraft_servers.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reason: Mapped[str] = mapped_column(String(512), default="", server_default="")
    # [今回追加] 失効前通知の送信日時 (NULL = 未通知)。二重通知防止用。
    notified_expiry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    group = relationship("Usergroup", back_populates="permission_links")
    permission = relationship("Permission")
    server = relationship("MinecraftServer")


class DelegationRule(Base):
    """[今回追加] 中間管理者への限定委任ルール。

    委任元 (granter) が委任先 (delegatee) に対し、ユーザー管理操作の範囲を
    限定して委任する。delegatee は本ルールの範囲内でのみ
    ・ユーザーの作成 / 編集 / 削除 / パスワード変更
    ・ロール割り当て
    ・個別権限 (permission grant) の付与
    を実行できる (services/delegation_service.py が一元チェック)。

    - max_permission_level: 管理可能ユーザーの最大 permission_level。
      数値が小さいほど強いため、delegatee が管理できるのは
      permission_level >= max_permission_level のユーザーのみ。
    - allowed_role_ids: 付与可能なロール ID の JSON 配列 (空 = ロール付与禁止)。
    - allowed_permission_keys: 付与可能な permission key の JSON 配列
      (空 = 個別権限付与禁止)。
    - allowed_server_ids: 管理可能サーバー範囲。"*" = 全サーバー、
      それ以外はサーバー ID の JSON 配列。
    - 委任先は「自分が持たない権限を他者へ付与できない」制約も常に受ける。
    """

    __tablename__ = "delegation_rules"
    __table_args__ = (UniqueConstraint("granter_id", "delegatee_id", name="uq_delegation_rules_granter_delegatee"),)
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    granter_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    delegatee_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    max_permission_level: Mapped[int] = mapped_column(Integer, default=100, server_default="100")
    allowed_role_ids: Mapped[str] = mapped_column(Text, default="[]", server_default="[]")
    allowed_permission_keys: Mapped[str] = mapped_column(Text, default="[]", server_default="[]")
    allowed_server_ids: Mapped[str] = mapped_column(Text, default="*", server_default="*")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    granter = relationship("User", foreign_keys=[granter_id])
    delegatee = relationship("User", foreign_keys=[delegatee_id])


class OAuthClientSecret(Base):
    """[F-013] セルフホスト型 OAuth アプリの client_id / client_secret 保管庫。

    Google Drive / OneDrive / Dropbox 連携用の OAuth アプリ認証情報を
    バックエンド DB のみに保持し、フロントエンドには client_secret を
    渡さない設計とする。client_secret は core/crypto.py の対称暗号
    (SECRET_KEY 派生 Fernet 鍵) で暗号化して保存する。
    プロバイダ (google_drive / onedrive / dropbox) ごとに 1 レコード。
    参照は OAuth コールバック / リフレッシュ時にバックエンド内でのみ行う。
    """

    __tablename__ = "oauth_client_secrets"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    provider: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    client_id: Mapped[str] = mapped_column(String(256), default="", server_default="")
    client_secret_encrypted: Mapped[str] = mapped_column(Text, default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class UserSession(Base):
    """[今回追加] アクティブセッション (発行済み JWT) のレジストリ。

    ログイン成功時に発行した JWT の jti を記録し、以下を実現する:
      - セッション一覧 (自分のログイン中端末の表示)
      - 他端末ログアウト (jti 単位 / 一括の失効)
      - 権限変更時のセッション失効 (レコード全削除 = 全端末の強制ログアウト)

    失効判定は core/security.py の get_current_user が毎リクエスト行う。
    既存の users.token_invalid_before 方式と併用 (二重防御)。
    管理ロジックは services/session_registry.py に集約する。
    """

    __tablename__ = "user_sessions"
    __table_args__ = (UniqueConstraint("user_id", "jti", name="uq_user_sessions_user_jti"),)
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    # JWT ID (発行済みトークンの一意識別子)
    jti: Mapped[str] = mapped_column(String(64), index=True)
    ip_address: Mapped[str] = mapped_column(String(64), default="", server_default="")
    user_agent: Mapped[str] = mapped_column(String(256), default="", server_default="")
    # [今回追加: アクティブセッション管理拡張] User-Agent から解析した
    # 端末 / OS / ブラウザ情報と、IP アドレスから推定した概算地域コード。
    # いずれも pure Python で解析するため Windows / Ubuntu / Termux で同一に動作する。
    device_info: Mapped[str] = mapped_column(String(64), default="", server_default="")
    os_info: Mapped[str] = mapped_column(String(64), default="", server_default="")
    browser_info: Mapped[str] = mapped_column(String(64), default="", server_default="")
    geo_region: Mapped[str] = mapped_column(String(64), default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # NULL = 有効。失効 (個別ログアウト / 他端末ログアウト) 時に時刻が入る。
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user = relationship("User")


class AlertRule(Base):
    """[第4回追加: 監査 Phase2 / 改修1, 2, 3] サーバー単位の閾値アラートルール。

    - server_id: NULL = 全サーバー対象のグローバルルール。
    - metric: alert_engine.SUPPORTED_METRICS のいずれか (cpu_percent / memory_mb /
      tps / mspt / player_count / disk_free_mb / uptime_percent /
      collection_delay_ms / missing_rate_percent)。
    - operator / threshold: 発火条件。recover_threshold は発火と分離した
      復旧閾値 (ヒステリシス)。NULL = alert_engine が方向に応じた既定値を使う。
    - duration_seconds: 「N 秒継続」の持続時間条件 (0 = 即時)。
    - cooldown_seconds / renotify_interval_seconds / max_notifications:
      通知嵐防止のための再通知制御。
    - channels: 通知チャネルの JSON 配列文字列 (web / discord / email / webhook)。
    - schedule_config: 評価スケジュールの JSON ({"enabled":bool,
      "start_minute":int|null,"end_minute":int|null,"weekdays":[0-6]|null})。
      時刻は UTC 基準 (DST の影響を排除するため)。
    - action_config: 自動対応の JSON ({"action":"none|warning|backup_proposal|
      restart_proposal"})。破壊的操作は提案型のみで、自動再起動は行わない。
    """

    __tablename__ = "alert_rules"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    server_id: Mapped[str | None] = mapped_column(
        String,
        ForeignKey("minecraft_servers.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(128), default="", server_default="")
    metric: Mapped[str] = mapped_column(String(32), index=True)
    operator: Mapped[str] = mapped_column(String(32), default="ge")
    threshold: Mapped[float] = mapped_column(Float, default=0.0)
    unit: Mapped[str] = mapped_column(String(16), default="", server_default="")
    severity: Mapped[str] = mapped_column(String(16), default="warning", server_default="warning")
    duration_seconds: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    recover_threshold: Mapped[float | None] = mapped_column(Float, nullable=True)
    cooldown_seconds: Mapped[int] = mapped_column(Integer, default=300, server_default="300")
    renotify_interval_seconds: Mapped[int] = mapped_column(Integer, default=3600, server_default="3600")
    max_notifications: Mapped[int] = mapped_column(Integer, default=10, server_default="10")
    channels: Mapped[str] = mapped_column(Text, default='["web"]', server_default='["web"]')
    schedule_config: Mapped[str] = mapped_column(Text, default="{}", server_default="{}")
    action_config: Mapped[str] = mapped_column(Text, default='{"action":"none"}', server_default='{"action":"none"}')
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")
    created_by: Mapped[str] = mapped_column(String(64), default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    server = relationship("MinecraftServer")


class AlertIncident(Base):
    """[第4回追加: 監査 Phase2 / 改修5] アラートのインシデント履歴。

    - status: open / acknowledged / in_progress / resolved / suppressed。
    - 発火時刻 fired_at・復旧時刻 resolved_at は UTC 保存。
    - notify_count / last_notified_at で再通知間隔・最大通知数を制御する。
    - detail: 直近の評価結果 (eval_status / current_value / 配送結果) の JSON。
      エンジンが再起動後もここから発火状態を復元できる (改修8)。
    - 担当者 assignee_id・確認者 acknowledged_by・解決者 resolved_by を保持する。
    """

    __tablename__ = "alert_incidents"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    rule_id: Mapped[str | None] = mapped_column(
        String,
        ForeignKey("alert_rules.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    server_id: Mapped[str | None] = mapped_column(
        String,
        ForeignKey("minecraft_servers.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    metric: Mapped[str] = mapped_column(String(32), default="", server_default="")
    severity: Mapped[str] = mapped_column(String(16), default="warning", server_default="warning")
    status: Mapped[str] = mapped_column(String(16), default="open", server_default="open", index=True)
    fired_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notify_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    fire_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    resolve_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    detail: Mapped[str] = mapped_column(Text, default="{}", server_default="{}")
    assignee_id: Mapped[str | None] = mapped_column(String, nullable=True)
    acknowledged_by: Mapped[str] = mapped_column(String(64), default="", server_default="")
    resolved_by: Mapped[str] = mapped_column(String(64), default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    rule = relationship("AlertRule")
    server = relationship("MinecraftServer")


class AlertIncidentEntry(Base):
    """[第4回追加: 監査 Phase2 / 改修5] インシデントのタイムライン記録。

    entry_type: comment (担当者コメント) / status (状態遷移) / assignee
    (担当者変更) / notify (通知配送結果) / action (自動対応・承認実行)。
    関連イベント (グラフマーカーとの相関) は server_metric_events と
    時刻・サーバーで紐付くため、本テーブルには参照情報のみ記録する。
    """

    __tablename__ = "alert_incident_entries"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    incident_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("alert_incidents.id", ondelete="CASCADE"),
        index=True,
    )
    entry_type: Mapped[str] = mapped_column(String(16), default="comment", server_default="comment")
    actor: Mapped[str] = mapped_column(String(64), default="", server_default="")
    body: Mapped[str] = mapped_column(Text, default="", server_default="")
    detail: Mapped[str] = mapped_column(Text, default="{}", server_default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    incident = relationship("AlertIncident")


class ServerMetricEvent(Base):
    """[第4回追加: 監査 Phase2 / 改修6] メトリクス時系列と相関させるイベント。

    起動 / 停止 / クラッシュ / バックアップ / リストア / スケジューラー /
    監査ログの出来事を記録し、分析画面のグラフ上にマーカーとして重ねる。
    - occurred_at は UTC 保存。表示タイムゾーンへの変換はフロント側 (Intl)。
    - (server_id, event_type, occurred_at) の一意制約で同一イベントの
      重複記録を DB 層で防ぐ (改修10 テスト対象)。
    """

    __tablename__ = "server_metric_events"
    __table_args__ = (UniqueConstraint("server_id", "event_type", "occurred_at", name="uq_server_metric_events_dedup"),)
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    server_id: Mapped[str | None] = mapped_column(
        String,
        ForeignKey("minecraft_servers.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    event_type: Mapped[str] = mapped_column(String(32), index=True)
    label: Mapped[str] = mapped_column(String(256), default="", server_default="")
    detail: Mapped[str] = mapped_column(Text, default="{}", server_default="{}")
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    # [第5回追加: 改修7] 監査可能性: 作成者 (ユーザー名。自動記録は "system") と
    # 作成元 (auto=システムフック / manual=手動登録 / api=API 直接)。
    created_by: Mapped[str] = mapped_column(String(64), default="system", server_default="system")
    source: Mapped[str] = mapped_column(String(16), default="auto", server_default="auto")

    server = relationship("MinecraftServer")


class MetricRollup(Base):
    """[第5回追加: 改修4 / 監査 F-09] 長期データのダウンサンプリング集計テーブル。

    生データ (server_metrics) とは別テーブルで保持し、既存データを壊さない。
    - granularity: "5m" / "1h" / "1d"。バケット境界は UTC エポック整列 (5m/1h)
      または UTC 暦日 (1d)。boundary_basis は API/レポートで明示する。
    - metrics_json: { field: {min,max,avg,p95,measured_count,missing_count} }。
      欠測は 0 に置換せず measured/missing 件数で表現する (services/metrics_aggregation)。
    - 再計算方針: 既存バケットは DELETE→再挿入の冪等再計算
      (services/metrics_downsample.rollup_server)。空バケットは保存しない。
    - 保持期間: app_settings.metrics_rollup_retention_days_{5m,1h,1d}
      (既定 90 / 366 / 1825 日、0 以下 = 無期限)。
    """

    __tablename__ = "metric_rollups"
    __table_args__ = (UniqueConstraint("server_id", "granularity", "bucket_start", name="uq_metric_rollups_bucket"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    server_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("minecraft_servers.id", ondelete="CASCADE"),
        index=True,
    )
    granularity: Mapped[str] = mapped_column(String(8), index=True)
    bucket_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    sample_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    metrics_json: Mapped[str] = mapped_column(Text, default="{}", server_default="{}")
    quality: Mapped[str] = mapped_column(String(16), default="ok", server_default="ok")
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SavedView(Base):
    """[第5回追加: 改修9 / 監査 F-37] 分析画面の保存済みビュー。

    - config: 表示状態 (サーバー / 期間 / 系列 / 閾値 / タイムゾーン / 粒度) の JSON。
      内容のバリデーションはルーターで行い、秘匿値は保存しない。
    - share_scope: "private" (所有者のみ) / "all" (全ユーザー)。
      "all" でも config 内のサーバーに対する server.metrics.read 権限が無い
      ユーザーには当該ビューを返さない (共有範囲を超える情報露出の防止)。
    - shared_user_ids: share_scope="private" 時に個別共有するユーザー ID の JSON 配列。
    - 所有者 (owner_id) と管理者のみが更新 / 削除できる (ルーターで検証)。
    """

    __tablename__ = "saved_views"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    owner_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    name: Mapped[str] = mapped_column(String(128))
    config: Mapped[str] = mapped_column(Text, default="{}", server_default="{}")
    share_scope: Mapped[str] = mapped_column(String(16), default="private", server_default="private")
    shared_user_ids: Mapped[str] = mapped_column(Text, default="[]", server_default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    owner = relationship("User")


class PlayerSessionHash(Base):
    """[今回追加: 監査 F-17/F-42] プライバシー配慮型プレイヤーセッションハッシュ。

    - プレイヤー名平文は絶対に DB / ログへ保存しない。
    - 管理者が明示的に同意・有効化した期間のみ、サーバー別ソルト付き SHA-256
      ハッシュ (player_hash) を記録する。
    - 日次 / 週次 / 月次 UU、初回 vs リピーター比率、平均滞在時間の算出に使用する。
    - 保持期限 (metrics_retention_days) 超過分は metrics_retention ジョブで自動削除。
    - ソルト再生成により、過去ハッシュはプレイヤー名と永久照合不能となり即時完全匿名化される。
    """

    __tablename__ = "player_session_hashes"
    __table_args__ = (
        Index("ix_player_session_hashes_server_time", "server_id", "sampled_at"),
        Index("ix_player_session_hashes_lookup", "server_id", "player_hash", "sampled_at"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    server_id: Mapped[str] = mapped_column(String, ForeignKey("minecraft_servers.id", ondelete="CASCADE"), index=True)
    player_hash: Mapped[str] = mapped_column(String(64), index=True)
    sampled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    server = relationship("MinecraftServer")


# ────────────────────────────────────────────────────────────
# [今回追加: インポート刷新 Part 01 基盤] 共通 Import Session 基盤のモデル。
#   要件 REQ-001 / REQ-030。カラム・型・既定・インデックス・FK は
#   指示書 全体編 §F-1 / パート間契約 §H-2 の確定仕様どおり。
#   既存モデルへの変更は行わない (追加のみ)。
# ────────────────────────────────────────────────────────────
class ImportSession(Base):
    """[今回追加] インポートセッション (import_sessions)。

    archive / folder / directory / orphan の全インポート経路を共通管理する。
    - id は UUID v7 (core.ids.new_uuid7)。時刻ソート可能で衝突しない。
    - 論理削除 (deleted_at) で監査保持。物理削除は GC (Part 05) が行う。
    - received_bytes / next_chunk_index は永続化された受信状態で、
      チャンクの冪等再送・レジューム判定の根拠となる。
    - config_json には設定・警告・phase4_dispatched 等を格納する (§F-6)。
    """

    __tablename__ = "import_sessions"
    __table_args__ = (
        Index("ix_import_sessions_user_created", "user_id", "created_at"),
        Index("ix_import_sessions_status", "status"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid7)
    user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id"), index=True)
    import_type: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(16), default="created", server_default="created")
    target_server_name: Mapped[str] = mapped_column(String(128), default="", server_default="")
    display_name: Mapped[str] = mapped_column(String(128), default="", server_default="")
    assigned_port: Mapped[int | None] = mapped_column(Integer, nullable=True)
    port_secondary: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_bytes: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")
    received_bytes: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")
    total_files: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    received_files: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    next_chunk_index: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    commit_requested: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    config_json: Mapped[str] = mapped_column(Text, default="{}", server_default="{}")
    error_code: Mapped[str] = mapped_column(String(64), default="", server_default="")
    error_detail: Mapped[str] = mapped_column(Text, default="", server_default="")
    last_heartbeat: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    server_id: Mapped[str | None] = mapped_column(
        String,
        ForeignKey("minecraft_servers.id"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    failed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user = relationship("User")
    server = relationship("MinecraftServer")
    tasks = relationship("ImportTask", back_populates="session", lazy="select")


class ImportTask(Base):
    """[今回追加] インポートタスク履歴 (import_tasks)。

    セッションに紐づく実行単位 (Phase 4 等) を永続化する。
    インメモリの TaskManager と対になり、再起動後の復旧・履歴表示の根拠となる。
    """

    __tablename__ = "import_tasks"
    task_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid7)
    session_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("import_sessions.id"),
        index=True,
    )
    phase: Mapped[str] = mapped_column(String(24))
    status: Mapped[str] = mapped_column(String(16), default="running", server_default="running")
    progress_percent: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    error_code: Mapped[str] = mapped_column(String(64), default="", server_default="")
    detail_json: Mapped[str] = mapped_column(Text, default="{}", server_default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    session = relationship("ImportSession", back_populates="tasks")
