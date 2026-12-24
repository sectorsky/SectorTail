# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests for the "while you were away" digest and the "next steps" suggestions on the home screen.
JA: ホームの「留守のあいだの記録」と「次にすること」の検証。
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest
import pytest_asyncio
from database import Base
from models import AutomationProfile, Backup, MinecraftServer, Notification, ServerCrashRecord, ServerMetric, User
from services import dashboard_guide_service as guide
from services import permission_service as perms
from services.dashboard_widget_builders import build_backup_schedule_widget
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

NOW = datetime(2026, 3, 10, 9, 0, tzinfo=timezone.utc)
SINCE = NOW - timedelta(hours=10)
ADMIN = User(id="admin", username="admin", role="admin")
MEMBER = User(id="member", username="member", role="user")


@pytest_asyncio.fixture
async def db(tmp_path: Path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{(tmp_path / 'guide.db').as_posix()}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    guide._play_cache.clear()
    async with async_sessionmaker(engine, expire_on_commit=False)() as session:
        yield session
    await engine.dispose()


def _server(server_id: str, **columns: Any) -> MinecraftServer:
    columns.setdefault("server_type", "paper")
    columns.setdefault("status", "stopped")
    return MinecraftServer(id=server_id, name=server_id, directory=f"/srv/{server_id}", **columns)


async def _save(db: Any, *rows: Any) -> None:
    db.add_all(rows)
    await db.commit()


def _backup(server_id: str, status: str, at: datetime) -> Backup:
    return Backup(server_id=server_id, name="b", path=f"/b/{server_id}/{at.isoformat()}", status=status, created_at=at)


def _failure(server_id: str, at: datetime) -> Notification:
    return Notification(server_id=server_id, type="backup", status="failed", title="t", created_at=at)


def _automation(server_id: str | None, **columns: Any) -> AutomationProfile:
    task = {"task_type": "backup_run_profile", "server_id": "covered", "params": {"profile_id": "p"}}
    columns.setdefault("is_enabled", True)
    return AutomationProfile(name="backup", server_id=server_id, tasks=json.dumps([task]), **columns)


def test_away_period_is_limited_to_the_past_week():
    assert guide.resolve_away_since(None, NOW) == NOW - timedelta(hours=24)
    assert guide.resolve_away_since(NOW - timedelta(days=90), NOW) == NOW - timedelta(days=7)
    assert guide.resolve_away_since(NOW + timedelta(days=1), NOW) == NOW
    assert guide.resolve_away_since(SINCE.replace(tzinfo=None), NOW) == SINCE


@pytest.mark.asyncio
async def test_digest_counts_only_what_happened_since(db):
    server = _server("s1")
    samples = [
        ServerMetric(server_id="s1", sampled_at=at, timestamp=at, player_count=count)
        for at, count in (
            (SINCE - timedelta(hours=1), 9),
            (SINCE + timedelta(seconds=30), 0),
            (SINCE + timedelta(seconds=60), 2),
            (SINCE + timedelta(seconds=90), 4),
        )
    ]
    await _save(
        db,
        server,
        *samples,
        ServerCrashRecord(server_id="s1", occurred_at=SINCE + timedelta(hours=1)),
        ServerCrashRecord(server_id="s1", occurred_at=SINCE - timedelta(hours=1)),
        _backup("s1", "done", SINCE + timedelta(hours=2)),
        _backup("s1", "done", SINCE - timedelta(hours=2)),
        _backup("s1", "cancelled", SINCE + timedelta(hours=3)),
        _failure("s1", SINCE + timedelta(hours=4)),
        _failure("s1", SINCE - timedelta(hours=4)),
    )
    digest = await guide.build_away_digest_widget(db, ADMIN, [server], SINCE, is_admin=True)
    assert digest["since"].startswith("2026-03-09T23:00:00")
    assert digest["servers"] == [
        {
            "server_id": "s1",
            "display_name": "s1",
            "played_minutes": 1.0,
            "peak_players": 4,
            "crashes": 1,
            "backups": 1,
            "failed_backups": 1,
        }
    ]


@pytest.mark.asyncio
async def test_digest_leaves_out_figures_the_user_may_not_read(db, monkeypatch):
    server = _server("s1")
    await _save(db, server, _backup("s1", "done", NOW))

    async def only_backups(_db, _user, permission, _server_id):
        return permission == "server.backup.read"

    monkeypatch.setattr(perms, "user_has_server_permission", only_backups)
    row = (await guide.build_away_digest_widget(db, MEMBER, [server], SINCE, is_admin=False))["servers"][0]
    assert row["backups"] == 1
    assert row["played_minutes"] is row["peak_players"] is row["crashes"] is None


@pytest.mark.asyncio
async def test_first_step_is_to_create_a_server(db, monkeypatch):
    assert [s["kind"] for s in await guide.build_next_steps_widget(db, ADMIN, [], is_admin=True)] == ["create_server"]

    async def nothing(*_args):
        return False

    monkeypatch.setattr(perms, "user_has_permission", nothing)
    assert await guide.build_next_steps_widget(db, MEMBER, [], is_admin=False) == []


@pytest.mark.asyncio
async def test_steps_follow_the_state_of_each_server(db):
    servers = [
        _server("fresh"),
        _server("covered", last_started_at=NOW, upnp_enabled=True),
        _server("open", last_started_at=NOW),
    ]
    await _save(db, *servers, _automation(None))
    steps = await guide.build_next_steps_widget(db, ADMIN, servers, is_admin=True)
    assert [(s["kind"], s["server_id"]) for s in steps] == [
        ("start_server", "fresh"),
        ("auto_backup", "fresh"),
        ("auto_backup", "open"),
        ("invite_friends", "open"),
    ]


@pytest.mark.asyncio
async def test_a_disabled_automation_does_not_count_as_automatic_backup(db):
    server = _server("covered", last_started_at=NOW, upnp_enabled=True)
    await _save(db, server, _automation("covered", is_enabled=False))
    steps = await guide.build_next_steps_widget(db, ADMIN, [server], is_admin=True)
    assert [s["kind"] for s in steps] == ["auto_backup"]


@pytest.mark.asyncio
async def test_steps_are_limited_to_what_the_user_may_do(db, monkeypatch):
    server = _server("s1")
    await _save(db, server)

    async def may_start(_db, _user, permission, _server_id):
        return permission == "server.lifecycle.start"

    monkeypatch.setattr(perms, "user_has_server_permission", may_start)
    steps = await guide.build_next_steps_widget(db, MEMBER, [server], is_admin=False)
    assert [s["kind"] for s in steps] == ["start_server"]


@pytest.mark.asyncio
async def test_a_recent_finished_backup_is_not_reported_as_outdated(db):
    servers = [_server("fresh"), _server("old"), _server("broken"), _server("none")]
    now = datetime.now(timezone.utc)
    await _save(
        db,
        *servers,
        _backup("fresh", "done", now - timedelta(days=1)),
        _backup("old", "done", now - timedelta(days=8)),
        _backup("broken", "failed", now),
    )
    health = (await build_backup_schedule_widget(db, ADMIN, servers, None, is_admin=True))["backup_health"]
    assert {row["server_id"]: row["stale"] for row in health} == {"fresh": False, "old": True, "broken": True, "none": True}
