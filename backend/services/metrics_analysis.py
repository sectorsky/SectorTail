"""
[今回追加: 監査 Phase1 / ダッシュボード改修1, 6] メトリクス集計・稼働率の純粋関数。

API ルータ (routers/metrics.py) とテストの双方から利用するため、
DB / FastAPI に依存しない純粋関数として実装する。

設計上の注意:
  - 欠測 (None / NaN) を 0 として集計しない。avg / min / max / p95 / latest は
    実測値のみから計算し、measured_count / missing_count を併記する (改修1)。
  - 稼働率は「サンプル数の比率」ではなく、各サンプルが代表する時間幅
    (次サンプルまでの間隔。系列末尾は名目収集間隔または期間終端まで) を
    状態別に積算する (改修6)。期間内にサンプルが無い場合は
    availability_percent=None + 理由コードを返す。
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence

# 集計対象の数値指標 (server_metrics のカラム名と一致)
AGGREGATED_FIELDS = (
    "cpu_percent",
    "memory_mb",
    "player_count",
    "tps",
    "mspt",
    "tick_lag_ms",
    "host_cpu_percent",
    "host_memory_percent",
    "disk_used_percent",
    "disk_free_mb",
    "disk_read_kbps",
    "disk_write_kbps",
    "net_sent_kbps",
    "net_recv_kbps",
    "io_wait_percent",
    "entity_count",
    "tile_entity_count",
    "world_size_mb",
    "loaded_chunks_count",
    # [第7回追加: 監査 F-14/F-16] JVM / ワールド高度指標も期間集計の対象にする。
    "jvm_heap_used_mb",
    "jvm_heap_max_mb",
    "gc_time_ms",
    "world_load_time_ms",
)


def _attr(sample: Any, field: str) -> Any:
    """ORM オブジェクト / dict のどちらからでも属性を取得する。"""
    if isinstance(sample, dict):
        return sample.get(field)
    return getattr(sample, field, None)


def percentile(sorted_vals: Sequence[float], pct: float) -> Optional[float]:
    """線形補間つきパーセンタイル。空なら None。"""
    n = len(sorted_vals)
    if n == 0:
        return None
    if n == 1:
        return float(sorted_vals[0])
    rank = (pct / 100.0) * (n - 1)
    lo = int(rank)
    hi = min(lo + 1, n - 1)
    frac = rank - lo
    return float(sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * frac)


def aggregate_field(samples: Sequence[Any], field: str) -> Dict[str, Any]:
    """
    1 指標の平均/最小/最大/p95/最新値/実測数/欠測数を返す。
    None / NaN は欠測として除外する (0 へ置換しない)。
    latest は時系列順に見て最後の実測値。
    """
    vals: List[float] = []
    latest: Optional[float] = None
    for s in samples:
        v = _attr(s, field)
        if v is None:
            continue
        try:
            fv = float(v)
        except (TypeError, ValueError):
            continue
        if fv != fv:  # NaN
            continue
        vals.append(fv)
        latest = fv
    total = len(samples)
    srt = sorted(vals)
    return {
        "avg": round(sum(vals) / len(vals), 2) if vals else None,
        "min": round(srt[0], 2) if vals else None,
        "max": round(srt[-1], 2) if vals else None,
        "p95": round(percentile(srt, 95), 2) if vals else None,
        "latest": round(latest, 2) if latest is not None else None,
        "measured_count": len(vals),
        "missing_count": total - len(vals),
    }


def aggregate_metrics(samples: Sequence[Any]) -> Dict[str, Dict[str, Any]]:
    """全指標の集計を返す。"""
    return {f: aggregate_field(samples, f) for f in AGGREGATED_FIELDS}


def compute_data_quality(samples: Sequence[Any], truncated: bool = False) -> Dict[str, Any]:
    """
    サンプル数・欠測数・欠測率・最終収集時刻を返す。
    欠測は collection_status != 'ok' のサンプル (部分欠測/失敗/停止/到達不能)。
    """
    total = len(samples)
    counts = {"ok": 0, "partial": 0, "failed": 0, "not_running": 0, "unreachable": 0, "other": 0}
    last: Optional[datetime] = None
    for s in samples:
        st = _attr(s, "collection_status") or "other"
        counts[st if st in counts else "other"] += 1
        ca = _attr(s, "collected_at") or _attr(s, "sampled_at")
        if isinstance(ca, datetime) and (last is None or ca > last):
            last = ca
    missing = total - counts["ok"]
    return {
        "total": total,
        "ok": counts["ok"],
        "partial": counts["partial"],
        "failed": counts["failed"],
        "not_running": counts["not_running"],
        "unreachable": counts["unreachable"],
        "other": counts["other"],
        "missing_samples": missing,
        "missing_rate": round(missing / total, 4) if total else None,
        "last_collected_at": last,
        "truncated": truncated,
    }


def classify_state(server_state: Optional[str], collection_status: Optional[str]) -> str:
    """サンプルを稼働率バケット (running/stopped/error/unreachable) へ分類する。"""
    if server_state == "unreachable" or collection_status == "unreachable":
        return "unreachable"
    if server_state in ("crashed", "starting", "stopping"):
        return "error"
    if server_state == "stopped" or collection_status == "not_running":
        return "stopped"
    if collection_status in ("failed", "partial"):
        return "error"
    return "running"


def _ts(dt: datetime) -> float:
    """naive datetime を UTC とみなして epoch 秒へ変換する。"""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def compute_uptime(
    samples: Sequence[Any],
    since: datetime,
    until: datetime,
    nominal_interval_seconds: float,
) -> Dict[str, Any]:
    """
    期間 [since, until] の稼働時間をサンプル間隔ベースで積算する。

    - 各サンプルは「次のサンプルが観測されるまで」の時間幅を代表する。
      系列末尾は名目収集間隔または期間終端の早い方まで代表する。
    - 期間先頭〜最初のサンプル、最後のサンプル代表幅〜期間終端は「未観測」
      (unobserved) として分離し、可用性の分母に含めない。
    - サンプルが 0 件の場合は availability_percent=None +
      unavailable_reason='no_samples'。観測時間が 0 の場合は 'insufficient_data'。
    """
    buckets = {"running": 0.0, "stopped": 0.0, "error": 0.0, "unreachable": 0.0, "unobserved": 0.0}
    pts = [s for s in samples if isinstance(_attr(s, "sampled_at"), datetime)]
    pts.sort(key=lambda s: _attr(s, "sampled_at"))

    since_ts = _ts(since)
    until_ts = _ts(until)

    def _result(availability: Optional[float], reason: Optional[str]) -> Dict[str, Any]:
        return {
            "running_seconds": round(buckets["running"], 1),
            "stopped_seconds": round(buckets["stopped"], 1),
            "error_seconds": round(buckets["error"], 1),
            "unreachable_seconds": round(buckets["unreachable"], 1),
            "unobserved_seconds": round(buckets["unobserved"], 1),
            "availability_percent": availability,
            "unavailable_reason": reason,
        }

    if not pts or until_ts <= since_ts:
        return _result(None, "no_samples")

    interval = max(1.0, float(nominal_interval_seconds))

    first_t = _ts(_attr(pts[0], "sampled_at"))
    if first_t > since_ts:
        buckets["unobserved"] += first_t - since_ts

    for i, s in enumerate(pts):
        t0 = max(_ts(_attr(s, "sampled_at")), since_ts)
        if i + 1 < len(pts):
            t1 = _ts(_attr(pts[i + 1], "sampled_at"))
        else:
            t1 = min(t0 + interval, until_ts)
        t1 = min(t1, until_ts)
        dur = max(0.0, t1 - t0)
        buckets[classify_state(_attr(s, "server_state"), _attr(s, "collection_status"))] += dur

    last_end = min(_ts(_attr(pts[-1], "sampled_at")) + interval, until_ts)
    if until_ts > last_end:
        buckets["unobserved"] += until_ts - last_end

    denom = buckets["running"] + buckets["stopped"] + buckets["error"] + buckets["unreachable"]
    if denom <= 0:
        return _result(None, "insufficient_data")
    return _result(round(buckets["running"] / denom * 100.0, 2), None)
