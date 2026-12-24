# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests for server groups: who may change them, simultaneous edits, and what happens when servers move or go away.
JA: サーバーグループのテスト。変更できる人、同時の編集、サーバーを移動・削除したときの扱いを検証する。
"""

from __future__ import annotations

import pytest
import pytest_asyncio
from core.dependencies import get_current_user
from database import _run_migrations
from main import app
from models import AuditLog, MinecraftServer, ServerGroup, User
from services import permission_service as perms
from services import server_group_service as groups
from sqlalchemy import insert, inspect, select, text
from sqlalchemy.ext.asyncio import create_async_engine

URL = "/api/server-groups"


@pytest_asyncio.fixture
async def servers(db_session, tmp_path):
    for order, name in enumerate("abcd"):
        (tmp_path / name).mkdir()
        db_session.add(
            MinecraftServer(id=name, name=name, server_type="paper", mc_version="1.21", port=26000 + order, directory=str(tmp_path / name), sort_order=order)
        )
    await db_session.commit()


@pytest.fixture
def as_helper(monkeypatch):
    """
    EN: Sign in as a user who sees `visible` and may change `editable`.
    JA: `visible` を閲覧でき、`editable` を変更できる利用者としてログインする。
    """

    def switch(visible: str, editable: str):
        async def allowed(_db, _user):
            return set(visible)

        async def has(_db, _user, key, server_id):
            return server_id in (editable if key == "server.update" else visible)

        monkeypatch.setattr(perms, "allowed_server_ids", allowed)
        monkeypatch.setattr(perms, "user_has_server_permission", has)
        app.dependency_overrides[get_current_user] = lambda: User(id="h", username="helper", role="user", is_active=True)

    return switch


async def _create(client, name, ids, **extra):
    return await client.post(URL, json={"name": name, "server_ids": list(ids), **extra})


@pytest.mark.asyncio
async def test_a_group_keeps_its_order_and_appears_in_the_server_list(async_client, db_session, servers):
    created = await _create(async_client, "  Bedrock  ", "ca", ready_timeout_seconds=120)
    assert created.status_code == 201
    group = created.json()
    assert (group["name"], group["server_ids"], group["revision"], group["can_edit"]) == ("Bedrock", ["c", "a"], 1, True)
    listed = {row["id"]: (row["group_id"], row["group_name"], row["group_position"]) for row in (await async_client.get("/api/servers")).json()}
    assert listed == {"a": (group["id"], "Bedrock", 1), "b": (None, "", 0), "c": (group["id"], "Bedrock", 0), "d": (None, "", 0)}
    actions = (await db_session.execute(select(AuditLog.action))).scalars().all()
    assert "server_group_create" in actions


@pytest.mark.asyncio
async def test_a_server_belongs_to_one_group_and_an_emptied_group_disappears(async_client, servers):
    first = (await _create(async_client, "one", "ab")).json()
    second = (await _create(async_client, "two", "bc")).json()
    state = {item["id"]: (item["server_ids"], item["revision"]) for item in (await async_client.get(URL)).json()}
    assert state == {first["id"]: (["a"], 2), second["id"]: (["b", "c"], 1)}
    body = {"name": "two", "server_ids": ["a", "b", "c"], "revision": 1}
    assert (await async_client.put(f"{URL}/{second['id']}", json=body)).status_code == 200
    assert [item["id"] for item in (await async_client.get(URL)).json()] == [second["id"]]


@pytest.mark.asyncio
async def test_an_edit_based_on_an_older_state_is_refused(async_client, servers):
    group = (await _create(async_client, "one", "ab")).json()
    path = f"{URL}/{group['id']}"
    assert (await async_client.put(path, json={"name": "x", "server_ids": ["b", "a"], "revision": 1})).json()["revision"] == 2
    for revision in (1, None):
        refused = await async_client.put(path, json={"name": "y", "server_ids": ["a"], "revision": revision})
        assert (refused.status_code, refused.json()["detail"]) == (409, "i18n:api.server_groups.changed_elsewhere")
    assert (await async_client.get(URL)).json()[0]["server_ids"] == ["b", "a"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("visible", "editable", "ids", "status"),
    [
        ("abcd", "abcd", "cd", 201),
        ("abcd", "c", "cd", 403),
        ("cd", "cd", "cb", 403),
        ("abcd", "acd", "ac", 403),
        ("acd", "acd", "ac", 403),
        ("cd", "cd", ["c", "missing"], 403),
    ],
    ids=["all", "one-not-editable", "one-not-visible", "source-member-not-editable", "source-member-not-visible", "unknown-id-is-not-confirmed"],
)
async def test_every_server_involved_needs_permission(async_client, servers, as_helper, visible, editable, ids, status):
    await _create(async_client, "existing", "ab")
    as_helper(visible, editable)
    assert (await _create(async_client, "new", ids)).status_code == status


@pytest.mark.asyncio
async def test_changing_or_deleting_checks_current_members_as_well(async_client, servers, as_helper):
    group = (await _create(async_client, "existing", "ab")).json()
    path = f"{URL}/{group['id']}"
    as_helper("ab", "a")
    assert (await async_client.put(path, json={"name": "x", "server_ids": ["a"], "revision": 1})).status_code == 403
    assert (await async_client.delete(path)).status_code == 403
    as_helper("ab", "ab")
    assert (await async_client.delete(path)).status_code == 204
    assert (await async_client.get(URL)).json() == []


@pytest.mark.asyncio
async def test_servers_that_cannot_be_seen_are_not_named(async_client, servers, as_helper):
    await _create(async_client, "mixed", "ab")
    await _create(async_client, "secret", "cd")
    as_helper("a", "a")
    listed = (await async_client.get(URL)).json()
    assert [(item["name"], item["server_ids"], item["has_hidden_servers"], item["can_edit"]) for item in listed] == [("mixed", ["a"], True, False)]


@pytest.mark.asyncio
@pytest.mark.parametrize("body", [{"name": " ", "server_ids": ["a"]}, {"name": "x", "server_ids": []}, {"name": "x", "server_ids": ["a"], "ready_timeout_seconds": 5}, {"name": "x"}])
async def test_incomplete_groups_are_rejected(async_client, servers, body):
    assert (await async_client.post(URL, json=body)).status_code == 422


@pytest.mark.asyncio
async def test_repeated_and_missing_servers_are_rejected(async_client, servers):
    assert (await _create(async_client, "x", "aa")).status_code == 400
    assert (await _create(async_client, "x", ["a", "missing"])).status_code == 404


@pytest.mark.asyncio
async def test_deleting_servers_shrinks_and_finally_removes_the_group(async_client, db_session, servers):
    group = (await _create(async_client, "one", "ab")).json()
    for server_id, expected in (("a", ["b"]), ("b", None)):
        server = await db_session.get(MinecraftServer, server_id)
        await groups.leave_group(db_session, server)
        await db_session.delete(server)
        await db_session.commit()
        members = await groups.group_members(db_session, [group["id"]])
        assert [item.id for item in members[group["id"]]] == (expected or [])
    assert (await db_session.execute(select(ServerGroup))).scalars().all() == []


@pytest.mark.asyncio
async def test_an_older_database_gains_the_columns_and_keeps_its_servers(tmp_path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/old.db")
    try:
        async with engine.begin() as conn:
            await conn.run_sync(lambda sync: MinecraftServer.metadata.create_all(sync))
            # EN: Rebuild the table without the new columns, as an earlier version left it.
            # JA: 以前の版が残した状態を再現するため、新しい列のないテーブルに作り直す。
            sql = await conn.scalar(text("SELECT sql FROM sqlite_master WHERE name = 'minecraft_servers'"))
            older = "\n".join(line for line in sql.split("\n") if "group_" not in line).replace(", \n)", "\n)")
            await conn.execute(text("DROP TABLE minecraft_servers"))
            await conn.execute(text(older))
        async with engine.begin() as conn:
            for _ in range(2):
                await _run_migrations(conn)
            columns = await conn.run_sync(lambda sync: {c["name"] for c in inspect(sync).get_columns("minecraft_servers")})
            await conn.execute(insert(MinecraftServer).values(id="old", name="old", port=25565))
            row = (await conn.execute(select(MinecraftServer.group_id, MinecraftServer.group_position))).one()
        assert {"group_id", "group_position"} <= columns
        assert tuple(row) == (None, 0)
    finally:
        await engine.dispose()
