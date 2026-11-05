"""
EN: API and worker tests for Modpack manifest import and installation.
JA: ModpackマニフェストインポートおよびインストールAPIのテスト。
"""

import pytest
from httpx import AsyncClient
from models import MinecraftServer


@pytest.mark.asyncio
async def test_server_mods_modpack_endpoint(async_client: AsyncClient, db_session, admin_user, admin_token, tmp_path):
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

    # Modpack install should start background task
    resp = await async_client.post(
        "/api/servers/test-modpack-install/mods/install_modpack",
        json={"file_url": "https://example.com/modpack.zip", "provider": "modrinth"},
        headers=headers,
    )

    assert resp.status_code == 200
    data = resp.json()
    assert "task_id" in data
