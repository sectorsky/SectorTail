"""
[第3回追加: 改修1] プレイヤー分析の純粋関数。

server_metrics の player_count 時系列から、
  ・同時接続数 (avg / max / latest)
  ・ピーク同時接続数とピーク時刻
  ・ピーク時間帯 (上位時間帯)
  ・セッション数 (0→正への遷移数)
  ・平均セッション時間 (連続「>0」区間を代表幅で積算)
を算出する。

設計上の注意:
  - 欠測 (None) は 0 とみなさず、各統計から除外する。
  - サンプル間隔ベースの代表幅 (次サンプルまで) でセッション時間を積算し、
    サンプル数の比率に頼らない (metrics_analysis.compute_uptime と同じ方式)。
  - プレイヤー名・UUID 等の個人識別情報は一切保存しない。
    ユニークユーザー数・初回/再訪は本フェーズでは算出せず、
    識別子を保存する場合の同意・保持・匿名化方針 (改修レポート §2 改修1) を
    定義するに留める (第6回方針と矛盾しない最小限設計)。
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence

from services.metrics_analysis import _attr, _ts


def compute_player_analysis(
    samples: Sequence[Any],
    nominal_interval_seconds: float,
) -> Dict[str, Any]:
    """プレイヤー分析を返す。

    戻り値:
      avg_concurrent / max_concurrent / latest_concurrent / measured_count
      peak_concurrent, peak_at (ISO) — 最大同時接続とその時刻 (最初の到達)
      peak_hour (0-23) / peak_hour_avg — 時間帯別平均が最大の時間帯 (UTC)
      session_count — 0 → 正への遷移回数
      avg_session_seconds — セッション区間の平均時間 (代表幅積算)
      unavailable_reason — 実測 0 件なら 'no_data'
    """
    pts = [s for s in samples if isinstance(_attr(s, "sampled_at"), datetime)]
    pts.sort(key=lambda s: _attr(s, "sampled_at"))
    interval = max(1.0, float(nominal_interval_seconds))

    vals: List[int] = []
    peak = -1
    peak_at: Optional[datetime] = None
    hour_sum: Dict[int, float] = {}
    hour_n: Dict[int, int] = {}
    session_count = 0
    session_total = 0.0
    cur_session = 0.0
    in_session = False
    prev: Optional[int] = None

    for i, s in enumerate(pts):
        v = _attr(s, "player_count")
        t0 = _ts(_attr(s, "sampled_at"))
        if i + 1 < len(pts):
            t1 = _ts(_attr(pts[i + 1], "sampled_at"))
        else:
            t1 = t0 + interval
        width = max(0.0, t1 - t0)

        if v is None:
            continue
        iv = int(v)
        vals.append(iv)
        if iv > peak:
            peak = iv
            peak_at = _attr(s, "sampled_at")
        hh = _attr(s, "sampled_at").hour
        hour_sum[hh] = hour_sum.get(hh, 0.0) + iv
        hour_n[hh] = hour_n.get(hh, 0) + 1

        if prev is not None:
            if prev == 0 and iv > 0:
                session_count += 1
                cur_session = 0.0
                in_session = True
            if in_session:
                if iv > 0:
                    cur_session += width
                else:
                    session_total += cur_session
                    cur_session = 0.0
                    in_session = False
        prev = iv
    if in_session:
        session_total += cur_session

    peak_hour: Optional[int] = None
    peak_hour_avg: Optional[float] = None
    if hour_n:
        best = max(hour_sum, key=lambda h: (hour_sum[h] / hour_n[h], -h))
        peak_hour = best
        peak_hour_avg = round(hour_sum[best] / hour_n[best], 2)

    if not vals:
        return {
            "avg_concurrent": None,
            "max_concurrent": None,
            "latest_concurrent": None,
            "measured_count": 0,
            "peak_concurrent": None,
            "peak_at": None,
            "peak_hour": None,
            "peak_hour_avg": None,
            "session_count": 0,
            "avg_session_seconds": None,
            "unavailable_reason": "no_data",
        }
    return {
        "avg_concurrent": round(sum(vals) / len(vals), 2),
        "max_concurrent": max(vals),
        "latest_concurrent": vals[-1],
        "measured_count": len(vals),
        "peak_concurrent": peak if peak >= 0 else None,
        "peak_at": peak_at.isoformat() if peak_at else None,
        "peak_hour": peak_hour,
        "peak_hour_avg": peak_hour_avg,
        "session_count": session_count,
        "avg_session_seconds": round(session_total / session_count, 1) if session_count else None,
        "unavailable_reason": None,
    }
