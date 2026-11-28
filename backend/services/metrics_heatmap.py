# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Heatmap telemetry aggregation service grouping activity and load into day-of-week and hourly matrices.
JA: 曜日および時間帯マトリクスへアクティビティおよび負荷を集計するヒートマップ集計サービス。
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence

from services.metrics_analysis import _attr

# ヒートマップで選択可能な指標 (単位混在を防ぐため、利用可能なものに限定)
HEATMAP_FIELDS = (
    "player_count",
    "cpu_percent",
    "tps",
    "mspt",
    "tick_lag_ms",
)


def compute_heatmap(
    samples: Sequence[Any],
    field: str = "player_count",
) -> Dict[str, Any]:
    """曜日×時間のヒートマップ集計 (UTC バケット)。

    戻り値:
      field, unit, timezone_basis='UTC'
      cells: 7x24 の {weekday, hour, avg, max, min, count} 配列 (観測ありのみ)
      max_value: セル色スケール用の最大 avg
      measured_count / missing_count
    """
    if field not in HEATMAP_FIELDS:
        field = "player_count"
    # セル集計: {(weekday, hour): [sum, max, min, count]}
    agg: Dict[tuple, List[float]] = {}
    measured = 0
    missing = 0
    for s in samples:
        ts = _attr(s, "sampled_at")
        if not isinstance(ts, datetime):
            continue
        if ts.tzinfo is None:
            from datetime import timezone as _tz

            ts = ts.replace(tzinfo=_tz.utc)
        v = _attr(s, field)
        if v is None:
            missing += 1
            continue
        try:
            fv = float(v)
        except (TypeError, ValueError):
            missing += 1
            continue
        if fv != fv:  # NaN
            missing += 1
            continue
        measured += 1
        # Python の weekday(): 月=0 〜 日=6。UTC の曜日・時間で一意に分類。
        key = (ts.weekday(), ts.hour)
        cell = agg.get(key)
        if cell is None:
            agg[key] = [fv, fv, fv, 1]
        else:
            cell[0] += fv
            cell[1] = max(cell[1], fv)
            cell[2] = min(cell[2], fv)
            cell[3] += 1

    cells: List[Dict[str, Any]] = []
    max_value: Optional[float] = None
    for (weekday, hour), (s, mx, mn, c) in sorted(agg.items()):
        avg = round(s / c, 2)
        cells.append(
            {
                "weekday": weekday,
                "hour": hour,
                "avg": avg,
                "max": round(mx, 2),
                "min": round(mn, 2),
                "count": c,
            }
        )
        if max_value is None or avg > max_value:
            max_value = avg

    unit = {
        "player_count": "count",
        "cpu_percent": "percent",
        "tps": "tps",
        "mspt": "ms",
        "tick_lag_ms": "ms",
    }[field]

    return {
        "field": field,
        "unit": unit,
        "timezone_basis": "UTC",
        "cells": cells,
        "max_value": max_value,
        "measured_count": measured,
        "missing_count": missing,
    }
