# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Service and API integration tests for server world datapack inspection, security guards, Modrinth install, and live apply.
JA: サーバーワールドデータパックの一覧・安全性検証・Modrinth 導入・稼働中ライブ適用に関する単体・統合テスト。
"""

from __future__ import annotations

import io
import json
import stat
import zipfile
from pathlib import Path

import pytest
from core.security import create_access_token, get_current_user, hash_password
from httpx import AsyncClient
from main import app
from models import MinecraftServer, Permission, Role, RolePermission, RoleServerScope, User, UserRole
from routers import datapacks as datapacks_router
from services import datapack_service


def _build_datapack_zip_bytes(
    *,
    pack_format: int | None = 48,
    description: str = "Sample Datapack",
    raw_mcmeta: bytes | None = None,
    extra_member: tuple[str, bytes] | None = None,
    symlink_member: str | None = None,
) -> bytes:
    """
    EN: Construct an in-memory .zip datapack archive for test upload and validation scenarios.
    JA: テスト用アップロードおよび検証シナリオ向けにメモリ上で .zip データパックを構築する。
    """
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        if raw_mcmeta is not None:
            zf.writestr("pack.mcmeta", raw_mcmeta)
        elif pack_format is not None:
            mcmeta = {"pack": {"pack_format": pack_format, "description": description}}
            zf.writestr("pack.mcmeta", json.dumps(mcmeta).encode("utf-8"))
        zf.writestr("data/demo/function/hello.mcfunction", b"say hello\n")
        if extra_member is not None:
            zf.writestr(extra_member[0], extra_member[1])
        if symlink_member is not None:
            zinfo = zipfile.ZipInfo(symlink_member)
            zinfo.create_system = 3
            zinfo.external_attr = (stat.S_IFLNK | 0o777) << 16
            zf.writestr(zinfo, b"/etc/passwd")
    return buf.getvalue()


class _FakeProcess:
    """
    EN: Mock running server process recording dispatched console commands.
    JA: 送信されたコンソールコマンドを記録する稼働中サーバープロセスのモック。
    """

    def __init__(self, running: bool = True) -> None:
        self.status = "running" if running else "stopped"
        self.commands: list[str] = []

    async def send_command(self, cmd: str) -> bool:
        self.commands.append(cmd)
        return True


def test_supported_server_types_and_level_name_guard(tmp_path: Path):
    assert datapack_service.is_datapacks_supported("vanilla")[0] is True
    assert datapack_service.is_datapacks_supported("paper")[0] is True
    assert datapack_service.is_datapacks_supported("fabric")[0] is True
    assert datapack_service.is_datapacks_supported("bedrock")[0] is False
    assert datapack_service.is_datapacks_supported("velocity")[0] is False

    srv_dir = tmp_path / "srv"
    srv_dir.mkdir()
    (srv_dir / "server.properties").write_text("level-name=custom_world\n", encoding="utf-8")
    assert datapack_service.resolve_level_name(srv_dir) == "custom_world"

    for unsafe_val in ("../outside", "/etc", "a/b", "a\\b", "bad:world"):
        (srv_dir / "server.properties").write_text(f"level-name={unsafe_val}\n", encoding="utf-8")
        with pytest.raises(ValueError, match="invalid_level_name"):
            datapack_service.resolve_level_name(srv_dir)


@pytest.mark.asyncio
async def test_datapack_lifecycle_upload_validation_toggle_and_delete(
    async_client: AsyncClient, db_session, admin_user, admin_token, tmp_path, monkeypatch
):
    srv_dir = tmp_path / "vanilla_srv"
    srv_dir.mkdir()
    (srv_dir / "server.properties").write_text("level-name=my_survival\n", encoding="utf-8")
    server = MinecraftServer(
        id="dp-vanilla",
        name="Vanilla DP",
        directory=str(srv_dir),
        server_type="vanilla",
        mc_version="1.21.1",
        status="stopped",
    )
    bedrock = MinecraftServer(
        id="dp-bedrock",
        name="Bedrock",
        directory=str(tmp_path / "bedrock_srv"),
        server_type="bedrock",
        mc_version="1.21",
        status="stopped",
    )
    db_session.add_all([server, bedrock])
    await db_session.commit()

    monkeypatch.setattr(datapacks_router.MinecraftManager, "get", lambda _sid: None)
    headers = {"Authorization": f"Bearer {admin_token}"}

    # EN: Unsupported Bedrock and Proxy servers report supported=False safely.
    # JA: 非対応の Bedrock サーバーは安全に supported=False を返す。
    b_resp = await async_client.get("/api/servers/dp-bedrock/datapacks", headers=headers)
    assert b_resp.status_code == 200
    assert b_resp.json()["supported"] is False

    # EN: Valid .zip upload lands inside custom_world/datapacks/ and exposes pack_format + description.
    # JA: 正常な .zip アップロードが対象ワールドの datapacks/ に配置され、メタデータが返ることを確認する。
    good_zip = _build_datapack_zip_bytes(pack_format=48, description="Timber Pack")
    up_ok = await async_client.post(
        "/api/servers/dp-vanilla/datapacks/upload",
        files={"file": ("timber.zip", good_zip, "application/zip")},
        headers=headers,
    )
    assert up_ok.status_code == 200
    assert (srv_dir / "my_survival" / "datapacks" / "timber.zip").is_file()

    listing = (await async_client.get("/api/servers/dp-vanilla/datapacks", headers=headers)).json()
    assert listing["level_name"] == "my_survival"
    assert len(listing["items"]) == 1
    assert listing["items"][0]["pack_format"] == 48
    assert listing["items"][0]["description"] == "Timber Pack"

    # EN: Toggle disables then re-enables the archive via .disabled extension.
    # JA: トグル操作で .disabled 拡張子の付与と復元が行われることを確認する。
    t_off = await async_client.post(
        "/api/servers/dp-vanilla/datapacks/toggle",
        json={"name": "timber.zip", "enable": False},
        headers=headers,
    )
    assert t_off.status_code == 200
    assert t_off.json()["name"] == "timber.zip.disabled"
    assert (srv_dir / "my_survival" / "datapacks" / "timber.zip.disabled").is_file()

    t_on = await async_client.post(
        "/api/servers/dp-vanilla/datapacks/toggle",
        json={"name": "timber.zip.disabled", "enable": True},
        headers=headers,
    )
    assert t_on.status_code == 200
    assert t_on.json()["name"] == "timber.zip"

    # EN: Reject missing pack.mcmeta, ZipSlip traversal entries, and ZIP symlinks.
    # JA: pack.mcmeta 欠落・ZipSlip 経路・ZIP シンボリックリンクを含む不正アーカイブをすべて拒否する。
    for bad_name, bad_bytes in [
        ("nometa.zip", _build_datapack_zip_bytes(pack_format=None)),
        ("zipslip.zip", _build_datapack_zip_bytes(extra_member=("../evil.txt", b"x"))),
        ("symlink.zip", _build_datapack_zip_bytes(symlink_member="data/link")),
    ]:
        bad_resp = await async_client.post(
            "/api/servers/dp-vanilla/datapacks/upload",
            files={"file": (bad_name, bad_bytes, "application/zip")},
            headers=headers,
        )
        assert bad_resp.status_code == 400

    # EN: Delete removes the datapack file cleanly.
    # JA: 削除リクエストで対象データパックが確実に削除されることを確認する。
    del_resp = await async_client.delete("/api/servers/dp-vanilla/datapacks/timber.zip", headers=headers)
    assert del_resp.status_code == 200
    assert not (srv_dir / "my_survival" / "datapacks" / "timber.zip").exists()


@pytest.mark.asyncio
async def test_datapack_modrinth_install_and_live_console_rbac(
    async_client: AsyncClient, db_session, admin_user, admin_token, tmp_path, monkeypatch
):
    srv_dir = tmp_path / "paper_dp"
    srv_dir.mkdir()
    server = MinecraftServer(
        id="dp-paper",
        name="Paper DP",
        directory=str(srv_dir),
        server_type="paper",
        mc_version="1.21.1",
        status="running",
    )
    db_session.add(server)

    # EN: Create a non-admin user holding file permissions without server.console.write.
    # JA: ファイル操作権限のみを持ち server.console.write を持たない一般ユーザーを作成する。
    perm_read = Permission(key="server.file.read", description="read")
    perm_write = Permission(key="server.file.write", description="write")
    db_session.add_all([perm_read, perm_write])
    await db_session.flush()

    role = Role(name="FileOnlyRole", description="file only")
    db_session.add(role)
    await db_session.flush()
    db_session.add(RoleServerScope(role_id=role.id, allow_all=True))
    db_session.add_all(
        [
            RolePermission(role_id=role.id, permission_id=perm_read.id),
            RolePermission(role_id=role.id, permission_id=perm_write.id),
        ]
    )

    file_user = User(
        username="dp_file_user",
        hashed_password=hash_password("Pass1234!"),
        role="user",
        is_active=True,
    )
    db_session.add(file_user)
    await db_session.flush()
    db_session.add(UserRole(user_id=file_user.id, role_id=role.id))
    await db_session.commit()

    file_token = create_access_token({"sub": file_user.username, "role": "user"})
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    file_headers = {"Authorization": f"Bearer {file_token}"}

    # EN: Search verifies Modrinth project_type:datapack facet and mocked install writes validated ZIP.
    # JA: Modrinth 検索で project_type:datapack が指定され、導入時に検証済み ZIP が保存されることを確認する。
    captured_params: dict[str, object] = {}

    class _MockModrinthClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return None

        async def get(self, url: str, params=None):
            captured_params.update(params or {})

            class _Resp:
                status_code = 200

                def raise_for_status(self):
                    return None

                def json(self):
                    return {
                        "total_hits": 1,
                        "hits": [
                            {
                                "project_id": "abc123",
                                "slug": "terralith",
                                "title": "Terralith",
                                "description": "Worldgen datapack",
                                "author": "StardustLabs",
                                "downloads": 1000,
                                "versions": ["1.21.1"],
                            }
                        ],
                    }

            return _Resp()

    monkeypatch.setattr(datapacks_router.httpx, "AsyncClient", lambda **kwargs: _MockModrinthClient())
    s_resp = await async_client.get(
        "/api/servers/dp-paper/datapacks/search",
        params={"query": "terralith", "version": "1.21.1"},
        headers=admin_headers,
    )
    assert s_resp.status_code == 200
    assert "project_type:datapack" in str(captured_params.get("facets", ""))

    async def _fake_validate_url(url: str, *, resolve_dns: bool = True) -> str:
        return url

    async def _fake_stream_download(url: str, dest_path: Path, *, max_bytes: int, client_factory=None) -> int:
        content = _build_datapack_zip_bytes(pack_format=48, description="Terralith Pack")
        dest_path.write_bytes(content)
        return len(content)

    monkeypatch.setattr(datapacks_router, "validate_mod_download_url", _fake_validate_url)
    monkeypatch.setattr(datapacks_router, "stream_mod_download", _fake_stream_download)

    inst_resp = await async_client.post(
        "/api/servers/dp-paper/datapacks/install",
        json={
            "file_url": "https://cdn.modrinth.com/data/abc123/versions/v1/Terralith.zip",
            "filename": "Terralith.zip",
            "project_id": "abc123",
        },
        headers=admin_headers,
    )
    assert inst_resp.status_code == 200
    assert (srv_dir / "world" / "datapacks" / "Terralith.zip").is_file()

    # EN: Users lacking server.console.write cannot invoke live console datapack commands.
    # JA: server.console.write 権限がないユーザーからのライブコマンド実行は HTTP 403 で拒否される。
    fake_proc = _FakeProcess(running=True)
    monkeypatch.setattr(datapacks_router.MinecraftManager, "get", lambda _sid: fake_proc)

    prev_user_override = app.dependency_overrides.get(get_current_user)
    app.dependency_overrides[get_current_user] = lambda: file_user
    try:
        allowed_read = await async_client.get(
            "/api/servers/dp-paper/datapacks",
            headers=file_headers,
        )
        assert allowed_read.status_code == 200
        denied = await async_client.post(
            "/api/servers/dp-paper/datapacks/apply-live",
            json={"action": "reload"},
            headers=file_headers,
        )
        assert denied.status_code == 403
        assert fake_proc.commands == []
    finally:
        if prev_user_override is not None:
            app.dependency_overrides[get_current_user] = prev_user_override
        else:
            app.dependency_overrides.pop(get_current_user, None)

    # EN: Block command/quote injection in pack name while allowing exact validated commands.
    # JA: パック名へのコマンドインジェクションを遮断し、正当なコマンドのみ実行されることを確認する。
    injected = await async_client.post(
        "/api/servers/dp-paper/datapacks/apply-live",
        json={"action": "enable", "name": 'Terralith.zip"; stop'},
        headers=admin_headers,
    )
    assert injected.status_code == 400

    live_enable = await async_client.post(
        "/api/servers/dp-paper/datapacks/apply-live",
        json={"action": "enable", "name": "Terralith.zip"},
        headers=admin_headers,
    )
    assert live_enable.status_code == 200
    assert live_enable.json()["command"] == 'datapack enable "file/Terralith.zip"'
    assert fake_proc.commands[-1] == 'datapack enable "file/Terralith.zip"'

    live_reload = await async_client.post(
        "/api/servers/dp-paper/datapacks/apply-live",
        json={"action": "reload"},
        headers=admin_headers,
    )
    assert live_reload.status_code == 200
    assert fake_proc.commands[-1] == "reload"
