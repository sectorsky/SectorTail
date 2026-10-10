"""[第5回追加: 改修3 / 監査 F-09 系] バケット集計 (5m / 1h / 1d) の純粋関数。

設計:
  - DB / FastAPI に依存しない純粋関数。ルーター (routers/metrics.py)、
    ダウンサンプリング (metrics_downsample.py)、エクスポート (metrics_export.py)、
    テストの全てが同一実装を共有する。
  - 欠測 (None / NaN) は 0 に置換せず集計から除外し、measured_count /
    missing_count と品質状態 (quality) を必ず返す (監査 F-03 系の方針継続)。
  - バケット境界の基準 (boundary basis) を明文化する:
      5m / 1h : UTC エポック整列 (DST の影響を受けない)。
      1d      : ユーザー指定タイムゾーンの暦日 (既定 UTC)。
                DST 発生日は 23/25 時間のバケットになり得ることを
                レスポンスの timezone_basis / boundary_basis で明示する。
  - 期間 × 粒度の組み合わせには MAX_BUCKETS の上限を設け、
    ブラウザ / DB へ無制限のデータを返さない (今回改修の最優先要件)。

OS 依存処理なし (zoneinfo + tzdata は pure Python、Windows / Ubuntu / Termux 共通)。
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
    """期間 × 粒度の組み合わせが上限を超えた場合に投げる (422 へ変換)。"""

    def __init__(self, buckets: int, max_buckets: int):
        super().__init__(f"too many buckets: {buckets} > {max_buckets}")
        self.buckets = buckets
        self.max_buckets = max_buckets


def resolve_tz(tz_name: Optional[str]):
    """IANA タイムゾーン名を解決する。不正 / 未指定は UTC へフォールバック。"""
    if not tz_name:
        return timezone.utc, "UTC"
    try:
        return ZoneInfo(tz_name), tz_name
    except Exception:  # noqa: BLE001 - 不正名は UTC 扱い (fail-safe)
        return timezone.utc, "UTC"


def bucket_floor(dt: datetime, granularity: str, tz_name: Optional[str] = "UTC") -> datetime:
    """サンプル時刻が属するバケットの開始時刻 (UTC) を返す。

    5m / 1h は UTC エポック整列。1d は指定 TZ の暦日 0 時 (UTC へ逆変換)。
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
    """期間 [since, until) を覆う連続バケットの開始時刻 (UTC) を生成する。

    1d は TZ 暦日で 1 日ずつ進めるため、DST 遷移日は 23/25 時間のバケットに
    なる (意図的: ユーザーの暦日感覚と一致させる)。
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
    """期間 × 粒度の組み合わせを検証し、バケット数を返す。

    上限超過時は TooManyBucketsError を投げる (ルーターが 422 + i18n キーへ変換)。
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
    """バケットの品質状態。欠測を 0 として集計しない代わりに品質を明示する。"""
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
    """サンプル列を粒度バケットへ集計する。

    返り値:
      {
        "granularity": str,
        "timezone_basis": str,      # 実際に使われた TZ (不正指定時は "UTC")
        "boundary_basis": str,      # "utc_epoch" (5m/1h) | "local_calendar" (1d)
        "buckets": [
          {
            "bucket_start": datetime (UTC),
            "sample_count": int,
            "quality": "ok|degraded|poor|no_data",
            "metrics": { field: {min,max,avg,p95,measured_count,missing_count} }
          }, ...
        ],
        "total_samples": int,
      }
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
