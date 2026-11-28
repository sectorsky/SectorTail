# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests for server-specific Java runtime resolution, fallback logic, recommended Java matrix, and runtime management.
JA: サーバー個別Javaランタイム解決、フォールバックロジック、推奨Java判定マトリクス、および管理APIのテスト。
"""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException
from models import MinecraftServer, User
from routers.java import remove_java_version, required_java
from routers.servers import _server_to_dict, launch_preview, update_server
from schemas import LaunchPreviewRequest, ServerOut, ServerUpdate
from services.java_manager import (
    SUPPORTED_JAVA_LTS_VERSIONS,
    delete_java,
    get_java_usage_counts,
    get_required_java,
    resolve_java_for_server,
)
from services.minecraft_control import _build_process_for


def test_supported_java_lts_versions_and_recommended_matrix():
    """
    EN: Verify supported LTS list (25, 21, 17, 11, 8) and recommended Java version matrix across MC releases and server types.
    JA: サポート対象LTS一覧 (25, 21, 17, 11, 8) およびMCバージョン・サーバー種別別の推奨Java判定マトリクスを検証する。
    """
    assert SUPPORTED_JAVA_LTS_VERSIONS == (25, 21, 17, 11, 8)

    # EN: MC 1.16.5 and older require Java 8 LTS.
    # JA: MC 1.16.5 以下は Java 8 LTS が推奨されること。
    for old_ver in ("1.7.10", "1.8.8", "1.12.2", "1.16.5"):
        assert get_required_java(old_ver, "vanilla") == 8
        assert get_required_java(old_ver, "forge") == 8

    # EN: MC 1.17.x through 1.20.4 require Java 17 LTS.
    # JA: MC 1.17.x 〜 1.20.4 は Java 17 LTS が推奨されること。
    for mid_ver in ("1.17", "1.17.1", "1.18.2", "1.19.4", "1.20", "1.20.1", "1.20.4"):
        assert get_required_java(mid_ver, "paper") == 17
        assert get_required_java(mid_ver, "fabric") == 17

    # EN: MC 1.20.5+ and 1.21.x require Java 21 LTS across standard and modded servers.
    # JA: MC 1.20.5 以降および 1.21.x はバニラ・プラグイン・Modサーバーともに Java 21 LTS が推奨されること。
    for modern_ver in ("1.20.5", "1.20.6", "1.21", "1.21.1", "1.21.4"):
        for stype in ("vanilla", "paper", "purpur", "folia", "forge", "neoforge", "fabric", "youer"):
            assert get_required_java(modern_ver, stype) == 21

    # EN: Future MC 26.x / 1.26+ releases recommend Java 25 LTS.
    # JA: MC 26.x / 1.26 以降は最新LTSの Java 25 が推奨されること。
    assert get_required_java("26.1", "vanilla") == 25
    assert get_required_java("1.26", "paper") == 25

    # EN: Proxy and cross-play companion servers recommend modern LTS (21/25) and never fall back to Java 8.
    # JA: プロキシおよびクロスプレイ・接続補助サーバーは最新系LTS（21または25）を返し、決して Java 8 にならないこと。
    for proxy_or_companion in (
        "velocity",
        "bungeecord",
        "waterdogpe",
        "viaproxy",
        "geyser_standalone",
        "bedrock_connect",
        "mc_xbox_broadcast",
    ):
        for sample_ver in ("", "latest", "2109", "3.4.0-SNAPSHOT", "1.15", "2.0.4"):
            rec = get_required_java(sample_ver, proxy_or_companion)
            assert rec in (21, 25)
            assert rec != 8

    # EN: Empty, "latest", or unparseable version strings never fall back to Java 8.
    # JA: 空文字、"latest"、またはパース不能な文字列のデフォルトが絶対に Java 8 にならないこと。
    assert get_required_java("", "vanilla") == 25
    assert get_required_java("latest", "paper") == 25
    assert get_required_java("unknown-build", "vanilla") == 25
    assert get_required_java("", "forge") == 21


@pytest.mark.anyio
async def test_required_java_endpoint_returns_supported_lts():
    """
    EN: Verify /api/java/required returns the recommended major version and supported LTS list.
    JA: /api/java/required エンドポイントが推奨メジャーバージョンとサポート対象LTS一覧を返すことを検証する。
    """
    res_117 = await required_java(mc_version="1.17.1", server_type="vanilla")
    assert res_117["java_version"] == 17
    assert res_117["required_major"] == 17
    assert res_117["supported_lts"] == [25, 21, 17, 11, 8]

    res_proxy = await required_java(mc_version="1.12", server_type="geyser_standalone")
    assert res_proxy["java_version"] in (21, 25)


def test_server_to_dict_has_custom_icon_flag(tmp_path):
    """
    EN: Verify _server_to_dict and ServerOut accurately reflect whether server-icon.png exists on disk.
    JA: _server_to_dict および ServerOut が server-icon.png の存在有無 (has_custom_icon) を正確に反映することを検証する。
    """
    srv_dir = tmp_path / "icon_test_server"
    srv_dir.mkdir()

    server = MinecraftServer(
        id="srv-icon",
        name="icon_test_server",
        display_name="Icon Test Server",
        directory=str(srv_dir),
        mc_version="1.21.4",
        server_type="paper",
        port=25565,
        max_memory="2G",
        min_memory="1G",
        jvm_args="",
        jar_file="paper.jar",
        launch_file="paper.jar",
        status="stopped",
        auto_restart=False,
        eula_accepted=True,
        motd="A Minecraft Server",
        discord_channel_id="",
        dynmap_url="",
        created_at=datetime.now(timezone.utc),
    )

    # EN: Without server-icon.png, has_custom_icon must be False.
    # JA: server-icon.png が存在しない場合、has_custom_icon は False であること。
    d_without = _server_to_dict(server)
    assert d_without["has_custom_icon"] is False
    out_without = ServerOut(**d_without)
    assert out_without.has_custom_icon is False

    # EN: Once server-icon.png is created in the server directory, has_custom_icon must be True.
    # JA: サーバーディレクトリ直下に server-icon.png が存在する場合、has_custom_icon は True になること。
    icon_file = srv_dir / "server-icon.png"
    icon_file.write_bytes(b"\x89PNG\r\n\x1a\n")
    d_with = _server_to_dict(server)
    assert d_with["has_custom_icon"] is True
    out_with = ServerOut(**d_with)
    assert out_with.has_custom_icon is True


@pytest.mark.anyio
async def test_resolve_java_for_server_default():
    """
    EN: Verify dynamic automatic resolution when server.java_version is None.
    JA: server.java_version未指定時に動的自動解決されることを検証する。
    """
    server = MinecraftServer(
        id="srv-auto",
        name="Auto Java Server",
        mc_version="1.21.1",
        server_type="paper",
        java_version=None,
    )
    with patch("services.java_manager.ensure_java", new=AsyncMock(return_value="/opt/java/bin/java")) as mock_ensure:
        resolved = await resolve_java_for_server(server)
        assert resolved == "/opt/java/bin/java"
        mock_ensure.assert_awaited_once_with("1.21.1", server_type="paper")


@pytest.mark.anyio
async def test_resolve_java_for_server_specified():
    """
    EN: Verify prioritized resolution of specified server.java_version runtime path.
    JA: 指定されたJavaバージョンが優先解決されることを検証する。
    """
    server = MinecraftServer(
        id="srv-custom",
        name="Custom Java Server",
        mc_version="1.21.1",
        server_type="paper",
        java_version="17",
    )
    with (
        patch("services.java_manager.resolve_java_path_for_version", return_value="/opt/jdk-17/bin/java") as mock_res,
        patch("services.java_manager.ensure_java", new=AsyncMock(return_value="/opt/default/bin/java")) as mock_ensure,
    ):
        resolved = await resolve_java_for_server(server)
        assert resolved == "/opt/jdk-17/bin/java"
        mock_res.assert_called_once_with("17")
        mock_ensure.assert_not_called()


@pytest.mark.anyio
async def test_resolve_java_for_server_fallback_when_missing():
    """
    EN: Verify warning log and fallback resolution when specified Java is missing.
    JA: 指定Java未検出時に警告を出力し自動解決へフォールバックすることを検証する。
    """
    server = MinecraftServer(
        id="srv-missing",
        name="Missing Java Server",
        mc_version="1.21.1",
        server_type="paper",
        java_version="non-existent-java",
    )
    with (
        patch("services.java_manager.resolve_java_path_for_version", return_value=None),
        patch("services.java_manager.ensure_java", new=AsyncMock(return_value="/opt/fallback/bin/java")) as mock_ensure,
    ):
        resolved = await resolve_java_for_server(server)
        assert resolved == "/opt/fallback/bin/java"
        mock_ensure.assert_awaited_once_with("1.21.1", server_type="paper")


@pytest.mark.anyio
async def test_minecraft_control_does_not_overwrite_java_version(tmp_path):
    """
    EN: Verify process creation preserves server.java_version without overwriting.
    JA: プロセス生成時にserver.java_versionが上書きされず維持されることを検証する。
    """
    srv_dir = tmp_path / "paper_server"
    srv_dir.mkdir()
    (srv_dir / "paper.jar").write_bytes(b"dummy")

    server = MinecraftServer(
        id="srv-control",
        name="Control Server",
        directory=str(srv_dir),
        mc_version="1.21.1",
        server_type="paper",
        jar_file="paper.jar",
        launch_file="paper.jar",
        java_version=None,
    )

    with patch("services.minecraft_control.resolve_java_for_server", new=AsyncMock(return_value="/opt/java/bin/java")):
        proc = await _build_process_for(server)
        assert proc is not None
        assert proc.java_path == "/opt/java/bin/java"
        # EN: Confirm server.java_version remains None without being overwritten.
        # JA: server.java_version が None のまま維持されていることを確認する。
        assert server.java_version is None


@pytest.mark.anyio
async def test_java_usage_counts():
    """
    EN: Verify accurate calculation of active server counts using each Java version.
    JA: 各Javaバージョンを使用する稼働サーバー数が正しく集計されることを検証する。
    """
    db = MagicMock()
    # EN: Mock four servers configured with "17", "17", "jdk-21", and None.
    # JA: "17", "17", "jdk-21", None が設定された4台のサーバーをモックする。
    db.execute = AsyncMock(return_value=[("17",), ("17",), ("jdk-21",), (None,)])

    counts = await get_java_usage_counts(db)
    assert counts.get("17") == 2
    assert counts.get("jdk-21") == 1
    assert None not in counts
    assert "" not in counts


@pytest.mark.anyio
async def test_delete_java_validation(tmp_path):
    """
    EN: Verify path traversal prevention and deletion validation for Java runtimes.
    JA: Javaランタイム削除時のパストラバーサル防止および妥当性検証を確認する。
    """
    with pytest.raises(ValueError):
        delete_java("../outside")

    with pytest.raises(ValueError):
        delete_java("/bin/sh")

    with pytest.raises(ValueError):
        delete_java("..")

    # EN: Deleting a non-existent version returns False; deleting an existing directory succeeds.
    # JA: 存在しないバージョンは False を返し、存在するディレクトリは正常に削除されることを確認する。
    with patch("services.java_manager.settings.JAVA_DIR", str(tmp_path)):
        assert delete_java("jdk-999") is False

        jdk_dir = tmp_path / "jdk-888"
        jdk_dir.mkdir()
        assert jdk_dir.is_dir()
        assert delete_java("jdk-888") is True
        assert not jdk_dir.exists()


@pytest.mark.anyio
async def test_delete_installed_java_endpoint_blocks_when_in_use():
    """
    EN: Verify that deleting an in-use Java runtime is blocked with 400 error.
    JA: 使用中サーバーが存在するJavaランタイムの削除が400エラーで阻止されることを検証する。
    """
    db = MagicMock()
    # EN: Simulate one server actively referencing Java "21".
    # JA: サーバーで Java "21" を使用中の状態をモックする。
    db.execute = AsyncMock(return_value=[("21",)])

    admin = User(id="u1", username="admin", role="admin")

    with pytest.raises(HTTPException) as exc_info:
        await remove_java_version(version="21", db=db, current_user=admin)

    assert exc_info.value.status_code == 400
    assert "i18n:api.java.in_use_by_servers" in exc_info.value.detail


@pytest.mark.anyio
async def test_launch_preview_with_java_version(tmp_path):
    """
    EN: Verify launch_preview reflects the resolved executable path for the specified java_version.
    JA: launch_preview API で指定した java_version のパスがコマンドラインに反映されることを検証する。
    """
    db = MagicMock()
    server = MinecraftServer(
        id="srv-preview",
        name="Preview Server",
        directory=str(tmp_path),
        mc_version="1.21.1",
        server_type="paper",
        jar_file="paper.jar",
        launch_file="paper.jar",
        java_version=None,
    )
    mock_res = MagicMock()
    mock_res.scalar_one_or_none.return_value = server
    db.execute = AsyncMock(return_value=mock_res)

    user = User(id="u1", username="user", role="user")

    with patch("routers.servers.resolve_java_path_for_version", return_value="/custom/jdk-17/bin/java"):
        req = LaunchPreviewRequest(
            server_type="paper",
            launch_file="paper.jar",
            java_version="17",
        )
        res = await launch_preview(server_id="srv-preview", payload=req, db=db, current_user=user)
        assert res.command.startswith("/custom/jdk-17/bin/java")


@pytest.mark.anyio
async def test_update_server_java_version(tmp_path):
    """
    EN: Verify updating server java_version including reset and Bedrock normalization.
    JA: serverのjava_version更新、リセット、およびBedrock正規化を検証する。
    """
    db = MagicMock()
    server = MinecraftServer(
        id="srv-update",
        name="Update Server",
        display_name="Update Server",
        directory=str(tmp_path),
        mc_version="1.21.1",
        server_type="paper",
        port=25565,
        max_memory="2G",
        min_memory="1G",
        jar_file="paper.jar",
        launch_file="paper.jar",
        status="stopped",
        auto_restart=False,
        eula_accepted=True,
        motd="A Minecraft Server",
        discord_channel_id="",
        dynmap_url="",
        created_at=datetime.now(timezone.utc),
        rcon_enabled=False,
        java_version=None,
    )
    mock_res = MagicMock()
    mock_res.scalar_one_or_none.return_value = server
    db.execute = AsyncMock(return_value=mock_res)
    db.commit = AsyncMock()
    db.refresh = AsyncMock()

    user = User(id="u1", username="admin", role="admin")
    req_mock = MagicMock()
    req_mock.client.host = "127.0.0.1"

    # EN: Update java_version to "17".
    # JA: java_version を "17" に更新する。
    update_payload = ServerUpdate(java_version="17")
    await update_server(server_id="srv-update", payload=update_payload, request=req_mock, db=db, current_user=user)
    assert server.java_version == "17"

    # EN: Reset java_version to None when an empty string is provided.
    # JA: 空文字が指定された場合は None（デフォルト自動検出）にリセットする。
    reset_payload = ServerUpdate(java_version="")
    await update_server(server_id="srv-update", payload=reset_payload, request=req_mock, db=db, current_user=user)
    assert server.java_version is None

    # EN: Reject invalid java_version strings containing path traversal characters with HTTP 400.
    # JA: パストラバーサル等を含む不正な文字列は 400 エラーで拒否する。
    invalid_payload = ServerUpdate(java_version="../evil/path")
    with pytest.raises(HTTPException) as exc_info:
        await update_server(server_id="srv-update", payload=invalid_payload, request=req_mock, db=db, current_user=user)
    assert exc_info.value.status_code == 400
    assert "i18n:api.servers.invalid_java_version" in exc_info.value.detail

    # EN: Switching server_type to bedrock normalizes java_version to None.
    # JA: Bedrock サーバー種別への変更時は自動的に None に正規化される。
    bedrock_payload = ServerUpdate(server_type="bedrock", java_version="21")
    await update_server(server_id="srv-update", payload=bedrock_payload, request=req_mock, db=db, current_user=user)
    assert server.java_version is None


@pytest.mark.anyio
async def test_migrate_java_version_nullability_idempotent():
    """
    EN: Verify migration of java_version column to nullable in SQLite tables.
    JA: SQLite テーブルにおいて java_version カラムが NULL 許容へ正常に移行されることを検証する。
    """
    from database import _migrate_java_version_nullability
    from sqlalchemy.ext.asyncio import create_async_engine

    test_engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with test_engine.begin() as conn:
        # EN: Create a table with a NOT NULL constraint on java_version.
        # JA: NOT NULL 制約付きのテーブルを作成する。
        await conn.exec_driver_sql(
            "CREATE TABLE minecraft_servers (id VARCHAR PRIMARY KEY, name VARCHAR, java_version VARCHAR(32) NOT NULL)"
        )
        # EN: Execute migration and verify java_version is now nullable.
        # JA: マイグレーションを実行し NULL 許容になったことを確認する。
        await _migrate_java_version_nullability(conn)
        res = await conn.exec_driver_sql("PRAGMA table_info(minecraft_servers)")
        cols = res.fetchall()
        jv_col = next((c for c in cols if c[1] == "java_version"), None)
        assert jv_col is not None
        assert jv_col[3] == 0

        # EN: Execute migration a second time to verify idempotency.
        # JA: 2回目のマイグレーションを実行し冪等性を検証する。
        await _migrate_java_version_nullability(conn)
        res2 = await conn.exec_driver_sql("PRAGMA table_info(minecraft_servers)")
        cols2 = res2.fetchall()
        jv_col2 = next((c for c in cols2 if c[1] == "java_version"), None)
        assert jv_col2 is not None
        assert jv_col2[3] == 0
    await test_engine.dispose()
