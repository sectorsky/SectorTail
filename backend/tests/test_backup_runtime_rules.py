# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests for how many backups are kept and for the commands that run before and after a backup.
JA: バックアップを残す回数と、前後に実行するコマンドの扱いの検証。
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from database import Base
from models import Backup, BackupProfile, MinecraftServer, User
from services import app_settings_helper, backup_runtime
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


@pytest.mark.asyncio
@pytest.mark.parametrize(("keep_count", "remaining"), [(-1, 6), (0, 3), (2, 2)])
async def test_only_zero_follows_the_shared_backup_count(tmp_path: Path, monkeypatch, keep_count: int, remaining: int):
    """
    EN: 0 uses the app-wide count, while -1 keeps every backup.
    JA: 0 は全体設定の回数に従い、-1 はすべて残す。
    """

    async def _shared_count(key: str, default: int, **_kwargs) -> int:
        return 3 if key == "backup_max_count" else default

    monkeypatch.setattr(app_settings_helper, "get_app_setting_int", _shared_count)
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'keep.db'}")
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with async_sessionmaker(engine, expire_on_commit=False)() as db:
            db.add(MinecraftServer(id="srv", name="srv", server_type="paper", mc_version="1.21", directory=str(tmp_path)))
            profile = BackupProfile(id="p", server_id="srv", name="p", max_keep_count=keep_count)
            db.add(profile)
            now = datetime.now(timezone.utc)
            for index in range(6):
                db.add(Backup(id=f"b{index}", server_id="srv", profile_id="p", name=f"b{index}", path="", format="zip",
                              size_bytes=1, status="done", created_at=now - timedelta(hours=index)))
            await db.commit()
            await backup_runtime.cleanup_old_backups(db, "srv", profile)
            assert await db.scalar(select(func.count()).select_from(Backup)) == remaining
    finally:
        await engine.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize("status", ["running", "stopped"])
async def test_minecraft_commands_never_reach_the_host_shell(monkeypatch, status: str):
    """
    EN: Announcements go to a running server, save commands are left to the snapshot step, and the rest runs on the host.
    JA: 案内は動いているサーバーへ送り、保存のコマンドは実行せず、それ以外だけをホストで実行する。
    """
    sent: list[str] = []
    shell: list[str] = []

    async def _send(command: str) -> bool:
        sent.append(command)
        return True

    async def _shell(command: str) -> None:
        shell.append(command)

    monkeypatch.setattr(backup_runtime, "run_shell_command", _shell)
    commands = ["say Backup", "save-off", "save-all flush", "save-on", "echo done"]
    proc = SimpleNamespace(status=status, server_id="srv", send_command=_send)
    await backup_runtime.execute_tasks(proc, [{"type": "command", "command": command} for command in commands])

    assert sent == (["say Backup"] if status == "running" else [])
    assert shell == ["echo done"]


@pytest.mark.asyncio
async def test_deleting_settings_keeps_the_backups_made_with_them(tmp_path: Path):
    """
    EN: Settings that already produced backups can be deleted, and those backups stay in the history.
    JA: すでにバックアップを作った設定も消すことができ、作ったバックアップは履歴に残る。
    """
    from routers.backup import delete_profile
    from sqlalchemy import event

    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'delete.db'}")
    event.listen(engine.sync_engine, "connect", lambda conn, _record: conn.execute("PRAGMA foreign_keys=ON"))
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with async_sessionmaker(engine, expire_on_commit=False)() as db:
            user = User(id="admin", username="admin", hashed_password="x", role="admin")
            db.add_all([user, MinecraftServer(id="srv", name="srv", server_type="paper", mc_version="1.21", directory=str(tmp_path))])
            await db.flush()
            db.add(BackupProfile(id="p", server_id="srv", name="p"))
            await db.flush()
            db.add(Backup(id="b", server_id="srv", profile_id="p", name="b", path="", format="zip", size_bytes=1, status="done"))
            await db.commit()

            await delete_profile(server_id="srv", profile_id="p", db=db, current_user=user)

            assert (await db.execute(select(Backup.id, Backup.profile_id))).all() == [("b", None)]
            assert await db.scalar(select(func.count()).select_from(BackupProfile)) == 0
    finally:
        await engine.dispose()
