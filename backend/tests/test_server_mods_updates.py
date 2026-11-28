# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests for mod update checking, bulk upgrades, and configuration inspection.
JA: Mod更新確認、一括アップグレード、および設定ファイル候補検出のテスト。
"""

import pytest
from httpx import AsyncClient
from models import MinecraftServer


@pytest.mark.asyncio
async def test_server_mods_updates_bulk_action(
    async_client: AsyncClient, db_session, admin_user, admin_token, tmp_path
):
    server_dir = tmp_path / "server_mods_updates"
    server_dir.mkdir()
    mods_dir = server_dir / "mods"
    mods_dir.mkdir()

    (mods_dir / "test1.jar").write_text("dummy")
    (mods_dir / "test2.jar").write_text("dummy")

    server = MinecraftServer(
        id="test-mods-updates", name="Test Mods", directory=str(server_dir), server_type="fabric", mc_version="1.20.1"
    )
    db_session.add(server)
    await db_session.commit()

    headers = {"Authorization": f"Bearer {admin_token}"}

    # Disable test1.jar
    resp = await async_client.post(
        "/api/servers/test-mods-updates/mods/bulk_action",
        json={"action": "disable", "filenames": ["test1.jar"]},
        headers=headers,
    )
    assert resp.status_code == 200
    assert "test1.jar" in resp.json()["success"]
    assert (mods_dir / "test1.jar.disabled").exists()

    # Delete test2.jar
    resp = await async_client.post(
        "/api/servers/test-mods-updates/mods/bulk_action",
        json={"action": "delete", "filenames": ["test2.jar"]},
        headers=headers,
    )
    assert resp.status_code == 200
    assert "test2.jar" in resp.json()["success"]
    assert not (mods_dir / "test2.jar").exists()


@pytest.mark.asyncio
async def test_server_mods_config_candidates(async_client: AsyncClient, db_session, admin_user, admin_token, tmp_path):
    server_dir = tmp_path / "server_mods_cfg"
    server_dir.mkdir()
    cfg_dir = server_dir / "config"
    cfg_dir.mkdir()

    (cfg_dir / "WorldEdit-config.yml").write_text("dummy")

    server = MinecraftServer(id="test-mods-cfg", name="Test Mods", directory=str(server_dir), server_type="fabric")
    db_session.add(server)
    await db_session.commit()

    headers = {"Authorization": f"Bearer {admin_token}"}

    resp = await async_client.get(
        "/api/servers/test-mods-cfg/mods/config_candidates",
        params={"filename": "worldedit-bukkit-7.2.14.jar"},
        headers=headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["candidates"]) == 1
    assert "WorldEdit-config.yml" in data["candidates"][0]
