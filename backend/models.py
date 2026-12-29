# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: SQLAlchemy declarative ORM data models for SectorTail.
    Defines database schema for users, roles, permissions, servers, backups,
    metrics telemetry, alerting, and import sessions.
JA: SectorTail の SQLAlchemy 宣言的 ORM データモデル定義。
    ユーザー、ロール、権限、サーバー、バックアップ、メトリクステレメトリ、
    アラート、およびインポートセッションのスキーマを定義する。
"""

import uuid
from datetime import datetime, timezone

from core.ids import new_uuid7
from database import Base
from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship


def utcnow():
    """
    EN: Return current UTC datetime with timezone awareness.
    JA: タイムゾーン情報を持つ現在の UTC 日時を返す。
    """
    return datetime.now(timezone.utc)


class User(Base):
    """
    EN: Application user entity storing authentication credentials, role, preferences, and security state.
    JA: 認証資格情報、基本ロール、表示設定、およびセキュリティ状態を保持するアプリケーションユーザー。
    """

    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String)
    display_name: Mapped[str] = mapped_column(String(64), default="")
    role: Mapped[str] = mapped_column(String(16), default="user")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # EN: Deprecated user-level server scope storage; access control is enforced via RoleServerScope.
    # JA: ユーザー個別サーバースコープ列（アクセス制御は RoleServerScope に一元化）。
    allowed_servers: Mapped[str] = mapped_column(Text, default="*")
    language_preference: Mapped[str] = mapped_column(String(16), default="", server_default="")
    # EN: Permission rank (1..100, lower value grants higher authority; admin overrides rank order).
    # JA: 権限レベル（1〜100 の整数で小さいほど強い権限。admin ロールは最上位特権として評価）。
    permission_level: Mapped[int] = mapped_column(Integer, default=100, server_default="100")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    # EN: Last profile update timestamp displayed in user management tables.
    # JA: ユーザー管理画面の一覧・詳細で表示する更新日時。
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    last_login: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # EN: Session invalidation cutoff timestamp; JWTs issued before this time are rejected cleanly.
    # JA: セッション失効基準時刻。これより前の iat を持つ JWT は get_current_user で拒否する。
    token_invalid_before: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # EN: Two-factor authentication (TOTP) encrypted secret and enabled flag.
    # JA: 二要素認証（TOTP）の暗号化シークレットおよび有効フラグ。
    mfa_secret: Mapped[str] = mapped_column(Text, default="", server_default="")
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    # EN: MFA enforcement policy: "required", "optional", or "disabled" (defaults to "optional").
    # JA: MFA 運用区分: "required" (必須)、"optional" (任意)、"disabled" (不要)。
    mfa_policy: Mapped[str] = mapped_column(String(16), default="optional", server_default="optional")
    # EN: Flag controlling dismissal of login MFA setup guidance prompts.
    # JA: ログイン時の MFA 設定案内プロンプトの非表示状態フラグ。
    mfa_setup_dismissed: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    # EN: JSON array of hashed one-time MFA recovery codes.
    # JA: ハッシュ化された1回限り有効な MFA リカバリコード配列 (JSON)。
    mfa_recovery_codes_json: Mapped[str] = mapped_column(Text, default="[]", server_default="[]")
    # EN: Per-user serialized dashboard widget layout preferences (order, visibility, width).
    # JA: ユーザーごとのダッシュボードウィジェット配置設定（順序・表示有無・幅）を保持する JSON。
    dashboard_layout_json: Mapped[str] = mapped_column(Text, default="", server_default="")
    # EN: Per-user display preferences (always-open details, dismissed guides, last visit to the home screen).
    # JA: ユーザーごとの表示設定（くわしい設定を常に開く、閉じた案内、ホームを最後に見た時刻）を保持する JSON。
    ui_preferences_json: Mapped[str] = mapped_column(Text, default="", server_default="")
    # EN: Forces password replacement across REST, WebSocket, and SFTP until cleared.
    # JA: パスワード変更が完了するまで REST / WebSocket / SFTP の利用を制限する強制変更フラグ。
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    # EN: Expiration timestamp for generated temporary recovery passwords; cleared upon password rotation.
    # JA: 自動生成された緊急回復用仮パスワードの有効期限。パスワード変更完了時に NULL へクリアされる。
    recovery_password_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, default=None
    )
    # EN: Last consumed 30-second TOTP time step to prevent OTP replay within the acceptance window.
    # JA: 許容時間枠内でのワンタイムパスワード再使用を防ぐ直近使用済み 30 秒 TOTP ステップ番号。
    mfa_last_used_step: Mapped[int | None] = mapped_column(Integer, nullable=True, default=None)
    audit_logs = relationship("AuditLog", back_populates="user", lazy="select")
    # EN: Many-to-many relationship links between user and assigned roles.
    # JA: ユーザーと割り当てられたロールとの多対多リレーションシップ。
    role_links = relationship(
        "UserRole",
        back_populates="user",
        lazy="select",
        cascade="all, delete-orphan",
    )


class Role(Base):
    """
    EN: Named role entity grouping permissions assigned to users or user groups.
    JA: ユーザーまたはグループへ割り当て可能な権限を束ねる名称付きロール。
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
    """
    EN: Granular permission key (e.g. server.read, user.write) assigned to roles or granted directly.
    JA: ロールまたは個別付与に割り当てられる粒度の細かい権限キー（例: server.read, user.write）。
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
    """
    EN: Many-to-many junction entity associating roles with permission keys.
    JA: ロールと権限キーを関連付ける多対多の中間エンティティ。
    """

    __tablename__ = "role_permissions"
    __table_args__ = (UniqueConstraint("role_id", "permission_id", name="uq_role_permissions_role_perm"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    role_id: Mapped[str] = mapped_column(String, ForeignKey("roles.id", ondelete="CASCADE"), index=True)
    permission_id: Mapped[str] = mapped_column(String, ForeignKey("permissions.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    role = relationship("Role", back_populates="permission_links")
    permission = relationship("Permission", back_populates="role_links")


class UserRole(Base):
    """
    EN: Many-to-many junction entity associating users with assigned roles.
    JA: ユーザーと割り当てられたロールを関連付ける多対多の中間エンティティ。
    """

    __tablename__ = "user_roles"
    __table_args__ = (UniqueConstraint("user_id", "role_id", name="uq_user_roles_user_role"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    role_id: Mapped[str] = mapped_column(String, ForeignKey("roles.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user = relationship("User", back_populates="role_links")
    role = relationship("Role", back_populates="user_links")


class ServerGroup(Base):
    """
    EN: Servers that are used together and started in a fixed order. Members point to it through group_id.
    JA: 一緒に使い、決まった順に起動するサーバーのまとまり。属するサーバー側が group_id で参照する。
    """

    __tablename__ = "server_groups"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(64))
    # EN: How long to wait for each server to accept connections before giving up on the ones after it.
    # JA: 各サーバーが接続を受け付けるまで待つ時間の上限。超えた場合、それより後ろのサーバーは起動しない。
    ready_timeout_seconds: Mapped[int] = mapped_column(Integer, default=600, server_default="600")
    # EN: Raised by every change, so an edit based on an older state can be refused.
    # JA: 変更のたびに増やし、古い状態をもとにした編集を断るために使う。
    revision: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class MinecraftServer(Base):
    """
    EN: Minecraft server instance configuration, process state, resource limits, and network ports.
    JA: Minecraft サーバーインスタンスの設定、プロセス状態、リソース制限、およびネットワークポート。
    """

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
    # EN: Hard physical RSS memory limit in MB (null disables OS watchdog enforcement).
    # JA: 物理メモリ (RSS) のハード上限値 (MB単位、NULL の場合は watchdog による強制制限を無効化)。
    memory_max_mb: Mapped[int | None] = mapped_column(Integer, nullable=True, default=None)
    # EN: CPU quota percentage limit across all cores (null disables CPU throttling).
    # JA: CPU クォータ上限パーセンテージ (NULL の場合は CPU スロットル制限を無効化)。
    cpu_quota_percent: Mapped[int | None] = mapped_column(Integer, nullable=True, default=None)
    jvm_args: Mapped[str] = mapped_column(Text, default="")
    fabric_loader_version: Mapped[str] = mapped_column(String(64), default="", server_default="")
    fabric_installer_version: Mapped[str] = mapped_column(String(64), default="", server_default="")
    jar_file: Mapped[str] = mapped_column(String(256), default="server.jar")
    launch_file: Mapped[str] = mapped_column(String(256), default="server.jar", server_default="server.jar")
    status: Mapped[str] = mapped_column(String(16), default="stopped")
    auto_restart: Mapped[bool] = mapped_column(Boolean, default=False)
    # EN: Automatic startup on backend boot, crash watchdog policy, retry limits, and restart delays.
    # JA: バックエンド起動時の自動起動、クラッシュ監視ポリシー、再試行上限、および再起動待機秒数。
    auto_start_on_boot: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    auto_restart_on_crash: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    max_crash_restarts: Mapped[int] = mapped_column(Integer, default=3, server_default="3")
    crash_restart_delay_sec: Mapped[int] = mapped_column(Integer, default=10, server_default="10")
    # EN: Crash guard state (closed / half_open / open), why it opened, and the start of the current observation period.
    # JA: クラッシュガードの状態 (closed / half_open / open)、遮断理由、および現在の観察期間の起点。
    crash_guard_state: Mapped[str] = mapped_column(String(16), default="closed", server_default="closed")
    crash_guard_reason: Mapped[str] = mapped_column(String(32), default="", server_default="")
    crash_guard_tripped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    crash_guard_reset_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    eula_accepted: Mapped[bool] = mapped_column(Boolean, default=False)
    directory: Mapped[str] = mapped_column(String(512), default="")
    motd: Mapped[str] = mapped_column(String(256), default="A Minecraft Server")
    discord_channel_id: Mapped[str] = mapped_column(String(64), default="")
    discord_bot_token: Mapped[str] = mapped_column(Text, default="")
    # EN: Optional reference to a global or same-server DiscordCredentialSet (kind='bot') for bot token resolution.
    # JA: Bot トークン解決に使用するグローバルまたは同一サーバー所属 DiscordCredentialSet (kind='bot') の参照 ID。
    discord_bot_credential_id: Mapped[str | None] = mapped_column(String(64), nullable=True, default=None, index=True)
    # EN: Persistent per-server Discord webhook URL, auto-start policy, relay toggle, and authorized role/user IDs.
    # JA: サーバー単位の Discord Webhook URL、自動起動ポリシー、チャット中継トグル、およびコマンド許可ロール/ユーザー ID。
    discord_webhook_url: Mapped[str] = mapped_column(String(512), default="", server_default="")
    discord_auto_start_mode: Mapped[str] = mapped_column(
        String(32), default="backend_boot", server_default="backend_boot"
    )
    discord_chat_relay_enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")
    discord_allowed_role_ids: Mapped[str] = mapped_column(Text, default="", server_default="")
    # EN: Per-server JSON customization for Discord chat relay and lifecycle event notification templates.
    # JA: サーバー単位の Discord チャット中継およびライフサイクルイベント通知カスタマイズ JSON。
    discord_config_json: Mapped[str] = mapped_column(Text, default="", server_default="")
    # EN: Operational maintenance mode flag evaluated by scheduled task guards.
    # JA: スケジュール実行ガードによって評価されるサーバーメンテナンスモード状態フラグ。
    maintenance_mode: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    dynmap_url: Mapped[str] = mapped_column(String(256), default="")
    # EN: RCON integration settings for Java edition servers (null falls back to server.properties).
    # JA: Java 版向け RCON 連携設定（NULL の場合は server.properties の設定値にフォールバック）。
    rcon_enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    rcon_port: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rcon_password: Mapped[str] = mapped_column(String(128), default="", server_default="")
    # EN: Opt-in automatic LAN router port forwarding via UPnP / NAT-PMP / PCP for game ports.
    # JA: ゲームポート向けに UPnP / NAT-PMP / PCP でルーター開放を自動試行するオプトインフラグ。
    upnp_enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    # EN: Last known OS process ID and creation timestamp for safe orphan recovery after abrupt shutdowns.
    # JA: 異常終了後の安全な孤立プロセス回収に用いる直近稼働時の OS プロセス ID および生成時刻。
    last_pid: Mapped[int | None] = mapped_column(Integer, nullable=True, default=None)
    last_pid_create_time: Mapped[float | None] = mapped_column(Float, nullable=True, default=None)
    # EN: Persistent ascending display order index shared across server lists and workflows.
    # JA: サーバー一覧や関連画面で共有される永続的な昇順表示順インデックス。
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    # EN: Group this server belongs to, if any, and its place in the starting order.
    # JA: 属しているサーバーグループ（ない場合は NULL）と、その中での起動順。
    group_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("server_groups.id", ondelete="SET NULL"), nullable=True, default=None, index=True
    )
    group_position: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    # EN: Set while the files are only partly restored, which keeps the server from starting. Empty otherwise.
    # JA: ファイルの復元が途中で止まっている間だけ設定し、サーバーを起動できないようにする。通常は空。
    incomplete_restore_json: Mapped[str] = mapped_column(Text, default="", server_default="")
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
    automation_profiles = relationship(
        "AutomationProfile", back_populates="server", lazy="select", cascade="all, delete-orphan"
    )
    tags = relationship("ServerTag", back_populates="server", lazy="select", cascade="all, delete-orphan")
    discord_credentials = relationship(
        "DiscordCredentialSet",
        back_populates="server",
        lazy="select",
        cascade="all, delete-orphan",
    )
    discord_templates = relationship(
        "DiscordMessageTemplate",
        back_populates="server",
        lazy="select",
        cascade="all, delete-orphan",
    )


class ServerCrashRecord(Base):
    """
    EN: One recorded server crash with its bounded analysis result; raw logs are never stored here.
    JA: 1 件のサーバークラッシュと、長さを制限した解析結果の記録。ログの原文は保存しない。
    """

    __tablename__ = "server_crash_records"
    __table_args__ = (Index("ix_server_crash_records_server_time", "server_id", "occurred_at"),)
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    server_id: Mapped[str] = mapped_column(String, ForeignKey("minecraft_servers.id", ondelete="CASCADE"))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    exit_code: Mapped[int | None] = mapped_column(Integer, nullable=True, default=None)
    uptime_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True, default=None)
    category: Mapped[str] = mapped_column(String(32), default="unknown", server_default="unknown")
    guard_reason: Mapped[str] = mapped_column(String(32), default="", server_default="")
    analysis_json: Mapped[str] = mapped_column(Text, default="{}", server_default="{}")


class WorldResetJob(Base):
    """
    EN: One world reset, from reservation to result. A partial unique index allows one active job per server.
    JA: 予約から結果までのワールドリセット 1 件。部分一意インデックスで、実行前・実行中は 1 サーバー 1 件に限る。
    """

    __tablename__ = "world_reset_jobs"
    __table_args__ = (
        Index("ix_world_reset_jobs_server_time", "server_id", "created_at"),
        Index(
            "uq_world_reset_jobs_active",
            "server_id",
            unique=True,
            sqlite_where=text("status IN ('pending', 'running')"),
        ),
    )
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    server_id: Mapped[str] = mapped_column(String, ForeignKey("minecraft_servers.id", ondelete="CASCADE"))
    # EN: Kept without a foreign key so that the history survives deletion of the automation.
    # JA: オートメーションを削除しても履歴が残るよう、外部キーを設定しない。
    automation_id: Mapped[str | None] = mapped_column(String, nullable=True, default=None)
    automation_name: Mapped[str] = mapped_column(String(128), default="", server_default="")
    timing: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(16), default="pending", server_default="pending")
    options_json: Mapped[str] = mapped_column(Text, default="{}", server_default="{}")
    error_code: Mapped[str] = mapped_column(String(64), default="", server_default="")
    backup_filename: Mapped[str] = mapped_column(String(255), default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)


class ServerTag(Base):
    """
    EN: Tag label entity for organizing, filtering, and categorizing Minecraft servers.
    JA: Minecraft サーバーの分類・検索・整理を行うためのタグエンティティ。
    """

    __tablename__ = "server_tags"
    __table_args__ = (UniqueConstraint("server_id", "name", name="uq_server_tags_server_name"),)
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    server_id: Mapped[str] = mapped_column(String, ForeignKey("minecraft_servers.id"), index=True)
    name: Mapped[str] = mapped_column(String(64))
    kind: Mapped[str] = mapped_column(String(16), default="user")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    server = relationship("MinecraftServer", back_populates="tags")


class DiscordCredentialSet(Base):
    """
    EN: Discord integration credential set storing webhook URLs or bot tokens with scope isolation.
    JA: スコープ分離された Webhook URL または Bot トークンを保管する Discord 認証情報セット。
    """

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


class DiscordMessageTemplate(Base):
    """
    EN: User-defined reusable Discord message and embed templates scoped globally or per server.
    JA: グローバルまたはサーバー単位で再利用可能なユーザー定義 Discord メッセージ・Embed テンプレート。
    """

    __tablename__ = "discord_message_templates"
    __table_args__ = (UniqueConstraint("scope", "server_id", "name", name="uq_discord_tpl_scope_server_name"),)
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(128))
    category: Mapped[str] = mapped_column(String(32), default="custom")
    scope: Mapped[str] = mapped_column(String(16), default="global")
    server_id: Mapped[str | None] = mapped_column(
        String,
        ForeignKey("minecraft_servers.id"),
        nullable=True,
        index=True,
    )
    description: Mapped[str] = mapped_column(String(256), default="")
    template_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    server = relationship("MinecraftServer", back_populates="discord_templates")


# EN: Legacy storage configs table was eliminated; storage targets are stored in BackupProfile.storage_targets.
# JA: 保管先情報は BackupProfile.storage_targets に一元管理される。


class BackupProfile(Base):
    """
    EN: Backup configuration profile defining target paths, compression, and retention policies.
    JA: 対象パス、圧縮形式、および保持世代ポリシーを定義するバックアッププロファイル。
    """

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
    # EN: Retained storage config identifier column without foreign key constraint.
    # JA: 外部キー制約を持たない通常の文字列カラムとして維持されたストレージ構成識別子。
    storage_id: Mapped[str | None] = mapped_column(String, nullable=True)
    encryption_password: Mapped[str] = mapped_column(String(256), default="")
    # EN: Toggle applying generation retention limits to remote storage destinations as well.
    # JA: 世代保持ローテーション時にリモート保存先のバックアップも連動削除するかどうかを示すフラグ。
    remote_retention_enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")
    # EN: False stores backups only at storage_targets. write_mode then decides whether the archive is built locally
    #     first ("staged") or written straight to the destination ("direct").
    # JA: False の場合、storage_targets にだけ保存する。このとき write_mode で、先にローカルで作るか ("staged")、
    #     保存先へ直接書き込むか ("direct") を決める。
    keep_local: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")
    write_mode: Mapped[str] = mapped_column(String(16), default="staged", server_default="staged")
    # EN: For direct writing: keep the server running with world saving paused for a limited time ("live"), or stop it.
    # JA: 直接書き込みのとき、ワールドの保存を一定時間止めて動かし続けるか ("live")、停止するか ("stop") を決める。
    direct_server_mode: Mapped[str] = mapped_column(String(16), default="live", server_default="live")
    freeze_limit_minutes: Mapped[int] = mapped_column(Integer, default=15, server_default="15")
    # EN: Read every uploaded archive back and compare its hash.
    # JA: 送信したアーカイブを読み戻し、ハッシュを照合する。
    verify_readback: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    server = relationship("MinecraftServer", back_populates="backup_profiles")


class Backup(Base):
    """
    EN: Point-in-time server backup snapshot record storing archive metadata and storage location.
    JA: アーカイブメタデータおよび保管先パスを記録する時点サーバーバックアップスナップショット。
    """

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
    # EN: Archive encryption flag and per-destination remote artifact identifiers JSON.
    # JA: アーカイブ暗号化状態フラグおよび保存先別の実ファイル識別子 JSON。
    is_encrypted: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    remote_artifacts_json: Mapped[str] = mapped_column(Text, default="[]", server_default="[]")
    # EN: "kept" is a normal local archive, "none" exists only at its destinations, and "held" is a temporary local copy
    #     waiting to be sent again. path identifies the record even when no local file exists.
    # JA: "kept" は通常のローカル保存、"none" は保存先にだけあるもの、"held" は送り直しを待つ一時的なローカル保管。
    #     ローカルにファイルがない場合も、path は記録を識別する値として使う。
    local_state: Mapped[str] = mapped_column(String(16), default="kept", server_default="kept")
    # EN: "pre_restore" marks the copy made before a restore; empty for ordinary backups.
    # JA: "pre_restore" は復元の前に作ったコピーを示す。通常のバックアップでは空。
    purpose: Mapped[str] = mapped_column(String(16), default="", server_default="")
    # EN: Unfinished uploads that may still exist at a destination, by destination ID. Written only by backup_leftovers.
    # JA: 保存先に残っている可能性がある書きかけの送信（保存先 ID ごと）。backup_leftovers だけが書き込む。
    leftovers_json: Mapped[str] = mapped_column(Text, default="", server_default="")
    verification_log: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    server = relationship("MinecraftServer", back_populates="backups")


class RetainedBackupConnection(Base):
    """
    EN: Connection to a destination that no profile uses any more, kept because some backups exist only there. The row
        is removed together with the last of those backups.
    JA: どの設定からも外れたが、そこにしかないバックアップがあるために残している保存先の接続情報。該当するバックアップが
        なくなると、この行も削除する。
    """

    __tablename__ = "retained_backup_connections"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    server_id: Mapped[str] = mapped_column(String, ForeignKey("minecraft_servers.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(128), default="")
    storage_type: Mapped[str] = mapped_column(String(16), default="")
    # EN: One storage target in the format of BackupProfile.storage_targets, with encrypted credentials.
    # JA: BackupProfile.storage_targets と同じ形式の保存先 1 件。認証情報は暗号化してある。
    target_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AutomationProfile(Base):
    """
    EN: Automation made of a trigger (When), optional conditions (If), and ordered tasks (Then).
    JA: トリガー（When）・任意の条件（If）・順序付きタスク（Then）で構成するオートメーション。
    """

    __tablename__ = "automation_profiles"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    server_id: Mapped[str | None] = mapped_column(String, ForeignKey("minecraft_servers.id"), nullable=True)
    # EN: Set for an automation of a server group, which then has no server_id. Neither means SectorTail as a whole.
    # JA: サーバーグループのオートメーションで設定し、その場合 server_id は空になる。どちらも空なら SectorTail 全体用。
    group_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("server_groups.id", ondelete="CASCADE"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(128))
    trigger_type: Mapped[str] = mapped_column(String(16), default="schedule")
    trigger_config: Mapped[str] = mapped_column(Text, default="{}")
    conditions: Mapped[str] = mapped_column(Text, default="{}", server_default="{}")
    execution: Mapped[str] = mapped_column(Text, default="{}", server_default="{}")
    tasks: Mapped[str] = mapped_column(Text, default="[]")
    # EN: Controls only what the in-app notification center shows; history, logs, and outbound actions ignore it.
    # JA: アプリ内通知センターの表示だけを制御する。履歴・ログ・外部送信には影響しない。
    notification_center_mode: Mapped[str] = mapped_column(String(16), default="always", server_default="always")
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    last_run: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # EN: Schedule times up to this moment have been handled; later ones that passed unnoticed count as missed.
    # JA: この時刻までの予定は処理済みとし、これより後に過ぎた予定を取りこぼしとして扱う。
    schedule_checked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, default=utcnow
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    server = relationship("MinecraftServer", back_populates="automation_profiles")


class AutomationConfirmation(Base):
    """
    EN: Pending manual confirmation record for scheduled tasks configured with require_confirmation.
    JA: 実行前承認 (require_confirmation) が設定されたスケジュールタスクの承認待ちレコード。
    """

    __tablename__ = "automation_confirmations"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    profile_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("automation_profiles.id", ondelete="CASCADE"),
        index=True,
    )
    server_id: Mapped[str | None] = mapped_column(
        String,
        ForeignKey("minecraft_servers.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    status: Mapped[str] = mapped_column(String(24), default="pending", server_default="pending", index=True)
    run_context_json: Mapped[str] = mapped_column(Text, default="{}", server_default="{}")
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    decided_by: Mapped[str] = mapped_column(String(64), default="", server_default="")
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    profile = relationship("AutomationProfile")
    server = relationship("MinecraftServer")


class AutomationExecutionLog(Base):
    """
    EN: Persistent execution history log recording outcomes, timings, and task results for automation runs.
    JA: オートメーションの実行結果、所要時間、およびタスク詳細を永続保存する実行履歴ログ。
    """

    __tablename__ = "automation_execution_logs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    profile_id: Mapped[str | None] = mapped_column(
        String,
        ForeignKey("automation_profiles.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    server_id: Mapped[str | None] = mapped_column(
        String,
        ForeignKey("minecraft_servers.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    # EN: Kept after the group is gone, so its history never looks like that of a global automation.
    # JA: グループの削除後も残し、その履歴が全体用のオートメーションの履歴に見えないようにする。
    group_id: Mapped[str | None] = mapped_column(String, nullable=True, index=True)
    profile_name: Mapped[str] = mapped_column(String(128), default="", server_default="")
    trigger_type: Mapped[str] = mapped_column(String(32), default="schedule", server_default="schedule")
    run_mode: Mapped[str] = mapped_column(String(32), default="normal", server_default="normal")
    status: Mapped[str] = mapped_column(String(32), default="success", server_default="success", index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    summary: Mapped[str] = mapped_column(Text, default="", server_default="")
    task_results_json: Mapped[str] = mapped_column(Text, default="[]", server_default="[]")


class Notification(Base):
    """
    EN: Persistent notification record displayed in user notification center.
    JA: ユーザー通知センターに表示される永続通知レコード。
    """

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


class NotificationRead(Base):
    """
    EN: Per-user read receipt record tracking which notifications a user has acknowledged.
    JA: ユーザーごとの通知既読状態を記録する既読管理レコード。
    """

    __tablename__ = "notification_reads"
    __table_args__ = (UniqueConstraint("notification_id", "user_id", name="uq_notification_reads_notif_user"),)
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    notification_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("notifications.id", ondelete="CASCADE"),
        index=True,
    )
    user_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    read_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ScheduledTask(Base):
    """
    EN: Scheduled server task execution record.
    JA: スケジュールされたサーバータスクの実行レコード。
    """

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
    """
    EN: Periodic server performance telemetry record storing CPU, memory, TPS, and player count metrics.
    JA: CPU、メモリ、TPS、プレイヤー数等の周期的サーバーパフォーマンス指標を記録するメトリクス。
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
    # EN: Extended performance telemetry metrics (nullable; missing telemetry recorded in status flags).
    # JA: 拡張パフォーマンス指標（nullable。取得不能時は status フラグに理由を記録）。
    player_max: Mapped[int | None] = mapped_column(Integer, nullable=True)
    host_cpu_percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    host_memory_percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    disk_used_percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    disk_free_mb: Mapped[float | None] = mapped_column(Float, nullable=True)
    disk_read_kbps: Mapped[float | None] = mapped_column(Float, nullable=True)
    disk_write_kbps: Mapped[float | None] = mapped_column(Float, nullable=True)
    net_sent_kbps: Mapped[float | None] = mapped_column(Float, nullable=True)
    net_recv_kbps: Mapped[float | None] = mapped_column(Float, nullable=True)
    io_wait_percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    entity_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tile_entity_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    world_size_mb: Mapped[float | None] = mapped_column(Float, nullable=True)
    loaded_chunks_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # EN: Advanced JVM and world telemetry collected via JMX, RCON, or monitoring bridge (nullable).
    # JA: JMX、RCON、または監視ブリッジ経由で収集される高度 JVM / ワールド指標（nullable）。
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
    """
    EN: Immutable audit trail record logging administrative actions, authentication events, and system changes.
    JA: 管理操作、認証イベント、およびシステム変更を記録する改ざん防止監査ログレコード。
    """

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
    """
    EN: Server-level access scope granting a role access to specific Minecraft server instances.
    JA: 特定の Minecraft サーバーインスタンスに対するアクセスをロールへ許可するサーバー単位スコープ。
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
    """
    EN: Direct user-level permission grant or denial with optional server scope and expiration time.
    JA: サーバー限定スコープおよび有効期限を付与可能なユーザー個別権限（allow / deny）。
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
    # EN: Timestamp of pre-expiration notification dispatch (null when not yet notified).
    # JA: 失効前通知の送信日時タイムスタンプ（未通知時は NULL）。
    notified_expiry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # EN: Soft expiration state retaining expired grant history while excluding active evaluation.
    # JA: 失効済み権限の履歴を保持しつつ有効権限判定から除外するための論理失効フラグ。
    is_expired: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    expired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    user = relationship("User")
    permission = relationship("Permission")
    server = relationship("MinecraftServer")


class AppSetting(Base):
    """
    EN: Persistent key-value application setting record.
    JA: 永続化されたキー・値ペアのアプリケーション全体設定レコード。
    """

    __tablename__ = "app_settings"
    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class Usergroup(Base):
    """
    EN: User group entity organizing multiple users for consolidated role and permission management.
    JA: ロールおよび権限の一括管理のために複数ユーザーをまとめるグループ。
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
    """
    EN: Many-to-many junction entity associating users with user groups.
    JA: ユーザーとユーザーグループを関連付ける多対多の中間エンティティ。
    """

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
    """
    EN: Many-to-many junction entity associating user groups with assigned roles.
    JA: ユーザーグループと割り当てられたロールを関連付ける多対多の中間エンティティ。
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
    """
    EN: Group-level direct permission grant or denial inherited by all group members.
    JA: 全メンバーに継承されるグループ単位の個別権限（allow / deny）。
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
    # EN: Timestamp of pre-expiration notification dispatch (null when not yet notified).
    # JA: 失効前通知の送信日時タイムスタンプ（未通知時は NULL）。
    notified_expiry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # EN: Soft expiration state retaining expired grant history while excluding active evaluation.
    # JA: 失効済み権限の履歴を保持しつつ有効権限判定から除外するための論理失効フラグ。
    is_expired: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    expired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    group = relationship("Usergroup", back_populates="permission_links")
    permission = relationship("Permission")
    server = relationship("MinecraftServer")


class DelegationRule(Base):
    """
    EN: Scoped administrative delegation rule granting restricted delegation rights to intermediate admins.
    JA: 中間管理者への限定的な管理権限の委任を定義する委任ルール。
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
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    granter = relationship("User", foreign_keys=[granter_id])
    delegatee = relationship("User", foreign_keys=[delegatee_id])


class OAuthClientSecret(Base):
    """
    EN: Vault storing self-hosted OAuth client ID and encrypted client secret for third-party services.
    JA: 外部連携向けセルフホスト型 OAuth クライアント ID および暗号化シークレットの保管庫。
    """

    __tablename__ = "oauth_client_secrets"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    provider: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    client_id: Mapped[str] = mapped_column(String(256), default="", server_default="")
    client_secret_encrypted: Mapped[str] = mapped_column(Text, default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class UserSession(Base):
    """
    EN: Registry of active JWT sessions enabling token tracking, revocation, and concurrent session limits.
    JA: トークン追跡、失効処理、および同時セッション数制限を可能にするアクティブセッションレジストリ。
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
    # EN: Client device, operating system, browser, and approximate geographical region.
    # JA: クライアント端末、OS、ブラウザ情報、および概算地域コード。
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


class LoginLockout(Base):
    """
    EN: Persistent per-(username, ip_address) login failure counter and temporary lockout deadline.
    JA: ユーザー名とクライアントIP単位でログイン失敗回数およびロック解除時刻を永続管理するモデル。
    """

    __tablename__ = "login_lockouts"
    __table_args__ = (UniqueConstraint("username", "ip_address", name="uq_login_lockouts_user_ip"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), index=True)
    ip_address: Mapped[str] = mapped_column(String(64), index=True)
    failed_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    first_failed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, index=True)


class AlertRule(Base):
    """
    EN: Metric threshold alerting rule defining evaluation conditions, duration, and severity.
    JA: 評価条件、継続時間、および重大度を定義するメトリクス閾値アラートルール。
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
    silenced_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[str] = mapped_column(String(64), default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    server = relationship("MinecraftServer")


class AlertIncident(Base):
    """
    EN: Incident lifecycle record triggered by alert rule evaluations.
    JA: アラートルール評価によって発火したインシデントのライフサイクル履歴レコード。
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
    """
    EN: Timeline event entry within an alert incident tracking comments, status transitions, and actions.
    JA: コメント、状態遷移、通知結果、自動対応等を記録するアラートインシデントのタイムライン項目。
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
    """
    EN: Event timeline marker correlated with server metric graphs (e.g. startup, backup, crash).
    JA: メトリクス時系列グラフ上に重ねて相関表示するためのサーバーイベントマーカー。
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
    # EN: Audit attribution capturing creator identity and registration source.
    # JA: 作成者識別子および登録元区分を記録する監査項目。
    created_by: Mapped[str] = mapped_column(String(64), default="system", server_default="system")
    source: Mapped[str] = mapped_column(String(16), default="auto", server_default="auto")

    server = relationship("MinecraftServer")


class MetricRollup(Base):
    """
    EN: Downsampled rollups of historical server metrics (5m, 1h, 1d granularities).
    JA: 長期保存向けにダウンサンプリング集計されたメトリクスデータ（5分、1時間、1日粒度）。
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
    """
    EN: Saved metric analytics dashboard view storing filter, range, and visualization settings.
    JA: フィルタ、期間、可視化設定等を保持する分析ダッシュボードの保存済みビュー。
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
    """
    EN: Privacy-preserving pseudonymized player session hash for gameplay telemetry.
    JA: 平文名を保持せず不可逆ハッシュによりプライバシーを保護したプレイヤーセッション履歴。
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
# EN: Server import session foundation models.
# JA: サーバーインポートセッション基盤モデル。
# ────────────────────────────────────────────────────────────
class ImportSession(Base):
    """
    EN: Common server import session tracking archive, folder, directory, and orphan upload pipelines.
    JA: アーカイブ、フォルダ、ディレクトリ、孤立サーバーの全インポート経路を共通管理するセッション。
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
    """
    EN: Persistent task phase tracking background progress during server import pipeline execution.
    JA: サーバーインポートパイプライン実行中の非同期進捗を永続化するタスク履歴。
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


# ────────────────────────────────────────────────────────────
# EN: Passkeys (WebAuthn) and User Login OAuth/OIDC SSO models.
# JA: Passkeys (WebAuthn) およびユーザーログイン用 OAuth/OIDC SSO モデル。
# ────────────────────────────────────────────────────────────
class UserPasskey(Base):
    """
    EN: WebAuthn public-key credential bound to a user account for passwordless, MFA, and reauth flows.
    JA: パスワードレスログイン・MFA・再認証に利用するユーザーアカウント紐付け済み WebAuthn 公開鍵クレデンシャル。
    """

    __tablename__ = "user_passkeys"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    credential_id: Mapped[str] = mapped_column(String(512), unique=True, index=True)
    public_key_cose: Mapped[str] = mapped_column(Text)
    cose_alg: Mapped[int] = mapped_column(Integer)
    sign_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    transports: Mapped[str] = mapped_column(Text, default="[]", server_default="[]")
    aaguid: Mapped[str] = mapped_column(String(64), default="", server_default="")
    backup_eligible: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    backup_state: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    label: Mapped[str] = mapped_column(String(128), default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user = relationship("User")


class SsoProvider(Base):
    """
    EN: Configured OIDC/OAuth2 identity provider for user panel authentication (separate from backup OAuth).
    JA: パネルユーザーログイン用 OIDC/OAuth2 アイデンティティプロバイダ設定（クラウドバックアップ用 OAuth とは独立）。
    """

    __tablename__ = "sso_providers"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    slug: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(128))
    preset: Mapped[str] = mapped_column(String(32), default="oidc", server_default="oidc")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1", index=True)
    issuer_url: Mapped[str] = mapped_column(String(512), default="", server_default="")
    authorization_endpoint: Mapped[str] = mapped_column(String(512), default="", server_default="")
    token_endpoint: Mapped[str] = mapped_column(String(512), default="", server_default="")
    userinfo_endpoint: Mapped[str] = mapped_column(String(512), default="", server_default="")
    jwks_uri: Mapped[str] = mapped_column(String(512), default="", server_default="")
    client_id: Mapped[str] = mapped_column(String(512), default="", server_default="")
    client_secret_encrypted: Mapped[str] = mapped_column(Text, default="", server_default="")
    scopes: Mapped[str] = mapped_column(String(512), default="openid profile email", server_default="openid profile email")
    pkce_required: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")
    jit_enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    jit_default_role: Mapped[str] = mapped_column(String(64), default="viewer", server_default="viewer")
    jit_require_approval: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    trust_idp_mfa: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    allow_private_idp_hosts: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    display_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class UserSsoLink(Base):
    """
    EN: Explicit binding between an external SSO provider subject identifier and a local User account.
    JA: 外部 SSO プロバイダの subject 識別子とローカルユーザーアカウント間の明示的な紐付けレコード。
    """

    __tablename__ = "user_sso_links"
    __table_args__ = (
        UniqueConstraint("provider_id", "subject", name="uq_user_sso_provider_subject"),
        UniqueConstraint("user_id", "provider_id", name="uq_user_sso_user_provider"),
    )
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    provider_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("sso_providers.id", ondelete="CASCADE"),
        index=True,
    )
    subject: Mapped[str] = mapped_column(String(256))
    provider_username: Mapped[str] = mapped_column(String(256), default="", server_default="")
    provider_email: Mapped[str] = mapped_column(String(256), default="", server_default="")
    linked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user = relationship("User")
    provider = relationship("SsoProvider")


class ServerPortMapping(Base):
    """
    EN: Tracks router port forwarding leases (UPnP IGD, NAT-PMP, or PCP) associated with a server instance.
    JA: サーバーインスタンスに紐づくルーターポート開放リース（UPnP IGD・NAT-PMP・PCP）の状態を記録するモデル。
    """

    __tablename__ = "server_port_mappings"
    __table_args__ = (
        UniqueConstraint("server_id", "protocol", "internal_port", name="uq_server_port_mapping"),
    )
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    server_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("minecraft_servers.id", ondelete="CASCADE"),
        index=True,
    )
    protocol: Mapped[str] = mapped_column(String(8))
    internal_port: Mapped[int] = mapped_column(Integer)
    external_port: Mapped[int] = mapped_column(Integer)
    mechanism: Mapped[str] = mapped_column(String(16), default="upnp", server_default="upnp")
    gateway_ip: Mapped[str] = mapped_column(String(64), default="", server_default="")
    external_ip: Mapped[str] = mapped_column(String(64), default="", server_default="")
    status: Mapped[str] = mapped_column(String(32), default="active", server_default="active")
    lease_seconds: Mapped[int] = mapped_column(Integer, default=3600, server_default="3600")
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str] = mapped_column(Text, default="", server_default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    server = relationship("MinecraftServer")


class TunnelEndpoint(Base):
    """
    EN: Managed external tunnel endpoint configuration and runtime state (playit.gg, cloudflared, or frpc).
    JA: 外部公開トンネルエンドポイント（playit.gg・cloudflared・frpc）の設定および実行状態管理モデル。
    """

    __tablename__ = "tunnel_endpoints"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(128))
    provider: Mapped[str] = mapped_column(String(32))
    target_type: Mapped[str] = mapped_column(String(16), default="server", server_default="server")
    server_id: Mapped[str | None] = mapped_column(
        String,
        ForeignKey("minecraft_servers.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    protocol: Mapped[str] = mapped_column(String(16), default="tcp", server_default="tcp")
    local_port: Mapped[int] = mapped_column(Integer)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0", index=True)
    auto_start: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    config_encrypted: Mapped[str] = mapped_column(Text, default="", server_default="")
    public_address: Mapped[str] = mapped_column(String(256), default="", server_default="")
    status: Mapped[str] = mapped_column(String(32), default="stopped", server_default="stopped")
    last_error: Mapped[str] = mapped_column(Text, default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    server = relationship("MinecraftServer")
