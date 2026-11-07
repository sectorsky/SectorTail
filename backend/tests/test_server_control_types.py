"""
EN: Tests for edition-specific server control commands, EULA handling, and lifecycle operations.
JA: エディション固有のサーバー制御コマンド、EULA処理、およびライフサイクルのテスト。
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock, call

import pytest
from models import MinecraftServer
from services.launch_command import build_launch_argv
from services.minecraft import MinecraftProcess
from services.minecraft_control import ensure_minecraft_process
from services.minecraft_save_control import freeze_world_writes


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

    # 2. WaterdogPE -> end
    waterdog_proc = MinecraftProcess(
        "srv-waterdog", "/tmp", "waterdog.jar", "java", "1G", "2G", "", server_type="waterdogpe"
    )
    waterdog_proc.status = "running"
    waterdog_proc.send_command = AsyncMock()
    waterdog_proc.process = MagicMock()
    waterdog_proc.process.wait = AsyncMock(return_value=0)
    await waterdog_proc.stop()
    waterdog_proc.send_command.assert_awaited_once_with("end")

    # 3. Velocity -> shutdown
    velocity_proc = MinecraftProcess(
        "srv-velocity", "/tmp", "velocity.jar", "java", "1G", "2G", "", server_type="velocity"
    )
    velocity_proc.status = "running"
    velocity_proc.send_command = AsyncMock()
    velocity_proc.process = MagicMock()
    velocity_proc.process.wait = AsyncMock(return_value=0)
    await velocity_proc.stop()
    velocity_proc.send_command.assert_awaited_once_with("shutdown")

    # 4. MCXboxBroadcast -> exit then stop
    mcxbox_proc = MinecraftProcess(
        "srv-mcxbox", "/tmp", "mcxbox.jar", "java", "1G", "2G", "", server_type="mc_xbox_broadcast"
    )
    mcxbox_proc.status = "running"
    mcxbox_proc.send_command = AsyncMock()
    mcxbox_proc.process = MagicMock()
    mcxbox_proc.process.wait = AsyncMock(return_value=0)
    await mcxbox_proc.stop()
    assert mcxbox_proc.send_command.await_count == 2
    mcxbox_proc.send_command.assert_has_awaits([call("exit"), call("stop")])

    # 5. Geyser Standalone -> stop
    geyser_proc = MinecraftProcess(
        "srv-geyser", "/tmp", "geyser.jar", "java", "1G", "2G", "", server_type="geyser_standalone"
    )
    geyser_proc.status = "running"
    geyser_proc.send_command = AsyncMock()
    geyser_proc.process = MagicMock()
    geyser_proc.process.wait = AsyncMock(return_value=0)
    await geyser_proc.stop()
    geyser_proc.send_command.assert_awaited_once_with("stop")

    # 6. BedrockConnect -> stop
    bc_proc = MinecraftProcess(
        "srv-bc", "/tmp", "bc.jar", "java", "1G", "2G", "", server_type="bedrock_connect"
    )
    bc_proc.status = "running"
    bc_proc.send_command = AsyncMock()
    bc_proc.process = MagicMock()
    bc_proc.process.wait = AsyncMock(return_value=0)
    await bc_proc.stop()
    bc_proc.send_command.assert_awaited_once_with("stop")

    # 7. ViaProxy -> stop
    vp_proc = MinecraftProcess(
        "srv-vp", "/tmp", "viaproxy.jar", "java", "1G", "2G", "", server_type="viaproxy"
    )
    vp_proc.status = "running"
    vp_proc.send_command = AsyncMock()
    vp_proc.process = MagicMock()
    vp_proc.process.wait = AsyncMock(return_value=0)
    await vp_proc.stop()
    vp_proc.send_command.assert_awaited_once_with("stop")

    # 8. Vanilla / Paper / Youer -> stop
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
async def test_aux_server_sigterm_graceful_stop():
    """
    EN: Verify graceful SIGTERM termination fallback when auxiliary servers do not exit via console commands.
    JA: 補助サーバーがコンソールコマンドで終了しない場合にSIGTERMによる正常停止へフォールバックすることを検証する。
    """
    for stype in ("bedrock_connect", "mc_xbox_broadcast", "viaproxy"):
        proc = MinecraftProcess(
            f"srv-{stype}", "/tmp", "server.jar", "java", "1G", "2G", "", server_type=stype
        )
        proc.status = "running"
        proc.send_command = AsyncMock()
        mock_subproc = MagicMock()
        mock_subproc.returncode = None
        mock_subproc.terminate = MagicMock()
        mock_subproc.wait = AsyncMock(side_effect=[asyncio.TimeoutError(), 0])
        proc.process = mock_subproc

        ok = await proc.stop()
        assert ok is True
        assert proc.status == "stopped"
        mock_subproc.terminate.assert_called_once()


@pytest.mark.anyio
async def test_proxy_eula_not_required(tmp_path):
    """
    EN: Verify that proxy and auxiliary server editions can start without requiring EULA agreement.
    JA: プロキシおよび補助サーバーがEULA同意なしで起動可能であることを検証する。
    """
    srv_dir = tmp_path / "proxy_servers"
    srv_dir.mkdir()

    proxy_types = (
        "velocity",
        "bungeecord",
        "waterdogpe",
        "geyser_standalone",
        "bedrock_connect",
        "mc_xbox_broadcast",
        "viaproxy",
    )
    mock_db = MagicMock()
    result_mock = MagicMock()
    mock_db.execute = AsyncMock(return_value=result_mock)

    for stype in proxy_types:
        jar_name = f"{stype}.jar"
        (srv_dir / jar_name).write_bytes(b"dummy")
        server = MinecraftServer(
            id=f"{stype}-1",
            name=f"{stype}-1",
            directory=str(srv_dir),
            server_type=stype,
            port=25577,
            jar_file=jar_name,
            launch_file=jar_name,
            eula_accepted=False,
        )
        result_mock.scalar_one_or_none.return_value = server
        _, _, err = await ensure_minecraft_process(mock_db, f"{stype}-1", require_startable=True)
        assert err != "eula_not_accepted", f"Proxy server {stype} failed with eula_not_accepted"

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


def test_proxy_and_aux_launch_command_args():
    """
    EN: Verify CLI flags and options in launch arguments for proxy and auxiliary server editions.
    JA: プロキシおよびネットワーク補助サーバーの起動引数に適切なオプションが含まれることを検証する。
    """
    # Geyser Standalone: nogui を付与し、--nogui は付与しない
    argv_geyser = build_launch_argv("geyser_standalone", "Geyser.jar", "1G", "2G", "")
    assert argv_geyser == ["java", "-Xms1G", "-Xmx2G", "-jar", "Geyser.jar", "nogui"]
    assert "--nogui" not in argv_geyser

    # BedrockConnect: nodb=true を付与し、--nogui は付与しない
    argv_bc = build_launch_argv("bedrock_connect", "BedrockConnect.jar", "1G", "2G", "")
    assert argv_bc == ["java", "-Xms1G", "-Xmx2G", "-jar", "BedrockConnect.jar", "nodb=true"]
    assert "--nogui" not in argv_bc

    # ViaProxy: --cli を付与し、--nogui は付与しない
    argv_vp = build_launch_argv("viaproxy", "ViaProxy.jar", "1G", "2G", "")
    assert argv_vp == ["java", "-Xms1G", "-Xmx2G", "-jar", "ViaProxy.jar", "--cli"]
    assert "--nogui" not in argv_vp

    # WaterdogPE / MCXboxBroadcast / BungeeCord / Velocity: 固有引数なし（--nogui は付与しない）
    for stype, jar in (
        ("waterdogpe", "Waterdog.jar"),
        ("mc_xbox_broadcast", "MCXboxBroadcastStandalone.jar"),
        ("bungeecord", "BungeeCord.jar"),
        ("velocity", "velocity.jar"),
    ):
        argv = build_launch_argv(stype, jar, "512M", "1G", "")
        assert argv == ["java", "-Xms512M", "-Xmx1G", "-jar", jar]
        assert "--nogui" not in argv


@pytest.mark.anyio
async def test_proxy_and_aux_freeze_world_writes_skipped():
    """
    EN: Verify that live world save freeze is skipped completely for proxy and auxiliary servers.
    JA: プロキシおよび補助サーバーに対してワールドセーブの一時停止処理が完全にスキップされることを検証する。
    """
    proxy_types = (
        "velocity",
        "bungeecord",
        "waterdogpe",
        "geyser_standalone",
        "bedrock_connect",
        "mc_xbox_broadcast",
        "viaproxy",
    )
    for stype in proxy_types:
        proc = MinecraftProcess(
            f"srv-{stype}", "/tmp", "server.jar", "java", "1G", "2G", "", server_type=stype
        )
        proc.status = "running"
        proc.send_command = AsyncMock()
        proc.process = MagicMock()

        async with freeze_world_writes(proc) as res:
            assert res["frozen"] is False
            assert res["reason"] == "process-not-runnable"

        proc.send_command.assert_not_awaited()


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


def test_next_port_for_type_edition_defaults():
    """
    EN: Verify edition-aware default port calculation and collision resolution.
    JA: エディション固有の既定ポート算出およびポート重複時の空き採番を検証する。
    """
    from routers.servers import _next_port_for_type

    # 1. Bedrock / 統合版プロキシ・ブリッジ系 (19132 起点)
    for stype in ("bedrock", "geyser_standalone", "bedrock_connect", "waterdogpe"):
        assert _next_port_for_type(stype, []) == 19132
        assert _next_port_for_type(stype, [19132]) == 19133
        assert _next_port_for_type(stype, [19132, 19133]) == 19134

    # 2. Velocity / BungeeCord プロキシ (25577 起点)
    for stype in ("velocity", "bungeecord"):
        assert _next_port_for_type(stype, []) == 25577
        assert _next_port_for_type(stype, [25577]) == 25578

    # 3. ViaProxy (25568 起点)
    assert _next_port_for_type("viaproxy", []) == 25568
    assert _next_port_for_type("viaproxy", [25568]) == 25569

    # 4. Java 一般サーバーおよび常駐Bot (25565 起点)
    for stype in ("vanilla", "paper", "purpur", "fabric", "forge", "neoforge", "youer", "mc_xbox_broadcast"):
        assert _next_port_for_type(stype, []) == 25565
        assert _next_port_for_type(stype, [25565, 25566]) == 25567


@pytest.mark.anyio
async def test_active_port_conflict_guard_on_startup(tmp_path):
    """
    EN: Verify startup guard blocks launching a server when another server on the same port is active, while allowing stopped duplicates and non-listening bots.
    JA: 同一ポートの別サーバーが稼働中の場合は起動を拒否し、停止中サーバー間のポート重複や待受を行わない常駐Botは許可することを検証する。
    """
    from services.minecraft import MinecraftManager
    from services.minecraft_control import find_active_port_conflict

    srv_dir = tmp_path / "port_guard"
    srv_dir.mkdir()
    (srv_dir / "server.jar").write_bytes(b"dummy")

    srv_a = MinecraftServer(
        id="srv-a",
        name="server-a",
        display_name="Server A",
        directory=str(srv_dir),
        server_type="paper",
        port=25565,
        jar_file="server.jar",
        launch_file="server.jar",
        eula_accepted=True,
        status="stopped",
    )
    srv_b = MinecraftServer(
        id="srv-b",
        name="server-b",
        display_name="Server B",
        directory=str(srv_dir),
        server_type="vanilla",
        port=25565,
        jar_file="server.jar",
        launch_file="server.jar",
        eula_accepted=True,
        status="stopped",
    )
    srv_bot = MinecraftServer(
        id="srv-bot",
        name="xbox-bot",
        display_name="Xbox Bot",
        directory=str(srv_dir),
        server_type="mc_xbox_broadcast",
        port=25565,
        jar_file="server.jar",
        launch_file="server.jar",
        eula_accepted=True,
        status="running",
    )

    mock_db = MagicMock()
    scalars_mock = MagicMock()
    res_mock = MagicMock()
    res_mock.scalar_one_or_none.return_value = srv_b
    res_mock.scalars.return_value = scalars_mock
    mock_db.execute = AsyncMock(return_value=res_mock)

    try:
        # 1. Both stopped (only non-listening bot is running) -> No conflict
        scalars_mock.all.return_value = [srv_a, srv_bot]
        conflict = await find_active_port_conflict(mock_db, srv_b)
        assert conflict is None

        # 2. srv_a is running in MinecraftManager -> Conflict detected with srv_a
        proc_a = MinecraftProcess("srv-a", str(srv_dir), "server.jar", "java", "1G", "2G", "", server_type="paper")
        proc_a.status = "running"
        MinecraftManager.set("srv-a", proc_a)
        conflict = await find_active_port_conflict(mock_db, srv_b)
        assert conflict is srv_a

        # ensure_minecraft_process returns port_active_conflict when require_startable=True
        proc_res, _, err_reason = await ensure_minecraft_process(mock_db, "srv-b", require_startable=True)
        assert proc_res is None
        assert err_reason == "port_active_conflict"

        # 3. Non-listening bot (mc_xbox_broadcast) itself does not get blocked by srv_a
        conflict_for_bot = await find_active_port_conflict(mock_db, srv_bot)
        assert conflict_for_bot is None
    finally:
        MinecraftManager.remove("srv-a")
        MinecraftManager.remove("srv-b")


