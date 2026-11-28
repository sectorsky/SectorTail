# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Historical baseline comparison service comparing active telemetry against past time windows.
JA: 現在のテレメトリ指標と過去の同一時間枠ベースラインを比較・評価するベースライン比較サービス。
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional, Sequence, Tuple

MIN_BASELINE_SAMPLES = 10
MIN_COVERAGE = 0.30  # 期待サンプル数に対する最低充足率

# ベースラインプリセット: 現在窓の開始時刻からのシフト量
BASELINE_PRESETS: Dict[str, timedelta] = {
    "prev_day": timedelta(days=1),
    "prev_week": timedelta(days=7),
    "prev_month": timedelta(days=30),  # 暦月ではなく固定 30 日 (仕様として明記)
}
SUPPORTED_BASELINES = tuple(BASELINE_PRESETS.keys()) + ("event",)


def resolve_baseline_window(
    baseline: str,
    since: datetime,
    until: datetime,
    event_at: Optional[datetime] = None,
) -> Tuple[Optional[datetime], Optional[datetime], Optional[str]]:
    """
    EN: Resolve historical baseline comparison time window [baseline_since, baseline_until).
    JA: 比較対象となる過去のベースライン期間 [baseline_since, baseline_until) を解決する。
    """
    if since.tzinfo is None:
        since = since.replace(tzinfo=timezone.utc)
    if until.tzinfo is None:
        until = until.replace(tzinfo=timezone.utc)
    length = until - since
    if length.total_seconds() <= 0:
        return None, None, "invalid_range"
    if baseline in BASELINE_PRESETS:
        shift = BASELINE_PRESETS[baseline]
        return since - shift, until - shift, None
    if baseline == "event":
        if event_at is None:
            return None, None, "event_not_found"
        if event_at.tzinfo is None:
            event_at = event_at.replace(tzinfo=timezone.utc)
        return event_at - length, event_at, None
    return None, None, "unknown_baseline"


def _attr(sample: Any, field: str) -> Any:
    if isinstance(sample, dict):
        return sample.get(field)
    return getattr(sample, field, None)


def _values(samples: Sequence[Any], field: str) -> Tuple[list, int]:
    """
    EN: Return list of valid float samples and count of missing/NaN samples in series.
    JA: 有効な測定値のリストおよび欠測・NaN サンプル数を返す。
    """
    vals: list = []
    missing = 0
    for s in samples:
        v = _attr(s, field)
        try:
            fv = float(v) if v is not None else None
        except (TypeError, ValueError):
            fv = None
        if fv is None or fv != fv:
            missing += 1
        else:
            vals.append(fv)
    return vals, missing


def compare_windows(
    current_samples: Sequence[Any],
    baseline_samples: Sequence[Any],
    field: str,
    nominal_interval_seconds: float = 10.0,
) -> Dict[str, Any]:
    """
    EN: Compare current time window metrics against historical baseline window for given metric.
    JA: 指定された指標について、現在の監視ウィンドウと過去のベースラインウィンドウを比較する。
    """
    cur_vals, cur_missing = _values(current_samples, field)
    base_vals, base_missing = _values(baseline_samples, field)

    def _pack(vals: list, missing: int, total: int) -> Dict[str, Any]:
        srt = sorted(vals)
        return {
            "avg": round(sum(vals) / len(vals), 2) if vals else None,
            "min": round(srt[0], 2) if vals else None,
            "max": round(srt[-1], 2) if vals else None,
            "measured_count": len(vals),
            "missing_count": missing,
            "sample_count": total,
        }

    current = _pack(cur_vals, cur_missing, len(current_samples))
    baseline = _pack(base_vals, base_missing, len(baseline_samples))

    # 充足率の推定 (名目間隔から期待サンプル数を割る)
    expected = max(1, int(len(baseline_samples) or 0))
    if len(baseline_samples) == 0 and nominal_interval_seconds > 0:
        expected = 1  # 窓そのものが空 = データなし
    coverage = (len(base_vals) / expected) if expected else 0.0

    if len(base_vals) < MIN_BASELINE_SAMPLES or coverage < MIN_COVERAGE:
        return {
            "status": "insufficient_data",
            "current": current,
            "baseline": baseline,
            "coverage": round(coverage, 4),
            "diff": None,
            "pct_change": None,
        }

    diff = None
    pct = None
    if current["avg"] is not None and baseline["avg"] is not None:
        diff = round(current["avg"] - baseline["avg"], 2)
        if baseline["avg"] != 0:
            pct = round(diff / baseline["avg"] * 100.0, 2)
    return {
        "status": "ok",
        "current": current,
        "baseline": baseline,
        "coverage": round(coverage, 4),
        "diff": diff,
        "pct_change": pct,
    }
