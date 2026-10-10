import pytest
import os
from httpx import AsyncClient
from models import MinecraftServer


@pytest.mark.asyncio
async def test_server_mods_lifecycle(async_client: AsyncClient, db_session, admin_user, admin_token, tmp_path):
    # サーバー作成
    server_dir = tmp_path / "server1"
    server_dir.mkdir()
    plugins_dir = server_dir / "plugins"
    plugins_dir.mkdir()

    server = MinecraftServer(
        id="test-server-mods", name="Test Mods Server", directory=str(server_dir), server_type="paper"
    )
    db_session.add(server)
    await db_session.commit()

    headers = {"Authorization": f"Bearer {admin_token}"}

    # 1. 最初は空
    resp = await async_client.get("/api/servers/test-server-mods/mods", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["mods"] == []

    # ダミーファイルの作成
    jar_path = plugins_dir / "testplugin.jar"
    jar_path.write_text("dummy")
    old_path = plugins_dir / "testplugin.jar.old"
    old_path.write_text("old_dummy")

    # 2. リスト取得 (.jar と .old が認識されること)
    resp = await async_client.get("/api/servers/test-server-mods/mods", headers=headers)
    assert resp.status_code == 200
    mods = resp.json()["mods"]
    assert len(mods) == 2
    assert mods[0]["filename"] == "testplugin.jar"
    assert mods[0]["status"] == "enabled"
    assert mods[1]["filename"] == "testplugin.jar.old"
    assert mods[1]["status"] == "old"

    # 3. Disable 化
    resp = await async_client.post(
        "/api/servers/test-server-mods/mods/disable", json={"filename": "testplugin.jar"}, headers=headers
    )
    assert resp.status_code == 200
    assert not jar_path.exists()
    assert (plugins_dir / "testplugin.jar.disabled").exists()

    # 4. Enable 化
    resp = await async_client.post(
        "/api/servers/test-server-mods/mods/enable", json={"filename": "testplugin.jar.disabled"}, headers=headers
    )
    assert resp.status_code == 200
    assert jar_path.exists()
    assert not (plugins_dir / "testplugin.jar.disabled").exists()

    # 5. パストラバーサル防止 (disable 時に ../ を指定)
    resp = await async_client.post(
        "/api/servers/test-server-mods/mods/disable", json={"filename": "../testplugin.jar"}, headers=headers
    )
    assert resp.status_code == 400

    # 6. Delete
    resp = await async_client.delete("/api/servers/test-server-mods/mods?filename=testplugin.jar", headers=headers)
    assert resp.status_code == 200
    assert not jar_path.exists()

    # 7. Upload
    files = {"file": ("newplugin.jar", b"upload_data", "application/java-archive")}
    resp = await async_client.post("/api/servers/test-server-mods/mods/upload", headers=headers, files=files)
    assert resp.status_code == 200
    assert (plugins_dir / "newplugin.jar").exists()
