# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: API and worker tests for Modpack manifest import and installation.
JA: ModpackマニフェストインポートおよびインストールAPIのテスト。
"""

from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient
from models import MinecraftServer


@pytest.mark.asyncio
async def test_server_mods_modpack_endpoint(
    async_client: AsyncClient, db_session, admin_user, admin_token, tmp_path, monkeypatch
):
    server_dir = tmp_path / "server_modpack"
    server_dir.mkdir()

    server = MinecraftServer(
        id="test-modpack-install",
        name="Test Mods",
        directory=str(server_dir),
        server_type="fabric",
        mc_version="1.20.1",
    )
    db_session.add(server)
    await db_session.commit()

    headers = {"Authorization": f"Bearer {admin_token}"}
    monkeypatch.setattr("services.webhook_guard.resolve_host_ips", lambda _h: ["104.21.0.1"])

    # Modpack install should start background task
    with patch("services.modpack_worker.run_modpack_install", new=AsyncMock()) as mocked_install:
        resp = await async_client.post(
            "/api/servers/test-modpack-install/mods/install_modpack",
            json={"file_url": "https://cdn.modrinth.com/data/test/modpack.mrpack", "provider": "modrinth"},
            headers=headers,
        )

    assert resp.status_code == 200
    data = resp.json()
    assert "task_id" in data
    mocked_install.assert_called_once()
