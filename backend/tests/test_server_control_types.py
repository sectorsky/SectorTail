"""
EN: Tests for edition-specific server control commands, EULA handling, and lifecycle operations.
JA: エディション固有のサーバー制御コマンド、EULA処理、およびライフサイクルのテスト。
"""

from unittest.mock import AsyncMock, MagicMock

import pytest
from models import MinecraftServer
from services.launch_command import build_launch_argv
from services.minecraft import MinecraftProcess
from services.minecraft_control import ensure_minecraft_process


@pytest.mark.anyio
async def test_stop_command_selection():
    """
    EN: Verify selection of appropriate server stop commands across server editions.
    JA: サーバー種別ごとに適切な停止コマンドが選択されることを検証する。
    """
    # 1. BungeeCord -> end
    bungee_proc = MinecraftProcess(
        "srv-bungee", "/tmp", "bungeecord.jar", "java", "1G", "2G", "", server_type="bungeecord"
    )
    bungee_proc.status = "running"
    bungee_proc.send_command = AsyncMock()
    bungee_proc.process = MagicMock()
    bungee_proc.process.wait = AsyncMock(return_value=0)
    await bungee_proc.stop()
    bungee_proc.send_command.assert_awaited_once_with("end")

    # 2. Velocity -> shutdown
    velocity_proc = MinecraftProcess(
        "srv-velocity", "/tmp", "velocity.jar", "java", "1G", "2G", "", server_type="velocity"
    )
    velocity_proc.status = "running"
    velocity_proc.send_command = AsyncMock()
    velocity_proc.process = MagicMock()
    velocity_proc.process.wait = AsyncMock(return_value=0)
    await velocity_proc.stop()
    velocity_proc.send_command.assert_awaited_once_with("shutdown")

    # 3. Vanilla / Paper / Youer 等 -> stop
    paper_proc = MinecraftProcess(
        "srv-paper", "/tmp", "paper.jar", "java", "1G", "2G", "", server_type="paper"
    )
    paper_proc.status = "running"
    paper_proc.send_command = AsyncMock()
    paper_proc.process = MagicMock()
    paper_proc.process.wait = AsyncMock(return_value=0)
    await paper_proc.stop()
    paper_proc.send_command.assert_awaited_once_with("stop")


@pytest.mark.anyio
async def test_proxy_eula_not_required(tmp_path):
    """
    EN: Verify that proxy server editions can start without requiring EULA agreement.
    JA: プロキシ系サーバー（Velocity, BungeeCord）がEULA同意なしで起動可能であることを検証する。
    """
    srv_dir = tmp_path / "velocity_server"
    srv_dir.mkdir()
    (srv_dir / "velocity.jar").write_bytes(b"dummy")

    # Velocity: eula_accepted=False でも eula_not_accepted にならない
    server_velocity = MinecraftServer(
        id="vel-1",
        name="vel-1",
        directory=str(srv_dir),
        server_type="velocity",
        port=25577,
        jar_file="velocity.jar",
        launch_file="velocity.jar",
        eula_accepted=False,
    )

    mock_db = MagicMock()
    result_mock = MagicMock()
    result_mock.scalar_one_or_none.return_value = server_velocity
    mock_db.execute = AsyncMock(return_value=result_mock)

    _, _, err = await ensure_minecraft_process(mock_db, "vel-1", require_startable=True)
    assert err != "eula_not_accepted"

    # Vanilla: eula_accepted=False だと eula_not_accepted になる
    (srv_dir / "server.jar").write_bytes(b"dummy")
    server_vanilla = MinecraftServer(
        id="van-1",
        name="van-1",
        directory=str(srv_dir),
        server_type="vanilla",
        port=25565,
        jar_file="server.jar",
        launch_file="server.jar",
        eula_accepted=False,
    )
    result_mock.scalar_one_or_none.return_value = server_vanilla
    _, _, err_vanilla = await ensure_minecraft_process(mock_db, "van-1", require_startable=True)
    assert err_vanilla == "eula_not_accepted"


def test_youer_launch_command_terminal_flags():
    """
    EN: Verify injection of JLine and ANSI terminal flags into launch arguments for Youer servers.
    JA: Youer サーバーの起動引数に JLine および ANSI 端末フラグが注入されることを検証する。
    """
    # 1. 既定 Youer 起動: -Dterminal.jline=true と -Dterminal.ansi=true が自動挿入される
    argv = build_launch_argv("youer", "youer-26.2.jar", "1G", "2G", "")
    assert "-Dterminal.jline=true" in argv
    assert "-Dterminal.ansi=true" in argv
    assert argv == [
        "java",
        "-Xms1G",
        "-Xmx2G",
        "-Dterminal.jline=true",
        "-Dterminal.ansi=true",
        "-jar",
        "youer-26.2.jar",
        "--nogui",
    ]

    # 2. ユーザーが明示的に terminal.jline を指定した場合は重複しない
    custom_args = "-Dterminal.jline=false -Dother=value"
    argv_custom = build_launch_argv("youer", "youer-26.2.jar", "1G", "2G", custom_args)
    assert argv_custom.count("-Dterminal.jline=false") == 1
    assert "-Dterminal.jline=true" not in argv_custom
    assert "-Dterminal.ansi=true" in argv_custom

    # 3. Vanilla サーバー等には余計なフラグが付与されない
    argv_vanilla = build_launch_argv("vanilla", "server.jar", "1G", "2G", "")
    assert "-Dterminal.jline=true" not in argv_vanilla
    assert "-Dterminal.ansi=true" not in argv_vanilla
