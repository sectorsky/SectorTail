# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Regression tests for server start/restart port conflict verification, socket release waiting, and multi-edition coverage.
JA: サーバー起動・再起動時のポート競合検査、ソケット解放待機、および全エディション対応の回帰テスト。
"""

from __future__ import annotations

import asyncio
import json
import logging
import random
import socket
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import database
import psutil
import pytest
from models import MinecraftServer, Notification
from services import lifecycle_guard, server_lifecycle_service
from services.minecraft import MinecraftManager, MinecraftProcess
from services.minecraft_control import (
    find_active_port_conflict,
    find_conflicting_port_number,
    perform_server_force_restart,
    perform_server_restart,
    perform_server_start,
)
from services.server_lifecycle_service import (
    find_blocking_port,
    find_first_busy_port,
    get_server_listening_ports,
    is_port_in_use,
    wait_for_ports_released,
)
from services.server_process_probe import has_only_closing_connections
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker


def _bind_free_socket(host: str, family: int, sock_type: int) -> tuple[socket.socket, int]:
    """
    EN: Allocate and bind a socket on a port verified free across IPv4/IPv6 TCP and UDP before binding.
    JA: バインド前に IPv4/IPv6 の TCP/UDP 全体で未使用と確認されたポートにソケットを割り当ててバインドする。
    """
    if family == socket.AF_INET6:
        probe = socket.socket(family, sock_type)
        try:
            if hasattr(socket, "IPV6_V6ONLY"):
                probe.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
            probe.bind((host, 0))
        finally:
            probe.close()

    for candidate in random.sample(range(20000, 48000), 48):
        if is_port_in_use(candidate):
            continue
        sock = socket.socket(family, sock_type)
        try:
            if family == socket.AF_INET6 and hasattr(socket, "IPV6_V6ONLY"):
                sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
            sock.bind((host, candidate))
            if sock_type == socket.SOCK_STREAM:
                sock.listen(1)
            return sock, candidate
        except OSError:
            sock.close()

    sock = socket.socket(family, sock_type)
    try:
        if family == socket.AF_INET6 and hasattr(socket, "IPV6_V6ONLY"):
            sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
        sock.bind((host, 0))
        if sock_type == socket.SOCK_STREAM:
            sock.listen(1)
        return sock, int(sock.getsockname()[1])
    except Exception:
        sock.close()
        raise


def _bind_ephemeral_tcp(host: str = "127.0.0.1", family: int = socket.AF_INET) -> tuple[socket.socket, int]:
    """
    EN: Bind an ephemeral TCP listener socket on a free port and return socket handle plus port number.
    JA: 空きポートでエフェメラル TCP リスナーソケットをバインドし、ソケットとポート番号を返す。
    """
    return _bind_free_socket(host, family, socket.SOCK_STREAM)


def _bind_ephemeral_udp(host: str = "127.0.0.1", family: int = socket.AF_INET) -> tuple[socket.socket, int]:
    """
    EN: Bind an ephemeral UDP socket on a free port and return socket handle plus port number.
    JA: 空きポートでエフェメラル UDP ソケットをバインドし、ソケットとポート番号を返す。
    """
    return _bind_free_socket(host, family, socket.SOCK_DGRAM)


def _assert_port_released(port: int, timeout: float = 0.5) -> None:
    """
    EN: Poll briefly until the OS finishes releasing a closed test socket, then assert the port is free.
    JA: OS がクローズ済みテストソケットの解放を完了するまで短時間ポーリングし、空き状態であることを検証する。
    """
    deadline = time.monotonic() + timeout
    while is_port_in_use(port) and time.monotonic() < deadline:
        time.sleep(0.02)
    assert is_port_in_use(port) is False


def _make_valid_server_dir(tmp_path, name: str, stype: str) -> str:
    """
    EN: Populate minimal server directory artifacts so startability checks pass for the given edition.
    JA: 指定エディションの起動前ファイル存在検証を通過するための最小ダミーファイルを作成する。
    """
    srv_dir = tmp_path / name
    srv_dir.mkdir(parents=True, exist_ok=True)
    if stype == "bedrock":
        (srv_dir / "bedrock_server").write_bytes(b"#!/bin/sh\n")
    else:
        (srv_dir / "server.jar").write_bytes(b"dummy")
    return str(srv_dir)


def test_is_port_in_use_tcp_udp_ipv6_and_invalid():
    """
    EN: Verify is_port_in_use detects IPv4 TCP, IPv4 UDP, IPv6-only sockets, and invalid port ranges.
    JA: is_port_in_use が IPv4 TCP/UDP、IPv6 専用ソケット、および無効ポート番号を正しく検出することを検証する。
    """
    assert is_port_in_use(0) is True
    assert is_port_in_use(65536) is True

    tcp_sock, tcp_port = _bind_ephemeral_tcp("127.0.0.1")
    try:
        assert is_port_in_use(tcp_port) is True
    finally:
        tcp_sock.close()
    _assert_port_released(tcp_port)

    udp_sock, udp_port = _bind_ephemeral_udp("127.0.0.1")
    try:
        assert is_port_in_use(udp_port) is True
    finally:
        udp_sock.close()
    _assert_port_released(udp_port)

    # EN: Skip IPv6 assertions automatically only if the test host lacks an IPv6 loopback interface.
    # JA: テスト実行環境に IPv6 ループバックが無い場合のみ IPv6 テストをスキップする。
    try:
        v6_sock, v6_port = _bind_ephemeral_udp("::1", socket.AF_INET6)
    except OSError:
        v6_sock = None
        v6_port = 0
    if v6_sock is not None:
        try:
            assert is_port_in_use(v6_port) is True
        finally:
            v6_sock.close()
        _assert_port_released(v6_port)


@pytest.mark.anyio
async def test_wait_for_ports_released_handles_delayed_socket_close():
    """
    EN: Confirm wait_for_ports_released polls until a delayed socket teardown completes or returns busy port on timeout.
    JA: wait_for_ports_released が遅延ソケット解放完了まで待機し、タイムアウト時は占有中ポート番号を返すことを検証する。
    """
    sock, port = _bind_ephemeral_tcp("127.0.0.1")

    async def _close_later():
        await asyncio.sleep(0.15)
        sock.close()

    closer = asyncio.create_task(_close_later())
    try:
        busy = await wait_for_ports_released([port], timeout=1.5, interval=0.04)
        assert busy is None
    finally:
        await closer
        sock.close()

    held_sock, held_port = _bind_ephemeral_tcp("127.0.0.1")
    try:
        busy_timeout = await wait_for_ports_released([held_port], timeout=0.12, interval=0.04)
        assert busy_timeout == held_port
    finally:
        held_sock.close()


def test_get_server_listening_ports_across_editions():
    """
    EN: Verify listening port resolution across Java, Modded, Plugin, Proxy, Crossplay, and Bedrock editions.
    JA: Java、Mod、Plugin、Proxy、Crossplay、Bedrock の各エディションにおける待受ポート解決仕様を検証する。
    """
    java_types = ("vanilla", "paper", "spigot", "purpur", "folia", "forge", "neoforge", "fabric", "youer")
    for idx, stype in enumerate(java_types):
        base = 25565 + idx * 10
        srv = SimpleNamespace(
            server_type=stype,
            port=base,
            port_secondary=base + 1,
            rcon_enabled=True,
            rcon_port=base + 2,
        )
        assert get_server_listening_ports(srv) == [base, base + 1, base + 2]

    proxy_types = ("velocity", "bungeecord", "waterdogpe", "viaproxy", "geyser_standalone", "bedrock_connect")
    for idx, stype in enumerate(proxy_types):
        base = 26000 + idx * 10
        srv = SimpleNamespace(
            server_type=stype,
            port=base,
            port_secondary=None,
            rcon_enabled=True,
            rcon_port=25575,
        )
        assert get_server_listening_ports(srv) == [base]

    bedrock_default = SimpleNamespace(server_type="bedrock", port=19132, port_secondary=None, rcon_enabled=True)
    assert get_server_listening_ports(bedrock_default) == [19132, 19133]

    bedrock_explicit = SimpleNamespace(server_type="bedrock", port=19132, port_secondary=19200, rcon_enabled=True)
    assert get_server_listening_ports(bedrock_explicit) == [19132, 19200]

    non_listening = SimpleNamespace(server_type="mc_xbox_broadcast", port=25565, rcon_enabled=True, rcon_port=25575)
    assert get_server_listening_ports(non_listening) == []
    assert find_first_busy_port(get_server_listening_ports(non_listening)) is None


@pytest.mark.anyio
async def test_force_kill_awaits_process_exit():
    """
    EN: Ensure MinecraftProcess.force_kill awaits subprocess termination so OS file descriptors close before returning.
    JA: force_kill がプロセス終了待機を完了させてから返却し、ソケット解放漏れを防ぐことを検証する。
    """
    proc = MinecraftProcess("srv-kill-1", "/tmp", "server.jar", "java", "1G", "2G", "")
    proc.status = "running"
    proc.pid = 99999
    mock_subproc = MagicMock()
    mock_subproc.returncode = None
    mock_subproc.wait = AsyncMock(return_value=-9)
    proc.process = mock_subproc

    await proc.force_kill()

    mock_subproc.kill.assert_called_once()
    mock_subproc.wait.assert_awaited_once()
    assert proc.status == "stopped"
    assert proc.pid is None


@pytest.mark.anyio
async def test_restart_endpoint_stops_server_and_releases_own_port(async_client, db_session, tmp_path, monkeypatch):
    """
    EN: Verify POST /servers/{id}/restart stops the running process before port checks so its own bound socket never self-collides.
    JA: 再起動 API が既存プロセス停止・ポート解放後に OS ポート検査を行い、自己ポート競合を起こさず再起動完了することを検証する。
    """
    sock, port = _bind_ephemeral_tcp("127.0.0.1")
    srv_dir = _make_valid_server_dir(tmp_path, "paper_srv", "paper")
    server = MinecraftServer(
        id="srv-restart-self",
        name="paper-srv",
        display_name="Paper Server",
        server_type="paper",
        mc_version="1.21.4",
        port=port,
        max_memory="4G",
        min_memory="2G",
        jvm_args="-XX:+UseG1GC",
        jar_file="server.jar",
        launch_file="server.jar",
        status="running",
        directory=srv_dir,
        eula_accepted=True,
        memory_max_mb=4096,
        cpu_quota_percent=200,
    )
    db_session.add(server)
    await db_session.commit()

    old_proc = MagicMock()
    old_proc.status = "running"

    async def _stop_releasing_socket():
        sock.close()
        old_proc.status = "stopped"
        return True

    old_proc.stop = AsyncMock(side_effect=_stop_releasing_socket)
    old_proc.force_kill = AsyncMock()
    MinecraftManager.set(server.id, old_proc)

    rebuilt_proc = MagicMock()
    rebuilt_proc.status = "stopped"
    rebuilt_proc.start = AsyncMock(return_value=True)
    build_mock = AsyncMock(return_value=rebuilt_proc)
    monkeypatch.setattr("routers.servers.build_process_for_server", build_mock)
    monkeypatch.setattr("routers.servers.srvnotify.notify_server_event", AsyncMock())
    monkeypatch.setattr("routers.servers.alertevt.emit_event", AsyncMock())

    try:
        resp = await async_client.post(f"/api/servers/{server.id}/restart")
        assert resp.status_code == 200
        assert resp.json() == {"message": "i18n:api.servers.restarted"}
        old_proc.stop.assert_awaited_once()
        build_mock.assert_awaited_once_with(server)
        rebuilt_proc.start.assert_awaited_once()
        assert MinecraftManager.get(server.id) is rebuilt_proc
        await db_session.refresh(server)
        assert server.status == "running"
    finally:
        sock.close()
        MinecraftManager.remove(server.id)


@pytest.mark.anyio
async def test_restart_endpoint_external_port_busy_marks_stopped(async_client, db_session, tmp_path, monkeypatch):
    """
    EN: Confirm restart detects externally held ports after stopping old process and persists status as stopped.
    JA: 旧プロセス停止後に外部プロセスがポートを占有し続けている場合は 409 を返し、DB 上の status を stopped に同期することを検証する。
    """
    ext_sock, port = _bind_ephemeral_tcp("127.0.0.1")
    srv_dir = _make_valid_server_dir(tmp_path, "vanilla_srv", "vanilla")
    server = MinecraftServer(
        id="srv-restart-ext-busy",
        name="vanilla-srv",
        display_name="Vanilla Server",
        server_type="vanilla",
        mc_version="1.21.4",
        port=port,
        jar_file="server.jar",
        launch_file="server.jar",
        status="running",
        directory=srv_dir,
        eula_accepted=True,
    )
    db_session.add(server)
    await db_session.commit()

    old_proc = MagicMock()
    old_proc.status = "running"
    old_proc.stop = AsyncMock(return_value=True)
    MinecraftManager.set(server.id, old_proc)

    monkeypatch.setattr(
        "services.server_lifecycle_service.wait_for_ports_released",
        AsyncMock(return_value=port),
    )

    try:
        resp = await async_client.post(f"/api/servers/{server.id}/restart")
        assert resp.status_code == 409
        assert resp.json()["detail"] == f"i18n:api.servers.port_in_use?port={port}"
        old_proc.stop.assert_awaited_once()
        assert MinecraftManager.get(server.id) is None
        await db_session.refresh(server)
        assert server.status == "stopped"
    finally:
        ext_sock.close()
        MinecraftManager.remove(server.id)


@pytest.mark.anyio
async def test_restart_endpoint_managed_conflict_does_not_stop_server(async_client, db_session, tmp_path):
    """
    EN: Ensure restart rejects conflicting managed servers before stopping the target server.
    JA: 他の管理対象サーバーが重複ポートで稼働中の場合、自サーバーを停止せずに再起動を 409 で拒否することを検証する。
    """
    srv_dir = _make_valid_server_dir(tmp_path, "bedrock_a", "bedrock")
    srv_a = MinecraftServer(
        id="srv-bed-a",
        name="bedrock-a",
        display_name="Bedrock A",
        server_type="bedrock",
        port=29132,
        port_secondary=29133,
        jar_file="",
        launch_file="bedrock_server",
        status="running",
        directory=srv_dir,
        eula_accepted=True,
    )
    srv_b = MinecraftServer(
        id="srv-bed-b",
        name="bedrock-b",
        display_name="Bedrock B",
        server_type="bedrock",
        port=29133,
        port_secondary=29134,
        jar_file="",
        launch_file="bedrock_server",
        status="running",
        directory=srv_dir,
        eula_accepted=True,
    )
    db_session.add_all([srv_a, srv_b])
    await db_session.commit()

    proc_a = MagicMock()
    proc_a.status = "running"
    proc_a.stop = AsyncMock()
    proc_b = MagicMock()
    proc_b.status = "running"
    MinecraftManager.set(srv_a.id, proc_a)
    MinecraftManager.set(srv_b.id, proc_b)

    try:
        resp = await async_client.post(f"/api/servers/{srv_a.id}/restart")
        assert resp.status_code == 409
        assert "port=29133" in resp.json()["detail"]
        proc_a.stop.assert_not_awaited()
    finally:
        MinecraftManager.remove(srv_a.id)
        MinecraftManager.remove(srv_b.id)


@pytest.mark.anyio
async def test_start_and_restart_state_transition_guards(async_client, db_session, tmp_path):
    """
    EN: Confirm starting, stopping, and running states are guarded cleanly on both /start and /restart endpoints.
    JA: starting / stopping / running の各遷移中ステータスに対する起動・再起動ガードが適切に 409/400 を返すことを検証する。
    """
    srv_dir = _make_valid_server_dir(tmp_path, "guard_srv", "fabric")
    server = MinecraftServer(
        id="srv-guard-1",
        name="guard-srv",
        display_name="Guard Server",
        server_type="fabric",
        port=28000,
        jar_file="server.jar",
        launch_file="server.jar",
        status="stopped",
        directory=srv_dir,
        eula_accepted=True,
    )
    db_session.add(server)
    await db_session.commit()

    proc = MagicMock()
    MinecraftManager.set(server.id, proc)
    try:
        proc.status = "starting"
        r1 = await async_client.post(f"/api/servers/{server.id}/start")
        r2 = await async_client.post(f"/api/servers/{server.id}/restart")
        assert r1.status_code == 409 and r1.json()["detail"] == "i18n:api.servers.not_running_starting"
        assert r2.status_code == 409 and r2.json()["detail"] == "i18n:api.servers.not_running_starting"

        proc.status = "stopping"
        r3 = await async_client.post(f"/api/servers/{server.id}/start")
        r4 = await async_client.post(f"/api/servers/{server.id}/restart")
        assert r3.status_code == 409 and r3.json()["detail"] == "i18n:api.servers.not_running_stopping"
        assert r4.status_code == 409 and r4.json()["detail"] == "i18n:api.servers.not_running_stopping"

        proc.status = "running"
        r5 = await async_client.post(f"/api/servers/{server.id}/start")
        assert r5.status_code == 400 and r5.json()["detail"] == "i18n:api.servers.already_running"
    finally:
        MinecraftManager.remove(server.id)


@pytest.mark.anyio
async def test_start_endpoint_edition_port_rules(async_client, db_session, tmp_path, monkeypatch):
    """
    EN: Verify /start skips port checks for mc_xbox_broadcast while checking Bedrock implicit IPv6 ports.
    JA: /start が非待受タイプ mc_xbox_broadcast のポート検査を回避しつつ統合版暗黙 IPv6 ポートは確実に検証することをテストする。
    """
    busy_sock, busy_port = _bind_ephemeral_tcp("127.0.0.1")
    v6_base = 29400
    bot_dir = _make_valid_server_dir(tmp_path, "bot_srv", "mc_xbox_broadcast")
    bed_dir = _make_valid_server_dir(tmp_path, "bed_v6_srv", "bedrock")

    bot = MinecraftServer(
        id="srv-bot-start",
        name="bot-start",
        server_type="mc_xbox_broadcast",
        port=busy_port,
        jar_file="server.jar",
        launch_file="server.jar",
        status="stopped",
        directory=bot_dir,
        eula_accepted=True,
    )
    bedrock = MinecraftServer(
        id="srv-bed-implicit-v6",
        name="bed-v6",
        server_type="bedrock",
        port=v6_base,
        port_secondary=None,
        jar_file="",
        launch_file="bedrock_server",
        status="stopped",
        directory=bed_dir,
        eula_accepted=True,
    )
    db_session.add_all([bot, bedrock])
    await db_session.commit()

    fake_proc = MagicMock()
    fake_proc.status = "stopped"
    fake_proc.start = AsyncMock(return_value=True)
    monkeypatch.setattr("routers.servers.build_process_for_server", AsyncMock(return_value=fake_proc))
    monkeypatch.setattr("routers.servers.srvnotify.notify_server_event", AsyncMock())
    monkeypatch.setattr("routers.servers.alertevt.emit_event", AsyncMock())

    # EN: Occupy only the implicit IPv6 port (v6_base + 1) while leaving main Bedrock port free.
    # JA: 統合版メインポートを空けたまま暗黙の IPv6 ポート（port + 1）だけを占有して衝突検証する。
    monkeypatch.setattr(
        "services.server_lifecycle_service.is_port_in_use",
        lambda p, host="0.0.0.0": p == v6_base + 1 or p == busy_port,
    )

    try:
        bot_resp = await async_client.post(f"/api/servers/{bot.id}/start")
        assert bot_resp.status_code == 200

        bed_resp = await async_client.post(f"/api/servers/{bedrock.id}/start")
        assert bed_resp.status_code == 409
        assert bed_resp.json()["detail"] == f"i18n:api.servers.port_in_use?port={v6_base + 1}"
    finally:
        busy_sock.close()
        MinecraftManager.remove(bot.id)
        MinecraftManager.remove(bedrock.id)


@pytest.mark.anyio
async def test_automation_control_start_restart_and_conflict(db_session, tmp_path, monkeypatch):
    """
    EN: Verify perform_server_start, perform_server_restart, perform_server_force_restart, and cross-port conflict detection.
    JA: perform_server_start / restart / force_restart および他サーバーとのサブポート競合検出を検証する。
    """
    sock, port = _bind_ephemeral_tcp("127.0.0.1")
    srv_dir = _make_valid_server_dir(tmp_path, "ctrl_srv", "neoforge")
    srv = MinecraftServer(
        id="srv-ctrl-1",
        name="ctrl-srv",
        display_name="Control Server",
        server_type="neoforge",
        port=port,
        jar_file="server.jar",
        launch_file="server.jar",
        status="stopped",
        directory=srv_dir,
        eula_accepted=True,
        memory_max_mb=2048,
        cpu_quota_percent=150,
    )
    other = MinecraftServer(
        id="srv-ctrl-2",
        name="ctrl-other",
        display_name="Other Server",
        server_type="paper",
        port=28500,
        port_secondary=port,
        jar_file="server.jar",
        launch_file="server.jar",
        status="running",
        directory=srv_dir,
        eula_accepted=True,
    )
    db_session.add_all([srv, other])
    await db_session.commit()

    try:
        # EN: Active secondary port overlap between managed servers triggers conflict detection cleanly.
        # JA: 他サーバーの port_secondary との重複が find_active_port_conflict で検出されることを検証。
        conflict = await find_active_port_conflict(db_session, srv)
        assert conflict is other
        assert find_conflicting_port_number(srv, other) == port

        other.status = "stopped"
        await db_session.commit()

        # EN: perform_server_start blocks cleanly on OS port_in_use when socket is bound.
        # JA: OS ポート使用中は perform_server_start が port_in_use を返すことを検証。
        start_busy = await perform_server_start(db_session, srv.id)
        assert start_busy.ok is False
        assert start_busy.message == "port_in_use"

        # EN: perform_server_restart stops running process holding its own port and relaunches cleanly.
        # JA: perform_server_restart が既存プロセス停止後に自ポートを解放し、再生成して起動できることを検証。
        old_proc = MagicMock()
        old_proc.status = "running"

        async def _release_sock():
            sock.close()
            old_proc.status = "stopped"
            return True

        old_proc.stop = AsyncMock(side_effect=_release_sock)
        old_proc.force_kill = AsyncMock()
        MinecraftManager.set(srv.id, old_proc)

        fresh_proc = MagicMock()
        fresh_proc.status = "stopped"
        fresh_proc.start = AsyncMock(return_value=True)
        monkeypatch.setattr("services.minecraft_control.build_process_for_server", AsyncMock(return_value=fresh_proc))

        res_restart = await perform_server_restart(db_session, srv.id)
        assert res_restart.ok is True
        assert res_restart.message == "restarted"
        old_proc.stop.assert_awaited_once()
        fresh_proc.start.assert_awaited_once()

        # EN: perform_server_force_restart marks DB stopped if start() fails after killing old process.
        # JA: 強制再起動時に新プロセス起動が失敗した場合、DB 上の status を stopped へ復旧することを検証。
        failing_proc = MagicMock()
        failing_proc.status = "crashed"
        failing_proc.start = AsyncMock(return_value=False)
        monkeypatch.setattr("services.minecraft_control.build_process_for_server", AsyncMock(return_value=failing_proc))

        res_force = await perform_server_force_restart(db_session, srv.id)
        assert res_force.ok is False
        assert res_force.message == "start_failed"
        await db_session.refresh(srv)
        assert srv.status == "stopped"
    finally:
        sock.close()
        MinecraftManager.remove(srv.id)
        MinecraftManager.remove(other.id)


# ---------------------------------------------------------------------------
# EN: Connections that outlive their server
# JA: サーバーの終了後も残る接続
# ---------------------------------------------------------------------------


def _connection(port: int, status: str, kind: int = socket.SOCK_STREAM) -> SimpleNamespace:
    return SimpleNamespace(laddr=SimpleNamespace(ip="127.0.0.1", port=port), status=status, type=kind, pid=None)


@pytest.mark.parametrize(
    "connections, expected",
    [
        ([_connection(25565, psutil.CONN_TIME_WAIT), _connection(25565, psutil.CONN_FIN_WAIT2)], True),
        ([_connection(25565, psutil.CONN_TIME_WAIT), _connection(25565, psutil.CONN_LISTEN)], False),
        ([_connection(25565, psutil.CONN_TIME_WAIT), _connection(25565, psutil.CONN_ESTABLISHED)], False),
        ([_connection(25565, psutil.CONN_TIME_WAIT), _connection(25565, psutil.CONN_NONE, socket.SOCK_DGRAM)], False),
        ([_connection(25566, psutil.CONN_TIME_WAIT)], False),
        ([], False),
        (psutil.AccessDenied(), False),
        (PermissionError(), False),
    ],
)
def test_only_closing_connections_count_as_a_port_that_becomes_free(monkeypatch, connections, expected):
    monkeypatch.setattr(psutil, "net_connections", MagicMock(side_effect=[connections]))
    assert has_only_closing_connections(25565) is expected


@pytest.fixture
def ports(monkeypatch):
    """
    EN: Ports in a chosen state: "closing" or "used". `looks` counts how often a port was tried, and `free_after` is the
        number of looks after which everything is free.
    JA: 状態（"closing" または "used"）を指定したポート。`looks` はポートを試した回数、`free_after` はすべてが空くまでの
        回数を表す。
    """
    state = SimpleNamespace(taken={}, looks=0, free_after=10**9)

    def in_use(port, host="0.0.0.0"):
        state.looks += 1
        return port in state.taken and state.looks <= state.free_after

    monkeypatch.setattr(server_lifecycle_service, "is_port_in_use", in_use)
    monkeypatch.setattr(server_lifecycle_service, "has_only_closing_connections", lambda p: state.taken.get(p) == "closing")
    monkeypatch.setattr(server_lifecycle_service, "_CLOSING_POLL_SECONDS", 0.01)
    return state


@pytest.mark.anyio
async def test_closing_connections_are_waited_for_even_without_a_time_limit_for_used_ports(ports):
    ports.taken, ports.free_after = {25565: "closing"}, 12
    assert await wait_for_ports_released([25565], timeout=0.0) is None
    assert ports.looks > 12


@pytest.mark.anyio
async def test_a_used_port_is_reported_at_once_with_what_is_known_about_it(ports, monkeypatch, caplog):
    ports.taken = {25565: "closing", 25575: "used"}
    listening = [_connection(25575, psutil.CONN_LISTEN)]
    monkeypatch.setattr(psutil, "net_connections", lambda kind: listening)
    with caplog.at_level(logging.WARNING, logger="services.server_lifecycle_service"):
        assert await wait_for_ports_released([25565, 25575], timeout=0.0) == 25575
    assert "Port 25575 is still taken" in caplog.text and "LISTEN" in caplog.text


@pytest.mark.anyio
async def test_the_wait_for_closing_connections_has_a_limit_and_can_be_ended(ports):
    ports.taken = {25565: "closing"}
    assert await wait_for_ports_released([25565], timeout=0.0, closing_timeout=0.05) == 25565
    assert await wait_for_ports_released([25565], timeout=60.0, gave_up=lambda: True) == 25565


@pytest.mark.anyio
async def test_a_port_that_becomes_free_between_two_looks_is_free(ports):
    ports.taken, ports.free_after = {25565: "used"}, 1
    assert await find_blocking_port([25565]) == (None, False)


@pytest.fixture
async def stopped_server(db_session, tmp_path, monkeypatch):
    server = MinecraftServer(
        id="srv-closing", name="closing", server_type="paper", port=25565, jar_file="server.jar", launch_file="server.jar",
        rcon_enabled=False, status="stopped", directory=_make_valid_server_dir(tmp_path, "closing", "paper"), eula_accepted=True,
    )
    db_session.add(server)
    await db_session.commit()
    monkeypatch.setattr(database, "AsyncSessionLocal", async_sessionmaker(db_session.bind, expire_on_commit=False))
    process = MagicMock(status="stopped", last_start_error="", start=AsyncMock(return_value=True))
    for module in ("services.minecraft_control", "routers.servers"):
        monkeypatch.setattr(f"{module}.build_process_for_server", AsyncMock(return_value=process))
    monkeypatch.setattr("routers.servers.srvnotify.notify_server_event", AsyncMock())
    monkeypatch.setattr("routers.servers.alertevt.emit_event", AsyncMock())
    yield SimpleNamespace(id=server.id, process=process, url=f"/api/servers/{server.id}")
    MinecraftManager.remove(server.id)


async def _until_background_launches_end() -> None:
    from routers.servers import _BACKGROUND_LAUNCHES

    if _BACKGROUND_LAUNCHES:
        await asyncio.wait(set(_BACKGROUND_LAUNCHES), timeout=10)


@pytest.mark.anyio
@pytest.mark.parametrize("operation", ["start", "restart"])
async def test_a_single_server_starts_in_the_background_once_its_port_is_free(
    async_client, db_session, ports, stopped_server, operation
):
    ports.taken = {25565: "closing"}
    old = MagicMock(status="running", stop=AsyncMock(return_value=True))
    if operation == "restart":
        MinecraftManager.set(stopped_server.id, old)
    response = await async_client.post(f"{stopped_server.url}/{operation}")
    assert (response.status_code, response.json()) == (
        200, {"message": "i18n:api.servers.waiting_for_port", "background": True}
    )
    assert old.stop.await_count == (operation == "restart")
    stopped_server.process.start.assert_not_awaited()
    # EN: Nobody else can start the server in the meantime.
    # JA: その間、ほかの操作ではサーバーを起動できない。
    assert (await async_client.post(f"{stopped_server.url}/start")).status_code == 409
    ports.taken = {}
    await _until_background_launches_end()
    stopped_server.process.start.assert_awaited_once()
    assert (await db_session.execute(select(Notification))).scalars().all() == []
    assert not lifecycle_guard._slots


@pytest.mark.anyio
@pytest.mark.parametrize("forced", [False, True])
async def test_a_background_start_that_fails_is_told_unless_someone_stopped_it(
    async_client, db_session, ports, stopped_server, forced
):
    ports.taken = {25565: "closing"}
    assert (await async_client.post(f"{stopped_server.url}/start")).json()["background"] is True
    if forced:
        lifecycle_guard.cancel(stopped_server.id)
    else:
        ports.taken = {25565: "used"}
    await _until_background_launches_end()
    stopped_server.process.start.assert_not_awaited()
    told = (await db_session.execute(select(Notification))).scalars().all()
    if forced:
        assert told == []
    else:
        assert [(n.type, n.status, n.message) for n in told] == [
            ("server", "failed", "i18n:notifications.server_launch_failed_port?port=25565")
        ]
        assert json.loads(told[0].detail)["port"] == 25565
