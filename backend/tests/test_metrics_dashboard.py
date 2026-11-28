# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Regression tests for metrics dashboard probe execution, uptime calculation, and host metrics.
JA: メトリクスダッシュボードのプローブ実行、稼働時間算出、およびホストメトリクスの回帰テスト。
"""

from datetime import datetime, timedelta, timezone

import pytest
from services import metrics_analysis
from services.metrics_probe import (
    ERR_NOT_SUPPORTED,
    STATUS_NOT_SUPPORTED,
    STATUS_OK,
    ForgeMetricsProbe,
    PaperMetricsProbe,
    VanillaMetricsProbe,
    edition_capabilities,
    probe_host_metrics,
)


def _s(sampled_at, **kw):
    """
    EN: Helper to build test sample dictionary defaulting status to running/ok.
    JA: 既定状態をrunning/okとするテスト用サンプル辞書を構築するヘルパー。
    """
    base = {
        "sampled_at": sampled_at,
        "collected_at": sampled_at,
        "server_state": "running",
        "collection_status": "ok",
    }
    base.update(kw)
    return base


# ── aggregate_field ──────────────────────────────────────────


def test_aggregate_basic_stats():
    t0 = datetime(2026, 9, 1, tzinfo=timezone.utc)
    samples = [
        _s(t0, cpu_percent=10.0),
        _s(t0 + timedelta(seconds=10), cpu_percent=20.0),
        _s(t0 + timedelta(seconds=20), cpu_percent=None),  # 欠測
        _s(t0 + timedelta(seconds=30), cpu_percent=50.0),
    ]
    agg = metrics_analysis.aggregate_field(samples, "cpu_percent")
    assert agg["min"] == 10.0
    assert agg["max"] == 50.0
    assert agg["avg"] == pytest.approx(26.67, abs=0.01)
    assert agg["latest"] == 50.0
    assert agg["measured_count"] == 3
    # 欠測は 0 として数えず missing_count に計上される
    assert agg["missing_count"] == 1


def test_aggregate_all_missing_returns_nulls_not_zero():
    t0 = datetime(2026, 9, 1, tzinfo=timezone.utc)
    samples = [_s(t0, tps=None), _s(t0 + timedelta(seconds=10), tps=None)]
    agg = metrics_analysis.aggregate_field(samples, "tps")
    assert agg["avg"] is None
    assert agg["min"] is None
    assert agg["max"] is None
    assert agg["p95"] is None
    assert agg["latest"] is None
    assert agg["measured_count"] == 0
    assert agg["missing_count"] == 2


def test_aggregate_p95_linear_interpolation():
    t0 = datetime(2026, 9, 1, tzinfo=timezone.utc)
    samples = [_s(t0 + timedelta(seconds=i), mspt=float(i + 1)) for i in range(100)]
    agg = metrics_analysis.aggregate_field(samples, "mspt")
    # 1..100 の p95 (線形補間): 95.05
    assert agg["p95"] == pytest.approx(95.05, abs=0.01)


def test_aggregate_latest_skips_trailing_nulls():
    t0 = datetime(2026, 9, 1, tzinfo=timezone.utc)
    samples = [
        _s(t0, memory_mb=512.0),
        _s(t0 + timedelta(seconds=10), memory_mb=768.0),
        _s(t0 + timedelta(seconds=20), memory_mb=None),
    ]
    agg = metrics_analysis.aggregate_field(samples, "memory_mb")
    assert agg["latest"] == 768.0


# ── compute_data_quality ─────────────────────────────────────


def test_data_quality_counts_and_rate():
    t0 = datetime(2026, 9, 1, tzinfo=timezone.utc)
    samples = [
        _s(t0),
        _s(t0 + timedelta(seconds=10), collection_status="partial"),
        _s(t0 + timedelta(seconds=20), collection_status="not_running", server_state="stopped"),
        _s(t0 + timedelta(seconds=30)),
    ]
    q = metrics_analysis.compute_data_quality(samples)
    assert q["total"] == 4
    assert q["ok"] == 2
    assert q["partial"] == 1
    assert q["not_running"] == 1
    assert q["missing_samples"] == 2
    assert q["missing_rate"] == pytest.approx(0.5)
    assert q["last_collected_at"] == t0 + timedelta(seconds=30)
    assert q["truncated"] is False


def test_data_quality_empty():
    q = metrics_analysis.compute_data_quality([])
    assert q["total"] == 0
    assert q["missing_rate"] is None
    assert q["last_collected_at"] is None


# ── compute_uptime ───────────────────────────────────────────


def test_uptime_uses_sample_intervals_not_sample_counts():
    """
    EN: Verify that uptime calculations accumulate sampling intervals rather than raw sample counts.
    JA: 稼働時間算出がサンプル数ではなくサンプリング間隔の積算を使用することを検証する。
    """
    t0 = datetime(2026, 9, 1, 0, 0, 0, tzinfo=timezone.utc)
    since = t0
    until = t0 + timedelta(seconds=30)
    samples = [
        _s(t0, server_state="running", collection_status="ok"),
        _s(t0 + timedelta(seconds=10), server_state="stopped", collection_status="not_running"),
        _s(t0 + timedelta(seconds=20), server_state="unreachable", collection_status="unreachable"),
    ]
    up = metrics_analysis.compute_uptime(samples, since, until, 10)
    assert up["running_seconds"] == pytest.approx(10.0)
    assert up["stopped_seconds"] == pytest.approx(10.0)
    assert up["unreachable_seconds"] == pytest.approx(10.0)
    assert up["unobserved_seconds"] == pytest.approx(0.0)
    # 稼働率 = running / (running+stopped+error+unreachable) = 1/3
    assert up["availability_percent"] == pytest.approx(33.33, abs=0.01)
    assert up["unavailable_reason"] is None


def test_uptime_marks_unobserved_head_and_tail():
    t0 = datetime(2026, 9, 1, tzinfo=timezone.utc)
    since = t0
    until = t0 + timedelta(seconds=100)
    samples = [
        _s(t0 + timedelta(seconds=20), server_state="running", collection_status="ok"),
        _s(t0 + timedelta(seconds=30), server_state="running", collection_status="ok"),
    ]
    up = metrics_analysis.compute_uptime(samples, since, until, 10)
    # 先頭 20 秒 + 末尾 (40〜100 の 60 秒) が未観測
    assert up["unobserved_seconds"] == pytest.approx(80.0)
    assert up["running_seconds"] == pytest.approx(20.0)
    assert up["availability_percent"] == pytest.approx(100.0)


def test_uptime_no_samples_returns_reason():
    t0 = datetime(2026, 9, 1, tzinfo=timezone.utc)
    up = metrics_analysis.compute_uptime([], t0, t0 + timedelta(hours=1), 10)
    assert up["availability_percent"] is None
    assert up["unavailable_reason"] == "no_samples"


def test_uptime_failed_sample_counts_as_error():
    t0 = datetime(2026, 9, 1, tzinfo=timezone.utc)
    samples = [
        _s(t0, server_state="running", collection_status="failed"),
        _s(t0 + timedelta(seconds=10), server_state="crashed", collection_status="not_running"),
    ]
    up = metrics_analysis.compute_uptime(samples, t0, t0 + timedelta(seconds=20), 10)
    assert up["error_seconds"] == pytest.approx(20.0)
    assert up["availability_percent"] == pytest.approx(0.0)


# ── edition_capabilities ─────────────────────────────────────


def test_capabilities_forge_supports_tps_and_entities():
    caps = edition_capabilities("forge")["metrics"]
    assert caps["tps_mspt_ticklag"]["supported"] is True
    assert caps["entity_count"]["supported"] is True
    assert caps["entity_count"]["reason"] is None


def test_capabilities_vanilla_reasons_are_explanatory():
    caps = edition_capabilities("vanilla")["metrics"]
    assert caps["tps_mspt_ticklag"]["supported"] is False
    assert caps["tps_mspt_ticklag"]["reason"] == "edition_not_supported"
    assert caps["entity_count"]["reason"] == "requires_forge_or_neoforge"
    # コンソールから原理的に取得できない指標は理由コード付き
    assert caps["tile_entity_count"]["supported"] is False
    assert caps["tile_entity_count"]["reason"] in ("not_exposed_by_console", "rcon_not_configured")
    assert caps["loaded_chunks_count"]["reason"] in ("not_exposed_by_console", "rcon_not_configured")
    assert caps["world_load_time"]["reason"] in ("not_exposed_by_console", "rcon_not_configured")


def test_capabilities_fabric_notes_carpet_requirement():
    caps = edition_capabilities("fabric")["metrics"]
    assert caps["tps_mspt_ticklag"]["supported"] is True
    assert caps["tps_mspt_ticklag"]["note"] == "requires_carpet_mod"


def test_capabilities_platform_flags_present():
    caps = edition_capabilities("paper")
    assert caps["platform"] in ("windows", "linux", "darwin", "termux")
    assert "disk_io" in caps["metrics"]
    assert "io_wait" in caps["metrics"]


# ── ワールドプローブ (forge entity list) ──────────────────────


class _FakeProc:
    """
    EN: Fake process mock simulating log buffer and command response dispatch.
    JA: ログバッファおよびコマンド応答送信をシミュレートするモックプロセス。
    """

    def __init__(self, scripted_lines=None, send_ok=True):
        self.log_buffer = []
        self._scripted = list(scripted_lines or [])
        self._send_ok = send_ok

    async def send_command(self, command: str) -> bool:
        if not self._send_ok:
            return False
        self.log_buffer.extend(self._scripted)
        return True


@pytest.mark.asyncio
async def test_world_probe_forge_parses_entity_total():
    probe = ForgeMetricsProbe()
    proc = _FakeProc(
        scripted_lines=[
            "[12:00:00] [Server thread/INFO]: minecraft:zombie: 12",
            "[12:00:00] [Server thread/INFO]: minecraft:skeleton: 5",
            "[12:00:00] [Server thread/INFO]: Total: 17",
        ]
    )
    count, status, err = await probe.probe_world_metrics(proc, timeout=1.0)
    assert count == 17
    assert status == STATUS_OK
    assert err is None


@pytest.mark.asyncio
async def test_world_probe_unsupported_editions_do_not_fabricate():
    for probe in (VanillaMetricsProbe(), PaperMetricsProbe()):
        proc = _FakeProc(scripted_lines=[])
        count, status, err = await probe.probe_world_metrics(proc, timeout=0.5)
        assert count is None
        assert status == STATUS_NOT_SUPPORTED
        assert err == ERR_NOT_SUPPORTED


@pytest.mark.asyncio
async def test_world_probe_unknown_command_is_not_supported():
    probe = ForgeMetricsProbe()
    proc = _FakeProc(scripted_lines=["Unknown or incomplete command, see below for error"])
    count, status, err = await probe.probe_world_metrics(proc, timeout=1.0)
    assert count is None
    assert status == STATUS_NOT_SUPPORTED


@pytest.mark.asyncio
async def test_world_probe_timeout_returns_no_value():
    probe = ForgeMetricsProbe()
    proc = _FakeProc(scripted_lines=[])
    count, status, err = await probe.probe_world_metrics(proc, timeout=0.3)
    assert count is None
    assert status != STATUS_OK


# ── ホスト計測の耐障害性 ──────────────────────────────────────


@pytest.mark.asyncio
async def test_probe_host_metrics_never_raises(monkeypatch):
    """
    EN: Verify that host metrics probing never raises unhandled exceptions on failure.
    JA: ホストメトリクス計測失敗時も未処理例外を送出せずステータスとして返すことを検証する。
    """
    import services.metrics_probe as mp

    def _boom(*args, **kwargs):
        raise PermissionError("denied")

    monkeypatch.setattr(mp.psutil, "cpu_percent", _boom)
    monkeypatch.setattr(mp.psutil, "virtual_memory", _boom)
    monkeypatch.setattr(mp.psutil, "disk_io_counters", _boom)
    monkeypatch.setattr(mp.psutil, "net_io_counters", _boom)
    monkeypatch.setattr(mp.shutil, "disk_usage", _boom)
    # 差分計測の 0.5 秒 sleep を潰す
    monkeypatch.setattr(mp.time, "sleep", lambda *_a, **_k: None)

    host = await probe_host_metrics(None)
    assert host.host_cpu_percent is None
    assert host.host_memory_percent is None
    assert host.host_status != STATUS_OK
    assert host.disk_status != STATUS_OK
    assert host.io_status != STATUS_OK
    assert host.net_status != STATUS_OK


@pytest.mark.asyncio
async def test_probe_host_metrics_real_sample_smoke():
    """
    EN: Smoke test confirming real host CPU and memory metrics sampling.
    JA: 実環境でホストCPUおよびメモリ指標がサンプリングできることを確認するスモークテスト。
    """
    import services.metrics_probe as mp

    mp._ORIG_SLEEP = getattr(mp, "_ORIG_SLEEP", None)
    host = await probe_host_metrics(None)
    assert host.host_memory_percent is not None
    assert 0.0 <= host.host_memory_percent <= 100.0
