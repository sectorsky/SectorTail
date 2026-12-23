# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Regression tests for centralized 16-type server capabilities, Java SLP and Bedrock RakNet protocol pings,
    zero-`list` proxy/MCXboxBroadcast handling, rate-limited drift reconciliation, and RCON-first probe throttling.
JA: 全 16 種別ケイパビリティ定義、Java SLP / Bedrock RakNet Ping 解析・通信、プロキシおよび MCXboxBroadcast への
    `list` 誤送信防止、乖離補正 5 分クールダウン、RCON 優先・60 秒間引きを検証する回帰テスト。
"""

from __future__ import annotations

import asyncio
import json
import socket
import struct
import threading
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from models import MinecraftServer
from routers import servers as servers_router
from routers import settings as settings_router
from services import metrics_probe as mp
from services import metrics_service as ms
from services import server_download as sd
from services import server_protocol_ping as spp
from services.automation_engine.log_event_bridge import reset_log_index
from services.automation_engine.state_tracker import AutomationStateTracker
from services.dashboard_widget_builders import build_online_players_widget
from services.minecraft import MinecraftManager, MinecraftProcess
from services.server_capabilities import SERVER_CAPABILITIES, get_server_capabilities


def test_all_16_server_types_have_explicit_capabilities_and_proxy_guards():
    """
    EN: Verify all 16 supported server types are defined in SERVER_CAPABILITIES and auxiliary apps disable list/world.
    JA: 対応全 16 サーバー種別が集中定義に含まれ、補助アプリやプロキシで `list` が無効化されていることを検証する。
    """
    for stype in sd.ALLOWED_SERVER_TYPES:
        assert stype in SERVER_CAPABILITIES, f"missing capability for {stype}"

    xbox = get_server_capabilities("mc_xbox_broadcast")
    assert xbox.is_listening is False
    assert xbox.ping_protocol == "none"
    assert xbox.supports_console_list is False
    assert xbox.supports_player_tracking is False
    assert xbox.supports_world_metrics is False
    assert xbox.supports_local_jcmd is False

    xbox_ed = mp.edition_capabilities("mc_xbox_broadcast")["metrics"]
    assert xbox_ed["player_count"]["supported"] is False
    assert xbox_ed["world_size_mb"]["supported"] is False

    for proxy_type in ("velocity", "bungeecord", "viaproxy"):
        c = get_server_capabilities(proxy_type)
        assert c.ping_protocol == "java_slp"
        assert c.supports_console_list is False
    for bproxy in ("waterdogpe", "geyser_standalone", "bedrock_connect"):
        c = get_server_capabilities(bproxy)
        assert c.ping_protocol == "bedrock_raknet"
        assert c.supports_console_list is False


def test_parse_list_lines_and_protocol_ping_packets():
    """
    EN: Verify Java 1-line and Bedrock 2-line list parsing plus SLP JSON and RakNet Pong decoders.
    JA: Java 1行／Bedrock 2行の list 出力解析および SLP JSON・RakNet Pong デコーダを検証する。
    """
    j_cnt, j_max, j_names = mp.parse_list_lines(["[12:00:00 INFO]: There are 2 of a max of 20 players online: Steve, Alex"])
    assert (j_cnt, j_max, j_names) == (2, 20, ["Steve", "Alex"])

    b_cnt, b_max, b_names = mp.parse_list_lines(["There are 2/10 players online:", "Player One, Player Two"])
    assert (b_cnt, b_max, b_names) == (2, 10, ["Player One", "Player Two"])

    slp = spp.parse_java_slp_json(
        json.dumps({"players": {"online": 3, "max": 20, "sample": [{"name": "Alice"}, {"name": "Bob"}]}})
    )
    assert slp is not None and slp.online == 3 and slp.max_players == 20 and slp.sample_names == ["Alice", "Bob"]
    assert spp.parse_java_slp_json("{broken") is None

    pong_text = "MCPE;Dedicated Server;748;1.26.71;4;10;12345;Bedrock;Survival;1;19132;19133;".encode("utf-8")
    pong_pkt = b"\x1c" + struct.pack(">QQ", 1, 2) + spp.RAKNET_MAGIC + struct.pack(">H", len(pong_text)) + pong_text
    rak = spp.parse_bedrock_raknet_pong(pong_pkt)
    assert rak is not None and rak.online == 4 and rak.max_players == 10
    assert spp.parse_bedrock_raknet_pong(b"\x01short") is None


@pytest.mark.asyncio
async def test_loopback_java_slp_and_bedrock_raknet_roundtrip():
    """
    EN: Verify pure-stdlib TCP SLP and UDP RakNet exchanges succeed cleanly against local mock sockets.
    JA: 標準ライブラリ実装の TCP SLP および UDP RakNet 送受信がローカルモックに対して正常動作することを検証する。
    """
    payload = json.dumps({"players": {"online": 1, "max": 12, "sample": [{"name": "Tester"}]}}).encode("utf-8")

    async def _handle_slp(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        pkt_len = await spp._read_varint(reader, 2.0)
        assert pkt_len is not None
        await reader.readexactly(pkt_len)
        await reader.readexactly(2)  # status request 0x01 0x00
        body = b"\x00" + spp._encode_varint(len(payload)) + payload
        writer.write(spp._encode_varint(len(body)) + body)
        await writer.drain()
        writer.close()
        await writer.wait_closed()

    tcp_server = await asyncio.start_server(_handle_slp, "127.0.0.1", 0)
    tcp_port = tcp_server.sockets[0].getsockname()[1]
    try:
        res = await spp.ping_java_slp("127.0.0.1", tcp_port, timeout=2.0)
        assert res is not None and res.online == 1 and res.max_players == 12 and res.sample_names == ["Tester"]
    finally:
        tcp_server.close()
        await tcp_server.wait_closed()

    # UDP RakNet mock responder
    udp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    udp_sock.bind(("127.0.0.1", 0))
    udp_port = udp_sock.getsockname()[1]
    udp_sock.settimeout(2.0)

    def _serve_udp():
        try:
            data, addr = udp_sock.recvfrom(2048)
            assert data[0] == 0x01
            info = "MCPE;Mock;748;1.26.71;2;20;99;World;Survival;1;19132;19133;".encode("utf-8")
            pkt = b"\x1c" + data[1:9] + struct.pack(">Q", 99) + spp.RAKNET_MAGIC + struct.pack(">H", len(info)) + info
            udp_sock.sendto(pkt, addr)
        finally:
            udp_sock.close()

    t = threading.Thread(target=_serve_udp, daemon=True)
    t.start()
    try:
        rak = await spp.ping_bedrock_raknet("127.0.0.1", udp_port, timeout=2.0)
        assert rak is not None and rak.online == 2 and rak.max_players == 20
    finally:
        t.join(timeout=3.0)


@pytest.mark.asyncio
async def test_proxy_and_mc_xbox_broadcast_never_receive_list(monkeypatch, db_session):
    """
    EN: Verify ProxyMetricsProbe, MinecraftProcess helpers, and MetricsCollector never send `list`
        to MCXboxBroadcast or proxies, and MCXboxBroadcast reports collection_status='ok' on CPU/RAM alone.
    JA: MCXboxBroadcast やプロキシに対して `list` が一切送信されず、MCXboxBroadcast は CPU/RAM のみで ok 扱いになることを検証する。
    """
    proc = MinecraftProcess(
        server_id="xbox-1",
        server_dir="/tmp",
        jar_file="app.jar",
        java_path="java",
        min_mem="512M",
        max_mem="1G",
        jvm_args="",
        server_type="mc_xbox_broadcast",
    )
    proc.port = 0
    proc.status = "running"
    proc.process = MagicMock()
    proc.send_command = AsyncMock(return_value=True)
    proc.get_resource_usage = MagicMock(return_value={"cpu": 1.5, "memory_mb": 120.0})

    assert await proc.get_online_player_count() is None
    assert await proc.get_online_player_names() is None
    assert await mp.ProxyMetricsProbe().probe_player_count_ex(proc, 1.0) == (
        None,
        None,
        mp.STATUS_NOT_SUPPORTED,
        mp.ERR_NOT_SUPPORTED,
    )
    assert await mp.ProxyMetricsProbe().probe_player_names(proc, 1.0) == []
    proc.send_command.assert_not_awaited()

    srv = MinecraftServer(
        id="xbox-1",
        name="xbox1",
        display_name="Xbox",
        server_type="mc_xbox_broadcast",
        mc_version="latest",
        port=0,
        directory="/tmp",
    )
    db_session.add(srv)
    await db_session.commit()

    captured_metrics = []

    class _FakeSessionCtx:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_a):
            return False

        def add(self, obj):
            captured_metrics.append(obj)

        async def commit(self):
            return None

        async def rollback(self):
            return None

    import database as db_mod

    MinecraftManager._processes["xbox-1"] = proc
    ms.clear_latest_metrics("xbox-1")
    monkeypatch.setattr(db_mod, "AsyncSessionLocal", lambda: _FakeSessionCtx())
    monkeypatch.setattr(ms, "probe_host_metrics", AsyncMock(return_value=None))
    monkeypatch.setattr(ms, "resolve_jmx_url", AsyncMock(return_value=""))
    monkeypatch.setattr(ms, "probe_jvm_metrics_local", AsyncMock(return_value=(None, None, None, "not_measured", None)))

    try:
        collector = ms.MetricsCollector()
        await collector._collect_one(
            server_id="xbox-1",
            server_type="mc_xbox_broadcast",
            db_status="running",
            server_dir="",
            sample_timeout=1.0,
            retry_max=0,
            backoff_ms=0,
            world_every=6,
            server=srv,
        )
        assert len(captured_metrics) == 1
        assert captured_metrics[0].collection_status == mp.STATUS_OK
        assert captured_metrics[0].player_count is None
        proc.send_command.assert_not_awaited()

        # Dashboard widget skips mc_xbox_broadcast cleanly.
        widget = await build_online_players_widget(db_session, MagicMock(role="admin"), [srv], is_admin=True)
        assert widget["total_players"] == 0 and widget["servers"] == []
    finally:
        MinecraftManager._processes.pop("xbox-1", None)
        ms.clear_latest_metrics("xbox-1")


@pytest.mark.asyncio
async def test_hybrid_ping_drift_cooldown_and_tps_throttling(monkeypatch):
    """
    EN: Verify auto mode runs zero `list` when ping matches logs, reconciles once after 2 mismatches with 300s cooldown,
        and throttles stdin TPS commands to console_probe_interval while preferring RCON.
    JA: auto 方式で通常時 `list` 0 回、連続 2 回乖離時のみ 300 秒クールダウンで 1 回だけ補正、
        および RCON 無効時の stdin TPS 間引き・RCON 優先を検証する。
    """
    sid = "srv-hybrid-1"
    proc = MagicMock()
    proc.status = "running"
    proc.server_type = "paper"
    proc.port = 25565
    proc.log_buffer = []
    proc._total_log_lines = 0
    proc.is_orphan_adopted = False
    proc.get_resource_usage = MagicMock(return_value={"cpu": 10.0, "memory_mb": 512.0})
    proc.get_online_player_names = AsyncMock(return_value=["Alice", "Bob"])

    class _FakeSessionCtx:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_a):
            return False

        def add(self, _obj):
            return None

        async def commit(self):
            return None

        async def rollback(self):
            return None

    import database as db_mod

    MinecraftManager._processes[sid] = proc
    ms.clear_latest_metrics(sid)
    AutomationStateTracker.instance().clear_tracked_online_players(sid)
    AutomationStateTracker.instance().record_player_join(sid, "Alice")
    AutomationStateTracker.instance().record_player_join(sid, "Bob")

    tps_mock = AsyncMock(return_value=(20.0, 12.0, 0.0, mp.TPS_MEASURED, None))
    # EN: Simulate a freshly booted Linux VM where time.monotonic() starts well below the 300s cooldown.
    # JA: 起動直後で time.monotonic() が 300 秒未満の Linux VM（CI ランナー相当）を決定論的に再現する。
    fake_clock = {"now": 10.0}
    monkeypatch.setattr(ms.time, "monotonic", lambda: fake_clock["now"])
    monkeypatch.setattr(db_mod, "AsyncSessionLocal", lambda: _FakeSessionCtx())
    monkeypatch.setattr(ms, "probe_host_metrics", AsyncMock(return_value=None))
    monkeypatch.setattr(ms, "resolve_rcon_config", AsyncMock(return_value=None))
    monkeypatch.setattr(ms, "resolve_jmx_url", AsyncMock(return_value=""))
    monkeypatch.setattr(ms, "probe_jvm_metrics_local", AsyncMock(return_value=(None, None, None, "not_measured", None)))
    monkeypatch.setattr(mp.PaperMetricsProbe, "probe_tps", tps_mock)
    monkeypatch.setattr(mp.PaperMetricsProbe, "probe_world_metrics_ex", AsyncMock(return_value=(None, None, None, None, "not_measured", None)))
    monkeypatch.setattr(ms, "probe_world_size_mb", AsyncMock(return_value=None))

    ping_res = spp.ProtocolPingResult(online=2, max_players=20, sample_names=[], protocol="java_slp")
    collector = ms.MetricsCollector()
    reset_log_index(sid)
    try:
        with patch("services.server_protocol_ping.probe_server_protocol", new=AsyncMock(return_value=ping_res)):
            # Cycle 1 (t=10s): matches tracked players -> zero list, TPS probed once.
            await collector._collect_one(sid, "paper", "running", "", 1.0, 0, 0, 6, console_probe_interval=60.0)
            # Cycle 2 (t=20s, within 60s): still zero list, TPS reused from cache even though t < 60s!
            fake_clock["now"] = 20.0
            await collector._collect_one(sid, "paper", "running", "", 1.0, 0, 0, 6, console_probe_interval=60.0)
            proc.get_online_player_names.assert_not_awaited()
            assert tps_mock.await_count == 1

            # Simulate mismatch at t=30s/40s (still < 300s): reconcile on 2nd consecutive mismatch.
            AutomationStateTracker.instance().clear_tracked_online_players(sid)
            fake_clock["now"] = 30.0
            await collector._collect_one(sid, "paper", "running", "", 1.0, 0, 0, 6, console_probe_interval=60.0)
            proc.get_online_player_names.assert_not_awaited()  # 1st mismatch only
            fake_clock["now"] = 40.0
            await collector._collect_one(sid, "paper", "running", "", 1.0, 0, 0, 6, console_probe_interval=60.0)
            assert proc.get_online_player_names.await_count == 1  # 2nd mismatch reconciles!

            # Immediate 3rd/4th mismatch stays suppressed by 300s cooldown.
            AutomationStateTracker.instance().clear_tracked_online_players(sid)
            fake_clock["now"] = 50.0
            await collector._collect_one(sid, "paper", "running", "", 1.0, 0, 0, 6, console_probe_interval=60.0)
            fake_clock["now"] = 60.0
            await collector._collect_one(sid, "paper", "running", "", 1.0, 0, 0, 6, console_probe_interval=60.0)
            assert proc.get_online_player_names.await_count == 1

            # Advancing past the 300s cooldown allows reconciliation again (mismatch_count already >= 2).
            fake_clock["now"] = 341.0
            await collector._collect_one(sid, "paper", "running", "", 1.0, 0, 0, 6, console_probe_interval=60.0)
            assert proc.get_online_player_names.await_count == 2

            # Verify _collect_one invokes scan_logs_and_record with the real signature (no silent TypeError).
            AutomationStateTracker.instance().clear_tracked_online_players(sid)
            proc.log_buffer = ["[12:00:00] [Server thread/INFO]: Charlie joined the game"]
            proc._total_log_lines = 1
            fake_clock["now"] = 361.0
            await collector._collect_one(sid, "paper", "running", "", 1.0, 0, 0, 6, console_probe_interval=60.0)
            assert "Charlie" in AutomationStateTracker.instance().get_tracked_online_players(sid)

            # /status reads shared cache without invoking proc.get_online_player_count().
            proc.get_online_player_count = AsyncMock(return_value=99)
            proc.started_at = None
            status_out = await servers_router.server_status(
                server_id=sid,
                db=MagicMock(execute=AsyncMock(return_value=MagicMock(scalar_one_or_none=MagicMock(return_value=None)))),
                current_user=MagicMock(),
            )
            assert status_out["online_players"] == 2
            proc.get_online_player_count.assert_not_awaited()
    finally:
        MinecraftManager._processes.pop(sid, None)
        ms.clear_latest_metrics(sid)
        reset_log_index(sid)
        AutomationStateTracker.instance().clear_tracked_online_players(sid)


@pytest.mark.asyncio
async def test_settings_validation_for_monitoring_keys(db_session):
    """
    EN: Verify PATCH /api/settings accepts valid monitoring keys and rejects invalid mode or interval values.
    JA: PATCH /api/settings が監視関連設定の正常値を受理し、不正なモード／間隔値を拒否することを検証する。
    """
    from fastapi import HTTPException

    admin = MagicMock(id="u-adm", username="adm", role="admin")
    req = MagicMock()
    req.client = MagicMock(host="127.0.0.1")
    req.headers = {}
    req.scope = {}
    res = await settings_router.update_settings(
        body={"metrics_console_probe_interval_seconds": "90", "metrics_player_probe_mode": "log_only"},
        request=req,
        db=db_session,
        current_user=admin,
    )
    assert res["message"] == "i18n:api.settings.saved"

    with pytest.raises(HTTPException) as bad_mode:
        await settings_router.update_settings(
            body={"metrics_player_probe_mode": "invalid_mode"},
            request=req,
            db=db_session,
            current_user=admin,
        )
    assert bad_mode.value.status_code == 400
    assert bad_mode.value.detail == "i18n:api.settings.invalid_player_probe_mode"

    with pytest.raises(HTTPException) as bad_interval:
        await settings_router.update_settings(
            body={"metrics_console_probe_interval_seconds": "3"},
            request=req,
            db=db_session,
            current_user=admin,
        )
    assert bad_interval.value.status_code == 400
