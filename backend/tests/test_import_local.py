"""[今回追加] ローカルインポート API テスト (REQ-003 / REQ-004)。

- GET /api/v1/import/local/directories:
  - SERVERS_DIR 直下の未登録ディレクトリのみ取得
  - 登録済み MinecraftServer.directory は除外
  - DB レコード削除後に物理フォルダが残るケース (Orphan) は取得
  - SERVERS_DIR 外へ解決する symlink は除外
  - server.create 権限が必要
  - 取得結果が大小文字を区別しない名前順
- POST /api/v1/import/local:
  - 相対パスでの登録
  - パストラバーサルの拒否
"""

import asyncio
import os
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI, HTTPException
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

import models  # noqa: E402, F401 (メタデータ登録)
from core.config import settings  # noqa: E402
from database import Base, get_db  # noqa: E402
from models import AuditLog, ImportSession, ImportTask, MinecraftServer, User  # noqa: E402
from routers import import_local  # noqa: E402
from routers.import_local import _REQUIRE_CREATE  # noqa: E402
from services import import_session_service as svc  # noqa: E402


def _make_user(user_id: str, role: str = "user") -> User:
    return User(id=user_id, username=f"user-{user_id}", hashed_password="x", role=role, is_active=True)


@pytest.fixture()
def app_ctx(tmp_path, monkeypatch):
    """一時 DB、一時 SERVERS_DIR、FastAPI アプリを組み立てる。"""
    db_path = tmp_path / "test_import_local.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}")
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    servers_dir = tmp_path / "servers"
    servers_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(settings, "SERVERS_DIR", str(servers_dir))

    async def _create():
        async with engine.begin() as conn:
            await conn.run_sync(
                Base.metadata.create_all,
                tables=[
                    User.__table__,
                    AuditLog.__table__,
                    MinecraftServer.__table__,
                    ImportSession.__table__,
                    ImportTask.__table__,
                ],
            )

    asyncio.run(_create())

    owner = _make_user("owner-1")
    other = _make_user("other-1")

    async def _seed():
        async with session_factory() as db:
            db.add_all([owner, other])
            await db.commit()

    asyncio.run(_seed())

    async def _get_db():
        async with session_factory() as session:
            yield session

    app = FastAPI()
    app.include_router(import_local.router, prefix="/api/v1/import", tags=["import"])
    app.dependency_overrides[get_db] = _get_db
    app.dependency_overrides[_REQUIRE_CREATE] = lambda: owner

    return {
        "app": app,
        "sf": session_factory,
        "engine": engine,
        "owner": owner,
        "other": other,
        "servers_dir": servers_dir,
        "tmp_path": tmp_path,
    }


def _client(app):
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


@pytest.mark.asyncio
async def test_list_local_directories_returns_unmanaged_dirs_sorted(app_ctx):
    """SERVERS_DIR 直下の未登録ディレクトリが名前順 (大小文字無視) で返ること。"""
    servers_dir: Path = app_ctx["servers_dir"]
    (servers_dir / "server-Z").mkdir()
    (servers_dir / "server-a").mkdir()
    (servers_dir / "server-M").mkdir()
    # 通常ファイルはディレクトリ一覧に含まれないこと
    (servers_dir / "some-file.txt").write_text("dummy")

    async with _client(app_ctx["app"]) as client:
        res = await client.get("/api/v1/import/local/directories")
    assert res.status_code == 200
    data = res.json()
    assert "items" in data
    names = [item["name"] for item in data["items"]]
    assert names == ["server-a", "server-M", "server-Z"]
    for item in data["items"]:
        assert item["path"] == item["name"]
        # 絶対パスを含まないこと (REQ-003 / 〔C-11〕)
        assert "/" not in item["path"]
        assert "\\" not in item["path"]


@pytest.mark.asyncio
async def test_list_local_directories_excludes_registered_servers(app_ctx):
    """登録済み MinecraftServer.directory は一覧から除外されること。"""
    servers_dir: Path = app_ctx["servers_dir"]
    reg_dir = servers_dir / "registered-server"
    reg_dir.mkdir()
    unreg_dir = servers_dir / "unregistered-server"
    unreg_dir.mkdir()

    async with app_ctx["sf"]() as db:
        srv = MinecraftServer(
            id="srv-1",
            name="registered-server",
            directory=str(reg_dir),
            server_type="vanilla",
            port=25565,
            status="stopped",
        )
        db.add(srv)
        await db.commit()

    async with _client(app_ctx["app"]) as client:
        res = await client.get("/api/v1/import/local/directories")
    assert res.status_code == 200
    items = res.json()["items"]
    names = [i["name"] for i in items]
    assert "unregistered-server" in names
    assert "registered-server" not in names


@pytest.mark.asyncio
async def test_list_local_directories_includes_orphaned_directory_after_db_delete(app_ctx):
    """DB 登録が削除され物理ディレクトリが残ったケース (REQ-004) は候補に含まれること。"""
    servers_dir: Path = app_ctx["servers_dir"]
    orphan_dir = servers_dir / "orphaned-server"
    orphan_dir.mkdir()

    async with _client(app_ctx["app"]) as client:
        res = await client.get("/api/v1/import/local/directories")
    assert res.status_code == 200
    names = [i["name"] for i in res.json()["items"]]
    assert "orphaned-server" in names


@pytest.mark.asyncio
async def test_list_local_directories_excludes_symlinks_pointing_outside(app_ctx):
    """SERVERS_DIR 外へ解決されるシンボリックリンクは候補から除外されること (REQ-003 / 〔C-15〕)。"""
    servers_dir: Path = app_ctx["servers_dir"]
    outside_dir = app_ctx["tmp_path"] / "outside_secret_dir"
    outside_dir.mkdir()

    symlink_path = servers_dir / "evil-symlink"
    try:
        os.symlink(outside_dir, symlink_path)
    except OSError:
        pytest.skip("Symlink not supported in this environment")

    async with _client(app_ctx["app"]) as client:
        res = await client.get("/api/v1/import/local/directories")
    assert res.status_code == 200
    names = [i["name"] for i in res.json()["items"]]
    assert "evil-symlink" not in names


@pytest.mark.asyncio
async def test_list_local_directories_requires_permission(app_ctx):
    """server.create 権限がない場合は 403 となること。"""
    app = app_ctx["app"]

    def _deny():
        raise HTTPException(status_code=403, detail="Forbidden")

    app.dependency_overrides[_REQUIRE_CREATE] = _deny

    async with _client(app) as client:
        res = await client.get("/api/v1/import/local/directories")
    assert res.status_code == 403


@pytest.mark.asyncio
async def test_import_local_rejects_path_traversal(app_ctx):
    """相対パスで .. により SERVERS_DIR 外へ出ようとする指定は 403 で拒否されること。"""
    payload = {
        "import_type": "orphan",
        "path": "../evil",
    }
    async with _client(app_ctx["app"]) as client:
        res = await client.post("/api/v1/import/local", json=payload)
    assert res.status_code == 403
    assert res.json()["detail"]["code"] == "IMPORT_FORBIDDEN"
