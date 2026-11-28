# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Verification suite covering hybrid server mod/plugin destination routing, .7z/.rar extraction security,
    asynchronous Java runtime management, modern jarless modded server detection, file transfer permissions,
    and in-place server version upgrades.
JA: ハイブリッドサーバーの Mod/Plugin 自動振り分け、.7z/.rar 展開安全性、Java 非同期導入とアーキテクチャ検出、
    モダン Forge/NeoForge 検出、サーバー間ファイル転送権限、およびインプレース更新の検証テストスイート。
"""

from __future__ import annotations

import io
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from core.security import get_current_user, hash_password
from main import app
from models import MinecraftServer, Permission, User, UserPermissionGrant
from services import file_service, java_manager, minecraft_control, mod_destination, server_upgrade, sevenzip
from services.import_engine import minecraft_detect
from services.path_safety import UnsafePathError


def _make_jar_bytes(entries: dict[str, str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, content in entries.items():
            zf.writestr(name, content)
    return buf.getvalue()


def test_youer_mod_destination_routing_and_jar_inspection(tmp_path: Path):
    """
    EN: Verify artifact classification across plugin metadata, mod metadata, JAR inspection, and explicit fallback.
    JA: メタデータ・JAR 内部定義・明示フォールバックによる Youer ハイブリッドサーバーの配置先分類を検証する。
    """
    server = SimpleNamespace(server_type="youer", directory=str(tmp_path))

    assert mod_destination.classify_artifact_subdir("youer", project_type="plugin") == "plugins"
    assert mod_destination.classify_artifact_subdir("youer", loaders=["paper", "purpur"]) == "plugins"
    assert mod_destination.classify_artifact_subdir("youer", loaders=["neoforge"]) == "mods"
    assert mod_destination.classify_artifact_subdir("youer", loaders=["neoforge", "paper"]) == "mods"

    plugin_jar = _make_jar_bytes({"plugin.yml": "name: TestPlugin\nversion: 1.0\n"})
    mod_jar = _make_jar_bytes({"META-INF/neoforge.mods.toml": 'modLoader="javafml"\n'})
    hybrid_jar = _make_jar_bytes({"META-INF/mods.toml": "modLoader=javafml\n", "plugin.yml": "name: Dual\n"})
    ambiguous_jar = _make_jar_bytes({"README.txt": "hello\n"})

    assert mod_destination.inspect_jar_artifact_kind(plugin_jar) == "plugins"
    assert mod_destination.inspect_jar_artifact_kind(mod_jar) == "mods"
    assert mod_destination.inspect_jar_artifact_kind(hybrid_jar) == "mods"
    assert mod_destination.inspect_jar_artifact_kind(ambiguous_jar) is None

    assert mod_destination.resolve_artifact_dir(server, jar_path_or_bytes=plugin_jar) == str((tmp_path / "plugins").resolve())
    assert mod_destination.resolve_artifact_dir(
        server, jar_path_or_bytes=ambiguous_jar, explicit_target="plugins"
    ) == str((tmp_path / "plugins").resolve())
    assert mod_destination.resolve_artifact_dir(
        server, jar_path_or_bytes=ambiguous_jar, explicit_target="mods"
    ) == str((tmp_path / "mods").resolve())


@pytest.mark.asyncio
async def test_youer_upload_target_dir_validation(async_client, db_session, tmp_path: Path):
    """
    EN: Ensure manual upload endpoint accepts valid target_dir values and rejects unknown target directories.
    JA: 手動アップロード API が妥当な target_dir 指定を受理し、不正な配置先指定を 400 で拒否することを検証する。
    """
    srv_dir = tmp_path / "youer_srv"
    srv_dir.mkdir(parents=True)
    srv = MinecraftServer(
        id="srv-youer-upload",
        name="Youer Test",
        server_type="youer",
        mc_version="1.21.1",
        directory=str(srv_dir),
    )
    db_session.add(srv)
    await db_session.commit()

    ambiguous_jar = _make_jar_bytes({"custom/Asset.txt": "opaque"})
    bad_resp = await async_client.post(
        "/api/servers/srv-youer-upload/mods/upload?target_dir=invalid_dir",
        files={"file": ("opaque.jar", ambiguous_jar, "application/java-archive")},
    )
    assert bad_resp.status_code == 400
    assert "i18n:api.mods.invalid_target_dir" in str(bad_resp.json())

    ok_resp = await async_client.post(
        "/api/servers/srv-youer-upload/mods/upload?target_dir=plugins",
        files={"file": ("opaque.jar", ambiguous_jar, "application/java-archive")},
    )
    assert ok_resp.status_code == 200
    assert (srv_dir / "plugins" / "opaque.jar").is_file()


@pytest.mark.asyncio
async def test_archive_extract_7z_and_rar_safety(async_client, db_session, tmp_path: Path, monkeypatch):
    """
    EN: Verify .7z/.rar dispatch in file extraction, traversal/symlink rejection, and 422 error when RAR CLI is absent.
    JA: .7z/.rar の展開ディスパッチ、トラバーサル/シンボリックリンク拒否、および RAR ツール未導入時の 422 応答を検証する。
    """
    srv_dir = tmp_path / "files_srv"
    srv_dir.mkdir(parents=True)
    (srv_dir / "pack.rar").write_bytes(b"Rar!\x1a\x07\x01\x00")
    (srv_dir / "pack.7z").write_bytes(b"7z\xbc\xaf'\x1c")
    srv = MinecraftServer(
        id="srv-archive-1",
        name="Archive Test",
        server_type="paper",
        mc_version="1.21.1",
        directory=str(srv_dir),
    )
    db_session.add(srv)
    await db_session.commit()

    # EN: Missing host RAR extractor returns HTTP 422 with dedicated i18n detail key.
    # JA: RAR 展開コマンドが存在しない環境では専用の i18n キーを伴う HTTP 422 を返す。
    monkeypatch.setattr(sevenzip.shutil, "which", lambda _cmd: None)
    resp_missing = await async_client.post(
        "/api/files/srv-archive-1/extract",
        json={"path": "pack.rar"},
    )
    assert resp_missing.status_code == 422
    assert resp_missing.json()["detail"] == "i18n:files.rar_extractor_unavailable"

    # EN: Path traversal and symlink entries inside RAR archives are blocked prior to extraction.
    # JA: RAR アーカイブ内のトラバーサルおよびシンボリックリンクは展開コマンド実行前に確実に遮断する。
    dest = tmp_path / "rar_dest"
    dest.mkdir()
    monkeypatch.setattr(sevenzip, "_rar_candidates", lambda: [("/usr/bin/unrar", "unrar")])
    monkeypatch.setattr(
        sevenzip,
        "_list_rar_with_candidate",
        lambda _cmd, _kind, _path: [{"name": "../escape.txt", "size": 10, "is_dir": False, "is_link": False}],
    )
    with pytest.raises(UnsafePathError):
        sevenzip.extract_rar(str(srv_dir / "pack.rar"), str(dest))

    monkeypatch.setattr(
        sevenzip,
        "_list_rar_with_candidate",
        lambda _cmd, _kind, _path: [{"name": "evil_link", "size": 0, "is_dir": False, "is_link": True}],
    )
    with pytest.raises(UnsafePathError):
        sevenzip.extract_rar(str(srv_dir / "pack.rar"), str(dest))

    called_formats: list[str] = []
    monkeypatch.setattr(sevenzip, "extract", lambda src, dst: called_formats.append(f"7z:{Path(src).name}->{dst}"))
    monkeypatch.setattr(sevenzip, "extract_rar", lambda src, dst: called_formats.append(f"rar:{Path(src).name}->{dst}"))

    assert await file_service.extract_archive(str(srv_dir), "pack.7z") is True
    assert await file_service.extract_archive(str(srv_dir), "pack.rar") is True
    assert any(entry.startswith("7z:pack.7z->") for entry in called_formats)
    assert any(entry.startswith("rar:pack.rar->") for entry in called_formats)


@pytest.mark.asyncio
async def test_java_installed_arch_and_async_download_task(async_client, tmp_path: Path, monkeypatch):
    """
    EN: Verify list_installed_javas includes architecture labels and Java download endpoint queues a TaskManager task.
    JA: list_installed_javas の arch 付与および Java ダウンロード API による TaskManager タスク発行を検証する。
    """
    jdk_dir = tmp_path / "jdk-21"
    (jdk_dir / "bin").mkdir(parents=True)
    (jdk_dir / "release").write_text('JAVA_VERSION="21.0.5"\nOS_ARCH="aarch64"\n', encoding="utf-8")

    monkeypatch.setattr(java_manager.settings, "JAVA_DIR", str(tmp_path))
    monkeypatch.setattr(java_manager, "is_termux", lambda: False)

    javas = await java_manager.list_installed_javas()
    assert len(javas) == 1
    assert javas[0]["version"] == "jdk-21"
    assert javas[0]["arch"] == "aarch64"

    monkeypatch.setattr(java_manager, "get_os_arch", lambda: ("linux", "x64"))
    import routers.java as java_router

    monkeypatch.setattr(java_router, "get_os_arch", lambda: ("linux", "x64"))
    fake_task = SimpleNamespace(id="task-java-21")
    monkeypatch.setattr(java_router, "start_java_download_task", lambda major, target: fake_task)

    resp = await async_client.post("/api/java/download/21")
    assert resp.status_code == 200
    assert resp.json() == {"success": True, "task_id": "task-java-21", "major": 21}

    resp_bad = await async_client.post("/api/java/download/5")
    assert resp_bad.status_code == 400


def test_modern_jarless_modded_detection_and_shared_non_eula(tmp_path: Path):
    """
    EN: Verify jarless NeoForge and Forge (1.17+) detection and shared non-EULA server type constants.
    JA: JAR を持たないモダン NeoForge/Forge 構成の検出と共通 EULA 不要サーバー種別定義を検証する。
    """
    nf_root = tmp_path / "neoforge_srv"
    nf_lib = nf_root / "libraries" / "net" / "neoforged" / "neoforge" / "21.1.72"
    nf_lib.mkdir(parents=True)
    (nf_lib / "unix_args.txt").write_text("-cp ...", encoding="utf-8")
    (nf_root / "run.sh").write_text("#!/bin/sh\njava @libraries/net/neoforged/neoforge/21.1.72/unix_args.txt\n", encoding="utf-8")

    res_nf = minecraft_detect.detect_server(nf_root)
    assert res_nf.server_type == "neoforge"
    assert res_nf.mc_version == "1.21.1"
    assert res_nf.jar_file == "libraries/net/neoforged/neoforge/21.1.72/unix_args.txt"
    assert res_nf.ambiguous is False

    fg_root = tmp_path / "forge_srv"
    fg_lib = fg_root / "libraries" / "net" / "minecraftforge" / "forge" / "1.20.1-47.3.0"
    fg_lib.mkdir(parents=True)
    (fg_lib / "win_args.txt").write_text("-cp ...", encoding="utf-8")

    res_fg = minecraft_detect.detect_server(fg_root)
    assert res_fg.server_type == "forge"
    assert res_fg.mc_version == "1.20.1"
    assert res_fg.jar_file == "libraries/net/minecraftforge/forge/1.20.1-47.3.0/win_args.txt"
    assert res_fg.ambiguous is False

    for proxy_type in (
        "velocity",
        "bungeecord",
        "waterdogpe",
        "geyser_standalone",
        "bedrock_connect",
        "mc_xbox_broadcast",
        "viaproxy",
    ):
        assert proxy_type in minecraft_control.NON_EULA_TYPES
    assert "vanilla" not in minecraft_control.NON_EULA_TYPES


@pytest.mark.asyncio
async def test_transfer_conflict_without_source_and_move_delete_permission(async_client, db_session, tmp_path: Path):
    """
    EN: Verify conflict check accepts optional source_server_id and move operations enforce server.file.delete on source.
    JA: 転送競合チェックの source_server_id 省略許容および移動操作での転送元 server.file.delete 権限強制を検証する。
    """
    src_dir = tmp_path / "src_srv"
    dst_dir = tmp_path / "dst_srv"
    src_dir.mkdir(parents=True)
    dst_dir.mkdir(parents=True)
    (src_dir / "config.yml").write_text("k: v\n", encoding="utf-8")
    (dst_dir / "config.yml").write_text("k: old\n", encoding="utf-8")

    src_srv = MinecraftServer(
        id="srv-tr-src",
        name="Source",
        server_type="paper",
        mc_version="1.21.1",
        directory=str(src_dir),
    )
    dst_srv = MinecraftServer(
        id="srv-tr-dst",
        name="Dest",
        server_type="paper",
        mc_version="1.21.1",
        directory=str(dst_dir),
    )
    db_session.add_all([src_srv, dst_srv])
    await db_session.commit()

    # EN: Conflict check works without source_server_id and detects colliding filename on destination.
    # JA: 転送元 ID を省略した競合チェックでも転送先の同名ファイルを検出できる。
    conflict_resp = await async_client.post(
        "/api/transfer/conflicts",
        json={"destination_server_id": "srv-tr-dst", "destination_dir": "", "names": ["config.yml"]},
    )
    assert conflict_resp.status_code == 200
    assert conflict_resp.json()["conflicts"] == ["config.yml"]

    # EN: Non-admin user with read on source + full write/delete/read on dest is blocked from 'move' without source delete.
    # JA: 転送元読取と転送先書込・削除権限のみ持つユーザーは、転送元削除権限がない限り move 操作を拒否される。
    non_admin = User(
        username="transfer_tester",
        hashed_password=hash_password("pw-12345"),
        role="user",
        is_active=True,
    )
    db_session.add(non_admin)
    await db_session.commit()
    await db_session.refresh(non_admin)

    for key in ("server.file.read", "server.file.write", "server.file.delete"):
        perm = Permission(key=key, description=key)
        db_session.add(perm)
        await db_session.flush()
        if key == "server.file.read":
            db_session.add(
                UserPermissionGrant(user_id=non_admin.id, permission_id=perm.id, effect="allow", server_id="srv-tr-src")
            )
        db_session.add(
            UserPermissionGrant(user_id=non_admin.id, permission_id=perm.id, effect="allow", server_id="srv-tr-dst")
        )
    await db_session.commit()

    prev_override = app.dependency_overrides.get(get_current_user)
    app.dependency_overrides[get_current_user] = lambda: non_admin
    try:
        move_denied = await async_client.post(
            "/api/transfer",
            json={
                "source_server_id": "srv-tr-src",
                "destination_server_id": "srv-tr-dst",
                "paths": ["config.yml"],
                "destination_dir": "",
                "operation": "move",
                "conflict_strategy": "overwrite",
            },
        )
        assert move_denied.status_code == 403
        assert "server.file.delete" in str(move_denied.json())
    finally:
        if prev_override is not None:
            app.dependency_overrides[get_current_user] = prev_override
        else:
            app.dependency_overrides.pop(get_current_user, None)


@pytest.mark.asyncio
async def test_server_upgrade_returns_old_version_and_syncs_launch_file(tmp_path: Path, monkeypatch):
    """
    EN: Verify in-place upgrade preserves the pre-upgrade version string in old_version and updates launch_file.
    JA: インプレース更新が更新前の mc_version を old_version に返し、launch_file を新しい実行ファイルへ同期することを検証する。
    """
    srv_dir = tmp_path / "upg_srv"
    srv_dir.mkdir(parents=True)
    (srv_dir / "paper-1.20.4.jar").write_bytes(b"old-jar")

    srv = SimpleNamespace(
        id="srv-upg-1",
        name="UpgradeSrv",
        server_type="paper",
        mc_version="1.20.4",
        jar_file="paper-1.20.4.jar",
        launch_file="paper-1.20.4.jar",
        directory=str(srv_dir),
        status="stopped",
    )

    monkeypatch.setattr(server_upgrade, "_download_jar_for_server", AsyncMock(return_value="paper-1.21.1-55.jar"))

    res = await server_upgrade.upgrade_server_version(
        srv,
        target_version="1.21.1",
        target_type="paper",
        target_build="55",
        download_now=True,
    )
    assert res["old_version"] == "1.20.4"
    assert res["new_version"] == "1.21.1"
    assert srv.mc_version == "1.21.1"
    assert srv.jar_file == "paper-1.21.1-55.jar"
    assert srv.launch_file == "paper-1.21.1-55.jar"
