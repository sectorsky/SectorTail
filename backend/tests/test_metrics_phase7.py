# -*- coding: utf-8 -*-
"""[第7回追加: 監査 F-14/F-16] JMX / RCON / プラグイン連携プローブの回帰テスト。

検証項目:
  - RCON パケットのフレーム構造 (little-endian int32 + ペイロード + 終端)
  - RCON 実行: 正常応答 / 認証失敗 / 接続失敗 / タイムアウト時に値を捏造しない
  - プラグイン応答パース (spark 形式 / Forge 形式のチャンク合計)
  - JMX パース (Jolokia JSON / Prometheus テキスト)
  - 未設定時のフォールバック (not_supported + 理由コード、値は None)
  - SSRF 防止: localhost 以外の JMX URL を拒否する
  - capabilities が連携設定有無を supported/reason へ正しく反映する
  - エラーメッセージにパスワード等の秘密情報が含まれない
"""

import asyncio
import json
import socket
import struct
import threading

import pytest

from services.metrics_probe import (
    ERR_AUTH_FAILED,
    ERR_CONNECTION_FAILED,
    ERR_JMX_HOST_NOT_ALLOWED,
    ERR_JMX_NOT_CONFIGURED,
    ERR_PLUGIN_MISSING,
    ERR_RCON_NOT_CONFIGURED,
    SAFE_ERROR_MESSAGES,
    STATUS_NOT_SUPPORTED,
    STATUS_OK,
    STATUS_PARTIAL,
    ForgeMetricsProbe,
    VanillaMetricsProbe,
    _rcon_packet,
    edition_capabilities,
    parse_advanced_metrics,
    parse_jolokia_gc_time,
    parse_jolokia_memory,
    parse_prometheus_jvm,
    probe_jvm_metrics,
    rcon_execute_sync,
    safe_error_message,
)

SECRET = "s3cr3t-pa55w0rd"


# ── RCON パケット構造 ────────────────────────────────────────
def test_rcon_packet_layout():
    pkt = _rcon_packet(1, 3, "pw")
    (length,) = struct.unpack("<i", pkt[:4])
    assert length == len(pkt) - 4
    req_id, ptype = struct.unpack("<ii", pkt[4:12])
    assert (req_id, ptype) == (1, 3)
    assert pkt[12:14] == b"pw"
    assert pkt.endswith(b"\x00\x00")


# ── 擬似 RCON サーバー (loopback / 標準ライブラリのみ) ────────
class _FakeRconServer:
    def __init__(self, password=SECRET, response="Tile entities: 1,234\r\nLoaded chunks: 567"):
        self.password = password
        self.response = response
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(1)
        self.port = self.sock.getsockname()[1]
        self.thread = threading.Thread(target=self._serve, daemon=True)
        self.thread.start()

    def _recv_exact(self, conn, n):
        data = b""
        while len(data) < n:
            chunk = conn.recv(n - len(data))
            if not chunk:
                raise ConnectionError("closed")
            data += chunk
        return data

    def _serve(self):
        try:
            conn, _ = self.sock.accept()
            with conn:
                for _ in range(2):
                    (length,) = struct.unpack("<i", self._recv_exact(conn, 4))
                    body = self._recv_exact(conn, length)
                    req_id, ptype = struct.unpack("<ii", body[:8])
                    payload = body[8:-2].decode("utf-8", errors="replace")
                    if ptype == 3:  # auth
                        ok = payload == self.password
                        resp = _rcon_packet(req_id if ok else -1, 2, "")
                    else:  # command
                        resp = _rcon_packet(req_id, 0, self.response)
                    conn.sendall(resp)
        except Exception:
            pass
        finally:
            self.sock.close()

    def close(self):
        try:
            self.sock.close()
        except Exception:
            pass


def test_rcon_execute_success():
    srv = _FakeRconServer()
    try:
        text, err = rcon_execute_sync("127.0.0.1", srv.port, SECRET, "spark tps", 3.0)
        assert err is None
        assert "Tile entities" in text
        assert SECRET not in text
    finally:
        srv.close()


def test_rcon_execute_auth_failed():
    srv = _FakeRconServer()
    try:
        text, err = rcon_execute_sync("127.0.0.1", srv.port, "wrong-password", "spark tps", 3.0)
        assert text is None
        assert err == ERR_AUTH_FAILED
    finally:
        srv.close()


def test_rcon_execute_connection_failed():
    # 誰も listen していないポート → 接続失敗 (値は捏造しない)
    text, err = rcon_execute_sync("127.0.0.1", 1, SECRET, "spark tps", 1.0)
    assert text is None
    assert err == ERR_CONNECTION_FAILED


def test_rcon_error_messages_do_not_leak_secret():
    for code in (ERR_AUTH_FAILED, ERR_CONNECTION_FAILED):
        msg = safe_error_message(code)
        assert SECRET not in msg
        assert "password" not in msg.lower()


# ── プラグイン応答パース ─────────────────────────────────────
def test_parse_advanced_metrics_spark_format():
    text = "TPS from last 5s, 10s: 19.9, 20.0\nTile entities: 1,234\nLoaded chunks: 567\nWorld load time: 890.5 ms"
    out = parse_advanced_metrics(text)
    assert out["tile_entity_count"] == 1234.0
    assert out["loaded_chunks_count"] == 567.0
    assert out["world_load_time_ms"] == 890.5


def test_parse_advanced_metrics_forge_chunks_sum():
    text = (
        "Dimension minecraft:overworld: 1,000 chunks\n"
        "Dimension minecraft:the_nether: 200 chunks\n"
        "Dimension minecraft:the_end: 50 chunks"
    )
    out = parse_advanced_metrics(text)
    assert out["loaded_chunks_count"] == 1250.0
    assert out["tile_entity_count"] is None  # 不明な指標は捏造しない


def test_parse_advanced_metrics_empty():
    out = parse_advanced_metrics("")
    assert all(v is None for v in out.values())


# ── JMX パース ──────────────────────────────────────────────
def test_parse_jolokia_memory():
    payload = json.dumps({"value": {"HeapMemoryUsage": {"used": 512 * 1024 * 1024, "max": 2048 * 1024 * 1024}}})
    out = parse_jolokia_memory(payload)
    assert out["jvm_heap_used_mb"] == 512.0
    assert out["jvm_heap_max_mb"] == 2048.0


def test_parse_jolokia_gc_time():
    payload = json.dumps(
        {
            "value": {
                "G1 Young Generation": {"CollectionTime": 1200},
                "G1 Old Generation": {"CollectionTime": 300},
            }
        }
    )
    assert parse_jolokia_gc_time(payload) == 1500.0
    assert parse_jolokia_gc_time("{}") is None


def test_parse_prometheus_jvm():
    text = "\n".join(
        [
            "# HELP jvm_memory_used_bytes ...",
            'jvm_memory_used_bytes{area="heap",id="G1 Eden"} 1.0E8',
            'jvm_memory_used_bytes{area="heap",id="G1 Old"} 1.0E8',
            'jvm_memory_used_bytes{area="nonheap",id="Metaspace"} 5.0E7',
            'jvm_memory_max_bytes{area="heap",id="G1 Old"} 4.294967296E9',
            'jvm_gc_collection_seconds_sum{gc="G1 Young"} 12.5',
        ]
    )
    out = parse_prometheus_jvm(text)
    assert out["jvm_heap_used_mb"] == round(2.0e8 / 1024 / 1024, 1)
    assert out["jvm_heap_max_mb"] == 4096.0
    assert out["gc_time_ms"] == 12500.0


# ── 未設定 / SSRF フォールバック ─────────────────────────────
def test_probe_jvm_metrics_not_configured():
    used, mx, gc, status, err = asyncio.run(probe_jvm_metrics("", 1.0))
    assert (used, mx, gc) == (None, None, None)
    assert status == STATUS_NOT_SUPPORTED
    assert err == ERR_JMX_NOT_CONFIGURED


def test_probe_jvm_metrics_rejects_non_loopback():
    used, mx, gc, status, err = asyncio.run(probe_jvm_metrics("http://169.254.169.254/latest/meta-data", 1.0))
    assert (used, mx, gc) == (None, None, None)
    assert status == STATUS_NOT_SUPPORTED
    assert err == ERR_JMX_HOST_NOT_ALLOWED


# ── capabilities への連携設定反映 ────────────────────────────
def test_capabilities_default_not_configured():
    caps = edition_capabilities("paper")
    m = caps["metrics"]
    assert m["jvm_heap"]["supported"] is False
    assert m["jvm_heap"]["reason"] == "jmx_not_configured"
    assert m["gc_time"]["reason"] == "jmx_not_configured"
    assert m["tile_entity_count"]["supported"] is False
    assert m["tile_entity_count"]["reason"] == "rcon_not_configured"
    assert m["loaded_chunks_count"]["reason"] == "rcon_not_configured"
    assert m["world_load_time"]["reason"] == "rcon_not_configured"
    # 連携方式セクション
    integ = caps["integrations"]
    assert integ["console"]["supported"] is True
    assert integ["rcon"]["supported"] is False
    assert integ["jmx"]["supported"] is False
    assert integ["plugin"]["reason"] == "rcon_not_configured"


def test_capabilities_with_integrations_configured():
    caps = edition_capabilities("paper", rcon_configured=True, jmx_configured=True)
    m = caps["metrics"]
    assert m["jvm_heap"]["supported"] is True
    assert m["gc_time"]["supported"] is True
    assert m["tile_entity_count"]["supported"] is True
    assert m["tile_entity_count"]["note"] == "requires_spark_plugin"
    assert caps["integrations"]["rcon"]["supported"] is True
    assert caps["integrations"]["jmx"]["supported"] is True


# ── 拡張ワールドプローブ (RCON 未設定時のフォールバック) ─────
class _FakeProc:
    def __init__(self, scripted_lines=None, send_ok=True):
        self.log_buffer = []
        self._scripted = list(scripted_lines or [])
        self._send_ok = send_ok

    async def send_command(self, command: str) -> bool:
        if not self._send_ok:
            return False
        self.log_buffer.extend(self._scripted)
        return True


def test_probe_world_metrics_ex_forge_without_rcon():
    probe = ForgeMetricsProbe()
    proc = _FakeProc(["Total: 42"])
    entity, tile, chunks, wload, status, err = asyncio.run(probe.probe_world_metrics_ex(proc, timeout=2.0, rcon=None))
    assert entity == 42  # コンソール経由の既存取得は維持
    assert tile is None and chunks is None and wload is None  # 捏造しない
    assert status == STATUS_PARTIAL
    assert err == ERR_RCON_NOT_CONFIGURED


def test_probe_world_metrics_ex_vanilla_without_rcon():
    probe = VanillaMetricsProbe()
    proc = _FakeProc([])
    entity, tile, chunks, wload, status, err = asyncio.run(probe.probe_world_metrics_ex(proc, timeout=2.0, rcon=None))
    assert entity is None and tile is None and chunks is None
    assert status == STATUS_NOT_SUPPORTED
    assert err == ERR_RCON_NOT_CONFIGURED
