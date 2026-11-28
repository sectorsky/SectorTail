# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Telemetry data aggregation service bucketizing samples into granular time windows with timezone alignment.
JA: タイムゾーン境界に合わせて時系列サンプルを粒度バケットへ集計するテレメトリ集計サービス。
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Sequence
from zoneinfo import ZoneInfo

from services.metrics_analysis import percentile

# サポートする粒度と秒数 (raw はバケット化しないためここには含めない)
GRANULARITY_SECONDS: Dict[str, int] = {"5m": 300, "1h": 3600, "1d": 86400}
SUPPORTED_GRANULARITIES = ("raw", "5m", "1h", "1d")

# 期間 × 粒度の組み合わせ上限 (1 応答あたりの最大バケット数)
MAX_BUCKETS = 2000

# 集計対象の数値指標 (server_metrics のカラム名と一致)
AGGREGATABLE_FIELDS = (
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
    "world_size_mb",
)


class TooManyBucketsError(ValueError):
    """
    EN: Exception raised when the requested range and granularity combination exceeds maximum bucket limit.
    JA: 要求された期間と粒度の組み合わせが集計バケット数上限を超過した場合に送出される例外。
    """

    def __init__(self, buckets: int, max_buckets: int):
        super().__init__(f"too many buckets: {buckets} > {max_buckets}")
        self.buckets = buckets
        self.max_buckets = max_buckets


def resolve_tz(tz_name: Optional[str]):
    """
    EN: Resolve IANA timezone string into ZoneInfo object, falling back safely to UTC on error.
    JA: IANA タイムゾーン名を ZoneInfo オブジェクトへ解決し、不正時は安全に UTC へフォールバックする。
    """
    if not tz_name:
        return timezone.utc, "UTC"
    try:
        return ZoneInfo(tz_name), tz_name
    except Exception:  # noqa: BLE001 - 不正名は UTC 扱い (fail-safe)
        return timezone.utc, "UTC"


def bucket_floor(dt: datetime, granularity: str, tz_name: Optional[str] = "UTC") -> datetime:
    """
    EN: Calculate the start timestamp (UTC) of the granularity bucket containing sample timestamp.
    JA: サンプル時刻が属する粒度バケットの開始時刻 (UTC) を算出する。
    """
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    sec = GRANULARITY_SECONDS.get(granularity)
    if granularity in ("5m", "1h") and sec:
        epoch = int(dt.timestamp())
        return datetime.fromtimestamp(epoch - (epoch % sec), tz=timezone.utc)
    tz, _ = resolve_tz(tz_name)
    local = dt.astimezone(tz)
    day0 = local.replace(hour=0, minute=0, second=0, microsecond=0)
    return day0.astimezone(timezone.utc)


def bucket_range(
    since: datetime,
    until: datetime,
    granularity: str,
    tz_name: Optional[str] = "UTC",
) -> List[datetime]:
    """
    EN: Generate contiguous sequence of bucket start timestamps covering [since, until) range.
    JA: 指定期間 [since, until) を網羅する連続した集計バケット開始時刻シーケンスを生成する。
    """
    start = bucket_floor(since, granularity, tz_name)
    out: List[datetime] = [start]
    if granularity in ("5m", "1h"):
        step = timedelta(seconds=GRANULARITY_SECONDS[granularity])
        cur = start
        while cur + step < until and len(out) <= MAX_BUCKETS + 1:
            cur = cur + step
            out.append(cur)
    else:
        tz, _ = resolve_tz(tz_name)
        cur_local = start.astimezone(tz)
        while len(out) <= MAX_BUCKETS + 1:
            nxt_local = (cur_local + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
            nxt = nxt_local.astimezone(timezone.utc)
            if nxt >= until:
                break
            out.append(nxt)
            cur_local = nxt_local
    return out


def validate_range_granularity(since: datetime, until: datetime, granularity: str) -> int:
    """
    EN: Validate time range and granularity combination returning total number of expected buckets.
    JA: 期間と粒度の組み合わせを検証し、生成される期待バケット数を返す。
    """
    if granularity == "raw":
        return 0
    buckets = len(bucket_range(since, until, granularity))
    if buckets > MAX_BUCKETS:
        raise TooManyBucketsError(buckets, MAX_BUCKETS)
    return buckets


def _attr(sample: Any, field: str) -> Any:
    if isinstance(sample, dict):
        return sample.get(field)
    return getattr(sample, field, None)


def _to_float(v: Any) -> Optional[float]:
    if v is None:
        return None
    try:
        fv = float(v)
    except (TypeError, ValueError):
        return None
    if fv != fv:  # NaN
        return None
    return fv


def _quality(measured: int, missing: int, samples: int) -> str:
    """
    EN: Determine data quality status of bucket without treating missing samples as zero values.
    JA: 欠測サンプルをゼロ値として扱わず、バケットのデータ品質ステータスを判定明示する。
    """
    if samples == 0:
        return "no_data"
    if missing == 0:
        return "ok"
    rate = missing / samples
    if rate < 0.5:
        return "degraded"
    return "poor"


def aggregate_buckets(
    samples: Sequence[Any],
    fields: Sequence[str],
    granularity: str,
    tz_name: Optional[str] = "UTC",
    since: Optional[datetime] = None,
    until: Optional[datetime] = None,
) -> Dict[str, Any]:
    """
    EN: Aggregate raw telemetry sample sequence into aligned granularity buckets with summary stats.
    JA: 一連の生テレメトリサンプル列をタイムゾーン境界バケットへ集計し統計サマリーを算出する。
    """
    if granularity not in GRANULARITY_SECONDS:
        raise ValueError(f"unsupported granularity: {granularity}")
    _, resolved_tz = resolve_tz(tz_name)
    pts = [s for s in samples if isinstance(_attr(s, "sampled_at"), datetime)]
    pts.sort(key=lambda s: _attr(s, "sampled_at"))

    if since is None:
        since = _attr(pts[0], "sampled_at") if pts else datetime.now(timezone.utc)
    if until is None:
        until = datetime.now(timezone.utc)
    if since.tzinfo is None:
        since = since.replace(tzinfo=timezone.utc)
    if until.tzinfo is None:
        until = until.replace(tzinfo=timezone.utc)

    starts = bucket_range(since, until, granularity, resolved_tz)
    index = {int(b.timestamp()): i for i, b in enumerate(starts)}

    bucket_samples: List[List[Any]] = [[] for _ in starts]
    for s in pts:
        b = bucket_floor(_attr(s, "sampled_at"), granularity, resolved_tz)
        i = index.get(int(b.timestamp()))
        if i is not None:
            bucket_samples[i].append(s)

    out_buckets: List[Dict[str, Any]] = []
    for i, bstart in enumerate(starts):
        members = bucket_samples[i]
        per_field: Dict[str, Dict[str, Any]] = {}
        worst_quality = "ok" if members else "no_data"
        for f in fields:
            vals: List[float] = []
            for s in members:
                fv = _to_float(_attr(s, f))
                if fv is not None:
                    vals.append(fv)
            measured = len(vals)
            missing = len(members) - measured
            srt = sorted(vals)
            per_field[f] = {
                "min": round(srt[0], 2) if vals else None,
                "max": round(srt[-1], 2) if vals else None,
                "avg": round(sum(vals) / len(vals), 2) if vals else None,
                "p95": round(percentile(srt, 95), 2) if vals else None,
                "measured_count": measured,
                "missing_count": missing,
            }
            q = _quality(measured, missing, len(members))
            # 指標ごとの最悪品質をバケット品質とする
            order = {"ok": 0, "degraded": 1, "poor": 2, "no_data": 3}
            if order[q] > order[worst_quality]:
                worst_quality = q
        out_buckets.append(
            {
                "bucket_start": bstart,
                "sample_count": len(members),
                "quality": worst_quality,
                "metrics": per_field,
            }
        )

    return {
        "granularity": granularity,
        "timezone_basis": resolved_tz,
        "boundary_basis": "local_calendar" if granularity == "1d" else "utc_epoch",
        "buckets": out_buckets,
        "total_samples": len(pts),
    }
