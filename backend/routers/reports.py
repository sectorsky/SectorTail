"""[第5回追加: 改修5 / 監査 F-35, F-40 系 / F-34] 日次・週次レポート API。

稼働率 / ピークプレイヤー数 / CPU・メモリ・TPS・MSPT の傾向 / アラート /
欠測率 / 容量推移を含むレポートを生成・配信する。

- 形式:
  - HTML (ブラウザ表示・印刷用)
  - PDF (サーバーサイドネイティブ生成、ストリーミング配信)
- エンドポイント:
  - GET /api/metrics/{server_id}/report (format=html|pdf)
  - GET /api/metrics/{server_id}/report/pdf
  - GET /api/reports/daily/pdf?server_id={server_id}
  - GET /api/reports/weekly/pdf?server_id={server_id}
- 文言: lang=ja/en で i18n (services.i18n_helper)。
- 日時: tz パラメータのタイムゾーンで表示 (zoneinfo + tzdata)。
- 権限: server.metrics.read (ロール×サーバー単位)。監査ログへ server_id FK 厳密記録。

OS 依存処理なし (標準ライブラリ + Pillow、Windows / Ubuntu / Termux 共通)。
"""

from __future__ import annotations

from typing import Annotated, Optional

from core.dependencies import DbSession
from core.security import require_server_permission
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import HTMLResponse
from models import AlertIncident, MinecraftServer, ServerMetric, User
from services import audit_service, metrics_report
from services.app_settings_helper import get_app_setting_int
from services.metrics_export import sanitize_filename_part
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()
direct_router = APIRouter()


async def _generate_report_payload(
    server_id: str,
    kind: str,
    format_type: str,
    lang: Optional[str],
    tz: Optional[str],
    request: Request,
    db: AsyncSession,
    current_user,
) -> Response:
    """レポート集計とレスポンス生成の共通処理。"""
    if kind not in metrics_report.REPORT_KINDS:
        raise HTTPException(status_code=422, detail="i18n:report.invalid_kind")
    lang_code = "ja_JP" if (lang or "").lower().startswith("ja") else "en_US"
    tz_name = tz or "UTC"
    try:
        from zoneinfo import ZoneInfo

        ZoneInfo(tz_name)
    except Exception:  # noqa: BLE001
        tz_name = "UTC"

    server = (await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))).scalars().first()
    if server is None:
        raise HTTPException(status_code=404, detail="i18n:api.servers.not_found")

    since, until = metrics_report.report_window(kind)
    samples = (
        (
            await db.execute(
                select(ServerMetric)
                .where(ServerMetric.server_id == server_id)
                .where(ServerMetric.sampled_at >= since)
                .where(ServerMetric.sampled_at <= until)
                .order_by(ServerMetric.sampled_at)
                .limit(200000)
            )
        )
        .scalars()
        .all()
    )
    incidents = (
        (
            await db.execute(
                select(AlertIncident)
                .where(AlertIncident.server_id == server_id)
                .where(AlertIncident.fired_at >= since)
                .where(AlertIncident.fired_at <= until)
                .order_by(AlertIncident.fired_at.desc())
                .limit(200)
            )
        )
        .scalars()
        .all()
    )

    interval = max(1, await get_app_setting_int("metrics_interval_seconds", 10))
    data = metrics_report.collect_report_data(samples, incidents, kind, interval)

    display_name = server.display_name or server.name
    audit_service.record(
        db,
        "metrics.report",
        actor=current_user,
        target=server.name,
        detail={"kind": kind, "format": format_type, "lang": lang_code, "tz": tz_name},
        ip_address=request.client.host if request.client else "",
        server_id=server.id,
    )
    await db.commit()

    if format_type.lower() == "pdf":
        pdf_bytes = metrics_report.build_report_pdf(data, display_name, lang_code, tz_name)
        sid = sanitize_filename_part(server.name)
        filename = f"report_{sid}_{kind}.pdf"
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    html_body = metrics_report.build_report_html(data, display_name, lang_code, tz_name)
    return HTMLResponse(content=html_body)


@router.get("/{server_id}/report")
async def get_report(
    *, server_id: str,
    request: Request,
    kind: Annotated[str, Query()] = 'daily',
    format: Annotated[str, Query()] = 'html',
    lang: Annotated[Optional[str], Query()] = None,
    tz: Annotated[Optional[str], Query()] = None,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.metrics.read"))],
):
    """日次・週次レポートを HTML または PDF で取得する。"""
    return await _generate_report_payload(
        server_id=server_id,
        kind=kind,
        format_type=format,
        lang=lang,
        tz=tz,
        request=request,
        db=db,
        current_user=current_user,
    )


@router.get("/{server_id}/report/pdf")
async def get_report_pdf(
    *, server_id: str,
    request: Request,
    kind: Annotated[str, Query()] = 'daily',
    lang: Annotated[Optional[str], Query()] = None,
    tz: Annotated[Optional[str], Query()] = None,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.metrics.read"))],
):
    """日次・週次レポートをネイティブ PDF で直接ストリーミング取得する。"""
    return await _generate_report_payload(
        server_id=server_id,
        kind=kind,
        format_type="pdf",
        lang=lang,
        tz=tz,
        request=request,
        db=db,
        current_user=current_user,
    )


@direct_router.get("/daily/pdf")
async def get_direct_daily_pdf(
    *, server_id: Annotated[str, Query()] = ...,
    request: Request = None,
    lang: Annotated[Optional[str], Query()] = None,
    tz: Annotated[Optional[str], Query()] = None,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.metrics.read"))],
):
    """[F-35] GET /api/reports/daily/pdf: 定型日次 PDF レポートのストリーミング配信。"""
    return await _generate_report_payload(
        server_id=server_id,
        kind="daily",
        format_type="pdf",
        lang=lang,
        tz=tz,
        request=request,
        db=db,
        current_user=current_user,
    )


@direct_router.get("/weekly/pdf")
async def get_direct_weekly_pdf(
    *, server_id: Annotated[str, Query()] = ...,
    request: Request = None,
    lang: Annotated[Optional[str], Query()] = None,
    tz: Annotated[Optional[str], Query()] = None,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.metrics.read"))],
):
    """[F-35] GET /api/reports/weekly/pdf: 定型週次 PDF レポートのストリーミング配信。"""
    return await _generate_report_payload(
        server_id=server_id,
        kind="weekly",
        format_type="pdf",
        lang=lang,
        tz=tz,
        request=request,
        db=db,
        current_user=current_user,
    )
