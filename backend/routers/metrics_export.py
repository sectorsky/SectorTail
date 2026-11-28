# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Server telemetry metrics export, aggregation, baseline comparison, and forecasting router.
JA: サーバーテレメトリメトリクスのエクスポート、粒度集計、ベースライン比較、容量予測ルーター。

Provides REST endpoints for streaming CSV/JSON/Excel metrics exports with audit logging,
bucket aggregation (5m, 1h, 1d), comparative baseline analysis, capacity trend forecasting,
and server change event markers.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from core.rate_limiter import limiter
from core.security import require_server_permission
from database import get_db
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from models import MinecraftServer, ServerMetric, ServerMetricEvent
from schemas import (
    AggregateResponseOut,
    BaselineCompareOut,
    BaselineWindowOut,
    ForecastOut,
    ForecastPredictionOut,
    MetricBucketMetricOut,
    MetricBucketOut,
    MetricChangeEventCreate,
    MetricEventOut,
)
from services import alert_events, audit_service, metrics_forecast
from services.app_settings_helper import get_app_setting_int
from services.export_limiter import DEFAULT_MAX_CONCURRENT, export_concurrency
from services.metrics_aggregation import (
    AGGREGATABLE_FIELDS,
    GRANULARITY_SECONDS,
    MAX_BUCKETS,
    TooManyBucketsError,
    aggregate_buckets,
    validate_range_granularity,
)
from services.metrics_baseline import (
    BASELINE_PRESETS,
    compare_windows,
    resolve_baseline_window,
)
from services.metrics_export import (
    EXPORT_METRIC_FIELDS,
    ExportTracker,
    build_export_filename,
    generate_metrics_excel,
    iter_json_rows,
    resample_raw_mean_1m,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.background import BackgroundTask

router = APIRouter()

# エクスポートの安全上限 (app_settings で変更可能)
DEFAULT_EXPORT_MAX_ROWS = 50000  # metrics_export_max_rows
DEFAULT_EXPORT_MAX_DAYS = 366  # metrics_export_max_days
DEFAULT_EXPORT_TIMEOUT_SECONDS = 55  # metrics_export_timeout_seconds
EXPORT_CHUNK_SIZE = 500  # DB からの 1 回あたり取得件数
EXPORT_RATE_LIMIT = "10/minute"
AGGREGATE_INLINE_MAX_ROWS = 200000

_EXPORT_FORMATS = ("csv", "json", "xlsx", "excel")
_AGGREGATE_METHODS = ("raw", "mean")


def _as_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _resolve_range(hours: Optional[int], start: Optional[datetime], end: Optional[datetime]):
    now = datetime.now(timezone.utc)
    since = start if start is not None else now - timedelta(hours=hours or 24)
    until = end if end is not None else now
    return _as_utc(since), _as_utc(until)


def _validate_fields(fields_param: Optional[str]) -> List[str]:
    if not fields_param:
        return list(EXPORT_METRIC_FIELDS)
    out: List[str] = []
    for f in fields_param.split(","):
        f = f.strip()
        if f and f in AGGREGATABLE_FIELDS:
            out.append(f)
    if not out:
        raise HTTPException(status_code=422, detail="i18n:metrics.invalid_fields")
    return out


def _resolve_tz(tz_name: Optional[str]):
    """
    EN: Resolve ZoneInfo from timezone string, falling back to UTC if invalid or unspecified.
    JA: タイムゾーン文字列からZoneInfoを解決し、無効または未指定時はUTCへフォールバックする。
    """
    if not tz_name:
        return None, "UTC"
    try:
        from zoneinfo import ZoneInfo

        return ZoneInfo(tz_name), tz_name
    except Exception:  # noqa: BLE001
        return None, "UTC"


# ──────────────────────────────────────────────────────────────
# EN: Streaming metrics export (CSV, JSON, Excel) with audit logging.
# JA: 監査ログ記録付きストリーミングメトリクスエクスポート（CSV、JSON、Excel）。
# ──────────────────────────────────────────────────────────────
@router.get("/{server_id}/export")
@limiter.limit(EXPORT_RATE_LIMIT)
async def export_metrics(
    request: Request,
    server_id: str,
    format: str = Query("csv"),
    hours: Optional[int] = Query(None),
    start: Optional[datetime] = Query(None),  # noqa: B008
    end: Optional[datetime] = Query(None),  # noqa: B008
    granularity: str = Query("raw"),
    agg: str = Query("raw"),
    fields: Optional[str] = Query(None),
    tz: Optional[str] = Query(None),
    lang: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),  # noqa: B008
    current_user=Depends(require_server_permission("server.metrics.export")),  # noqa: B008
):
    """
    EN: Stream exported server telemetry metrics in CSV, JSON (NDJSON), or Excel format.
    JA: サーバーテレメトリメトリクスをCSV、JSON（NDJSON）、またはExcel形式でストリーミングエクスポートする。
    """
    if format not in _EXPORT_FORMATS:
        raise HTTPException(status_code=422, detail="i18n:metrics.invalid_format")
    if granularity not in ("raw", "5m", "1h", "1d"):
        raise HTTPException(status_code=422, detail=f"i18n:metrics.invalid_granularity?value={granularity}")
    if agg not in _AGGREGATE_METHODS:
        raise HTTPException(status_code=422, detail="i18n:metrics.invalid_agg")
    since, until = _resolve_range(hours, start, end)
    if until <= since:
        raise HTTPException(status_code=422, detail="i18n:metrics.invalid_range")

    max_days = await get_app_setting_int("metrics_export_max_days", DEFAULT_EXPORT_MAX_DAYS)
    if (until - since).total_seconds() > max_days * 86400:
        raise HTTPException(status_code=422, detail=f"i18n:metrics.export_range_too_long?max={max_days}")
    max_rows = await get_app_setting_int("metrics_export_max_rows", DEFAULT_EXPORT_MAX_ROWS)
    timeout_s = await get_app_setting_int("metrics_export_timeout_seconds", DEFAULT_EXPORT_TIMEOUT_SECONDS)
    field_list = _validate_fields(fields)
    tzinfo, tz_used = _resolve_tz(tz)
    # 言語は ja 系 / それ以外 (en) の 2 系統のみ (不明指定は en フォールバック)
    lang_code = "ja_JP" if (lang or "").lower().startswith("ja") else "en_US"

    server = (await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))).scalars().first()
    if server is None:
        raise HTTPException(status_code=404, detail="i18n:api.servers.not_found")

    # 監査ログ: 要求条件を記録 (行数はストリーミング後に追記できないため
    # truncated 判定はトラッカー経由で別記録しない — 要求条件が監査対象)。
    audit_service.record(
        db,
        "metrics.export",
        actor=current_user,
        target=server.name,
        detail={
            "format": format,
            "granularity": granularity,
            "agg": agg,
            "since": since.isoformat(),
            "until": until.isoformat(),
            "fields": field_list,
            "tz": tz_used,
            "lang": lang_code,
        },
        server_id=server.id,
    )
    await db.commit()

    tracker = ExportTracker(max_rows, timeout_s).start()

    # EN: Enforce concurrent export upper limit to prevent DB/memory exhaustion under load.
    # JA: 同時エクスポート数の上限を適用し、高負荷時のDBおよびメモリ枯渇を防止する（429拒否）。
    max_concurrent = await get_app_setting_int("metrics_export_max_concurrent", DEFAULT_MAX_CONCURRENT)
    if not export_concurrency.try_acquire(max_concurrent):
        raise HTTPException(status_code=429, detail="i18n:metrics.export_busy")
    # EN: Ensure the slot is unconditionally released when streaming finishes or aborts.
    # JA: ストリーミング完了または切断時に必ずエクスポートスロットを解放する。
    release_bg = BackgroundTask(export_concurrency.release)

    async def _row_source():
        """
        EN: Async generator streaming metric rows from database in chunks with budget bounds.
        JA: 上限レコード数を強制しながらデータベースからチャンク単位でメトリクス行を取得する非同期ジェネレータ。
        """
        from database import AsyncSessionLocal

        offset = 0
        async with AsyncSessionLocal() as sdb:
            while True:
                stmt = (
                    select(ServerMetric)
                    .where(ServerMetric.server_id == server_id)
                    .where(ServerMetric.sampled_at >= since)
                    .where(ServerMetric.sampled_at <= until)
                    .order_by(ServerMetric.sampled_at)
                    .offset(offset)
                    .limit(EXPORT_CHUNK_SIZE)
                )
                rows = (await sdb.execute(stmt)).scalars().all()
                if not rows:
                    break
                for row in rows:
                    if not tracker.check(1):
                        return
                    yield row
                offset += len(rows)
                if len(rows) < EXPORT_CHUNK_SIZE:
                    break

    fmt_ext = "xlsx" if format in ("xlsx", "excel") else format
    filename = build_export_filename(server.name, lang_code, granularity, fmt_ext)

    # EN: Multi-sheet structured Excel (.xlsx) workbook export.
    # JA: 複数シート構造の Excel (.xlsx) ワークブック出力。
    if format in ("xlsx", "excel"):
        from fastapi import Response
        from models import AlertIncident, ServerMetricEvent
        from services import metrics_report

        all_rows = [r async for r in _row_source()]
        incidents = (
            (
                await db.execute(
                    select(AlertIncident)
                    .where(AlertIncident.server_id == server_id)
                    .where(AlertIncident.fired_at >= since)
                    .where(AlertIncident.fired_at <= until)
                    .order_by(AlertIncident.fired_at.desc())
                    .limit(500)
                )
            )
            .scalars()
            .all()
        )
        events = (
            (
                await db.execute(
                    select(ServerMetricEvent)
                    .where(ServerMetricEvent.server_id == server_id)
                    .where(ServerMetricEvent.occurred_at >= since)
                    .where(ServerMetricEvent.occurred_at <= until)
                    .order_by(ServerMetricEvent.occurred_at.desc())
                    .limit(500)
                )
            )
            .scalars()
            .all()
        )

        interval = max(1, await get_app_setting_int("metrics_interval_seconds", 10))
        report_kind = "daily" if (until - since).days <= 1 else "weekly"
        summary_data = metrics_report.collect_report_data(all_rows, incidents, report_kind, interval)

        excel_samples = resample_raw_mean_1m(all_rows, field_list) if agg == "mean" else all_rows
        excel_bytes = generate_metrics_excel(
            server_id=server.id,
            server_name=server.display_name or server.name,
            since=since,
            until=until,
            timezone_str=tz_used,
            samples=excel_samples,
            summary_data=summary_data,
            incidents=incidents,
            events=events,
            fields=field_list,
            lang=lang_code,
            tz=tzinfo,
        )
        return Response(
            content=excel_bytes,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
            background=release_bg,
        )

    if format == "csv":
        if granularity == "raw" and agg == "mean":
            from services.metrics_export import iter_csv_rows as _gen

            all_rows = [r async for r in _row_source()]
            resampled = resample_raw_mean_1m(all_rows, field_list)

            async def _csv_mean_stream():
                for chunk in _gen(resampled, field_list, lang_code, tzinfo, include_header=True):
                    yield chunk

            return StreamingResponse(
                _csv_mean_stream(),
                media_type="text/csv; charset=utf-8",
                headers={"Content-Disposition": f'attachment; filename="{filename}"'},
                background=release_bg,
            )

        if granularity == "raw":

            async def _csv_stream():
                from services.metrics_export import iter_csv_rows as _gen

                batch: List[Any] = []
                async for row in _row_source():
                    batch.append(row)
                    if len(batch) >= 200:
                        # ヘッダなし (ヘッダは _csv_full が先に書き出す)
                        for chunk in _gen(batch, field_list, lang_code, tzinfo, include_header=False):
                            yield chunk
                        batch = []
                if batch:
                    for chunk in _gen(batch, field_list, lang_code, tzinfo, include_header=False):
                        yield chunk

            # ヘッダ行だけ先に出す (BOM + ヘッダ)
            async def _csv_full():
                import csv as _csv_mod
                import io

                from services.metrics_export import csv_columns

                buf = io.StringIO()
                buf.write("﻿")
                w = _csv_mod.writer(buf, lineterminator="\r\n")
                w.writerow(csv_columns(lang_code, field_list))
                yield buf.getvalue()
                async for chunk in _csv_stream():
                    yield chunk

            return StreamingResponse(
                _csv_full(),
                media_type="text/csv; charset=utf-8",
                headers={"Content-Disposition": f'attachment; filename="{filename}"'},
                background=release_bg,
            )
        # 集計粒度: メモリ内でバケット化 (MAX_BUCKETS 内) してから CSV 化
        all_rows = [r async for r in _row_source()]
        result = aggregate_buckets(all_rows, field_list, granularity, tz_used, since, until)

        async def _csv_agg():
            import csv as _csv_mod
            import io

            from services.metrics_export import csv_columns as _cols

            buf = io.StringIO()
            buf.write("﻿")
            w = _csv_mod.writer(buf, lineterminator="\r\n")
            w.writerow(
                _cols(lang_code, field_list)[: 1 + len(field_list)]
                + [
                    # 集計列 (sample_count / quality)
                    "sample_count",
                    "quality",
                ]
            )
            yield buf.getvalue()
            for b in result["buckets"]:
                buf2 = io.StringIO()
                w2 = _csv_mod.writer(buf2, lineterminator="\r\n")
                mrow = [b["bucket_start"].isoformat()]
                for f in field_list:
                    m = b["metrics"].get(f, {})
                    mrow.append("" if m.get("avg") is None else m.get("avg"))
                mrow += [b["sample_count"], b["quality"]]
                w2.writerow(mrow)
                yield buf2.getvalue()

        return StreamingResponse(
            _csv_agg(),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
            background=release_bg,
        )

    # JSON (JSON Lines ストリーミング)
    async def _json_stream():
        if granularity == "raw" and agg == "mean":
            all_rows = [r async for r in _row_source()]
            resampled = resample_raw_mean_1m(all_rows, field_list)
            for chunk in iter_json_rows(resampled, field_list, tzinfo):
                yield chunk
        elif granularity == "raw":
            batch = []
            async for row in _row_source():
                batch.append(row)
                if len(batch) >= 200:
                    for chunk in iter_json_rows(batch, field_list, tzinfo):
                        yield chunk
                    batch = []
            if batch:
                for chunk in iter_json_rows(batch, field_list, tzinfo):
                    yield chunk
        else:
            all_rows = [r async for r in _row_source()]
            result = aggregate_buckets(all_rows, field_list, granularity, tz_used, since, until)
            for b in result["buckets"]:
                rec = {
                    "bucket_start": b["bucket_start"].isoformat(),
                    "sample_count": b["sample_count"],
                    "quality": b["quality"],
                    "metrics": b["metrics"],
                }
                yield json.dumps(rec, ensure_ascii=False) + "\n"

    return StreamingResponse(
        _json_stream(),
        media_type="application/x-ndjson; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        background=release_bg,
    )


# ──────────────────────────────────────────────────────────────
# EN: Metric granularity aggregation endpoint (5m, 1h, 1d).
# JA: 粒度別メトリクス集約エンドポイント（5分、1時間、1日）。
# ──────────────────────────────────────────────────────────────
async def _aggregate_large_window(
    db: AsyncSession,
    server_id: str,
    field_list: List[str],
    granularity: str,
    tz_used: str,
    since: datetime,
    until: datetime,
) -> Dict[str, Any]:
    """
    EN: Aggregate windows exceeding the inline raw-row threshold using rollups and chunked column streaming.
    JA: 生行しきい値を超える集計期間をロールアップおよびチャンク分割カラム集計で欠落なく処理する。
    """
    from models import MetricRollup
    from services.metrics_aggregation import _to_float, bucket_floor, bucket_range, resolve_tz

    _, resolved_tz = resolve_tz(tz_used)
    starts = bucket_range(since, until, granularity, resolved_tz)
    epoch_to_idx = {int(b.timestamp()): idx for idx, b in enumerate(starts)}

    # EN: Pre-computed rollups align to UTC calendar days for 1d; restrict 1d rollup reuse to UTC requests.
    # JA: 1d ロールアップは UTC 境界で計算されるため、1d の再利用は UTC 要求時のみに限定する。
    rollup_buckets: Dict[int, MetricRollup] = {}
    if granularity in ("5m", "1h") or resolved_tz == "UTC":
        r_since = bucket_floor(since, granularity, resolved_tz)
        rollups = (
            await db.execute(
                select(MetricRollup)
                .where(MetricRollup.server_id == server_id)
                .where(MetricRollup.granularity == granularity)
                .where(MetricRollup.bucket_start >= r_since)
                .where(MetricRollup.bucket_start <= until)
            )
        ).scalars().all()
        for r in rollups:
            bs = _as_utc(r.bucket_start)
            if bs is not None:
                rollup_buckets[int(bs.timestamp())] = r

    n_buckets = len(starts)
    uncovered = [idx for idx, b in enumerate(starts) if int(b.timestamp()) not in rollup_buckets]

    acc: Dict[int, Dict[str, Any]] = {}
    if uncovered:
        for idx in uncovered:
            acc[idx] = {
                "samples": 0,
                "fields": {
                    f: {"min": None, "max": None, "sum": 0.0, "measured": 0}
                    for f in field_list
                },
            }
        min_start = starts[uncovered[0]]
        col_stmt = (
            select(ServerMetric.sampled_at, *[getattr(ServerMetric, f) for f in field_list])
            .where(ServerMetric.server_id == server_id)
            .where(ServerMetric.sampled_at >= max(since, min_start))
            .where(ServerMetric.sampled_at <= until)
            .execution_options(yield_per=10000)
        )
        stream_res = await db.stream(col_stmt)
        async for row in stream_res:
            sampled_at = row[0]
            if not isinstance(sampled_at, datetime):
                continue
            b = bucket_floor(sampled_at, granularity, resolved_tz)
            idx = epoch_to_idx.get(int(b.timestamp()))
            if idx is None or idx not in acc:
                continue
            entry = acc[idx]
            entry["samples"] += 1
            f_map = entry["fields"]
            for fi, fname in enumerate(field_list):
                fv = _to_float(row[fi + 1])
                if fv is None:
                    continue
                st = f_map[fname]
                st["measured"] += 1
                st["sum"] += fv
                st["min"] = fv if st["min"] is None or fv < st["min"] else st["min"]
                st["max"] = fv if st["max"] is None or fv > st["max"] else st["max"]

    order = {"ok": 0, "degraded": 1, "poor": 2, "no_data": 3}
    out_buckets: List[Dict[str, Any]] = []
    for idx in range(n_buckets):
        bstart = starts[idx]
        b_epoch = int(bstart.timestamp())
        rollup = rollup_buckets.get(b_epoch)
        if rollup is not None:
            try:
                parsed = json.loads(rollup.metrics_json or "{}")
            except Exception:  # noqa: BLE001
                parsed = {}
            sc = int(rollup.sample_count or 0)
            per_field: Dict[str, Dict[str, Any]] = {}
            for f in field_list:
                raw_m = parsed.get(f) or {}
                per_field[f] = {
                    "min": raw_m.get("min"),
                    "max": raw_m.get("max"),
                    "avg": raw_m.get("avg"),
                    "p95": raw_m.get("p95"),
                    "measured_count": int(raw_m.get("measured_count", 0)),
                    "missing_count": int(raw_m.get("missing_count", sc)),
                }
            out_buckets.append(
                {
                    "bucket_start": bstart,
                    "sample_count": sc,
                    "quality": rollup.quality or ("ok" if sc > 0 else "no_data"),
                    "metrics": per_field,
                }
            )
            continue

        entry = acc.get(idx)
        sc = int(entry["samples"]) if entry else 0
        per_field = {}
        worst_q = "ok" if sc > 0 else "no_data"
        for f in field_list:
            st = entry["fields"][f] if entry else {"min": None, "max": None, "sum": 0.0, "measured": 0}
            measured = int(st["measured"])
            missing = max(0, sc - measured)
            per_field[f] = {
                "min": round(st["min"], 2) if st["min"] is not None else None,
                "max": round(st["max"], 2) if st["max"] is not None else None,
                "avg": round(st["sum"] / measured, 2) if measured > 0 else None,
                "p95": None,
                "measured_count": measured,
                "missing_count": missing,
            }
            if sc == 0:
                q = "no_data"
            elif missing == 0:
                q = "ok"
            elif missing / sc < 0.5:
                q = "degraded"
            else:
                q = "poor"
            if order[q] > order[worst_q]:
                worst_q = q
        out_buckets.append(
            {
                "bucket_start": bstart,
                "sample_count": sc,
                "quality": worst_q,
                "metrics": per_field,
            }
        )

    return {
        "granularity": granularity,
        "timezone_basis": resolved_tz,
        "boundary_basis": "local_calendar" if granularity == "1d" else "utc_epoch",
        "buckets": out_buckets,
    }


@router.get("/{server_id}/aggregate", response_model=AggregateResponseOut)
async def get_aggregate(
    server_id: str,
    granularity: str = Query("1h"),
    hours: Optional[int] = Query(None),
    start: Optional[datetime] = Query(None),  # noqa: B008
    end: Optional[datetime] = Query(None),  # noqa: B008
    fields: Optional[str] = Query(None),
    tz: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),  # noqa: B008
    current_user=Depends(require_server_permission("server.metrics.read")),  # noqa: B008
):
    """
    EN: Aggregate server metrics into time buckets (5m, 1h, 1d) with statistical summaries.
    JA: サーバーメトリクスを指定粒度（5分、1時間、1日）の時間バケットに集約し統計値を返す。
    """
    from sqlalchemy import func

    if granularity not in GRANULARITY_SECONDS:
        raise HTTPException(status_code=422, detail=f"i18n:metrics.invalid_granularity?value={granularity}")
    since, until = _resolve_range(hours, start, end)
    if until <= since:
        raise HTTPException(status_code=422, detail="i18n:metrics.invalid_range")
    try:
        validate_range_granularity(since, until, granularity)
    except TooManyBucketsError as exc:
        raise HTTPException(
            status_code=422,
            detail=f"i18n:metrics.too_many_buckets?buckets={exc.buckets}&max={exc.max_buckets}",
        ) from None
    field_list = _validate_fields(fields)
    _, tz_used = _resolve_tz(tz)

    total_raw = int(
        (
            await db.execute(
                select(func.count(ServerMetric.id))
                .where(ServerMetric.server_id == server_id)
                .where(ServerMetric.sampled_at >= since)
                .where(ServerMetric.sampled_at <= until)
            )
        ).scalar_one()
        or 0
    )

    if total_raw <= AGGREGATE_INLINE_MAX_ROWS:
        rows = (
            (
                await db.execute(
                    select(ServerMetric)
                    .where(ServerMetric.server_id == server_id)
                    .where(ServerMetric.sampled_at >= since)
                    .where(ServerMetric.sampled_at <= until)
                    .order_by(ServerMetric.sampled_at)
                )
            )
            .scalars()
            .all()
        )
        result = aggregate_buckets(rows, field_list, granularity, tz_used, since, until)
    else:
        result = await _aggregate_large_window(db, server_id, field_list, granularity, tz_used, since, until)
    buckets = [
        MetricBucketOut(
            bucket_start=b["bucket_start"],
            sample_count=b["sample_count"],
            quality=b["quality"],
            metrics={f: MetricBucketMetricOut(**b["metrics"][f]) for f in field_list},
        )
        for b in result["buckets"]
    ]
    return AggregateResponseOut(
        server_id=server_id,
        granularity=result["granularity"],
        timezone_basis=result["timezone_basis"],
        boundary_basis=result["boundary_basis"],
        since=since,
        until=until,
        max_buckets=MAX_BUCKETS,
        buckets=buckets,
    )


# ──────────────────────────────────────────────────────────────
# EN: Baseline comparison (prev day, prev week, prev month, event).
# JA: 比較用ベースライン（前日、前週、前月、イベント前後）。
# ──────────────────────────────────────────────────────────────
@router.get("/{server_id}/baseline", response_model=BaselineCompareOut)
async def get_baseline(
    server_id: str,
    baseline: str = Query("prev_day"),
    metric: str = Query("cpu_percent"),
    hours: Optional[int] = Query(None),
    start: Optional[datetime] = Query(None),  # noqa: B008
    end: Optional[datetime] = Query(None),  # noqa: B008
    event_id: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),  # noqa: B008
    current_user=Depends(require_server_permission("server.metrics.read")),  # noqa: B008
):
    """
    EN: Compare current metrics window against a historical baseline (prev_day, prev_week, event).
    JA: 現在のメトリクス期間を過去のベースライン（前日、前週、イベント前後）と比較する。
    """
    if baseline not in tuple(BASELINE_PRESETS.keys()) + ("event",):
        raise HTTPException(status_code=422, detail=f"i18n:metrics.invalid_baseline?value={baseline}")
    if metric not in AGGREGATABLE_FIELDS:
        raise HTTPException(status_code=422, detail=f"i18n:metrics.invalid_compare_metric?value={metric}")
    since, until = _resolve_range(hours, start, end)
    if until <= since:
        raise HTTPException(status_code=422, detail="i18n:metrics.invalid_range")

    event_at: Optional[datetime] = None
    if baseline == "event":
        if not event_id:
            raise HTTPException(status_code=422, detail="i18n:metrics.baseline_event_required")
        ev = (
            (
                await db.execute(
                    select(ServerMetricEvent)
                    .where(ServerMetricEvent.id == event_id)
                    .where(ServerMetricEvent.server_id == server_id)
                )
            )
            .scalars()
            .first()
        )
        if ev is None:
            raise HTTPException(status_code=404, detail="i18n:metrics.baseline_event_not_found")
        event_at = _as_utc(ev.occurred_at)
        # イベント前後比較: 現在窓をイベント直後の同長窓へ再設定する
        length = until - since
        until = event_at + length
        since = event_at

    b_since, b_until, err = resolve_baseline_window(baseline, since, until, event_at)
    if err:
        raise HTTPException(status_code=422, detail=f"i18n:metrics.baseline_error?reason={err}")

    async def _fetch(s0, e0):
        return (
            (
                await db.execute(
                    select(ServerMetric)
                    .where(ServerMetric.server_id == server_id)
                    .where(ServerMetric.sampled_at >= s0)
                    .where(ServerMetric.sampled_at <= e0)
                    .order_by(ServerMetric.sampled_at)
                    .limit(100000)
                )
            )
            .scalars()
            .all()
        )

    current_rows = await _fetch(since, until)
    baseline_rows = await _fetch(b_since, b_until)

    interval = max(1, await get_app_setting_int("metrics_interval_seconds", 10))
    result = compare_windows(current_rows, baseline_rows, metric, interval)

    def _w(v: Dict[str, Any]) -> BaselineWindowOut:
        return BaselineWindowOut(**v)

    return BaselineCompareOut(
        server_id=server_id,
        metric=metric,
        baseline=baseline,
        status=result["status"],
        coverage=result["coverage"],
        diff=result["diff"],
        pct_change=result["pct_change"],
        current=_w(result["current"]),
        baseline_window=_w(result["baseline"]),
        since=since,
        until=until,
        baseline_since=b_since,
        baseline_until=b_until,
    )


# ──────────────────────────────────────────────────────────────
# EN: Capacity forecasting endpoint (disk, memory, player trends).
# JA: 容量予測エンドポイント（ディスク、メモリ、プレイヤー傾向）。
# ──────────────────────────────────────────────────────────────
@router.get("/{server_id}/forecast", response_model=ForecastOut)
async def get_forecast(
    server_id: str,
    metric: str = Query("disk_free_mb"),
    days: int = Query(30, ge=1, le=90),
    history_days: int = Query(30, ge=1, le=366),
    threshold: Optional[float] = Query(None),
    db: AsyncSession = Depends(get_db),  # noqa: B008
    current_user=Depends(require_server_permission("server.metrics.read")),  # noqa: B008
):
    """
    EN: Calculate linear capacity usage trend forecast and projected threshold dates.
    JA: 線形回帰に基づいて容量使用傾向の予測および閾値到達予測日を算出する。
    """
    if metric not in metrics_forecast.SUPPORTED_FORECAST_METRICS:
        raise HTTPException(status_code=422, detail=f"i18n:metrics.invalid_forecast_metric?value={metric}")
    now = datetime.now(timezone.utc)
    since = now - timedelta(days=history_days)
    rows = (
        (
            await db.execute(
                select(ServerMetric)
                .where(ServerMetric.server_id == server_id)
                .where(ServerMetric.sampled_at >= since)
                .where(ServerMetric.sampled_at <= now)
                .order_by(ServerMetric.sampled_at)
                .limit(200000)
            )
        )
        .scalars()
        .all()
    )

    result = metrics_forecast.forecast_trend(rows, metric, days, now=now)
    pred = result.get("prediction")
    days_to_th: Optional[float] = None
    th_status: Optional[str] = None
    th_reason: Optional[str] = None
    if threshold is not None:
        th_res = metrics_forecast.days_until_threshold(rows, metric, float(threshold), now=now)
        days_to_th = th_res.get("days")
        th_status = th_res.get("status")
        th_reason = th_res.get("reason")
    return ForecastOut(
        server_id=server_id,
        metric=metric,
        status=result.get("status", "insufficient_data"),
        reason=result.get("reason"),
        method=result.get("method"),
        window_days=result.get("window_days"),
        points=result.get("points", 0),
        slope_per_day=result.get("slope_per_day"),
        r2=result.get("r2"),
        rmse=result.get("rmse"),
        seasonality_eta2=result.get("seasonality_eta2"),
        horizon_days=result.get("horizon_days", days),
        prediction=ForecastPredictionOut(**pred) if pred else None,
        threshold=threshold,
        days_until_threshold=days_to_th,
        threshold_status=th_status,
        threshold_reason=th_reason,
    )


# ──────────────────────────────────────────────────────────────
# EN: Manual registration of server change event markers.
# JA: サーバー変更イベントマーカーの手動登録。
# ──────────────────────────────────────────────────────────────
@router.post("/{server_id}/events", response_model=MetricEventOut, status_code=201)
async def create_change_event(
    server_id: str,
    payload: MetricChangeEventCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),  # noqa: B008
    current_user=Depends(require_server_permission("server.metrics.write")),  # noqa: B008
):
    """
    EN: Manually record a significant server change event marker (version, mod, config, backup).
    JA: サーバーの重大な変更イベント（バージョン更新、Mod追加、設定変更、バックアップ等）を手動登録する。
    """
    server = (await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))).scalars().first()
    if server is None:
        raise HTTPException(status_code=404, detail="i18n:api.servers.not_found")

    if payload.event_type not in alert_events.CHANGE_EVENT_TYPES:
        raise HTTPException(
            status_code=422,
            detail=f"i18n:metrics.invalid_event_type?value={payload.event_type}",
        )
    occurred_at = _as_utc(payload.occurred_at) or datetime.now(timezone.utc)
    actor = current_user.username
    await alert_events.emit_event(
        payload.event_type,
        server_id=server_id,
        label=payload.label,
        detail=payload.detail,
        occurred_at=occurred_at,
        created_by=actor,
        source="manual",
    )
    # emit_event は独立セッションで保存するため、直後に取得して返す
    row = (
        (
            await db.execute(
                select(ServerMetricEvent)
                .where(ServerMetricEvent.server_id == server_id)
                .where(ServerMetricEvent.event_type == payload.event_type)
                .where(ServerMetricEvent.occurred_at == occurred_at)
                .order_by(ServerMetricEvent.occurred_at.desc())
                .limit(1)
            )
        )
        .scalars()
        .first()
    )
    # 作成者・作成元を監査可能にするため UPDATE (emit は自動記録用既定値で作る)
    if row is not None:
        row.created_by = actor
        row.source = "manual"
        await db.commit()
        await db.refresh(row)
    audit_service.record(
        db,
        "metrics_event.create",
        actor=current_user,
        target=server.name,
        detail={"event_type": payload.event_type, "occurred_at": occurred_at.isoformat()},
        ip_address=request.client.host if request.client else "",
        server_id=server.id,
    )
    await db.commit()
    if row is None:
        # 一意制約で重複扱いされた場合は既存行を返す (冪等)
        row = (
            (
                await db.execute(
                    select(ServerMetricEvent)
                    .where(ServerMetricEvent.server_id == server_id)
                    .where(ServerMetricEvent.event_type == payload.event_type)
                    .where(ServerMetricEvent.occurred_at == occurred_at)
                    .limit(1)
                )
            )
            .scalars()
            .first()
        )
    if row is None:
        raise HTTPException(status_code=500, detail="i18n:common.internal_error")
    from services.alert_events import serialize_event

    data = serialize_event(row)
    return MetricEventOut(**data)


@router.delete("/{server_id}/events/{event_id}")
async def delete_change_event(
    server_id: str,
    event_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),  # noqa: B008
    current_user=Depends(require_server_permission("server.metrics.write")),  # noqa: B008
):
    """
    EN: Delete a manually registered server change event marker with server boundary validation and audit logging.
    JA: サーバースコープ検証と監査ログ記録を伴って手動登録された変更イベントマーカーを削除する。
    """
    if not event_id or event_id.startswith("audit-"):
        raise HTTPException(status_code=404, detail="i18n:metrics.baseline_event_not_found")
    row = (
        (
            await db.execute(
                select(ServerMetricEvent)
                .where(ServerMetricEvent.id == event_id)
                .where(ServerMetricEvent.server_id == server_id)
            )
        )
        .scalars()
        .first()
    )
    if row is None:
        raise HTTPException(status_code=404, detail="i18n:metrics.baseline_event_not_found")
    event_type = row.event_type
    label = row.label
    await db.delete(row)
    audit_service.record(
        db,
        "metrics_event.delete",
        actor=current_user,
        target=event_id,
        detail={"event_type": event_type, "label": label},
        ip_address=request.client.host if request.client else "",
        server_id=server_id,
    )
    await db.commit()
    return {"deleted": True, "id": event_id}
