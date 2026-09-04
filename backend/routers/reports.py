"""[第5回追加: 改修5 / 監査 F-35, F-40 系] 日次・週次レポート API。

稼働率 / ピークプレイヤー数 / CPU・メモリ・TPS・MSPT の傾向 / アラート /
欠測率 / 容量推移を含む自己完結 HTML レポートを生成する。

- 形式: HTML (追加依存なし、ブラウザ印刷で PDF 化可能)。PDF/Excel 形式は
  計画書どおり今回スコープ外 (拡張点として Accept ヘッダ分岐を残す)。
- 文言: lang=ja/en で i18n (services.i18n_helper)。
- 日時: tz パラメータのタイムゾーンで表示 (zoneinfo + tzdata)。
- 権限: server.metrics.read (ロール×サーバー単位)。監査ログへ記録する。

OS 依存処理なし (標準ライブラリのみ、Windows / Ubuntu / Termux 共通)。
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.security import require_server_permission
from database import get_db
from models import AlertIncident, MinecraftServer, ServerMetric
from services import audit_service, metrics_report
from services.app_settings_helper import get_app_setting_int

router = APIRouter()


@router.get("/{server_id}/report", response_class=HTMLResponse)
async def get_report(
    server_id: str,
    request: Request,
    kind: str = Query("daily"),
    lang: Optional[str] = Query(None),
    tz: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_server_permission("server.metrics.read")),
):
    if kind not in metrics_report.REPORT_KINDS:
        raise HTTPException(status_code=422, detail="i18n:report.invalid_kind")
    lang_code = "ja_JP" if (lang or "").lower().startswith("ja") else "en_US"
    tz_name = tz or "UTC"
    try:
        from zoneinfo import ZoneInfo
        ZoneInfo(tz_name)
    except Exception:  # noqa: BLE001
        tz_name = "UTC"

    server = (
        await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    ).scalars().first()
    if server is None:
        raise HTTPException(status_code=404, detail="i18n:api.servers.not_found")

    since, until = metrics_report.report_window(kind)
    samples = (
        await db.execute(
            select(ServerMetric)
            .where(ServerMetric.server_id == server_id)
            .where(ServerMetric.sampled_at >= since)
            .where(ServerMetric.sampled_at <= until)
            .order_by(ServerMetric.sampled_at)
            .limit(200000)
        )
    ).scalars().all()
    incidents = (
        await db.execute(
            select(AlertIncident)
            .where(AlertIncident.server_id == server_id)
            .where(AlertIncident.fired_at >= since)
            .where(AlertIncident.fired_at <= until)
            .order_by(AlertIncident.fired_at.desc())
            .limit(200)
        )
    ).scalars().all()

    interval = max(1, await get_app_setting_int("metrics_interval_seconds", 10))
    data = metrics_report.collect_report_data(samples, incidents, kind, interval)
    html_body = metrics_report.build_report_html(
        data, server.display_name or server.name, lang_code, tz_name
    )

    audit_service.record(
        db, "metrics.report", actor=current_user, target=server.name,
        detail={"kind": kind, "lang": lang_code, "tz": tz_name},
        ip_address=request.client.host if request.client else "",
    )
    await db.commit()
    return HTMLResponse(content=html_body)
