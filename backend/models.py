"""
SQLAlchemy データモデル定義。

[今回修正]
  ・ServerTag モデルを新規追加。
    - サーバー単位でユーザーが手動付与できる「ユーザー定義タグ」を保存する。
    - 既存の「サーバー作成時に自動でタグを作る機能」(server_type / status をタグ
      として扱うロジック) は壊さず、それと並んで使われる "拡張タグ" 層となる。
    - スケジューラの include_tags / exclude_tags 候補や、評価エンジン側の
      server_status_bridge.server_tags() でも参照される。
    - kind="auto" は将来 (システム自動生成タグを永続化したい場合) のための
      拡張ポイントとして用意し、今回は "user" (手動追加) のみで運用する。

[第3回タスクタブ拡張: Discord 資格情報セット]
  ・DiscordCredentialSet モデルを新規追加。
    - Discord 関連認証情報 (Webhook URL / Bot Token) を「名称付きの資格情報セット」
      として一元管理する。
    - scope="global" は全体設定 (server_id=None) で管理されるセット、
      scope="server" はサーバー単位設定で管理されるセット。
    - kind="webhook" は Webhook URL を、kind="bot" は Bot Token を機密値として
      保持する。Bot セットは default_channel_id を任意項目として持てる。
    - secret_value は core.crypto.encrypt_str() で暗号化したトークン文字列を
      保存し、平文では DB に残さない。API レスポンスでも平文は返さない。
    - is_enabled で無効化を表現し、削除と区別する。
    - (name, scope, server_id) のユニーク制約で同一スコープ内の同名衝突を防ぐ。
"""
import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base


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
    allowed_servers: Mapped[str] = mapped_column(Text, default="*")
    language_preference: Mapped[str] = mapped_column(String(16), default="", server_default="")
    # [今回追加] 権限レベル。1..100 の整数で、小さいほど強い権限。
    # admin (role=="admin") はこの数値より上位の特権として扱う (user_service.effective_rank)。
    permission_level: Mapped[int] = mapped_column(Integer, default=100, server_default="100")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    # [今回追加] 更新日時。ユーザー管理画面の一覧・詳細で表示する。
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    last_login: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # [今回追加] セッション失効基準時刻。これより前に発行 (iat) された JWT は
    # get_current_user で拒否される。disabled 化 / パスワード変更時に更新する。
    token_invalid_before: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    audit_logs = relationship("AuditLog", back_populates="user", lazy="select")


class MinecraftServer(Base):
    __tablename__ = "minecraft_servers"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(128))
    display_name: Mapped[str] = mapped_column(String(128), default="")
    server_type: Mapped[str] = mapped_column(String(32), default="vanilla")
    mc_version: Mapped[str] = mapped_column(String(32), default="")
    java_version: Mapped[str] = mapped_column(String(32), default="")
    port: Mapped[int] = mapped_column(Integer, default=25565)
    # [改修④] サブポート。サーバー種別で意味が変わる:
    #   Bedrock (統合版) : server-portv6 (IPv6 用ポート)
    #   Java 版          : query.port    (query 用ポート)
    # NULL の場合は従来通り (Bedrock=port+1 / Java=port と同値) として扱う。
    # database.py の軽量マイグレーションで既存 DB にもカラム追加される。
    port_secondary: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # [今回追加] サーバー最終起動日時 (UTC)。
    # 起動成功時に HTTP ルータ / スケジューラ共通サービスの双方から更新される。
    # プロセスのメモリ上の started_at と違い、バックエンド再起動後も永続的に保持される。
    # NULL = まだ一度も起動していない。database.py の軽量マイグレーションで既存 DB にも追加される。
    last_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    max_memory: Mapped[str] = mapped_column(String(16), default="2G")
    min_memory: Mapped[str] = mapped_column(String(16), default="1G")
    jvm_args: Mapped[str] = mapped_column(Text, default="")
    # [改修③] Fabric の loader / installer バージョン。
    # jvm_args への混入をやめ、専用カラムで保持する (起動コマンドには含めない)。
    # インストール時に servers/server_download.py が参照するメタ情報であり、
    # 既存データは jvm_args からの後方互換読み出しを維持する。
    fabric_loader_version: Mapped[str] = mapped_column(String(64), default="", server_default="")
    fabric_installer_version: Mapped[str] = mapped_column(String(64), default="", server_default="")
    jar_file: Mapped[str] = mapped_column(String(256), default="server.jar")
    # [改修①] サーバー単位の起動ファイル名。
    # Java 版 = jar ファイル名 / Bedrock (統合版) = 実行ファイル名を保持する。
    # 既存 DB 向けには database.py の軽量マイグレーションでカラム追加される
    # (既定値 "server.jar" は既存の jar_file と整合)。
    launch_file: Mapped[str] = mapped_column(String(256), default="server.jar", server_default="server.jar")
    status: Mapped[str] = mapped_column(String(16), default="stopped")
    auto_restart: Mapped[bool] = mapped_column(Boolean, default=False)
    eula_accepted: Mapped[bool] = mapped_column(Boolean, default=False)
    directory: Mapped[str] = mapped_column(String(512), default="")
    motd: Mapped[str] = mapped_column(String(256), default="A Minecraft Server")
    discord_channel_id: Mapped[str] = mapped_column(String(64), default="")
    discord_bot_token: Mapped[str] = mapped_column(String(128), default="")
    dynmap_url: Mapped[str] = mapped_column(String(256), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    backups = relationship("Backup", back_populates="server", lazy="select", cascade="all, delete-orphan")
    scheduled_tasks = relationship("ScheduledTask", back_populates="server", lazy="select", cascade="all, delete-orphan")
    metrics = relationship("ServerMetric", back_populates="server", lazy="select", cascade="all, delete-orphan")
    backup_profiles = relationship("BackupProfile", back_populates="server", lazy="select", cascade="all, delete-orphan")
    scheduler_profiles = relationship("SchedulerProfile", back_populates="server", lazy="select", cascade="all, delete-orphan")
    # [今回修正] ユーザー定義タグ (手動付与) — サーバー削除時に一緒に消える。
    tags = relationship("ServerTag", back_populates="server", lazy="select", cascade="all, delete-orphan")
    # [第3回] サーバー専用 Discord 資格情報セット — サーバー削除時に一緒に消える。
    discord_credentials = relationship(
        "DiscordCredentialSet", back_populates="server", lazy="select", cascade="all, delete-orphan",
    )


class ServerTag(Base):
    """サーバーに手動付与されたユーザー定義タグ。

    [今回追加]
      ・サーバー単位の設定画面で追加 / 編集 / 削除できる。
      ・スケジューラの対象/除外サーバータグの候補に自動反映される。
      ・kind="user" が通常の手動タグ。将来の拡張 (自動生成タグ永続化等) のために
        kind カラムを設けてある。
      ・(server_id, name) のユニーク制約で重複を防ぐ。
    """
    __tablename__ = "server_tags"
    __table_args__ = (
        UniqueConstraint("server_id", "name", name="uq_server_tags_server_name"),
    )
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    server_id: Mapped[str] = mapped_column(String, ForeignKey("minecraft_servers.id"), index=True)
    name: Mapped[str] = mapped_column(String(64))
    kind: Mapped[str] = mapped_column(String(16), default="user")  # "user" | "auto"
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    server = relationship("MinecraftServer", back_populates="tags")


class DiscordCredentialSet(Base):
    """Discord 資格情報セット (第3回追加)。

    Webhook URL / Bot Token を「名称付きの資格情報セット」として管理する。
    - kind="webhook" → secret_value に Webhook URL を暗号化保存
    - kind="bot"     → secret_value に Bot Token を暗号化保存。
                       任意の default_channel_id を持てる。
    - scope="global" → 全体設定で管理。server_id は NULL。
    - scope="server" → サーバー単位設定で管理。server_id を必ず持つ。

    平文機密値は外部 (API レスポンス / ログ / 通知) に絶対に出さない。
    is_enabled=False で「保持しつつ参照不可」を表現できる (削除と区別)。
    """
    __tablename__ = "discord_credential_sets"
    __table_args__ = (
        UniqueConstraint("scope", "server_id", "name", name="uq_discord_cred_scope_server_name"),
    )
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(128))
    kind: Mapped[str] = mapped_column(String(16), default="webhook")  # "webhook" | "bot"
    scope: Mapped[str] = mapped_column(String(16), default="global")  # "global" | "server"
    server_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("minecraft_servers.id"), nullable=True, index=True,
    )
    # 暗号化済みトークン (core.crypto.encrypt_str / decrypt_str)
    secret_value: Mapped[str] = mapped_column(Text, default="")
    # Bot セット時のみ意味を持つ任意項目
    default_channel_id: Mapped[str] = mapped_column(String(64), default="")
    description: Mapped[str] = mapped_column(String(256), default="")
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    server = relationship("MinecraftServer", back_populates="discord_credentials")


class StorageConfig(Base):
    __tablename__ = "storage_configs"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(128))
    storage_type: Mapped[str] = mapped_column(String(32))
    credentials: Mapped[str] = mapped_column(Text, default="{}")
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    priority: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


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
    storage_id: Mapped[str | None] = mapped_column(String, ForeignKey("storage_configs.id"), nullable=True)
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
    __tablename__ = "server_metrics"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    server_id: Mapped[str] = mapped_column(String, ForeignKey("minecraft_servers.id"))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    cpu_percent: Mapped[float] = mapped_column(Float, default=0.0)
    memory_mb: Mapped[float] = mapped_column(Float, default=0.0)
    player_count: Mapped[int] = mapped_column(Integer, default=0)
    tps: Mapped[float] = mapped_column(Float, default=20.0)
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
    user = relationship("User", back_populates="audit_logs")


class AppSetting(Base):
    __tablename__ = "app_settings"
    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
