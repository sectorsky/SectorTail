"""
Database setup with SQLAlchemy async
"""
import os
import logging
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import text
from core.config import settings

logger = logging.getLogger(__name__)

# データディレクトリ作成
os.makedirs(settings.DATA_DIR, exist_ok=True)
os.makedirs(settings.SERVERS_DIR, exist_ok=True)
os.makedirs(settings.BACKUP_DIR, exist_ok=True)
os.makedirs(settings.JAVA_DIR, exist_ok=True)

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.APP_DEBUG,
    connect_args={"check_same_thread": False},
)

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    pass


async def _run_migrations(conn):
    """
    既存DBに対して新カラムを安全に追加するマイグレーション。
    SQLite は ALTER TABLE ADD COLUMN のみサポート（DROP/RENAME 不可）。
    カラムが既に存在する場合は OperationalError を無視する。
    """
    migrations = [
        # i18n: ユーザーごとの言語設定カラム
        "ALTER TABLE users ADD COLUMN language_preference VARCHAR(16) NOT NULL DEFAULT ''",
    ]
    for stmt in migrations:
        try:
            await conn.execute(text(stmt))
            logger.info(f"Migration applied: {stmt[:60]}...")
        except Exception:
            # カラムが既に存在する場合など — 無視して続行
            pass


async def init_db():
    """テーブル作成 + マイグレーション"""
    import models  # noqa: F401 - models must be imported before create_all
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await _run_migrations(conn)
    logger.info("Database initialized")


async def create_default_admin():
    """初期管理者ユーザー admin/admin を作成"""
    from models import User
    from sqlalchemy import select
    # 循環参照回避のため、関数内でインポート
    from core.security import hash_password

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(User).where(User.username == "admin"))
        if result.scalar_one_or_none() is None:
            admin = User(
                username="admin",
                hashed_password=hash_password("admin"),
                display_name="管理者",
                role="admin",
                is_active=True,
            )
            db.add(admin)
            await db.commit()
            logger.info("Default admin user created (admin/admin)")


async def get_db():
    async with AsyncSessionLocal() as session:
        yield session
