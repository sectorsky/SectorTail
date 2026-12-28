# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Common pytest configuration, path setups, and shared test fixtures.
JA: バックエンドテストスイート共通のpytest設定、インポートパス、および共有フィクスチャ。
"""

# ruff: noqa: E402

from __future__ import annotations

import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path

_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

# EN: Point the app at a throwaway database before it is imported. Tests that call init_db() would otherwise
#     run schema migrations against the developer's real database configured in .env.
# JA: アプリの import 前に接続先を使い捨ての DB へ切り替える。init_db() を呼ぶテストが、.env で指定された
#     開発者の実データベースに対してマイグレーションを実行してしまうことを防ぐ。
_TEST_DB_DIR = tempfile.mkdtemp(prefix="sectortail-tests-")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_TEST_DB_DIR).as_posix()}/app.db"
atexit.register(shutil.rmtree, _TEST_DB_DIR, ignore_errors=True)

import pytest
import pytest_asyncio
from core.security import create_access_token, get_current_user, hash_password, require_admin
from database import Base, get_db
from httpx import ASGITransport, AsyncClient
from main import app
from models import User
from sqlalchemy import event, select
from sqlalchemy.engine import Engine
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


@event.listens_for(Engine, "connect")
def _skip_disk_sync_for_throwaway_databases(dbapi_connection, _connection_record):
    """
    EN: Stop SQLite from waiting for the disk on every commit. Test databases need not survive a power failure,
        and creating the schema per test otherwise forces hundreds of thousands of flushes, which is slow on Windows.
    JA: コミットごとのディスク同期待ちを省く。テスト用 DB は停電後に残る必要がなく、テストごとのスキーマ作成で
        数十万回の書き込み同期が発生すると、特に Windows で遅くなるためである。
    """
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA synchronous=OFF")
    finally:
        cursor.close()


@pytest.fixture(autouse=True)
def isolate_test_storage_dirs(tmp_path, monkeypatch):
    """
    EN: Redirect reset backup and item asset cache directories into tmp_path so tests never pollute the workspace.
    JA: 初期化バックアップおよびアイテムアセットキャッシュの出力先を tmp_path へ隔離し、テスト実行によるワークスペース汚染を防止する。
    """
    from core.config import settings
    from services import item_asset_service, item_icon_queue, world_manager

    monkeypatch.setattr(world_manager, "_RESET_BACKUP_DIR", str(tmp_path / "backups" / "dimension_resets"))
    monkeypatch.setattr(item_asset_service, "_CACHE_BASE_DIR", str(tmp_path / "data" / "cache" / "item_assets"))
    monkeypatch.setattr(item_icon_queue, "_CACHE_BASE_DIR", str(tmp_path / "data" / "cache" / "item_assets"))
    monkeypatch.setattr(settings, "BACKUP_DIR", str(tmp_path / "backups"))


@pytest.fixture(autouse=True)
def forget_settings_changed_in_app():
    """
    EN: Return the shared settings object to its initial values, so a setting saved by one test cannot affect another.
    JA: 共通の設定オブジェクトを初期値に戻し、あるテストで保存した設定が別のテストに影響しないようにする。
    """
    from services import runtime_settings

    yield
    runtime_settings.restore_initial_values()


@pytest_asyncio.fixture
async def db_session(tmp_path):
    """
    EN: Provide an isolated async database session backed by a temporary SQLite file.
    JA: 一時SQLiteファイルによる分離された非同期テスト用データベースセッションを提供する。
    """
    test_db = tmp_path / "test_suite.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{test_db}")
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        session_factory = async_sessionmaker(engine, expire_on_commit=False)
        async with session_factory() as session:
            yield session
    finally:
        await engine.dispose()


@pytest_asyncio.fixture
async def admin_user(db_session):
    """
    EN: Ensure and provide an admin user instance.
    JA: 管理者ユーザーインスタンスを取得または作成して提供する。
    """
    result = await db_session.execute(select(User).where(User.username == "test_admin"))
    user = result.scalar_one_or_none()
    if not user:
        user = User(
            username="test_admin",
            hashed_password=hash_password("test_admin_pass"),
            role="admin",
            is_active=True,
        )
        db_session.add(user)
        await db_session.commit()
        await db_session.refresh(user)
    return user


@pytest.fixture
def admin_token(admin_user):
    """
    EN: Generate a valid JWT access token for admin user.
    JA: 管理者ユーザー用の有効なJWTアクセストークンを生成する。
    """
    return create_access_token({"sub": admin_user.username, "role": "admin"})


@pytest_asyncio.fixture
async def async_client(db_session, admin_user):
    """
    EN: Provide an async HTTP test client connected to the FastAPI application.
    JA: FastAPIアプリケーションに接続された非同期HTTPテストクライアントを提供する。
    """

    async def _test_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _test_get_db
    app.dependency_overrides[get_current_user] = lambda: admin_user
    app.dependency_overrides[require_admin] = lambda: admin_user

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client

    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(get_current_user, None)
    app.dependency_overrides.pop(require_admin, None)
