# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: API tests for searching and installing mods and plugins from upstream repositories.
JA: 上流リポジトリからのMod・プラグイン検索およびインストールAPIのテスト。
"""

import pytest
from httpx import AsyncClient
from models import MinecraftServer


@pytest.mark.asyncio
async def test_server_mods_search_modrinth(async_client: AsyncClient, db_session, admin_user, admin_token, tmp_path):
    server_dir = tmp_path / "server_mods"
    server_dir.mkdir()
    server = MinecraftServer(
        id="test-mods-search", name="Test Mods", directory=str(server_dir), server_type="fabric", mc_version="1.20.1"
    )
    db_session.add(server)
    await db_session.commit()

    headers = {"Authorization": f"Bearer {admin_token}"}

    # 検索実行
    resp = await async_client.get(
        "/api/servers/test-mods-search/mods/search",
        params={"query": "fabric-api", "provider": "modrinth", "limit": 1},
        headers=headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "hits" in data
    assert data["server_type"] == "fabric"
    assert data["mc_version"] == "1.20.1"

    # Not testing external API structure strictly because it might be flaky, but we ensure it didn't crash
    if len(data["hits"]) > 0:
        hit = data["hits"][0]
        assert "id" in hit
        assert hit["provider"] == "modrinth"


@pytest.mark.asyncio
async def test_server_mods_install_validation(async_client: AsyncClient, db_session, admin_user, admin_token, tmp_path):
    # install API validation checks
    server_dir = tmp_path / "server_mods_val"
    server_dir.mkdir()
    server = MinecraftServer(
        id="test-mods-search", name="Test Mods", directory=str(server_dir), server_type="fabric", mc_version="1.20.1"
    )
    db_session.add(server)
    await db_session.commit()

    headers = {"Authorization": f"Bearer {admin_token}"}

    # Missing server
    resp = await async_client.post(
        "/api/servers/invalid-server/mods/install",
        json={"file_url": "https://cdn.modrinth.com/data.jar", "filename": "test.jar"},
        headers=headers,
    )
    assert resp.status_code == 404

    # Invalid URL scheme / domain
    resp = await async_client.post(
        "/api/servers/test-mods-search/mods/install",
        json={"file_url": "http://evil.com/malware.jar", "filename": "test.jar"},
        headers=headers,
    )
    assert resp.status_code == 400
    assert "invalid_download_url" in resp.json()["detail"]

    # Traversal (safe_join is tested elsewhere, but we ensure extension is appended)
    resp = await async_client.post(
        "/api/servers/test-mods-search/mods/install",
        json={"file_url": "https://cdn.modrinth.com/data.jar", "filename": "../test"},
        headers=headers,
    )
    # The filename gets ".jar" appended, so it becomes "../test.jar", which safe_join rejects with 400
    assert resp.status_code == 400
