# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Integration and unit tests for server mods and plugins lifecycle management.
JA: サーバーModおよびプラグインのライフサイクル管理の統合・単体テスト。
"""

from pathlib import Path

import pytest
from httpx import AsyncClient
from models import MinecraftServer
from routers.server_mods import _find_mod_file, _get_mods_dir, _get_mods_dirs


@pytest.mark.asyncio
async def test_server_mods_lifecycle(async_client: AsyncClient, db_session, admin_user, admin_token, tmp_path):
    # サーバー作成
    server_dir = tmp_path / "server1"
    server_dir.mkdir()
    plugins_dir = server_dir / "plugins"
    plugins_dir.mkdir()

    server = MinecraftServer(
        id="test-server-mods",
        name="Test Mods Server",
        directory=str(server_dir),
        server_type="paper",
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
    assert resp.status_code in (400, 404)

    # 6. Delete
    resp = await async_client.delete("/api/servers/test-server-mods/mods?filename=testplugin.jar", headers=headers)
    assert resp.status_code == 200
    assert not jar_path.exists()

    # 7. Upload
    files = {"file": ("newplugin.jar", b"upload_data", "application/java-archive")}
    resp = await async_client.post("/api/servers/test-server-mods/mods/upload", headers=headers, files=files)
    assert resp.status_code == 200
    assert (plugins_dir / "newplugin.jar").exists()


def test_server_mods_youer_hybrid(tmp_path):
    """
    EN: Verify that hybrid Youer servers scan both mods and plugins directories.
    JA: ハイブリッドサーバーYouerがmodsとpluginsの両ディレクトリを走査することを検証する。
    """
    server_dir = tmp_path / "server_youer"
    server_dir.mkdir()
    mods_dir = server_dir / "mods"
    mods_dir.mkdir()
    plugins_dir = server_dir / "plugins"
    plugins_dir.mkdir()

    server = MinecraftServer(
        id="test-youer-mods", name="Test Youer Server", directory=str(server_dir), server_type="youer"
    )

    # 1. ディレクトリリストが mods と plugins の両方を含む
    dirs = _get_mods_dirs(server)
    assert str(mods_dir) in dirs
    assert str(plugins_dir) in dirs
    assert _get_mods_dir(server) == str(mods_dir)

    # 2. mods/ に 1 つ、plugins/ に 1 つ作成
    (mods_dir / "somemod.jar").write_text("mod")
    (plugins_dir / "someplugin.jar").write_text("plugin")

    # 3. _find_mod_file で plugins 側のファイルを発見できる
    p_dir, p_path = _find_mod_file(server, "someplugin.jar")
    assert p_dir == str(plugins_dir)
    assert Path(p_path) == (plugins_dir / "someplugin.jar")

    # 4. _find_mod_file で mods 側のファイルを発見できる
    m_dir, m_path = _find_mod_file(server, "somemod.jar")
    assert m_dir == str(mods_dir)
    assert Path(m_path) == (mods_dir / "somemod.jar")

    # 5. 存在しないファイル
    not_dir, not_path = _find_mod_file(server, "nonexistent.jar")
    assert not_dir is None
    assert not_path is None


def test_server_mods_search_loaders_mappings():
    from routers.server_mods_search import (
        get_curseforge_class_id,
        get_curseforge_modloader_type,
        get_modrinth_loaders,
        get_modrinth_project_type,
    )

    # Modrinth loaders
    assert "purpur" in get_modrinth_loaders("purpur")
    assert "folia" in get_modrinth_loaders("folia")
    assert "velocity" in get_modrinth_loaders("velocity")
    assert "bungeecord" in get_modrinth_loaders("bungeecord")
    assert "neoforge" in get_modrinth_loaders("youer")

    # Project type
    assert get_modrinth_project_type("purpur") == "plugin"
    assert get_modrinth_project_type("folia") == "plugin"
    assert get_modrinth_project_type("velocity") == "plugin"
    assert get_modrinth_project_type("bungeecord") == "plugin"
    assert get_modrinth_project_type("youer") == "mod"

    # CurseForge class id
    assert get_curseforge_class_id("purpur") == 5
    assert get_curseforge_class_id("velocity") == 5
    assert get_curseforge_class_id("youer") == 6

    # CurseForge modloader
    assert get_curseforge_modloader_type("youer") == 6
    assert get_curseforge_modloader_type("velocity") == 0
