# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Shared setup for tests that run whole backups: a server with a world, a profile, and a scripted server process.
JA: バックアップ全体を実行するテストの共通準備。ワールドを持つサーバー、設定、台本どおりに動くサーバープロセスを用意する。
"""

from __future__ import annotations

import asyncio
import functools
import random
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from core.config import settings
from database import Base
from httpx import ASGITransport, AsyncClient
from models import Backup, BackupProfile, MinecraftServer, Notification, User
from services.minecraft import MinecraftManager
from services.storage_service import StorageService
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

SERVER_ID = "srv"


@functools.cache
def _server_files() -> dict[str, bytes]:
    noise = random.Random(7)
    return {
        "server.properties": b"motd=hello\nserver-port=25570\n",
        "plugins/config.yml": b"a: 1\n",
        "mods/big.jar": noise.randbytes(200_000),
        "world/level.dat": b"level",
        "world/region/r.0.0.mca": noise.randbytes(1_300_000),
        "world/playerdata/p.dat": b"player",
    }


def server_files() -> dict[str, bytes]:
    return dict(_server_files())


def write_files(folder: Path, files: dict[str, bytes]) -> None:
    for rel, data in files.items():
        path = folder / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def read_files(folder: Path) -> dict[str, bytes]:
    return {path.relative_to(folder).as_posix(): path.read_bytes() for path in folder.rglob("*") if path.is_file()}


class FakeProcess:
    """
    EN: Java server that confirms save commands in its log and notes every command.
    JA: 保存コマンドにログで応答し、受け取ったコマンドを記録する Java サーバー。
    """

    def __init__(self, folder: Path, status: str = "running"):
        self.server_id = SERVER_ID
        self.server_dir = str(folder)
        self.server_type = "paper"
        self.status = status
        self.process = object()
        self.log_buffer: list[str] = []
        self.events: list[str] = []
        self.confirms_flush = True
        self.last_start_error = ""

    async def send_command(self, command: str) -> bool:
        self.events.append(command)
        replies = {"save-off": "Automatic saving is now disabled", "save-all flush": "Saved the game"}
        if command in replies and (command != "save-all flush" or self.confirms_flush):
            self.log_buffer.append(replies[command])
        return True

    async def stop(self) -> bool:
        self.events.append("stop")
        self.status = "stopped"
        return True

    async def start(self) -> bool:
        self.events.append("start")
        self.status = "running"
        return True


@asynccontextmanager
async def backup_world(tmp_path: Path, monkeypatch, *, process: str = ""):
    """
    EN: Yield (session, server folder, process) backed by a database of its own.
    JA: 専用のデータベースを使う (セッション, サーバーのフォルダ, プロセス) を渡す。
    """
    import database

    monkeypatch.setattr(settings, "BACKUP_DIR", str(tmp_path / "backups"))
    monkeypatch.setattr("services.backup_delivery.RETRY_DELAYS_SECONDS", (0.0,))
    folder = tmp_path / "server"
    write_files(folder, server_files())
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'backup.db'}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(database, "AsyncSessionLocal", factory)
    proc = FakeProcess(folder, process) if process else None
    monkeypatch.setattr(MinecraftManager, "get", classmethod(lambda _cls, _server_id: proc))
    outside = asyncio.all_tasks()
    try:
        async with factory() as db:
            db.add(MinecraftServer(id=SERVER_ID, name="srv", server_type="paper", mc_version="1.21", directory=str(folder), port=25570))
            await db.commit()
            yield db, folder, proc
    finally:
        # EN: A finished backup tells Discord in the background, which still uses the database.
        # JA: 保存が終わると、裏で Discord への通知が動き、まだデータベースを使っている。
        if running := asyncio.all_tasks() - outside:
            await asyncio.wait(running, timeout=5)
        await engine.dispose()


@asynccontextmanager
async def api_client(db: AsyncSession, role: str = "admin"):
    """
    EN: Client for the real routes, signed in as a user with this role and using the test database.
    JA: このロールの利用者としてログインし、テスト用データベースを使う、実際のルート向けのクライアント。
    """
    import database
    from core.security import get_current_user
    from database import get_db
    from main import app

    async def _get_db():
        async with database.AsyncSessionLocal() as session:
            yield session

    user = await db.get(User, "tester")
    if user is None:
        user = User(id="tester", username="tester", hashed_password="x", role=role)
        db.add(user)
        await db.commit()
    app.dependency_overrides[get_db] = _get_db
    app.dependency_overrides[get_current_user] = lambda: user
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_current_user, None)


async def make_profile(db: AsyncSession, targets: list[dict[str, Any]], **values: Any) -> BackupProfile:
    ordered = [{**target, "priority": index + 1} for index, target in enumerate(targets)]
    profile = BackupProfile(
        server_id=SERVER_ID, name="Nightly",
        storage_targets=StorageService.to_storage_json(ordered),
        **{"retry_limit": 0, "compression_preset": "low", **values},
    )
    db.add(profile)
    await db.commit()
    return profile


async def run_backup(db: AsyncSession, profile: BackupProfile) -> tuple[bool, Backup | None, Notification]:
    """
    EN: Run the profile and return (result, newest record, notification).
    JA: 設定を実行し、(結果, 最新の記録, お知らせ) を返す。
    """
    from services.backup_runtime import execute_profile_backup
    from services.notification_service import NotificationService

    server = await db.get(MinecraftServer, SERVER_ID)
    notif = await NotificationService.create(db, type="backup", title="t", message="m", server_id=SERVER_ID)
    ok = await execute_profile_backup(db, profile, server, notif.id)
    fresh = {"populate_existing": True}
    query = select(Backup).order_by(Backup.created_at.desc(), Backup.name.desc())
    rows = (await db.execute(query, execution_options=fresh)).scalars().all()
    return ok, rows[0] if rows else None, await db.get(Notification, notif.id, populate_existing=True)


def local_files() -> list[str]:
    """
    EN: Every file below BACKUP_DIR, including hidden and temporary ones.
    JA: BACKUP_DIR 以下のすべてのファイル。隠しファイルと一時ファイルも含む。
    """
    root = Path(settings.BACKUP_DIR)
    return sorted(path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file())
