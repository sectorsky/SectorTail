# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: API and worker tests for Modpack manifest import and installation.
JA: ModpackマニフェストインポートおよびインストールAPIのテスト。
"""

import errno
import io
import json
import os
import shutil
import tempfile
import zipfile
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient
from models import MinecraftServer
from services import modpack_worker
from sqlalchemy.ext.asyncio import async_sessionmaker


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


PACK_URL = "https://cdn.modrinth.com/data/test/pack.mrpack"
JAR = b"PK\5\6" + b"\0" * 18


def _pack(provider: str) -> bytes:
    if provider == "modrinth":
        name = "modrinth.index.json"
        index = {"files": [{"path": "mods/new.jar", "downloads": ["https://cdn.modrinth.com/data/test/new.jar"]}]}
    else:
        name, index = "manifest.json", {"files": [{"projectID": 1, "fileID": 2}]}
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(name, json.dumps(index))
        archive.writestr("overrides/config/new.toml", "a = 1")
    return buffer.getvalue()


@pytest.fixture
def pack_server(db_session, tmp_path, monkeypatch):
    """
    EN: A server whose folder is on another disk than the temporary folder, where moving a file fails like on Linux.
    JA: 一時フォルダとは別のディスクにあるサーバー。Linux と同じく、ディスクをまたぐファイルの移動は失敗する。
    """
    temporary, folder = tmp_path / "temporary", tmp_path / "server"
    temporary.mkdir()
    (folder / "mods").mkdir(parents=True)
    replace = os.replace

    def replace_on_one_disk(source, target):
        if Path(source).is_relative_to(temporary) != Path(target).is_relative_to(temporary):
            raise OSError(errno.EXDEV, "Invalid cross-device link")
        replace(source, target)

    class Client:
        provider = "modrinth"

        def __init__(self, **_options):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_error):
            return False

        @asynccontextmanager
        async def stream(self, _method, url, **_options):
            body = _pack(self.provider) if url == PACK_URL else JAR

            async def chunks(_size):
                yield body

            yield SimpleNamespace(status_code=200, headers={}, raise_for_status=lambda: None, aiter_bytes=chunks)

        async def get(self, _url, **_options):
            data = {"downloadUrl": "https://edge.forgecdn.net/files/1/2/new.jar", "fileName": "new.jar"}
            return SimpleNamespace(status_code=200, json=lambda: {"data": data})

    monkeypatch.setattr(tempfile, "tempdir", str(temporary))
    monkeypatch.setattr(os, "replace", replace_on_one_disk)
    monkeypatch.setattr("services.webhook_guard.resolve_host_ips", lambda _host: ["104.21.0.1"])
    monkeypatch.setattr(modpack_worker.httpx, "AsyncClient", Client)
    monkeypatch.setattr(modpack_worker.settings, "CURSEFORGE_API_KEY", "key")
    monkeypatch.setattr(modpack_worker._alertevt, "emit_event", AsyncMock())
    monkeypatch.setattr(modpack_worker, "AsyncSessionLocal", async_sessionmaker(db_session.bind, expire_on_commit=False))

    async def install(provider: str) -> dict[str, bytes]:
        db_session.add(MinecraftServer(id="pack", name="pack", directory=str(folder), server_type="fabric"))
        await db_session.commit()
        Client.provider = provider
        await modpack_worker.run_modpack_install("task", "pack", PACK_URL, provider, "admin", is_admin=True)
        assert list(temporary.iterdir()) == []
        return {path.relative_to(folder).as_posix(): path.read_bytes() for path in folder.rglob("*") if path.is_file()}

    return SimpleNamespace(folder=folder, install=install)


@pytest.mark.asyncio
@pytest.mark.parametrize("provider", ["modrinth", "curseforge"])
async def test_mods_of_a_pack_reach_a_server_on_another_disk(pack_server, provider):
    (pack_server.folder / "mods/new.jar").write_bytes(b"former version")
    assert await pack_server.install(provider) == {"mods/new.jar": JAR, "config/new.toml": b"a = 1"}


@pytest.mark.asyncio
async def test_a_mod_that_cannot_be_copied_leaves_the_former_file_alone(pack_server, monkeypatch):
    (pack_server.folder / "mods/new.jar").write_bytes(b"former version")

    def fill_the_disk(_source, target, **_options):
        Path(target).write_bytes(JAR[:5])
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(shutil, "copyfile", fill_the_disk)
    monkeypatch.setattr(modpack_worker, "_copy_overrides", lambda *_paths, **_options: None)
    assert await pack_server.install("modrinth") == {"mods/new.jar": b"former version"}
