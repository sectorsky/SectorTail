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

DEFAULTS = {"advanced_open": False, "dismissed_guides": [], "home_seen_at": None, "overview_layout": None, "overview_presets": []}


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


@pytest.mark.asyncio
async def test_overview_layout_is_saved_and_reset_without_touching_other_choices(async_client):
    layout = {"top": ["players", "now"], "details": ["basics"], "wide": ["players"]}
    url = "/api/users/me/ui-preferences"
    await async_client.patch(url, json={"advanced_open": True})
    assert (await async_client.patch(url, json={"overview_layout": layout})).json()["overview_layout"] == layout
    kept = (await async_client.patch(url, json={"dismissed_guides": ["a"]})).json()
    assert (kept["overview_layout"], kept["advanced_open"]) == (layout, True)
    assert (await async_client.patch(url, json={"overview_layout": None})).json()["overview_layout"] is None
    assert (await async_client.get("/api/auth/me")).json()["ui_preferences"]["advanced_open"] is True


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "layout", [{"top": []}, {"top": ["Bad Id"], "details": []}, {"top": ["a"] * 61, "details": []}, {"top": [], "details": [], "x": 1}, {"top": [], "details": [], "wide": "now"}]
)
async def test_malformed_overview_layouts_are_rejected(async_client, layout):
    response = await async_client.patch("/api/users/me/ui-preferences", json={"overview_layout": layout})
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_named_layouts_are_kept_apart_from_the_current_one(async_client):
    layout = {"top": ["now"], "details": [], "wide": None}
    url = "/api/users/me/ui-preferences"
    await async_client.patch(url, json={"overview_layout": layout})
    saved = (await async_client.patch(url, json={"overview_presets": [{"name": " Night ", "layout": layout}]})).json()
    assert (saved["overview_presets"], saved["overview_layout"]) == ([{"name": "Night", "layout": layout}], layout)
    assert (await async_client.patch(url, json={"advanced_open": True})).json()["overview_presets"] == saved["overview_presets"]
    assert (await async_client.patch(url, json={"overview_presets": []})).json()["overview_presets"] == []


@pytest.mark.asyncio
@pytest.mark.parametrize("names", [["a", "a "], [""], ["x" * 41], list("abcdef")])
async def test_unusable_named_layouts_are_rejected(async_client, names):
    presets = [{"name": name, "layout": {"top": [], "details": []}} for name in names]
    response = await async_client.patch("/api/users/me/ui-preferences", json={"overview_presets": presets})
    assert response.status_code == 422
