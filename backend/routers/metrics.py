# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Minecraft server metrics and telemetry analytics router.
JA: Minecraftサーバーのメトリクスおよびテレメトリ分析ルーター。

Provides REST endpoints for time-series telemetry data querying, summary rollups,
platform and edition probe capabilities, cross-server organization overviews,
player presence analytics, correlation events, and statistical anomaly detection.
"""

from datetime import datetime, timedelta, timezone
from typing import Annotated, List, Optional

from core.dependencies import CurrentUser, DbSession
from core.security import require_permission, require_server_permission
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from models import MinecraftServer, ServerMetric, User
from schemas import (
    AnomalyBandPointOut,
    AnomalyDetectionResponseOut,
    AnomalyEventOut,
    CompareSeriesOut,
    HeatmapOut,
    MetricOut,
    MetricsCapabilitiesOut,
    MetricsCompareOut,
    MetricsEventsResponse,
    MetricsResponseOut,
    MetricsSummaryOut,
    OrgSummaryItemOut,
    OrgSummaryOut,
    PlayerAnalysisOut,
    PlayerDetailSettingsIn,
    PlayerDetailSettingsOut,
    ServerSummaryItemOut,
)
from services import (
    audit_service,
    metrics_analysis,
    metrics_anomaly,
    metrics_heatmap,
    metrics_player_analysis,
    player_presence,
)
from services.app_settings_helper import get_app_setting, get_app_setting_int
from services.metrics_aggregation import AGGREGATABLE_FIELDS, resolve_tz
from services.metrics_permissions import filter_metrics_comparable, filter_metrics_readable
from services.metrics_probe import edition_capabilities
from services.server_order_service import server_order_clauses
from sqlalchemy import extract, func, select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()

# 入力検証の閾値。最大期間は 366 日、1 応答の最大件数は 10,000 件。
MAX_HOURS = 24 * 366
MAX_LIMIT = 10000
DEFAULT_LIMIT = 2000
# サポートする基本データ粒度 (raw)。
SUPPORTED_GRANULARITIES = ("raw",)
# EN: Maximum sample budget loaded for summary aggregation; sets truncated=True when exceeded.
# JA: サマリー集計に読み込む最大サンプル数。超過時は truncated=True を返す。
SUMMARY_MAX_SAMPLES = 100000


def validate_metrics_query(
    hours: Optional[int],
    start: Optional[datetime],
    end: Optional[datetime],
    granularity: str,
    limit: int,
    offset: int,
) -> None:
    """
    EN: Validate query parameters for metrics endpoint and raise HTTP 422 with i18n keys on violation.
    JA: メトリクス照会エンドポイントのクエリパラメータを検証し、違反時はHTTP 422とi18nキーを送出する。
    """
    if granularity not in SUPPORTED_GRANULARITIES:
        raise HTTPException(
            status_code=422,
            detail=f"i18n:metrics.invalid_granularity?value={granularity}",
        )
    if hours is not None and (hours < 1 or hours > MAX_HOURS):
        raise HTTPException(
            status_code=422,
            detail=f"i18n:metrics.invalid_hours?min=1&max={MAX_HOURS}",
        )
    if limit < 1 or limit > MAX_LIMIT:
        raise HTTPException(
            status_code=422,
            detail=f"i18n:metrics.invalid_limit?min=1&max={MAX_LIMIT}",
        )
    if offset < 0:
        raise HTTPException(status_code=422, detail="i18n:metrics.invalid_offset")
    if start is not None and end is not None and end < start:
        raise HTTPException(status_code=422, detail="i18n:metrics.invalid_range")


def validate_summary_query(
    hours: Optional[int],
    start: Optional[datetime],
    end: Optional[datetime],
) -> None:
    """
    EN: Validate time window parameters for summary and analytics endpoints.
    JA: サマリーおよび分析エンドポイントの時間枠パラメータを検証する。
    """
    validate_metrics_query(hours, start, end, "raw", 1, 0)


# EN: Custom time range validation (shared across summary, heatmap, compare).
# JA: カスタム期間の境界検証（サマリー、ヒートマップ、比較で共有）。
MAX_RANGE_DAYS = 366
MAX_FUTURE_SKEW_SECONDS = 300


def validate_custom_range(since: datetime, until: datetime) -> None:
    """
    EN: Validate custom start/end time boundaries and reject future, empty, or oversized spans.
    JA: カスタム開始・終了日時の境界を検証し、未来時刻、空期間、または許容超過期間を拒否する。
    """
    now = datetime.now(timezone.utc)
    if until <= since:
        raise HTTPException(status_code=422, detail="i18n:metrics.invalid_range")
    if (until - since).total_seconds() > MAX_RANGE_DAYS * 86400:
        raise HTTPException(
            status_code=422,
            detail=f"i18n:metrics.range_too_long?max={MAX_RANGE_DAYS}",
        )
    if (since - now).total_seconds() > MAX_FUTURE_SKEW_SECONDS:
        raise HTTPException(status_code=422, detail="i18n:metrics.future_range")


def _as_utc(dt: Optional[datetime]) -> Optional[datetime]:
    """
    EN: Normalize naive datetime (e.g., from SQLite) to explicit UTC timezone.
    JA: SQLite等から返されるnaiveなdatetimeを明示的なUTCタイムゾーン付きオブジェクトに正規化する。
    """
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _resolve_range(
    hours: Optional[int],
    start: Optional[datetime],
    end: Optional[datetime],
):
    now = datetime.now(timezone.utc)
    since = start if start is not None else now - timedelta(hours=hours or 24)
    until = end if end is not None else now
    return _as_utc(since), _as_utc(until)


async def _fetch_samples(
    db: AsyncSession,
    server_id: str,
    since: datetime,
    until: datetime,
    limit: int,
    offset: int = 0,
) -> list:
    stmt = (
        select(ServerMetric)
        .where(ServerMetric.server_id == server_id)
        .where(ServerMetric.sampled_at >= since)
        .where(ServerMetric.sampled_at <= until)
        .order_by(ServerMetric.sampled_at)
        .offset(offset)
        .limit(limit + 1)
    )
    rows = (await db.execute(stmt)).scalars().all()
    return rows


# ──────────────────────────────────────────────────────────────
# 全サーバー最新状態サマリー
#   /{server_id} より先に宣言し、パス競合を回避する。
# ──────────────────────────────────────────────────────────────
@router.get("/summary", response_model=List[ServerSummaryItemOut])
async def get_all_server_summaries(
    *,
    db: DbSession,
    current_user: CurrentUser,
):
    from services import permission_service as perms
    from services.minecraft import MinecraftManager

    allowed = await perms.allowed_server_ids(db, current_user)
    servers = (await db.execute(select(MinecraftServer).order_by(*server_order_clauses()))).scalars().all()

    interval = max(1, await get_app_setting_int("metrics_interval_seconds", 10))
    cpu_th = await get_app_setting_int("metrics_threshold_cpu_percent", 90)
    mem_th = await get_app_setting_int("metrics_threshold_memory_mb", 0)  # 0=無効
    tps_th = int(await get_app_setting("metrics_threshold_tps") or 18)
    mspt_th = int(await get_app_setting("metrics_threshold_mspt") or 50)

    is_admin = getattr(current_user, "role", "user") == "admin"
    now = datetime.now(timezone.utc)
    stale_after = max(3 * interval, 60)

    out: List[ServerSummaryItemOut] = []
    for s in servers:
        # スコープ外のサーバーはレスポンス自体に含めない (二重防御)。
        if not perms.server_scope_allows(allowed, s.id):
            continue
        # メトリクス閲覧権限 (server.metrics.read) を持たないサーバーも返さない。
        if not is_admin:
            ok = await perms.user_has_server_permission(db, current_user, "server.metrics.read", s.id)
            if not ok:
                continue

        latest = (
            (
                await db.execute(
                    select(ServerMetric)
                    .where(ServerMetric.server_id == s.id)
                    .order_by(ServerMetric.sampled_at.desc())
                    .limit(1)
                )
            )
            .scalars()
            .first()
        )

        proc = MinecraftManager.get(s.id)
        live_status = proc.status if proc is not None else s.status

        alerts: List[str] = []
        data_missing = False
        missing_reason: Optional[str] = None
        last_sampled: Optional[datetime] = None
        if latest is None:
            data_missing = True
            missing_reason = "never_collected"
        else:
            last_sampled = _as_utc(latest.sampled_at)
            if last_sampled is not None and (now - last_sampled).total_seconds() > stale_after:
                data_missing = True
                missing_reason = "stale"
            elif latest.collection_status != "ok":
                data_missing = True
                missing_reason = "degraded"
            if latest.cpu_percent is not None and latest.cpu_percent >= cpu_th:
                alerts.append("cpu")
            if mem_th > 0 and latest.memory_mb is not None and latest.memory_mb >= mem_th:
                alerts.append("memory")
            if latest.tps is not None and latest.tps < tps_th:
                alerts.append("tps")
            if latest.mspt is not None and latest.mspt > mspt_th:
                alerts.append("mspt")

        out.append(
            ServerSummaryItemOut(
                server_id=s.id,
                name=s.name,
                display_name=s.display_name or "",
                server_type=s.server_type or "vanilla",
                status=live_status or "unknown",
                latest=MetricOut.model_validate(latest) if latest is not None else None,
                threshold_alerts=alerts,
                data_missing=data_missing,
                data_missing_reason=missing_reason,
                last_sampled_at=last_sampled,
            )
        )
    return out


# ──────────────────────────────────────────────────────────────
# EN: Organization-wide metrics summary scoped by permission.
# JA: 権限スコープに基づく組織横断メトリクスサマリー。
# ──────────────────────────────────────────────────────────────
@router.get("/organization/summary", response_model=OrgSummaryOut)
async def get_organization_summary(
    *,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("menu.metrics.read"))],
):
    """
    EN: Return cross-server metrics summary across all servers permitted for current user.
    JA: 現在のユーザーに権限があるサーバーのみを対象にした組織横断メトリクス集計を返す。
    """
    servers = (await db.execute(select(MinecraftServer).order_by(*server_order_clauses()))).scalars().all()
    server_ids = [s.id for s in servers]
    readable_ids = await filter_metrics_readable(db, current_user, server_ids)
    readable_set = set(readable_ids)

    now = datetime.now(timezone.utc)
    items: List[OrgSummaryItemOut] = []
    total_players = 0
    running_count = 0
    total_mem = 0.0
    cpu_vals: List[float] = []

    for s in servers:
        if s.id not in readable_set:
            continue

        latest = (
            (
                await db.execute(
                    select(ServerMetric)
                    .where(ServerMetric.server_id == s.id)
                    .order_by(ServerMetric.sampled_at.desc())
                    .limit(1)
                )
            )
            .scalars()
            .first()
        )

        is_running = bool(latest and latest.server_state == "running")
        if is_running:
            running_count += 1

        players = latest.player_count if latest else None
        if players is not None:
            total_players += players

        cpu = latest.cpu_percent if latest else None
        if cpu is not None:
            cpu_vals.append(cpu)

        mem = latest.memory_mb if latest else None
        if mem is not None:
            total_mem += mem

        items.append(
            OrgSummaryItemOut(
                server_id=s.id,
                name=s.name,
                display_name=s.display_name or "",
                running=is_running,
                player_count=players,
                cpu_percent=cpu,
                memory_mb=mem,
                tps=latest.tps if latest else None,
                last_sampled_at=latest.sampled_at.isoformat() if latest and latest.sampled_at else None,
            )
        )

    server_count = len(items)
    uptime_pct = round((running_count / server_count * 100.0), 1) if server_count > 0 else 0.0
    avg_cpu = round(sum(cpu_vals) / len(cpu_vals), 1) if cpu_vals else None
    tot_cpu = round(sum(cpu_vals), 1) if cpu_vals else None

    return OrgSummaryOut(
        generated_at=now.isoformat(),
        server_count=server_count,
        running_count=running_count,
        overall_uptime_percent=uptime_pct,
        total_online_players=total_players,
        total_concurrent_players=total_players,
        total_memory_mb=round(total_mem, 1),
        avg_cpu_percent=avg_cpu,
        total_cpu_percent=tot_cpu,
        window_hours=24,
        excluded_servers=len(servers) - server_count,
        servers=items,
    )


# ──────────────────────────────────────────────────────────────
# 計測能力情報 (プラットフォーム共通)
# ──────────────────────────────────────────────────────────────
@router.get("/capabilities/platform", response_model=MetricsCapabilitiesOut)
async def get_platform_capabilities(*, current_user: CurrentUser):
    caps = edition_capabilities("vanilla")
    return MetricsCapabilitiesOut(
        server_id=None,
        platform=str(caps["platform"]),
        edition="",
        metrics=caps["metrics"],
        integrations=caps.get("integrations", {}),
    )


# ──────────────────────────────────────────────────────────────
# 期間集計サマリー + 稼働率
# ──────────────────────────────────────────────────────────────
@router.get("/{server_id}/summary", response_model=MetricsSummaryOut)
async def get_metrics_summary(
    *,
    server_id: str,
    hours: Annotated[Optional[int], Query()] = None,
    start: Annotated[Optional[datetime], Query()] = None,
    end: Annotated[Optional[datetime], Query()] = None,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.metrics.read"))],
):
    validate_summary_query(hours, start, end)
    since, until = _resolve_range(hours, start, end)

    interval = max(1, await get_app_setting_int("metrics_interval_seconds", 10))

    # EN: Compute avg/min/max/count directly in SQL via database-agnostic SQLAlchemy functions to avoid
    #     materializing up to 100k ORM rows in application memory.
    # JA: 大量行のメモリ展開を避けるため SQLite と他 DB 共通の SQLAlchemy 抽象集約関数で DB 側集計を実行する。
    col_of = {f: getattr(ServerMetric, f) for f in metrics_analysis.AGGREGATED_FIELDS}
    agg_stmt = (
        select(
            func.count(ServerMetric.id),
            *[
                fn(col)
                for f in metrics_analysis.AGGREGATED_FIELDS
                for fn, col in (
                    (func.avg, col_of[f]),
                    (func.min, col_of[f]),
                    (func.max, col_of[f]),
                    (func.count, col_of[f]),
                )
            ],
        )
        .where(ServerMetric.server_id == server_id)
        .where(ServerMetric.sampled_at >= since)
        .where(ServerMetric.sampled_at <= until)
    )
    agg_row = (await db.execute(agg_stmt)).one()
    total_count = int(agg_row[0] or 0)
    truncated = total_count > SUMMARY_MAX_SAMPLES

    aggregates: dict = {}
    for i, f in enumerate(metrics_analysis.AGGREGATED_FIELDS):
        base = 1 + i * 4
        avg_v, min_v, max_v, cnt = agg_row[base], agg_row[base + 1], agg_row[base + 2], agg_row[base + 3]
        measured = int(cnt or 0)
        aggregates[f] = {
            "avg": round(float(avg_v), 2) if avg_v is not None else None,
            "min": round(float(min_v), 2) if min_v is not None else None,
            "max": round(float(max_v), 2) if max_v is not None else None,
            # EN: SQL aggregates cannot portably compute p95/latest across dialects,
            #     so they are populated from in-memory samples when within SUMMARY_MAX_SAMPLES.
            # JA: SQL 集約では DB 非依存に p95 / latest を算出できないため、
            #     サンプル数が上限以内の場合のみメモリ上のサンプルから補完する。
            "p95": None,
            "latest": None,
            "measured_count": measured,
            "missing_count": max(0, total_count - measured),
        }

    # データ品質は collection_status ごとの件数を SQL の GROUP BY で集計する。
    quality = await _aggregate_data_quality(db, server_id, since, until, truncated)

    # EN: Uptime, p95, and latest use exact ordered samples within SUMMARY_MAX_SAMPLES;
    #     beyond that threshold, populate latest via limited tail query and uptime via SQL GROUP BY.
    # JA: サンプル上限以内では全行取得で p95/latest/稼働率を厳密算出し、超過時も末尾取得で latest と SQL GROUP BY 稼働率を算出する。
    samples: list = []
    uptime: dict
    if total_count <= SUMMARY_MAX_SAMPLES:
        samples = await _fetch_samples(db, server_id, since, until, SUMMARY_MAX_SAMPLES)
        uptime = metrics_analysis.compute_uptime(samples, since, until, interval)
        for f in metrics_analysis.AGGREGATED_FIELDS:
            f_agg = metrics_analysis.aggregate_field(samples, f)
            aggregates[f]["p95"] = f_agg["p95"]
            aggregates[f]["latest"] = f_agg["latest"]
    else:
        tail_stmt = (
            select(ServerMetric)
            .where(ServerMetric.server_id == server_id)
            .where(ServerMetric.sampled_at >= since)
            .where(ServerMetric.sampled_at <= until)
            .order_by(ServerMetric.sampled_at.desc())
            .limit(50)
        )
        tail_rows = list((await db.execute(tail_stmt)).scalars().all())
        tail_rows.reverse()
        for f in metrics_analysis.AGGREGATED_FIELDS:
            f_agg = metrics_analysis.aggregate_field(tail_rows, f)
            aggregates[f]["latest"] = f_agg["latest"]

        state_stmt = (
            select(ServerMetric.server_state, ServerMetric.collection_status, func.count(ServerMetric.id))
            .where(ServerMetric.server_id == server_id)
            .where(ServerMetric.sampled_at >= since)
            .where(ServerMetric.sampled_at <= until)
            .group_by(ServerMetric.server_state, ServerMetric.collection_status)
        )
        state_rows = (await db.execute(state_stmt)).all()
        buckets = {"running": 0.0, "stopped": 0.0, "error": 0.0, "unreachable": 0.0}
        step = max(1.0, float(interval))
        for s_state, c_status, cnt in state_rows:
            bucket_name = metrics_analysis.classify_state(s_state, c_status)
            buckets[bucket_name] += float(cnt or 0) * step
        window_secs = max(0.0, (until - since).total_seconds())
        observed = buckets["running"] + buckets["stopped"] + buckets["error"] + buckets["unreachable"]
        if observed > window_secs > 0:
            scale = window_secs / observed
            for k in buckets:
                buckets[k] *= scale
            observed = window_secs
        unobserved = max(0.0, window_secs - observed)
        avail = round(buckets["running"] / observed * 100.0, 2) if observed > 0 else None
        uptime = {
            "running_seconds": round(buckets["running"], 1),
            "stopped_seconds": round(buckets["stopped"], 1),
            "error_seconds": round(buckets["error"], 1),
            "unreachable_seconds": round(buckets["unreachable"], 1),
            "unobserved_seconds": round(unobserved, 1),
            "availability_percent": avail,
            "unavailable_reason": None if observed > 0 else "no_samples",
        }

    return MetricsSummaryOut(
        server_id=server_id,
        since=since,
        until=until,
        nominal_interval_seconds=interval,
        granularity="raw",
        sample_count=total_count,
        aggregates=aggregates,
        data_quality=quality,
        uptime=uptime,
    )


async def _aggregate_data_quality(
    db: AsyncSession,
    server_id: str,
    since: datetime,
    until: datetime,
    truncated: bool,
) -> dict:
    """
    EN: Compute telemetry data quality statistics via SQL GROUP BY aggregation without loading all rows.
    JA: 全行をメモリ展開せずにSQLのGROUP BY集計を用いてテレメトリデータ品質統計を算出する。
    """
    stmt = (
        select(ServerMetric.collection_status, func.count(ServerMetric.id))
        .where(ServerMetric.server_id == server_id)
        .where(ServerMetric.sampled_at >= since)
        .where(ServerMetric.sampled_at <= until)
        .group_by(ServerMetric.collection_status)
    )
    counts = {"ok": 0, "partial": 0, "failed": 0, "not_running": 0, "unreachable": 0, "other": 0}
    total = 0
    for status, n in (await db.execute(stmt)).all():
        key = status if status in counts else "other"
        counts[key] += int(n or 0)
        total += int(n or 0)

    last_stmt = (
        select(func.max(ServerMetric.sampled_at))
        .where(ServerMetric.server_id == server_id)
        .where(ServerMetric.sampled_at >= since)
        .where(ServerMetric.sampled_at <= until)
    )
    last = (await db.execute(last_stmt)).scalar()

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


async def _aggregate_heatmap_sql(
    db: AsyncSession,
    server_id: str,
    since: datetime,
    until: datetime,
    field: str,
) -> dict:
    """
    EN: Aggregate day-of-week by hour heatmap grid via SQL queries directly in the database.
    JA: 曜日×時間のヒートマップグリッドをデータベース内のSQLクエリで直接集計する。
    """
    if field not in metrics_heatmap.HEATMAP_FIELDS:
        field = "player_count"
    col = getattr(ServerMetric, field)

    dow = extract("dow", ServerMetric.sampled_at)
    hour = extract("hour", ServerMetric.sampled_at)
    cell_stmt = (
        select(
            dow,
            hour,
            func.avg(col),
            func.max(col),
            func.min(col),
            func.count(col),
        )
        .where(ServerMetric.server_id == server_id)
        .where(ServerMetric.sampled_at >= since)
        .where(ServerMetric.sampled_at <= until)
        .where(col.isnot(None))
        .group_by(dow, hour)
    )
    cells: list = []
    max_value = None
    for d, h, avg_v, max_v, min_v, cnt in (await db.execute(cell_stmt)).all():
        if cnt is None or int(cnt) == 0:
            continue
        weekday = (int(d) + 6) % 7  # dow (日=0) → weekday (月=0)
        avg = round(float(avg_v), 2)
        cells.append(
            {
                "weekday": weekday,
                "hour": int(h),
                "avg": avg,
                "max": round(float(max_v), 2),
                "min": round(float(min_v), 2),
                "count": int(cnt),
            }
        )
        if max_value is None or avg > max_value:
            max_value = avg
    cells.sort(key=lambda c: (c["weekday"], c["hour"]))

    count_stmt = (
        select(func.count(ServerMetric.id), func.count(col))
        .where(ServerMetric.server_id == server_id)
        .where(ServerMetric.sampled_at >= since)
        .where(ServerMetric.sampled_at <= until)
    )
    total, measured = (await db.execute(count_stmt)).one()
    total = int(total or 0)
    measured = int(measured or 0)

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
        "missing_count": max(0, total - measured),
    }


# ──────────────────────────────────────────────────────────────
# サーバー個別の計測能力情報
# ──────────────────────────────────────────────────────────────
@router.get("/{server_id}/capabilities", response_model=MetricsCapabilitiesOut)
async def get_server_capabilities(
    *,
    server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.metrics.read"))],
):
    server = (await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))).scalars().first()
    if server is None:
        raise HTTPException(status_code=404, detail="i18n:api.servers.not_found")
    # EN: Reflect RCON and JMX integration status in capability metadata.
    # JA: RCONおよびJMX連携の設定状態を能力メタデータへ反映する。
    from services.metrics_service import resolve_jmx_url, resolve_rcon_config

    rcon_cfg = await resolve_rcon_config(getattr(server, "directory", "") or "", server=server)
    jmx_url = await resolve_jmx_url(server_id)
    # EN: Reflect jcmd local probe capability when JMX is unconfigured (Java servers only).
    # JA: JMX未設定時のjcmdローカル計測能力を反映する（Javaサーバーのみ対象）。
    from services.metrics_probe import jcmd_local_available
    from services.minecraft import MinecraftManager

    _is_bedrock = (server.server_type or "").lower() == "bedrock"
    _proc = MinecraftManager.get(server_id)
    _java_hint = getattr(_proc, "java_path", "") if _proc else ""
    jvm_local = (not _is_bedrock) and jcmd_local_available(_java_hint)
    caps = edition_capabilities(
        server.server_type or "vanilla",
        rcon_configured=rcon_cfg is not None,
        jmx_configured=bool(jmx_url),
        jvm_local_available=jvm_local,
        jvm_local_reason=(None if jvm_local else ("edition_not_supported" if _is_bedrock else "jcmd_unavailable")),
    )
    return MetricsCapabilitiesOut(
        server_id=server_id,
        platform=str(caps["platform"]),
        edition=str(caps["edition"]),
        metrics=caps["metrics"],
        integrations=caps.get("integrations", {}),
    )


# ──────────────────────────────────────────────────────────────
# 複数サーバー比較
#   /{server_id} より先に宣言し、パス競合を回避する。
#   権限の無いサーバーは series に含めず excluded_servers で件数のみ示す。
# ──────────────────────────────────────────────────────────────
COMPARE_METRICS = ("player_count", "cpu_percent", "memory_mb", "tps", "mspt")
COMPARE_MAX_SERVERS = 8
COMPARE_PER_SERVER_LIMIT = 5000


@router.get("/compare", response_model=MetricsCompareOut)
async def compare_metrics(
    *,
    server_ids: Annotated[str, Query()] = ...,
    metric: Annotated[str, Query()] = "player_count",
    hours: Annotated[Optional[int], Query()] = None,
    start: Annotated[Optional[datetime], Query()] = None,
    end: Annotated[Optional[datetime], Query()] = None,
    normalize: Annotated[str, Query()] = "none",
    db: DbSession,
    current_user: CurrentUser,
):
    # 入力検証: 同一期間・同一粒度 (raw)・同一単位 (metric 指定) を強制する。
    validate_summary_query(hours, start, end)
    if metric not in COMPARE_METRICS:
        raise HTTPException(status_code=422, detail=f"i18n:metrics.invalid_compare_metric?value={metric}")
    if normalize not in ("none", "max", "capacity"):
        raise HTTPException(status_code=422, detail=f"i18n:metrics.invalid_normalize?value={normalize}")
    ids = [s.strip() for s in server_ids.split(",") if s.strip()]
    if not ids:
        raise HTTPException(status_code=422, detail="i18n:metrics.compare_no_servers")
    if len(ids) > COMPARE_MAX_SERVERS:
        raise HTTPException(
            status_code=422,
            detail=f"i18n:metrics.compare_too_many?max={COMPARE_MAX_SERVERS}",
        )
    since, until = _resolve_range(hours, start, end)
    validate_custom_range(since, until)

    readable, compare_granted = await filter_metrics_comparable(db, current_user, ids)
    if getattr(current_user, "role", "user") != "admin" and compare_granted == 0:
        raise HTTPException(status_code=403, detail="i18n:auth.forbidden")
    excluded = len(ids) - len(readable)
    servers = (
        (await db.execute(select(MinecraftServer).where(MinecraftServer.id.in_(readable)))).scalars().all()
        if readable
        else []
    )
    meta = {s.id: s for s in servers}
    series: List[CompareSeriesOut] = []
    for sid in readable:
        rows = await _fetch_samples(db, sid, since, until, COMPARE_PER_SERVER_LIMIT)
        rows = rows[:COMPARE_PER_SERVER_LIMIT]
        srv = meta.get(sid)
        series.append(
            CompareSeriesOut(
                server_id=sid,
                name=srv.name if srv else sid,
                display_name=(srv.display_name or "") if srv else "",
                count=len(rows),
                metrics=[MetricOut.model_validate(m) for m in rows],
            )
        )
    return MetricsCompareOut(
        metric=metric,
        normalize=normalize,
        since=since,
        until=until,
        series=series,
        excluded_servers=excluded,
    )


async def _aggregate_heatmap_tz(
    db: AsyncSession,
    server_id: str,
    since: datetime,
    until: datetime,
    field: str,
    tzinfo,
    tz_label: str,
) -> dict:
    """
    EN: Aggregate day-of-week by hour heatmap buckets in a target IANA timezone via streaming samples.
    JA: 指定された IANA タイムゾーンでサンプル時刻を変換し、曜日×時間ヒートマップをストリーミング集計する。
    """
    if field not in metrics_heatmap.HEATMAP_FIELDS:
        field = "player_count"
    col = getattr(ServerMetric, field)
    stmt = (
        select(ServerMetric.sampled_at, col)
        .where(ServerMetric.server_id == server_id)
        .where(ServerMetric.sampled_at >= since)
        .where(ServerMetric.sampled_at <= until)
        .execution_options(yield_per=10000)
    )
    buckets: dict[tuple[int, int], list[float]] = {}
    total = 0
    measured = 0
    stream_res = await db.stream(stmt)
    async for sampled_at, raw_val in stream_res:
        total += 1
        if raw_val is None or sampled_at is None:
            continue
        measured += 1
        dt_utc = sampled_at.replace(tzinfo=timezone.utc) if sampled_at.tzinfo is None else sampled_at.astimezone(timezone.utc)
        local_dt = dt_utc.astimezone(tzinfo)
        key = (local_dt.weekday(), local_dt.hour)
        val = float(raw_val)
        acc = buckets.get(key)
        if acc is None:
            buckets[key] = [val, val, val, 1.0]
        else:
            acc[0] += val
            if val > acc[1]:
                acc[1] = val
            if val < acc[2]:
                acc[2] = val
            acc[3] += 1.0

    cells: list = []
    max_value = None
    for (weekday, hour), (total_v, max_v, min_v, cnt_v) in sorted(buckets.items()):
        cnt = int(cnt_v)
        avg = round(total_v / cnt, 2)
        cells.append(
            {
                "weekday": weekday,
                "hour": hour,
                "avg": avg,
                "max": round(max_v, 2),
                "min": round(min_v, 2),
                "count": cnt,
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
        "timezone_basis": tz_label,
        "cells": cells,
        "max_value": max_value,
        "measured_count": measured,
        "missing_count": max(0, total - measured),
    }


# ──────────────────────────────────────────────────────────────
# 曜日×時間ヒートマップ (UTC バケット / IANA TZ 対応)
# ──────────────────────────────────────────────────────────────
@router.get("/{server_id}/heatmap", response_model=HeatmapOut)
async def get_metrics_heatmap(
    *,
    server_id: str,
    metric: Annotated[str, Query()] = "player_count",
    hours: Annotated[Optional[int], Query()] = None,
    start: Annotated[Optional[datetime], Query()] = None,
    end: Annotated[Optional[datetime], Query()] = None,
    tz: Annotated[Optional[str], Query()] = None,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.metrics.read"))],
):
    validate_summary_query(hours, start, end)
    since, until = _resolve_range(hours, start, end)
    validate_custom_range(since, until)
    tzinfo, tz_label = resolve_tz(tz)
    if tz_label == "UTC" or tzinfo == timezone.utc:
        # EN: Aggregate weekday-by-hour heatmap buckets in SQL via portable extract('dow')/extract('hour') expressions.
        # JA: SQLite/PostgreSQL 等へ自動変換される SQLAlchemy extract() 集約で曜日×時間ヒートマップを DB 側計算する。
        data = await _aggregate_heatmap_sql(db, server_id, since, until, metric)
    else:
        data = await _aggregate_heatmap_tz(db, server_id, since, until, metric, tzinfo, tz_label)
    return HeatmapOut(
        server_id=server_id,
        field=data["field"],
        unit=data["unit"],
        timezone_basis=data["timezone_basis"],
        since=since,
        until=until,
        cells=data["cells"],
        max_value=data["max_value"],
        measured_count=data["measured_count"],
        missing_count=data["missing_count"],
    )


# ──────────────────────────────────────────────────────────────
# プレイヤー分析
# ──────────────────────────────────────────────────────────────
@router.get("/{server_id}/player-analysis", response_model=PlayerAnalysisOut)
async def get_player_analysis(
    *,
    server_id: str,
    hours: Annotated[Optional[int], Query()] = None,
    start: Annotated[Optional[datetime], Query()] = None,
    end: Annotated[Optional[datetime], Query()] = None,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.metrics.read"))],
):
    validate_summary_query(hours, start, end)
    since, until = _resolve_range(hours, start, end)
    validate_custom_range(since, until)
    rows = await _fetch_samples(db, server_id, since, until, SUMMARY_MAX_SAMPLES)
    interval = max(1, await get_app_setting_int("metrics_interval_seconds", 10))
    data = metrics_player_analysis.compute_player_analysis(rows, interval)
    detail_data = await metrics_player_analysis.compute_player_detail_analytics(db, server_id, since, until, interval)
    return PlayerAnalysisOut(
        server_id=server_id,
        since=since,
        until=until,
        **data,
        **detail_data,
    )


# ──────────────────────────────────────────────────────────────
# EN: Player presence detail analytics settings and salt management.
# JA: プレイヤー詳細分析設定およびソルト管理API。
# ──────────────────────────────────────────────────────────────
@router.get("/{server_id}/player-analysis/settings", response_model=PlayerDetailSettingsOut)
async def get_player_analysis_settings(
    *,
    server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.metrics.read"))],
):
    """
    EN: Return current status and retention settings for hashed player presence analytics.
    JA: ハッシュ化プレイヤー詳細分析の有効状態および保持設定を取得する。
    """
    enabled = await player_presence.is_detail_enabled(db, server_id)
    server = (await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))).scalar_one_or_none()
    default_days = await get_app_setting_int("metrics_retention_days_default", 30)
    retention_days = (
        server.metrics_retention_days if (server and server.metrics_retention_days is not None) else default_days
    )
    salt_rotated_at = await player_presence.get_salt_rotated_at(db, server_id)
    return PlayerDetailSettingsOut(
        enabled=enabled,
        retention_days=retention_days,
        salt_rotated_at=salt_rotated_at,
    )


@router.post("/{server_id}/player-analysis/settings", response_model=PlayerDetailSettingsOut)
async def update_player_analysis_settings(
    *,
    server_id: str,
    payload: PlayerDetailSettingsIn,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.metrics.write"))],
):
    """
    EN: Update enable status and retention policy for hashed player analytics (admin audit required).
    JA: ハッシュ化プレイヤー詳細分析の有効・無効および保持期間を更新する（管理者権限・監査必須）。
    """
    await player_presence.set_detail_enabled(db, server_id, payload.enabled)
    await audit_service.log_action(
        db=db,
        user=current_user,
        action="metrics.player_detail_settings.update",
        target=f"server:{server_id}",
        details={"enabled": payload.enabled},
        request=request,
    )
    server = (await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))).scalar_one_or_none()
    default_days = await get_app_setting_int("metrics_retention_days_default", 30)
    retention_days = (
        server.metrics_retention_days if (server and server.metrics_retention_days is not None) else default_days
    )
    salt_rotated_at = await player_presence.get_salt_rotated_at(db, server_id)
    return PlayerDetailSettingsOut(
        enabled=payload.enabled,
        retention_days=retention_days,
        salt_rotated_at=salt_rotated_at,
    )


@router.post("/{server_id}/player-analysis/rotate-salt", response_model=PlayerDetailSettingsOut)
async def rotate_player_salt(
    *,
    server_id: str,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.metrics.write"))],
):
    """
    EN: Immediately rotate anonymization salt, permanently breaking linkage to past player identities.
    JA: 匿名化ソルトを即時再生成し、過去の全ログと元のプレイヤー名との照合を永久に遮断する。
    """
    await player_presence.rotate_salt(db, server_id)
    await audit_service.log_action(
        db=db,
        user=current_user,
        action="metrics.player_salt.rotate",
        target=f"server:{server_id}",
        details={"rotated": True},
        request=request,
    )
    enabled = await player_presence.is_detail_enabled(db, server_id)
    server = (await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))).scalar_one_or_none()
    default_days = await get_app_setting_int("metrics_retention_days_default", 30)
    retention_days = (
        server.metrics_retention_days if (server and server.metrics_retention_days is not None) else default_days
    )
    salt_rotated_at = await player_presence.get_salt_rotated_at(db, server_id)
    return PlayerDetailSettingsOut(
        enabled=enabled,
        retention_days=retention_days,
        salt_rotated_at=salt_rotated_at,
    )


# ──────────────────────────────────────────────────────────────
# EN: Server metrics correlation events endpoint (declared prior to /{server_id} to avoid route conflicts).
# JA: メトリクス相関イベントエンドポイント（パス競合防止のため /{server_id} より前に宣言）。
# ──────────────────────────────────────────────────────────────
@router.get("/{server_id}/events", response_model=MetricsEventsResponse)
async def get_metric_events(
    *,
    server_id: str,
    hours: Annotated[Optional[int], Query()] = None,
    start: Annotated[Optional[datetime], Query()] = None,
    end: Annotated[Optional[datetime], Query()] = None,
    limit: Annotated[int, Query()] = 300,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.metrics.read"))],
):
    """
    EN: Query server lifecycle, backup, maintenance, and audit events within the specified time span.
    JA: 指定期間内のサーバーライフサイクル、バックアップ、保守、および監査イベントを取得する。
    """
    from models import AuditLog, ServerMetricEvent
    from services.alert_events import EVT_AUDIT, serialize_event

    validate_summary_query(hours, start, end)
    since, until = _resolve_range(hours, start, end)
    limit = max(1, min(1000, limit))

    server = (await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))).scalars().first()
    if server is None:
        raise HTTPException(status_code=404, detail="i18n:api.servers.not_found")

    rows = (
        (
            await db.execute(
                select(ServerMetricEvent)
                .where(ServerMetricEvent.server_id == server_id)
                .where(ServerMetricEvent.occurred_at >= since)
                .where(ServerMetricEvent.occurred_at <= until)
                .order_by(ServerMetricEvent.occurred_at.desc())
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )

    # 監査ログの該当サーバー操作 (server_id 外部キーによる直接関連付け。移行行フォールバック含む)
    from sqlalchemy import and_, or_

    audit_rows = (
        (
            await db.execute(
                select(AuditLog)
                .where(
                    or_(
                        AuditLog.server_id == server_id,
                        and_(AuditLog.server_id.is_(None), AuditLog.target == server.name),
                    )
                )
                .where(AuditLog.timestamp >= since)
                .where(AuditLog.timestamp <= until)
                .order_by(AuditLog.timestamp.desc())
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )

    events = [serialize_event(r) for r in rows]
    seen = {(e["event_type"], e["occurred_at"]) for e in events}
    for a in audit_rows:
        at = a.timestamp
        if at is None:
            continue
        if at.tzinfo is None:
            at = at.replace(tzinfo=timezone.utc)
        else:
            at = at.astimezone(timezone.utc)
        key = (EVT_AUDIT, at.isoformat())
        if key in seen:
            continue
        events.append(
            {
                "id": f"audit-{a.id}",
                "server_id": server_id,
                "event_type": EVT_AUDIT,
                "label": a.action,
                "detail": {"target": a.target},
                "occurred_at": at.isoformat(),
            }
        )
    events.sort(key=lambda e: e["occurred_at"] or "", reverse=True)
    return MetricsEventsResponse(
        server_id=server_id,
        since=since.isoformat() if since else None,
        until=until.isoformat() if until else None,
        events=events[:limit],
    )


# ──────────────────────────────────────────────────────────────
# EN: Time-series metrics endpoints with extended metrics columns.
# JA: 拡張指標カラムを含む時系列メトリクスエンドポイント。
# ──────────────────────────────────────────────────────────────
def _encode_cursor(dt: Optional[datetime], row_id: int) -> Optional[str]:
    """
    EN: Encode timestamp and row ID into a URL-safe base64 pagination cursor string.
    JA: タイムスタンプと行IDをURLセーフなBase64文字列のページネーションカーソルにエンコードする。
    """
    if dt is None:
        return None
    import base64

    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    raw = f"{int(dt.timestamp() * 1000)}:{row_id}".encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _decode_cursor(raw: Optional[str]):
    """
    EN: Decode URL-safe base64 cursor into timestamp and row ID tuple, raising HTTP 422 if invalid.
    JA: URLセーフなBase64カーソルをタイムスタンプと行IDのタプルに復号し、不正な場合はHTTP 422を送出する。
    """
    if not raw:
        return None
    import base64

    try:
        padded = raw + "=" * (-len(raw) % 4)
        text = base64.urlsafe_b64decode(padded.encode()).decode()
        ms_s, id_s = text.rsplit(":", 1)
        dt = datetime.fromtimestamp(int(ms_s) / 1000.0, tz=timezone.utc)
        return dt, int(id_s)
    except Exception:  # noqa: BLE001
        raise HTTPException(status_code=422, detail="i18n:metrics.invalid_cursor") from None


@router.get("/{server_id}", response_model=MetricsResponseOut)
async def get_metrics(
    *,
    server_id: str,
    hours: Annotated[Optional[int], Query()] = None,
    start: Annotated[Optional[datetime], Query()] = None,
    end: Annotated[Optional[datetime], Query()] = None,
    granularity: Annotated[str, Query()] = "raw",
    limit: Annotated[int, Query()] = DEFAULT_LIMIT,
    offset: Annotated[int, Query()] = 0,
    sort: Annotated[str, Query()] = "asc",
    cursor: Annotated[Optional[str], Query()] = None,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.metrics.read"))],
):
    """
    EN: Return paginated time-series metrics samples supporting cursor or offset pagination.
    JA: カーソルまたはオフセット方式によるページネーションをサポートする時系列メトリクスを返す。
    """
    validate_metrics_query(hours, start, end, granularity, limit, offset)
    if sort not in ("asc", "desc"):
        raise HTTPException(status_code=422, detail="i18n:metrics.invalid_sort")
    since, until = _resolve_range(hours, start, end)

    # 総件数: 期間内の count。行数が膨大でも count クエリは安価。
    total = (
        await db.execute(
            select(func.count())
            .select_from(ServerMetric)
            .where(ServerMetric.server_id == server_id)
            .where(ServerMetric.sampled_at >= since)
            .where(ServerMetric.sampled_at <= until)
        )
    ).scalar() or 0

    stmt = (
        select(ServerMetric)
        .where(ServerMetric.server_id == server_id)
        .where(ServerMetric.sampled_at >= since)
        .where(ServerMetric.sampled_at <= until)
    )
    cur = _decode_cursor(cursor)
    if cur is not None:
        c_dt, c_id = cur
        if sort == "asc":
            stmt = stmt.where(
                (ServerMetric.sampled_at > c_dt) | ((ServerMetric.sampled_at == c_dt) & (ServerMetric.id > c_id))
            )
        else:
            stmt = stmt.where(
                (ServerMetric.sampled_at < c_dt) | ((ServerMetric.sampled_at == c_dt) & (ServerMetric.id < c_id))
            )
    elif offset:
        stmt = stmt.offset(offset)
    stmt = stmt.order_by(
        ServerMetric.sampled_at.asc() if sort == "asc" else ServerMetric.sampled_at.desc(),
        ServerMetric.id.asc() if sort == "asc" else ServerMetric.id.desc(),
    ).limit(limit + 1)

    rows = (await db.execute(stmt)).scalars().all()
    has_more = len(rows) > limit
    metrics = rows[:limit]
    next_cursor = _encode_cursor(metrics[-1].sampled_at, metrics[-1].id) if (metrics and has_more) else None

    return MetricsResponseOut(
        server_id=server_id,
        granularity=granularity,
        count=len(metrics),
        total=total,
        has_more=has_more,
        next_cursor=next_cursor,
        sort=sort,
        since=since,
        until=until,
        metrics=[MetricOut.model_validate(m) for m in metrics],
    )


# ──────────────────────────────────────────────────────────────
# EN: Statistical anomaly detection and Bollinger bands endpoints.
# JA: 統計的異常検知およびボリンジャーバンドエンドポイント。
# ──────────────────────────────────────────────────────────────
@router.get("/{server_id}/anomalies", response_model=AnomalyDetectionResponseOut)
async def get_server_anomalies(
    *,
    server_id: str,
    metric: Annotated[str, Query()] = "cpu_percent",
    hours: Annotated[Optional[int], Query(ge=1, le=8784)] = 24,
    start: Annotated[Optional[datetime], Query()] = None,
    end: Annotated[Optional[datetime], Query()] = None,
    sensitivity: Annotated[str, Query()] = "medium",
    k: Annotated[Optional[float], Query(ge=1.0, le=5.0)] = None,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.metrics.read"))],
):
    """
    EN: Detect statistical metric anomalies and Bollinger bands using moving average and standard deviation.
    JA: 移動平均および標準偏差を用いて統計的メトリクス異常値とボリンジャーバンドを算出する。
    """
    if metric not in AGGREGATABLE_FIELDS:
        raise HTTPException(status_code=422, detail=f"i18n:metrics.invalid_compare_metric?value={metric}")
    srv = (await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))).scalars().first()
    if not srv:
        raise HTTPException(404, detail="i18n:server.not_found")

    since, until = _resolve_range(hours, start, end)
    validate_custom_range(since, until)

    stmt = (
        select(ServerMetric)
        .where(ServerMetric.server_id == server_id)
        .where(ServerMetric.sampled_at >= since)
        .where(ServerMetric.sampled_at <= until)
        .order_by(ServerMetric.sampled_at.asc())
        .limit(SUMMARY_MAX_SAMPLES)
    )
    rows = list((await db.execute(stmt)).scalars().all())

    sigma_th = metrics_anomaly.SENSITIVITY_SIGMA_MAP.get(sensitivity, 3.0)
    k_eff = float(k) if k is not None else float(sigma_th)
    band_points = metrics_anomaly.compute_bollinger_bands(rows, metric, window_size=15, k=k_eff)

    # 異常イベントの抽出
    anomalies: List[AnomalyEventOut] = []
    eps = metrics_anomaly.EPSILON_STD.get(metric, 0.1)
    for bp in band_points:
        if bp.get("is_anomaly") and bp.get("value") is not None:
            val = float(bp["value"])
            sma = float(bp["sma"]) if bp.get("sma") is not None else val
            eff_std = float(bp["eff_std"]) if bp.get("eff_std") else eps
            diff = val - sma
            anomalies.append(
                AnomalyEventOut(
                    epoch=bp["epoch"],
                    epoch_ms=bp.get("epoch_ms"),
                    type="anomaly_zscore",
                    value=val,
                    z_score=round(diff / max(eps, eff_std), 2),
                    deviation_str=f"{'+' if diff >= 0 else ''}{round(diff, 1)}",
                    reason="band_outlier",
                )
            )

    return AnomalyDetectionResponseOut(
        server_id=server_id,
        metric=metric,
        sensitivity=sensitivity,
        sigma_threshold=k_eff,
        points_count=len(band_points),
        anomalies_count=len(anomalies),
        bands=[AnomalyBandPointOut(**bp) for bp in band_points],
        anomalies=anomalies,
    )
