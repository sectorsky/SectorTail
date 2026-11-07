"""
EN: Tests for server-specific Java runtime resolution, fallback logic, and runtime management.
JA: サーバー個別Javaランタイム解決、フォールバックロジック、および管理APIのテスト。
"""

from unittest.mock import AsyncMock, patch

import pytest
from fastapi import HTTPException
from models import MinecraftServer, User
from routers.java import remove_java_version
from routers.servers import launch_preview, update_server
from schemas import LaunchPreviewRequest, ServerUpdate
from services.java_manager import (
    delete_java,
    get_java_usage_counts,
    resolve_java_for_server,
)
from services.minecraft_control import _build_process_for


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
        # server.java_version が None のまま維持されていること
        assert server.java_version is None


@pytest.mark.anyio
async def test_java_usage_counts():
    """
    EN: Verify accurate calculation of active server counts using each Java version.
    JA: 各Javaバージョンを使用する稼働サーバー数が正しく集計されることを検証する。
    """
    from unittest.mock import MagicMock

    db = MagicMock()
    # サーバー1: "17", サーバー2: "17", サーバー3: "jdk-21", サーバー4: None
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

    # 存在しないバージョンの場合は False
    with patch("services.java_manager.settings.JAVA_DIR", str(tmp_path)):
        assert delete_java("jdk-999") is False

        # 存在するディレクトリを作成して削除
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
    from unittest.mock import MagicMock

    db = MagicMock()
    # サーバーで "21" を使用中
    db.execute = AsyncMock(return_value=[("21",)])

    admin = User(id="u1", username="admin", role="admin")

    with pytest.raises(HTTPException) as exc_info:
        await remove_java_version(version="21", db=db, current_user=admin)

    assert exc_info.value.status_code == 400
    assert "i18n:api.java.in_use_by_servers" in exc_info.value.detail


@pytest.mark.anyio
async def test_launch_preview_with_java_version(tmp_path):
    """launch_preview API で指定した java_version のパスがコマンドラインに反映されること"""
    from unittest.mock import MagicMock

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
    from datetime import datetime, timezone
    from unittest.mock import MagicMock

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

    # 1. "17" への更新
    update_payload = ServerUpdate(java_version="17")
    await update_server(server_id="srv-update", payload=update_payload, request=req_mock, db=db, current_user=user)
    assert server.java_version == "17"

    # 2. 空文字への更新 (None / デフォルトにリセット)
    reset_payload = ServerUpdate(java_version="")
    await update_server(server_id="srv-update", payload=reset_payload, request=req_mock, db=db, current_user=user)
    assert server.java_version is None

    # 3. 不正な文字列 (パストラバーサル・記号) は 400 エラー
    invalid_payload = ServerUpdate(java_version="../evil/path")
    with pytest.raises(HTTPException) as exc_info:
        await update_server(server_id="srv-update", payload=invalid_payload, request=req_mock, db=db, current_user=user)
    assert exc_info.value.status_code == 400
    assert "i18n:api.servers.invalid_java_version" in exc_info.value.detail

    # 4. Bedrock サーバー種別への変更時は自動的に None に正規化される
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
        # NOT NULL 制約付きのテーブルを作成
        await conn.exec_driver_sql(
            "CREATE TABLE minecraft_servers (id VARCHAR PRIMARY KEY, name VARCHAR, java_version VARCHAR(32) NOT NULL)"
        )
        # マイグレーション実行
        await _migrate_java_version_nullability(conn)
        res = await conn.exec_driver_sql("PRAGMA table_info(minecraft_servers)")
        cols = res.fetchall()
        jv_col = next((c for c in cols if c[1] == "java_version"), None)
        assert jv_col is not None
        assert jv_col[3] == 0

        # 2回目のマイグレーション実行（冪等性検証）
        await _migrate_java_version_nullability(conn)
        res2 = await conn.exec_driver_sql("PRAGMA table_info(minecraft_servers)")
        cols2 = res2.fetchall()
        jv_col2 = next((c for c in cols2 if c[1] == "java_version"), None)
        assert jv_col2 is not None
        assert jv_col2[3] == 0
    await test_engine.dispose()

