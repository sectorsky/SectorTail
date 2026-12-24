# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests for per-account display preferences.
JA: アカウント単位の表示設定に関するテスト。
"""

from __future__ import annotations

from pathlib import Path

import pytest
from database import Base
from models import User
from services.ui_preferences_service import load_ui_preferences
from sqlalchemy import insert, select, text
from sqlalchemy.ext.asyncio import create_async_engine

DEFAULTS = {"advanced_open": False, "dismissed_guides": [], "home_seen_at": None}


@pytest.mark.asyncio
async def test_preferences_are_merged_and_returned_with_the_profile(async_client, db_session, admin_user):
    assert (await async_client.get("/api/auth/me")).json()["ui_preferences"] == DEFAULTS
    before = (await db_session.execute(select(User.updated_at).where(User.id == admin_user.id))).scalar_one()

    first = await async_client.patch("/api/users/me/ui-preferences", json={"advanced_open": True})
    assert first.status_code == 200
    second = await async_client.patch(
        "/api/users/me/ui-preferences", json={"dismissed_guides": ["first_run", "home.invite", "first_run"]}
    )
    assert second.json() == {**DEFAULTS, "advanced_open": True, "dismissed_guides": ["first_run", "home.invite"]}

    row = (
        await db_session.execute(select(User.ui_preferences_json, User.updated_at).where(User.id == admin_user.id))
    ).one()
    assert load_ui_preferences(row[0]).advanced_open is True
    assert row[1] == before


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "payload",
    [{"unknown": 1}, {"advanced_open": "maybe"}, {"dismissed_guides": ["Bad Id"]}, {"dismissed_guides": ["a"] * 201}],
)
async def test_invalid_preferences_are_rejected(async_client, payload):
    assert (await async_client.patch("/api/users/me/ui-preferences", json=payload)).status_code == 422


@pytest.mark.parametrize("raw", [None, "", "{", "[]", '{"advanced_open": "maybe"}'])
def test_missing_or_damaged_preferences_fall_back_to_defaults(raw):
    assert load_ui_preferences(raw).model_dump() == DEFAULTS


def test_unknown_keys_from_a_newer_version_are_ignored():
    assert load_ui_preferences('{"advanced_open": true, "added_later": 1}').advanced_open is True


@pytest.mark.asyncio
async def test_existing_database_gains_the_preferences_column(tmp_path: Path):
    from database import _run_migrations

    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'legacy.db'}")
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            await conn.execute(insert(User).values(id="u1", username="old", hashed_password="x"))
            await conn.execute(text("ALTER TABLE users DROP COLUMN ui_preferences_json"))
            for _ in range(2):
                await _run_migrations(conn)
            assert await conn.scalar(text("SELECT ui_preferences_json FROM users WHERE id = 'u1'")) == ""
    finally:
        await engine.dispose()
