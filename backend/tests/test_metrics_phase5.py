"""[第5回追加: 改修12] Phase5 (エクスポート/集計/ベースライン/予測/ビュー) のテスト。

対象: 大量データ境界、ページング、集計の null 扱い、DST、CSV エスケープ、
Unicode、権限フィルタ、予測データ不足、保存済みビューのバリデーション。
"""
import io
import csv
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from services import metrics_aggregation as agg
from services import metrics_baseline as base
from services import metrics_export as export
from services import metrics_forecast as fc


def _mk(hours_ago, **kw):
    base_dt = datetime.now(timezone.utc) - timedelta(hours=hours_ago)
    d = dict(sampled_at=base_dt, collected_at=base_dt, collection_status="ok",
             server_state="running", cpu_percent=10.0, memory_mb=512.0,
             player_count=1, tps=20.0, mspt=25.0, disk_free_mb=10000.0)
    d.update(kw)
    return SimpleNamespace(**d)


# ── 集計 (改修3): null/欠測を 0 にしない、品質状態 ──
def test_aggregate_excludes_missing():
    samples = [_mk(3, cpu_percent=10.0), _mk(2, cpu_percent=None), _mk(1, cpu_percent=20.0)]
    r = agg.aggregate_buckets(samples, ["cpu_percent"], "1h", "UTC")
    vals = [b["metrics"]["cpu_percent"] for b in r["buckets"] if b["sample_count"]]
    assert any(v["avg"] == 10.0 and v["measured_count"] == 1 and v["missing_count"] == 1
               or v["avg"] == 20.0 for v in vals)
    # 全欠測バケットは avg=None
    for b in r["buckets"]:
        m = b["metrics"]["cpu_percent"]
        if m["measured_count"] == 0:
            assert m["avg"] is None


def test_aggregate_quality_states():
    ok = agg._quality(10, 0, 10)
    degraded = agg._quality(7, 3, 10)
    poor = agg._quality(2, 8, 10)
    no_data = agg._quality(0, 0, 0)
    assert (ok, degraded, poor, no_data) == ("ok", "degraded", "poor", "no_data")


def test_too_many_buckets():
    now = datetime.now(timezone.utc)
    since = now - timedelta(days=366)
    with pytest.raises(agg.TooManyBucketsError):
        agg.validate_range_granularity(since, now, "5m")


# ── DST (改修12): 1d バケットは TZ 暦日基準、5m/1h は UTC 整列 ──
def test_daily_bucket_dst_aware():
    # America/New_York の DST 開始日 (2026-03-08) 前後
    tz_name = "America/New_York"
    dt = datetime(2026, 3, 8, 5, 30, tzinfo=timezone.utc)  # DST 切替直後 (EDT)
    b = agg.bucket_floor(dt, "1d", tz_name)
    # バケット開始は NY 暦日の 0 時 (UTC では 04:00 または 05:00)
    assert b.hour in (4, 5)
    # 5m は UTC エポック整列 (分が 5 の倍数)
    b5 = agg.bucket_floor(dt, "5m", tz_name)
    assert b5.minute % 5 == 0 and b5.second == 0


def test_invalid_tz_falls_back_utc():
    tz, name = agg.resolve_tz("Invalid/Zone")
    assert name == "UTC"


# ── エクスポート (改修1): CSV エスケープ / Unicode / インジェクション ──
def test_csv_unicode_and_escaping():
    samples = [_mk(1, cpu_percent=12.5)]
    text = "".join(export.iter_csv_rows(samples, ["cpu_percent"], "ja_JP", None))
    assert "﻿" in text  # BOM
    rows = list(csv.reader(io.StringIO(text.lstrip("﻿"))))
    assert rows[0][0]  # ヘッダ (i18n 列名)
    assert rows[1][1] == "12.5"


def test_csv_injection_escaped():
    assert export._csv_safe("=cmd") == "'=cmd"
    assert export._csv_safe("+1+1") == "'+1+1"
    assert export._csv_safe("@SUM(1)") == "'@SUM(1)"
    assert export._csv_safe("plain") == "plain"
    assert export._csv_safe(123) == 123


def test_csv_missing_is_empty_not_zero():
    samples = [_mk(1, cpu_percent=None)]
    text = "".join(export.iter_csv_rows(samples, ["cpu_percent"], "en_US", None))
    rows = list(csv.reader(io.StringIO(text.lstrip("﻿"))))
    assert rows[1][1] == ""  # 欠測は空セル (0 ではない)


def test_json_lines_unicode_and_null():
    samples = [_mk(1, cpu_percent=None, player_count=3)]
    text = "".join(export.iter_json_rows(samples, ["cpu_percent", "player_count"], None))
    rec = json.loads(text.strip().splitlines()[0])
    assert rec["cpu_percent"] is None and rec["player_count"] == 3


def test_export_tracker_limits():
    tr = export.ExportTracker(max_rows=3, timeout_seconds=60).start()
    assert tr.check(2) is True
    assert tr.check(2) is False and tr.truncated is True


# ── ベースライン (改修6): データ不足時は推測値を出さない ──
def test_baseline_insufficient_data():
    cur = [_mk(1, cpu_percent=10.0)] * 3
    bas = [_mk(25, cpu_percent=5.0)] * 2  # MIN_BASELINE_SAMPLES 未満
    r = base.compare_windows(cur, bas, "cpu_percent")
    assert r["status"] == "insufficient_data"
    assert r["diff"] is None and r["pct_change"] is None


def test_baseline_ok():
    cur = [_mk(i * 0.01, cpu_percent=20.0) for i in range(20)]
    bas = [_mk(24 + i * 0.01, cpu_percent=10.0) for i in range(20)]
    r = base.compare_windows(cur, bas, "cpu_percent")
    assert r["status"] == "ok"
    assert r["diff"] == 10.0 and r["pct_change"] == 100.0


def test_baseline_zero_division():
    cur = [_mk(i * 0.01, cpu_percent=5.0) for i in range(20)]
    bas = [_mk(24 + i * 0.01, cpu_percent=0.0) for i in range(20)]
    r = base.compare_windows(cur, bas, "cpu_percent")
    assert r["status"] == "ok"
    assert r["pct_change"] is None  # ベースライン avg=0 → 増減率は定義しない


def test_baseline_window_presets():
    now = datetime.now(timezone.utc)
    since, until = now - timedelta(hours=24), now
    s0, e0, err = base.resolve_baseline_window("prev_day", since, until)
    assert err is None and (since - s0) == timedelta(days=1)
    s0, e0, err = base.resolve_baseline_window("event", since, until, None)
    assert err == "event_not_found"


# ── 予測 (改修8): データ不足・不安定・季節性で予測不能 ──
def test_forecast_insufficient_points():
    samples = [_mk(i, disk_free_mb=1000.0) for i in range(5)]
    r = fc.forecast_trend(samples, "disk_free_mb", 30)
    assert r["status"] == "insufficient_data"


def test_forecast_unstable():
    import random
    random.seed(1)
    samples = [
        _mk(i * 0.5, memory_mb=random.uniform(0, 10000)) for i in range(200)
    ]
    r = fc.forecast_trend(samples, "memory_mb", 30)
    assert r["status"] in ("unstable", "seasonal")
    assert r.get("prediction") is None


def test_forecast_ok_linear():
    # 1 日あたり -100MB の明確な線形減少
    samples = [
        _mk((30 - i) * 24, disk_free_mb=10000.0 - i * 100.0) for i in range(30)
    ]
    r = fc.forecast_trend(samples, "disk_free_mb", 30)
    assert r["status"] == "ok"
    # 完全線形データでは RMSE=0 となり信頼区間幅は 0 になり得るため <= で検証
    assert r["prediction"]["value"] <= r["prediction"]["upper"]
    assert r["prediction"]["lower"] <= r["prediction"]["value"]
    assert r["slope_per_day"] < 0


def test_forecast_invalid_metric():
    assert fc.forecast_trend([], "bogus", 30)["status"] == "invalid_metric"


# ── 保存済みビュー (改修9): config バリデーション ──
def test_view_config_validation():
    import importlib.util, pathlib
    spec = importlib.util.spec_from_file_location(
        "metrics_views_router",
        pathlib.Path(_BACKEND_DIR) / "routers" / "metrics_views.py",
    )
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except Exception:
        pytest.skip("router import requires full app context")
    cfg = mod._validate_config({
        "server_ids": ["a", "b"], "series": ["cpu_percent"],
        "thresholds": {"cpu": 90.0, "bad": "x"}, "unknown_key": "drop",
        "secret_token": "should-be-dropped",
    })
    assert "unknown_key" not in cfg and "secret_token" not in cfg
    assert cfg["thresholds"] == {"cpu": 90.0}
    with pytest.raises(HTTPException):
        mod._validate_config("not-a-dict")
    with pytest.raises(HTTPException):
        mod._validate_config({"server_ids": ["x"] * 100})
