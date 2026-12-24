# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests for the live figures shown with servers: player counts and the backup-in-progress flag.
JA: サーバーとともに表示する現在の情報（参加人数と、バックアップ中の表示）の検証。
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
import pytest_asyncio
from core.security import get_current_user
from database import Base, get_db
from httpx import ASGITransport, AsyncClient
from main import app
from models import MinecraftServer, User
from services import backup_state, metrics_service, server_protocol_ping
from services import permission_service as perms
from services.minecraft import MinecraftManager
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


class _Process(SimpleNamespace):
    def get_resource_usage(self) -> dict:
        return {"cpu": 1.0, "memory_mb": 512.0}


@pytest_asyncio.fixture
async def client(tmp_path: Path, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{(tmp_path / 'live.db').as_posix()}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    async with sessions() as db:
        for sid in ("live", "off"):
            directory = tmp_path / sid
            directory.mkdir()
            db.add(MinecraftServer(id=sid, name=sid, server_type="paper", port=27015, directory=str(directory), status="stopped"))
        db.add(User(id="u1", username="viewer", hashed_password="x", role="user"))
        await db.commit()

    async def _db():
        async with sessions() as db:
            yield db

    process = _Process(status="running", started_at=None, server_type="paper")
    monkeypatch.setattr(MinecraftManager, "get", staticmethod(lambda sid: process if sid == "live" else None))
    monkeypatch.setattr(metrics_service, "_ONLINE_PLAYER_STATE", {"live": {"count": 3}, "off": {"count": 9}})
    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_current_user] = lambda: User(id="u1", username="viewer", role="user", is_active=True)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        yield http
    app.dependency_overrides.clear()
    await engine.dispose()


def _allow(monkeypatch, *permissions: str) -> None:
    async def scope(*_args):
        return None

    async def check(_db, _user, permission, _server_id):
        return permission in permissions

    monkeypatch.setattr(perms, "allowed_server_ids", scope)
    monkeypatch.setattr(perms, "server_scope_allows", lambda *_args: True)
    monkeypatch.setattr(perms, "user_has_server_permission", check)


@pytest.mark.asyncio
async def test_list_reports_players_of_running_servers_only(client, monkeypatch):
    _allow(monkeypatch, "server.lifecycle.read")
    rows = {row["id"]: row for row in (await client.get("/api/servers")).json()}
    assert rows["live"]["online_players"] == 3
    assert rows["off"]["online_players"] is None


@pytest.mark.asyncio
async def test_list_hides_players_without_the_live_state_permission(client, monkeypatch):
    _allow(monkeypatch)
    rows = {row["id"]: row for row in (await client.get("/api/servers")).json()}
    assert rows["live"]["online_players"] is None


@pytest.mark.asyncio
async def test_status_reports_a_backup_in_progress(client, monkeypatch):
    _allow(monkeypatch, "server.lifecycle.read")
    assert (await client.get("/api/servers/off/status")).json()["backup_running"] is False
    backup_state.mark_job_running("job", "off")
    try:
        assert (await client.get("/api/servers/off/status")).json()["backup_running"] is True
        assert (await client.get("/api/servers/live/status")).json()["backup_running"] is False
    finally:
        backup_state.mark_job_terminated("job")


@pytest.mark.asyncio
async def test_status_asks_the_server_itself_until_the_first_measurement(client, monkeypatch):
    _allow(monkeypatch, "server.lifecycle.read")
    monkeypatch.setattr(metrics_service, "_ONLINE_PLAYER_STATE", {})
    monkeypatch.setattr(metrics_service, "get_latest_metrics", lambda _sid: {})
    asked = []

    async def ping(server_type, port, *, timeout):
        asked.append((server_type, port))
        return SimpleNamespace(online=4, max_players=30)

    monkeypatch.setattr(server_protocol_ping, "probe_server_protocol", ping)
    status = (await client.get("/api/servers/live/status")).json()
    assert asked == [("paper", 27015)]
    assert (status["online_players"], status["max_players"]) == (4, 30)
