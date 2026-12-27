# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests that finished file operations are told to the person who did them, and only to that person.
JA: 終わったファイル操作が、操作した本人だけに知らされることを検証するテスト。
"""

import json
from pathlib import Path

import database
import pytest
import pytest_asyncio
from core.security import get_current_user
from main import app
from models import MinecraftServer, Notification, User
from routers import files
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

LANG = Path(__file__).resolve().parents[2] / "data" / "lang"


@pytest_asyncio.fixture
async def folder(db_session, tmp_path, monkeypatch):
    user = User(id="u", username="op", hashed_password="x", role="admin", is_active=True)
    db_session.add_all([user, MinecraftServer(id="s", name="s", server_type="paper", port=27000, directory=str(tmp_path))])
    await db_session.commit()
    monkeypatch.setattr(database, "AsyncSessionLocal", async_sessionmaker(db_session.bind, expire_on_commit=False))
    app.dependency_overrides[get_current_user] = lambda: user
    yield tmp_path
    app.dependency_overrides.pop(get_current_user, None)


@pytest.mark.asyncio
async def test_each_operation_is_told_once(async_client, db_session, folder):
    for name in ("one.txt", "two.txt", "three.txt"):
        (folder / name).write_text("x", encoding="utf-8")
    calls = [
        async_client.post("/api/files/s/mkdir", json={"path": "a&b=c"}),
        async_client.post("/api/files/s/compress", json={"paths": ["one.txt"], "dest_name": "all.zip"}),
        async_client.delete("/api/files/s/delete", params={"path": "one.txt"}),
        async_client.post("/api/files/s/batch-delete", json={"paths": ["two.txt", "three.txt"]}),
        async_client.post("/api/files/s/batch-download", json={"paths": ["all.zip", "a&b=c"]}),
    ]
    for call in calls:
        assert (await call).status_code == 200
    rows = (await db_session.execute(select(Notification).order_by(Notification.created_at))).scalars().all()
    assert [row.message for row in rows] == [
        "i18n:files.notif_created_dir?path=a%26b%3Dc",
        "i18n:files.notif_archive_created?name=all.zip",
        "i18n:files.notif_deleted?path=one.txt",
        "i18n:files.notif_deleted_many?count=2",
        "i18n:files.notif_prepared_items?count=2",
    ]
    assert {(row.type, row.status, row.user_id, row.server_id) for row in rows} == {("file", "success", "u", "s")}
    texts = json.loads((LANG / "ja_JP.json").read_text(encoding="utf-8"))["files"]
    assert all(row.title.removeprefix("i18n:files.") in texts for row in rows)


@pytest.mark.asyncio
async def test_a_failed_notification_does_not_fail_the_operation(async_client, db_session, folder, monkeypatch):
    async def refuse(*_args, **_kwargs):
        raise RuntimeError("database is locked")

    monkeypatch.setattr(files.NotificationService, "create", refuse)
    assert (await async_client.post("/api/files/s/mkdir", json={"path": "new"})).status_code == 200
    assert (folder / "new").is_dir()
