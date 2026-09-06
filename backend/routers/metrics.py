"""Metrics router

[Phase0 維持 + 今回拡張: 監査 Phase1 / ダッシュボード改修1, 2, 4, 5, 6, 7]
  - GET /api/metrics/{server_id}          : 時系列 (Phase0 契約を維持しつつ拡張指標を返す)
  - GET /api/metrics/{server_id}/summary  : [新設] 期間集計 (avg/min/max/p95/latest/
                                            サンプル数/欠測数/欠測率/最終収集時刻/粒度) と
                                            稼働率 (サンプル間隔ベース) を返す (改修1, 6)。
  - GET /api/metrics/{server_id}/capabilities : [新設] エディション×プラットフォームの
                                            計測能力 (supported/reason) を返す (改修2,3,4,5)。
  - GET /api/metrics/capabilities/platform    : [新設] サーバー非依存のプラットフォーム能力。
  - GET /api/metrics/summary                  : [新設] 全サーバーの最新状態サマリー。
                                            サーバースコープ権限を超える情報は返さない (改修7)。

閾値 (サーバーサマリーの閾値超過判定・FE の閾値ライン表示) は app_settings で変更可能:
  metrics_threshold_cpu_percent (既定 90) / metrics_threshold_memory_mb (既定 0=無効) /
  metrics_threshold_tps (既定 18) / metrics_threshold_mspt (既定 50)
"""
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.security import get_current_user, require_permission, require_server_permission
from database import get_db
from models import MinecraftServer, ServerMetric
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
from services.metrics_permissions import filter_metrics_readable
from services.metrics_probe import edition_capabilities

router = APIRouter()

# 入力検証の閾値。最大期間は 366 日、1 応答の最大件数は 10,000 件。
MAX_HOURS = 24 * 366
MAX_LIMIT = 10000
DEFAULT_LIMIT = 2000
# 現時点でサポートする粒度。集計粒度 (5m/1h/1d) は後続フェーズで追加する。
SUPPORTED_GRANULARITIES = ("raw",)
# [今回追加] サマリー集計に読み込む最大サンプル数。超過時は truncated=True を返す。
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
    GET /api/metrics/{server_id} の入力検証。
    不正な入力は 422 と i18n キー付きの detail で拒否する。
    純粋関数として切り出し、単体テストから直接検証できるようにする。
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
    """[今回追加] サマリー系エンドポイントの期間検証 (粒度/ページングは固定)。"""
    validate_metrics_query(hours, start, end, "raw", 1, 0)


# [第3回追加: 改修4] カスタム期間の境界検証 (サマリー/ヒートマップ/比較で共有)。
MAX_RANGE_DAYS = 366
MAX_FUTURE_SKEW_SECONDS = 300


def validate_custom_range(since: datetime, until: datetime) -> None:
    """カスタム期間の境界検証。空期間/未来期間/期間超過を 422 で拒否する。"""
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
    """SQLite が返す naive datetime を UTC 付きへ正規化する (表示変換は行わない)。"""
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
# [今回追加: 改修7] 全サーバー最新状態サマリー
#   /{server_id} より先に宣言し、パス競合を回避する。
# ──────────────────────────────────────────────────────────────
@router.get("/summary", response_model=List[ServerSummaryItemOut])
async def get_all_server_summaries(
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    from services import permission_service as perms
    from services.minecraft import MinecraftManager

    allowed = await perms.allowed_server_ids(db, current_user)
    servers = (await db.execute(select(MinecraftServer))).scalars().all()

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
            ok = await perms.user_has_server_permission(
                db, current_user, "server.metrics.read", s.id
            )
            if not ok:
                continue

        latest = (
            await db.execute(
                select(ServerMetric)
                .where(ServerMetric.server_id == s.id)
                .order_by(ServerMetric.sampled_at.desc())
                .limit(1)
            )
        ).scalars().first()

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
# [第8回追加: 監査 F-41] 組織横断サマリー (権限スコープ・存在秘匿)
# ──────────────────────────────────────────────────────────────
@router.get("/organization/summary", response_model=OrgSummaryOut)
async def get_organization_summary(
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_permission("menu.metrics.read")),
):
    """権限を持つサーバーのみを対象にした組織横断メトリクス集計を返す。

    - ロール×サーバースコープ (filter_metrics_readable) の二重評価で
      閲覧権限の無いサーバーを完全に除外・秘匿する。
    - 総同時接続数、全体稼働率、メモリ総量、CPU 平均等を算出して提供。
    """
    servers = (await db.execute(select(MinecraftServer))).scalars().all()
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
            await db.execute(
                select(ServerMetric)
                .where(ServerMetric.server_id == s.id)
                .order_by(ServerMetric.sampled_at.desc())
                .limit(1)
            )
        ).scalars().first()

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
# [今回追加: 改修2,3,4,5] 計測能力情報 (プラットフォーム共通)
# ──────────────────────────────────────────────────────────────
@router.get("/capabilities/platform", response_model=MetricsCapabilitiesOut)
async def get_platform_capabilities(current_user=Depends(get_current_user)):
    caps = edition_capabilities("vanilla")
    return MetricsCapabilitiesOut(
        server_id=None,
        platform=str(caps["platform"]),
        edition="",
        metrics=caps["metrics"],
        integrations=caps.get("integrations", {}),
    )


# ──────────────────────────────────────────────────────────────
# [今回追加: 改修1, 6] 期間集計サマリー + 稼働率
# ──────────────────────────────────────────────────────────────
@router.get("/{server_id}/summary", response_model=MetricsSummaryOut)
async def get_metrics_summary(
    server_id: str,
    hours: Optional[int] = Query(None),
    start: Optional[datetime] = Query(None),
    end: Optional[datetime] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_server_permission("server.metrics.read")),
):
    validate_summary_query(hours, start, end)
    since, until = _resolve_range(hours, start, end)

    rows = await _fetch_samples(db, server_id, since, until, SUMMARY_MAX_SAMPLES)
    truncated = len(rows) > SUMMARY_MAX_SAMPLES
    samples = rows[:SUMMARY_MAX_SAMPLES]

    interval = max(1, await get_app_setting_int("metrics_interval_seconds", 10))

    quality = metrics_analysis.compute_data_quality(samples, truncated=truncated)
    uptime = metrics_analysis.compute_uptime(samples, since, until, interval)

    return MetricsSummaryOut(
        server_id=server_id,
        since=since,
        until=until,
        nominal_interval_seconds=interval,
        granularity="raw",
        sample_count=len(samples),
        aggregates=metrics_analysis.aggregate_metrics(samples),
        data_quality=quality,
        uptime=uptime,
    )


# ──────────────────────────────────────────────────────────────
# [今回追加: 改修2,3,4,5] サーバー個別の計測能力情報
# ──────────────────────────────────────────────────────────────
@router.get("/{server_id}/capabilities", response_model=MetricsCapabilitiesOut)
async def get_server_capabilities(
    server_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_server_permission("server.metrics.read")),
):
    server = (
        await db.execute(
            select(MinecraftServer).where(MinecraftServer.id == server_id)
        )
    ).scalars().first()
    if server is None:
        raise HTTPException(status_code=404, detail="i18n:api.servers.not_found")
    # [第7回追加: F-14/F-16] RCON / JMX 連携の設定有無を能力情報へ反映する。
    # [TSK-06] RCON 解決は DB 値優先 (server レコードを渡す)。
    from services.metrics_service import resolve_jmx_url, resolve_rcon_config

    rcon_cfg = await resolve_rcon_config(getattr(server, "directory", "") or "", server=server)
    jmx_url = await resolve_jmx_url(server_id)
    # [TSK-05] JMX 未設定時のローカル計測 (jcmd) 利用可否を能力情報へ反映する。
    # Bedrock は JVM を持たないため対象外。jcmd が解決できれば稼働中でなくても
    # 「利用可能な能力」として supported=true とする (停止中の表示は not_measured)。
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
        jvm_local_reason=(
            None if jvm_local
            else ("edition_not_supported" if _is_bedrock else "jcmd_unavailable")
        ),
    )
    return MetricsCapabilitiesOut(
        server_id=server_id,
        platform=str(caps["platform"]),
        edition=str(caps["edition"]),
        metrics=caps["metrics"],
        integrations=caps.get("integrations", {}),
    )


# ──────────────────────────────────────────────────────────────
# [第3回追加: 改修3] 複数サーバー比較
#   /{server_id} より先に宣言し、パス競合を回避する。
#   権限の無いサーバーは series に含めず excluded_servers で件数のみ示す。
# ──────────────────────────────────────────────────────────────
COMPARE_METRICS = ("player_count", "cpu_percent", "memory_mb", "tps", "mspt")
COMPARE_MAX_SERVERS = 8
COMPARE_PER_SERVER_LIMIT = 5000


@router.get("/compare", response_model=MetricsCompareOut)
async def compare_metrics(
    server_ids: str = Query(...),
    metric: str = Query("player_count"),
    hours: Optional[int] = Query(None),
    start: Optional[datetime] = Query(None),
    end: Optional[datetime] = Query(None),
    normalize: str = Query("none"),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    # 入力検証: 同一期間・同一粒度 (raw)・同一単位 (metric 指定) を強制する。
    validate_summary_query(hours, start, end)
    if metric not in COMPARE_METRICS:
        raise HTTPException(
            status_code=422, detail=f"i18n:metrics.invalid_compare_metric?value={metric}"
        )
    if normalize not in ("none", "max", "capacity"):
        raise HTTPException(
            status_code=422, detail=f"i18n:metrics.invalid_normalize?value={normalize}"
        )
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

    readable = await filter_metrics_readable(db, current_user, ids)
    excluded = len(ids) - len(readable)
    servers = (
        (await db.execute(select(MinecraftServer).where(MinecraftServer.id.in_(readable))))
        .scalars()
        .all()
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


# ──────────────────────────────────────────────────────────────
# [第3回追加: 改修2] 曜日×時間ヒートマップ (UTC バケット)
# ──────────────────────────────────────────────────────────────
@router.get("/{server_id}/heatmap", response_model=HeatmapOut)
async def get_metrics_heatmap(
    server_id: str,
    metric: str = Query("player_count"),
    hours: Optional[int] = Query(None),
    start: Optional[datetime] = Query(None),
    end: Optional[datetime] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_server_permission("server.metrics.read")),
):
    validate_summary_query(hours, start, end)
    since, until = _resolve_range(hours, start, end)
    validate_custom_range(since, until)
    rows = await _fetch_samples(db, server_id, since, until, SUMMARY_MAX_SAMPLES)
    data = metrics_heatmap.compute_heatmap(rows, field=metric)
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
# [第3回追加: 改修1] プレイヤー分析
# ──────────────────────────────────────────────────────────────
@router.get("/{server_id}/player-analysis", response_model=PlayerAnalysisOut)
async def get_player_analysis(
    server_id: str,
    hours: Optional[int] = Query(None),
    start: Optional[datetime] = Query(None),
    end: Optional[datetime] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_server_permission("server.metrics.read")),
):
    validate_summary_query(hours, start, end)
    since, until = _resolve_range(hours, start, end)
    validate_custom_range(since, until)
    rows = await _fetch_samples(db, server_id, since, until, SUMMARY_MAX_SAMPLES)
    interval = max(1, await get_app_setting_int("metrics_interval_seconds", 10))
    data = metrics_player_analysis.compute_player_analysis(rows, interval)
    detail_data = await metrics_player_analysis.compute_player_detail_analytics(
        db, server_id, since, until, interval
    )
    return PlayerAnalysisOut(
        server_id=server_id,
        since=since,
        until=until,
        **data,
        **detail_data,
    )


# ──────────────────────────────────────────────────────────────
# [第8回追加: 監査 F-17/F-42] プレイヤー詳細分析 設定 & ソルト管理 API
# ──────────────────────────────────────────────────────────────
@router.get("/{server_id}/player-analysis/settings", response_model=PlayerDetailSettingsOut)
async def get_player_analysis_settings(
    server_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_server_permission("server.metrics.read")),
):
    """プレイヤー詳細分析 (ハッシュ収集) の有効状態および保持設定を返す。"""
    enabled = await player_presence.is_detail_enabled(db, server_id)
    server = (await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))).scalar_one_or_none()
    default_days = await get_app_setting_int("metrics_retention_days_default", 30)
    retention_days = server.metrics_retention_days if (server and server.metrics_retention_days is not None) else default_days
    salt_rotated_at = await player_presence.get_salt_rotated_at(db, server_id)
    return PlayerDetailSettingsOut(
        enabled=enabled,
        retention_days=retention_days,
        salt_rotated_at=salt_rotated_at,
    )


@router.post("/{server_id}/player-analysis/settings", response_model=PlayerDetailSettingsOut)
async def update_player_analysis_settings(
    server_id: str,
    payload: PlayerDetailSettingsIn,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_server_permission("server.metrics.write")),
):
    """プレイヤー詳細分析 (ハッシュ収集) の有効/無効を更新する (管理権限必須・監査記録)。"""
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
    retention_days = server.metrics_retention_days if (server and server.metrics_retention_days is not None) else default_days
    salt_rotated_at = await player_presence.get_salt_rotated_at(db, server_id)
    return PlayerDetailSettingsOut(
        enabled=payload.enabled,
        retention_days=retention_days,
        salt_rotated_at=salt_rotated_at,
    )


@router.post("/{server_id}/player-analysis/rotate-salt", response_model=PlayerDetailSettingsOut)
async def rotate_player_salt(
    server_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_server_permission("server.metrics.write")),
):
    """ソルトを即時再生成し、過去の全履歴を元のプレイヤー名と永久照合不能にする (即時匿名化・リセット)。"""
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
    retention_days = server.metrics_retention_days if (server and server.metrics_retention_days is not None) else default_days
    salt_rotated_at = await player_presence.get_salt_rotated_at(db, server_id)
    return PlayerDetailSettingsOut(
        enabled=enabled,
        retention_days=retention_days,
        salt_rotated_at=salt_rotated_at,
    )


# ──────────────────────────────────────────────────────────────
# [第4回追加: 監査 Phase2 / 改修6] メトリクス相関イベント API
#   /{server_id} より先に宣言し、パス競合を回避する。
# ──────────────────────────────────────────────────────────────
@router.get("/{server_id}/events", response_model=MetricsEventsResponse)
async def get_metric_events(
    server_id: str,
    hours: Optional[int] = Query(None),
    start: Optional[datetime] = Query(None),
    end: Optional[datetime] = Query(None),
    limit: int = Query(300),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_server_permission("server.metrics.read")),
):
    """起動 / 停止 / クラッシュ / バックアップ / リストア / スケジューラー /
    監査イベントを期間指定で返す (グラフのイベントマーカー用)。

    イベント時刻は UTC 保存のものを ISO (+00:00) で返し、表示タイムゾーンへの
    変換はフロントエンド (Intl) で行う (改修6: UTC 保存・ユーザー TZ 表示)。
    """
    from models import AuditLog, ServerMetricEvent
    from services.alert_events import EVT_AUDIT, serialize_event

    validate_summary_query(hours, start, end)
    since, until = _resolve_range(hours, start, end)
    limit = max(1, min(1000, limit))

    server = (
        await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    ).scalars().first()
    if server is None:
        raise HTTPException(status_code=404, detail="i18n:api.servers.not_found")

    rows = (
        await db.execute(
            select(ServerMetricEvent)
            .where(ServerMetricEvent.server_id == server_id)
            .where(ServerMetricEvent.occurred_at >= since)
            .where(ServerMetricEvent.occurred_at <= until)
            .order_by(ServerMetricEvent.occurred_at.desc())
            .limit(limit)
        )
    ).scalars().all()

    # 監査ログの該当サーバー操作 (server_id 外部キーによる直接関連付け。移行行フォールバック含む)
    from sqlalchemy import and_, or_
    audit_rows = (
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
    ).scalars().all()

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
        events.append({
            "id": f"audit-{a.id}",
            "server_id": server_id,
            "event_type": EVT_AUDIT,
            "label": a.action,
            "detail": {"target": a.target},
            "occurred_at": at.isoformat(),
        })
    events.sort(key=lambda e: e["occurred_at"] or "", reverse=True)
    return MetricsEventsResponse(
        server_id=server_id,
        since=since.isoformat() if since else None,
        until=until.isoformat() if until else None,
        events=events[:limit],
    )


# ──────────────────────────────────────────────────────────────
# 時系列 API (Phase0 契約。拡張指標カラムも MetricOut 経由で返す)
# ──────────────────────────────────────────────────────────────
def _encode_cursor(dt: Optional[datetime], row_id: int) -> Optional[str]:
    """[改修2] カーソル = "<epoch_ms>:<id>" を URL 安全 base64 で符号化。"""
    if dt is None:
        return None
    import base64
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    raw = f"{int(dt.timestamp() * 1000)}:{row_id}".encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _decode_cursor(raw: Optional[str]):
    """カーソルを復号する。不正な形式は 422。"""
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
        raise HTTPException(status_code=422, detail="i18n:metrics.invalid_cursor")


@router.get("/{server_id}", response_model=MetricsResponseOut)
async def get_metrics(
    server_id: str,
    hours: Optional[int] = Query(None),
    start: Optional[datetime] = Query(None),
    end: Optional[datetime] = Query(None),
    granularity: str = Query("raw"),
    limit: int = Query(DEFAULT_LIMIT),
    offset: int = Query(0),
    sort: str = Query("asc"),
    cursor: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_server_permission("server.metrics.read")),
):
    """[第5回改修2] ページング (cursor 優先 / offset 後方互換) + ソート方向。

    レスポンスに next_cursor / 返却件数 / 総件数 / 粒度 / 集計範囲を含める。
    cursor 指定時はキーセットページング (OFFSET 不要で大量データでも一定速度)。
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
                (ServerMetric.sampled_at > c_dt)
                | ((ServerMetric.sampled_at == c_dt) & (ServerMetric.id > c_id))
            )
        else:
            stmt = stmt.where(
                (ServerMetric.sampled_at < c_dt)
                | ((ServerMetric.sampled_at == c_dt) & (ServerMetric.id < c_id))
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
    next_cursor = (
        _encode_cursor(metrics[-1].sampled_at, metrics[-1].id)
        if (metrics and has_more)
        else None
    )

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
# [第8回追加: 監査 F-30] 統計的異常検知・ボリンジャーバンド API
# ──────────────────────────────────────────────────────────────
@router.get("/{server_id}/anomalies", response_model=AnomalyDetectionResponseOut)
async def get_server_anomalies(
    server_id: str,
    metric: str = Query("cpu_percent"),
    hours: int = Query(24, ge=1, le=720),
    sensitivity: str = Query("medium"),
    k: float = Query(2.0, ge=1.0, le=5.0),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_server_permission("server.metrics.read")),
):
    """指定サーバー・指定指標に対する統計的異常およびボリンジャーバンドを算出する。

    - 過去データから移動平均・標準偏差を算出し、3-sigma / Zスコア外れ値を検出。
    - sensitivity: low (3.5σ) / medium (3.0σ) / high (2.0σ)。
    - null や非稼働期間のサンプルは除外して誤検知を防止。
    """
    srv = (await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))).scalars().first()
    if not srv:
        raise HTTPException(404, detail="i18n:server.not_found")

    now = datetime.now(timezone.utc)
    since = now - timedelta(hours=hours)

    stmt = (
        select(ServerMetric)
        .where(ServerMetric.server_id == server_id)
        .where(ServerMetric.sampled_at >= since)
        .order_by(ServerMetric.sampled_at.asc())
        .limit(SUMMARY_MAX_SAMPLES)
    )
    rows = list((await db.execute(stmt)).scalars().all())

    sigma_th = metrics_anomaly.SENSITIVITY_SIGMA_MAP.get(sensitivity, 3.0)
    band_points = metrics_anomaly.compute_bollinger_bands(rows, metric, window_size=15, k=k)

    # 異常イベントの抽出
    anomalies: List[AnomalyEventOut] = []
    direction = metrics_anomaly.METRIC_ANOMALY_DIRECTION.get(metric, "both")

    for bp in band_points:
        if bp.get("is_anomaly") and bp.get("value") is not None:
            val = float(bp["value"])
            sma = float(bp["sma"]) if bp.get("sma") is not None else val
            diff = val - sma
            anomalies.append(
                AnomalyEventOut(
                    epoch=bp["epoch"],
                    type="anomaly_zscore",
                    value=val,
                    z_score=round(diff / max(1.0, abs(sma) * 0.1), 2),
                    deviation_str=f"{'+' if diff >= 0 else ''}{round(diff, 1)}",
                    reason="band_outlier",
                )
            )

    return AnomalyDetectionResponseOut(
        server_id=server_id,
        metric=metric,
        sensitivity=sensitivity,
        sigma_threshold=sigma_th,
        points_count=len(band_points),
        anomalies_count=len(anomalies),
        bands=[AnomalyBandPointOut(**bp) for bp in band_points],
        anomalies=anomalies,
    )

