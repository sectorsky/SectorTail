# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests that deleting a server answers at once, deletes its files in the background, and tells how that ended.
JA: サーバーの削除がすぐに応答し、ファイルを裏で削除して、その結果を知らせることを検証するテスト。
"""

import asyncio
import json
import os
import threading

import database
import pytest
import pytest_asyncio
from core.config import settings
from core.security import get_current_user, require_reauth
from main import app
from models import MinecraftServer, Notification, User
from services import import_session_service, server_removal
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

REMOVING = "i18n:notifications.server_files_removing"
REMOVED = "i18n:notifications.server_files_removed"
LEFT = "i18n:notifications.server_files_left"


@pytest_asyncio.fixture
async def world(db_session, tmp_path, monkeypatch):
    user = User(id="u", username="op", hashed_password="x", role="admin", is_active=True)
    root = tmp_path / "servers"
    folder = root / "big"
    (folder / "world").mkdir(parents=True)
    for number in range(20):
        (folder / "world" / f"{number}.mca").write_text("x", encoding="utf-8")
    db_session.add_all([user, MinecraftServer(id="s", name="big", server_type="paper", port=27000, directory=str(folder))])
    await db_session.commit()
    monkeypatch.setattr(settings, "SERVERS_DIR", str(root))
    monkeypatch.setattr(database, "AsyncSessionLocal", async_sessionmaker(db_session.bind, expire_on_commit=False))
    monkeypatch.setattr(server_removal, "_active", set())
    monkeypatch.setattr(server_removal, "_unremovable", set())
    app.dependency_overrides[get_current_user] = app.dependency_overrides[require_reauth] = lambda: user
    yield folder
    await server_removal.wait_for_all()
    app.dependency_overrides.pop(get_current_user, None)
    app.dependency_overrides.pop(require_reauth, None)


async def _told(db_session) -> list[tuple[str, str]]:
    db_session.expire_all()
    rows = (await db_session.execute(select(Notification).where(Notification.detail.contains("removing")))).scalars()
    return [(row.status, row.message) for row in rows]


@pytest.mark.asyncio
async def test_the_answer_does_not_wait_for_the_files(async_client, db_session, world, monkeypatch):
    gate, original = threading.Event(), server_removal.remove_tree
    monkeypatch.setattr(server_removal, "remove_tree", lambda path: (gate.wait(10), original(path)))
    try:
        response = await asyncio.wait_for(async_client.delete("/api/servers/s?delete_files=true"), timeout=5)
        assert response.json() == {"message": "i18n:api.servers.deleted_removing_files", "removing_files": True}
        assert not world.exists()
        assert await db_session.scalar(select(MinecraftServer.id)) is None
        assert await _told(db_session) == [("running", REMOVING)]
    finally:
        gate.set()
    await server_removal.wait_for_all()
    assert await _told(db_session) == [("success", REMOVED)]
    assert os.listdir(world.parent / ".import-staging") == []


@pytest.mark.asyncio
async def test_files_are_kept_unless_asked_for(async_client, db_session, world):
    response = await async_client.delete("/api/servers/s")
    assert response.json() == {"message": "i18n:api.servers.deleted"}
    assert len(os.listdir(world / "world")) == 20
    assert await _told(db_session) == []


@pytest.mark.asyncio
async def test_a_folder_that_cannot_be_moved_is_deleted_where_it_is(async_client, db_session, world, monkeypatch):
    def refuse(*_args):
        raise PermissionError("in use")

    monkeypatch.setattr(server_removal.os, "rename", refuse)
    await async_client.delete("/api/servers/s?delete_files=true")
    await server_removal.wait_for_all()
    assert not world.exists()
    assert await _told(db_session) == [("success", REMOVED)]


@pytest.mark.asyncio
async def test_a_failure_names_the_place_and_deletes_the_rest(async_client, db_session, world, monkeypatch):
    unlink = os.unlink

    def refuse_one(path, *args, **kwargs):
        if str(path).endswith("7.mca") and "17" not in str(path):
            raise PermissionError(13, "denied", str(path))
        return unlink(path, *args, **kwargs)

    monkeypatch.setattr(os, "unlink", refuse_one)
    await async_client.delete("/api/servers/s?delete_files=true")
    await server_removal.wait_for_all()
    ((status, message),) = await _told(db_session)
    assert (status, message.split("?")[0]) == ("failed", LEFT)
    left = world.parent / ".import-staging" / ".trash-s"
    assert os.listdir(left / "world") == ["7.mca"]
    # EN: The periodic cleanup does not fail on the same folder again and again.
    # JA: 定期整理が、同じフォルダで何度も失敗しないこと。
    assert server_removal.is_handled(left)


@pytest.mark.asyncio
async def test_the_folder_of_all_servers_is_never_deleted(async_client, db_session, world):
    (await db_session.get(MinecraftServer, "s")).directory = str(world.parent)
    await db_session.commit()
    await async_client.delete("/api/servers/s?delete_files=true")
    await server_removal.wait_for_all()
    assert len(os.listdir(world / "world")) == 20
    assert [status for status, _ in await _told(db_session)] == ["failed"]


@pytest.mark.asyncio
@pytest.mark.parametrize("place, status, remains", [("trash", "success", False), ("elsewhere", "failed", True), ("gone", "success", False)])
async def test_a_deletion_cut_off_by_a_restart_goes_on(db_session, world, place, status, remains):
    trash = world.parent / ".import-staging" / ".trash-s"
    trash.parent.mkdir()
    if place != "elsewhere":
        os.rename(world, trash)
    folder = {"trash": trash, "elsewhere": world, "gone": trash.with_name(".trash-x")}[place]
    db_session.add(
        Notification(
            id="n",
            type="server",
            title="t",
            status="failed",
            message="i18n:notifications.interrupted_by_restart",
            detail=json.dumps({"removing": str(folder)}),
        )
    )
    await db_session.commit()
    await server_removal.resume_on_boot()
    await server_removal.wait_for_all()
    assert [row[0] for row in await _told(db_session)] == [status]
    assert folder.exists() is remains


def test_the_cleanup_leaves_running_deletions_alone(world_free_trash):
    folder = world_free_trash
    server_removal._active.add(str(folder))
    try:
        import_session_service._remove_discarded_staging()
        assert folder.exists()
    finally:
        server_removal._active.discard(str(folder))
    import_session_service._remove_discarded_staging()
    assert not folder.exists()


@pytest.fixture
def world_free_trash(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "SERVERS_DIR", str(tmp_path / "servers"))
    folder = tmp_path / "servers" / ".import-staging" / ".trash-old"
    folder.mkdir(parents=True)
    return folder
