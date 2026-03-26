"""
SQLAlchemy ORM Models

[Fix③] サーバー削除 IntegrityError の修正:
  不具合: DELETE servers WHERE id=? を実行すると
           SQLAlchemy が関連テーブル (server_metrics, backups 等) の
           server_id を NULL に UPDATE しようとして
           NOT NULL 制約違反が起きていた。

  原因: relationship に cascade が未指定だったため
         SQLAlchemy のデフォルト動作 (SET NULL) が適用されていた。

  修正: MinecraftServer の全リレーションに
         cascade="all, delete-orphan" を追加。
         親レコード削除時に子レコードも連鎖削除されるようになる。
"""
import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    String, Integer, Boolean, DateTime, Text, Float,
    ForeignKey, JSON, Enum as SAEnum
)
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
    role: Mapped[str] = mapped_column(String(16), default="user")  # admin / user
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    allowed_servers: Mapped[str] = mapped_column(Text, default="*")  # JSON list or "*"
    # i18n: ユーザーごとの言語設定 (例: "ja_JP", "en_US")
    language_preference: Mapped[str] = mapped_column(String(16), default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_login: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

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
    max_memory: Mapped[str] = mapped_column(String(16), default="2G")
    min_memory: Mapped[str] = mapped_column(String(16), default="1G")
    jvm_args: Mapped[str] = mapped_column(Text, default="")
    jar_file: Mapped[str] = mapped_column(String(256), default="server.jar")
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

    # [Fix③] cascade="all, delete-orphan" を追加
    # 親 (MinecraftServer) 削除時に子レコードも連鎖削除し、
    # SQLAlchemy が server_id を NULL に UPDATE しようとする動作を防ぐ。
    backups = relationship(
        "Backup", back_populates="server", lazy="select",
        cascade="all, delete-orphan",
    )
    scheduled_tasks = relationship(
        "ScheduledTask", back_populates="server", lazy="select",
        cascade="all, delete-orphan",
    )
    metrics = relationship(
        "ServerMetric", back_populates="server", lazy="select",
        cascade="all, delete-orphan",
    )


class Backup(Base):
    __tablename__ = "backups"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    server_id: Mapped[str] = mapped_column(String, ForeignKey("minecraft_servers.id"))
    name: Mapped[str] = mapped_column(String(256))
    path: Mapped[str] = mapped_column(String(512))
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(16), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    server = relationship("MinecraftServer", back_populates="backups")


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
