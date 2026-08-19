import os
import logging

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from core.config import settings

logger = logging.getLogger(__name__)

os.makedirs(settings.DATA_DIR, exist_ok=True)
os.makedirs(settings.SERVERS_DIR, exist_ok=True)
os.makedirs(settings.BACKUP_DIR, exist_ok=True)
os.makedirs(settings.JAVA_DIR, exist_ok=True)

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.APP_DEBUG,
    connect_args={"check_same_thread": False},
)

AsyncSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def _run_migrations(conn):
    migrations = [
        "ALTER TABLE users ADD COLUMN language_preference VARCHAR(16) NOT NULL DEFAULT ''",
        "ALTER TABLE backups ADD COLUMN profile_id VARCHAR",
        "ALTER TABLE backup_profiles ADD COLUMN compression_mode VARCHAR(16) NOT NULL DEFAULT 'preset'",
        "ALTER TABLE backup_profiles ADD COLUMN compression_preset VARCHAR(16) NOT NULL DEFAULT 'medium'",
        "ALTER TABLE backup_profiles ADD COLUMN storage_path VARCHAR(512) NOT NULL DEFAULT ''",
        "ALTER TABLE backup_profiles ADD COLUMN storage_targets TEXT NOT NULL DEFAULT '[]'",
        "ALTER TABLE backup_profiles ADD COLUMN retry_limit INTEGER NOT NULL DEFAULT 2",
        "ALTER TABLE backups ADD COLUMN profile_name VARCHAR(128) NOT NULL DEFAULT ''",
        "ALTER TABLE backups ADD COLUMN format VARCHAR(16) NOT NULL DEFAULT 'zip'",
        "ALTER TABLE backups ADD COLUMN checksum_md5 VARCHAR(64) NOT NULL DEFAULT ''",
        "ALTER TABLE backups ADD COLUMN checksum_sha256 VARCHAR(64) NOT NULL DEFAULT ''",
        "ALTER TABLE backups ADD COLUMN checksum_verified BOOLEAN NOT NULL DEFAULT 0",
        "ALTER TABLE backups ADD COLUMN verification_log TEXT NOT NULL DEFAULT '{}'",
        # [改修④] Bedrock の server-portv6 / Java の query.port を個別管理するための
        # サブポートカラム。NULL = 未設定 (Bedrock は port+1 / Java は port と同値で同期)。
        "ALTER TABLE minecraft_servers ADD COLUMN port_secondary INTEGER",
        # [今回追加] サーバー最終起動日時。NULL = 未起動。
        # 既存 DB へは「カラムが既にある場合は失敗して握りつぶす」従来の軽量マイグレーションで追加される。
        "ALTER TABLE minecraft_servers ADD COLUMN last_started_at DATETIME",
        # [改修①] サーバー単位の起動ファイル名 (Java=jar名 / Bedrock=実行ファイル名)。
        # 既定値 "server.jar" は既存 jar_file と整合させるための初期値。
        "ALTER TABLE minecraft_servers ADD COLUMN launch_file VARCHAR(256) NOT NULL DEFAULT 'server.jar'",
        # [改修③] Fabric loader / installer バージョンを jvm_args から分離。
        "ALTER TABLE minecraft_servers ADD COLUMN fabric_loader_version VARCHAR(64) NOT NULL DEFAULT ''",
        "ALTER TABLE minecraft_servers ADD COLUMN fabric_installer_version VARCHAR(64) NOT NULL DEFAULT ''",
        # [今回追加] ユーザー管理基盤の拡張カラム。
        # 既存 DB へは従来通り「失敗したら握りつぶす」軽量マイグレーションで追加される。
        "ALTER TABLE users ADD COLUMN permission_level INTEGER NOT NULL DEFAULT 100",
        "ALTER TABLE users ADD COLUMN updated_at DATETIME",
        "ALTER TABLE users ADD COLUMN token_invalid_before DATETIME",
        # 既存 admin は最上位レベル 1 に引き上げる (一般ユーザーは既定 100 のまま)。
        "UPDATE users SET permission_level = 1 WHERE role = 'admin'",
    ]
    for stmt in migrations:
        try:
            await conn.execute(text(stmt))
            logger.info("Migration applied: %s...", stmt[:60])
        except Exception:
            pass


async def init_db():
    import models  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await _run_migrations(conn)
    logger.info("Database initialized")


async def create_default_admin():
    from sqlalchemy import select

    from core.security import hash_password
    from models import User

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(User).where(User.username == "admin"))
        if result.scalar_one_or_none() is None:
            admin = User(
                username="admin",
                hashed_password=hash_password("admin"),
                display_name="管理者",
                role="admin",
                is_active=True,
                # [今回追加] 初期 admin は最上位の権限レベル。
                permission_level=1,
            )
            db.add(admin)
            await db.commit()
            logger.info("Default admin user created (admin/admin)")


async def get_db():
    async with AsyncSessionLocal() as session:
        yield session
