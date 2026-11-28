# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests for player analytics, heatmap distribution, server comparison, and time-range validation.
JA: プレイヤー分析、ヒートマップ分布、サーバー比較、および期間検証のテスト。
"""

import importlib.util
import pathlib
from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException
from services import metrics_heatmap, metrics_player_analysis
from services.metrics_analysis import compute_data_quality

_spec = importlib.util.spec_from_file_location(
    "metrics_router_phase3",
    pathlib.Path(__file__).resolve().parent.parent / "routers" / "metrics.py",
)
_mr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mr)
validate_custom_range = _mr.validate_custom_range
validate_summary_query = _mr.validate_summary_query


def _mk(hours_ago, players, cpu=None, tps=None):
    from types import SimpleNamespace

    return SimpleNamespace(
        sampled_at=datetime.now(timezone.utc) - timedelta(hours=hours_ago),
        collected_at=datetime.now(timezone.utc) - timedelta(hours=hours_ago),
        player_count=players,
        cpu_percent=cpu,
        tps=tps,
        mspt=None,
        tick_lag_ms=None,
        collection_status="ok",
        server_state="running",
    )


def test_player_analysis_basic():
    samples = [_mk(5, 0), _mk(4, 2), _mk(3, 4), _mk(2, 4), _mk(1, 0), _mk(0, 3)]
    r = metrics_player_analysis.compute_player_analysis(samples, 3600)
    assert r["max_concurrent"] == 4 and r["peak_concurrent"] == 4
    assert r["session_count"] == 2  # 0->2 と 0->3
    assert r["unavailable_reason"] is None


def test_player_analysis_no_data():
    assert metrics_player_analysis.compute_player_analysis([], 10)["unavailable_reason"] == "no_data"


def test_heatmap_buckets_utc():
    samples = [_mk(h, 5) for h in range(48, 0, -1)]
    r = metrics_heatmap.compute_heatmap(samples, "player_count")
    assert r["measured_count"] == 48 and r["timezone_basis"] == "UTC"
    assert all(c["avg"] == 5 for c in r["cells"])


def test_heatmap_missing_excluded():
    samples = [_mk(1, 5), _mk(2, None)]
    r = metrics_heatmap.compute_heatmap(samples, "player_count")
    assert r["measured_count"] == 1 and r["missing_count"] == 1


def test_custom_range_rejects_inverted_and_future():
    now = datetime.now(timezone.utc)
    with pytest.raises(HTTPException):
        validate_custom_range(now, now - timedelta(hours=1))  # 空/逆転
    with pytest.raises(HTTPException):
        validate_custom_range(now + timedelta(days=2), now + timedelta(days=3))  # 未来
    with pytest.raises(HTTPException):
        validate_custom_range(now - timedelta(days=400), now)  # 期間超過
    validate_custom_range(now - timedelta(hours=2), now)  # 正常


def test_data_quality_counts():
    samples = [_mk(1, 1), _mk(2, 1)]
    samples[1].collection_status = "failed"
    dq = compute_data_quality(samples)
    assert dq["total"] == 2 and dq["ok"] == 1 and dq["missing_samples"] == 1
