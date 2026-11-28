# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Unit tests verifying partial per-tab server updates, null-field clearing, and metrics_retention_days round-tripping.
JA: タブ単位の部分サーバー更新、明示的 None 指定によるクリア処理、および metrics_retention_days 往復永続化の単体テスト。
"""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest
from models import MinecraftServer, User
from pydantic import ValidationError
from routers.servers import _server_to_dict, update_server
from schemas import ServerOut, ServerUpdate


def _make_server(tmp_path, server_type: str = "paper") -> MinecraftServer:
    """
    EN: Build an in-memory MinecraftServer instance bound to tmp_path for testing.
    JA: テスト用に tmp_path を指すインメモリ MinecraftServer インスタンスを生成する。
    """
    return MinecraftServer(
        id="srv-partial-1",
        name="partial_srv",
        display_name="Partial Server",
        directory=str(tmp_path),
        mc_version="1.21.4",
        server_type=server_type,
        port=25565,
        port_secondary=25566,
        max_memory="4G",
        min_memory="2G",
        jvm_args="-XX:+UseG1GC",
        jar_file="paper.jar",
        launch_file="paper.jar",
        status="stopped",
        auto_restart=True,
        auto_start_on_boot=True,
        auto_restart_on_crash=True,
        max_crash_restarts=5,
        crash_restart_delay_sec=15,
        eula_accepted=True,
        motd="Original MOTD",
        discord_channel_id="123456",
        dynmap_url="https://map.example.com",
        created_at=datetime.now(timezone.utc),
        rcon_enabled=True,
        rcon_port=25580,
        java_version="21",
        metrics_retention_days=30,
        memory_max_mb=4096,
        cpu_quota_percent=200,
    )


def _make_db(server: MinecraftServer) -> MagicMock:
    """
    EN: Build a mocked AsyncSession returning the specified server row.
    JA: 指定したサーバーレコードを返すモック AsyncSession を生成する。
    """
    db = MagicMock()
    mock_res = MagicMock()
    mock_res.scalar_one_or_none.return_value = server
    db.execute = AsyncMock(return_value=mock_res)
    db.commit = AsyncMock()
    db.refresh = AsyncMock()
    return db


@pytest.mark.anyio
async def test_partial_general_update_preserves_other_tabs(tmp_path):
    """
    EN: Verify updating general fields alone preserves runtime, integration, and retention values.
    JA: 基本タブ項目のみの部分更新で起動・連携・保持期間の各設定値が上書きされず保持されることを検証する。
    """
    server = _make_server(tmp_path)
    db = _make_db(server)
    user = User(id="u1", username="admin", role="admin")
    req_mock = MagicMock()
    req_mock.client.host = "127.0.0.1"

    res = await update_server(
        server_id=server.id,
        payload=ServerUpdate(display_name="Renamed Lobby", port=25570),
        request=req_mock,
        db=db,
        current_user=user,
    )

    assert res.display_name == "Renamed Lobby"
    assert res.port == 25570
    assert server.max_memory == "4G"
    assert server.jvm_args == "-XX:+UseG1GC"
    assert server.java_version == "21"
    assert server.rcon_port == 25580
    assert server.dynmap_url == "https://map.example.com"
    assert res.metrics_retention_days == 30
    assert res.memory_max_mb == 4096
    assert res.cpu_quota_percent == 200


@pytest.mark.anyio
async def test_clear_secondary_and_rcon_ports_to_default(tmp_path):
    """
    EN: Verify explicit null clears port_secondary and rcon_port and re-syncs server.properties defaults.
    JA: port_secondary と rcon_port に明示的 None を渡すとクリアされ server.properties も既定値へ再同期されることを検証する。
    """
    server = _make_server(tmp_path)
    db = _make_db(server)
    user = User(id="u1", username="admin", role="admin")
    req_mock = MagicMock()
    req_mock.client.host = "127.0.0.1"

    props_file = tmp_path / "server.properties"
    props_file.write_text("server-port=25565\nquery.port=25566\nrcon.port=25580\n", encoding="utf-8")

    # EN: Clear secondary port via General tab partial payload.
    # JA: 基本タブ相当の部分更新で port_secondary を None へクリアする。
    res_general = await update_server(
        server_id=server.id,
        payload=ServerUpdate(port=25565, port_secondary=None),
        request=req_mock,
        db=db,
        current_user=user,
    )
    assert res_general.port_secondary is None
    assert "query.port=25565" in props_file.read_text(encoding="utf-8")

    # EN: Clear rcon_port via Integrations tab partial payload.
    # JA: 連携タブ相当の部分更新で rcon_port を None へクリアし、既定の 25575 が同期されることを検証する。
    res_integrations = await update_server(
        server_id=server.id,
        payload=ServerUpdate(rcon_enabled=True, rcon_port=None),
        request=req_mock,
        db=db,
        current_user=user,
    )
    assert res_integrations.rcon_port is None
    assert "rcon.port=25575" in props_file.read_text(encoding="utf-8")


@pytest.mark.anyio
async def test_metrics_retention_days_roundtrip_and_reset(tmp_path):
    """
    EN: Verify metrics_retention_days accepts custom days, 0 (forever), explicit None reset, and bounds validation.
    JA: metrics_retention_days の数値指定、0 (無期限)、None リセット、および境界値バリデーションを検証する。
    """
    server = _make_server(tmp_path)
    db = _make_db(server)
    user = User(id="u1", username="admin", role="admin")
    req_mock = MagicMock()
    req_mock.client.host = "127.0.0.1"

    # EN: Update to 0 (infinite retention).
    # JA: 0 (無期限保持) への更新。
    res_zero = await update_server(
        server_id=server.id,
        payload=ServerUpdate(metrics_retention_days=0),
        request=req_mock,
        db=db,
        current_user=user,
    )
    assert server.metrics_retention_days == 0
    assert res_zero.metrics_retention_days == 0

    # EN: Reset explicitly back to None (inherit global default).
    # JA: 明示的な None 指定によるシステム既定へのリセット。
    res_none = await update_server(
        server_id=server.id,
        payload=ServerUpdate(metrics_retention_days=None),
        request=req_mock,
        db=db,
        current_user=user,
    )
    assert server.metrics_retention_days is None
    assert res_none.metrics_retention_days is None

    # EN: Serialization helper mirrors fields into ServerOut accurately.
    # JA: _server_to_dict が ServerOut へ対象フィールドを正しく出力することを検証する。
    server.metrics_retention_days = 90
    out = ServerOut(**_server_to_dict(server))
    assert out.metrics_retention_days == 90
    assert out.memory_max_mb == 4096
    assert out.cpu_quota_percent == 200

    with pytest.raises(ValidationError):
        ServerUpdate(metrics_retention_days=-1)
    with pytest.raises(ValidationError):
        ServerUpdate(metrics_retention_days=3651)


@pytest.mark.anyio
async def test_runtime_resource_limits_update_and_clear(tmp_path):
    """
    EN: Verify memory_max_mb and cpu_quota_percent support partial update, explicit None clearing, and bounds checks.
    JA: memory_max_mb と cpu_quota_percent の部分更新、明示的 None クリア、および境界値バリデーションを検証する。
    """
    server = _make_server(tmp_path)
    db = _make_db(server)
    user = User(id="u1", username="admin", role="admin")
    req_mock = MagicMock()
    req_mock.client.host = "127.0.0.1"

    # EN: Update hard resource limits via PATCH /servers/{id}.
    # JA: PATCH /servers/{id} によるハードリソース制限値の更新。
    res_set = await update_server(
        server_id=server.id,
        payload=ServerUpdate(memory_max_mb=8192, cpu_quota_percent=400),
        request=req_mock,
        db=db,
        current_user=user,
    )
    assert server.memory_max_mb == 8192
    assert server.cpu_quota_percent == 400
    assert res_set.memory_max_mb == 8192
    assert res_set.cpu_quota_percent == 400

    # EN: Clear overrides explicitly with None while preserving unrelated fields.
    # JA: 無関係なフィールドを維持したまま明示的な None 指定で無制限状態へクリアする。
    res_clear = await update_server(
        server_id=server.id,
        payload=ServerUpdate(memory_max_mb=None, cpu_quota_percent=None),
        request=req_mock,
        db=db,
        current_user=user,
    )
    assert server.memory_max_mb is None
    assert server.cpu_quota_percent is None
    assert res_clear.memory_max_mb is None
    assert res_clear.cpu_quota_percent is None
    assert server.display_name == "Partial Server"

    with pytest.raises(ValidationError):
        ServerUpdate(memory_max_mb=64)
    with pytest.raises(ValidationError):
        ServerUpdate(cpu_quota_percent=2000)
