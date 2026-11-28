# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Telemetry metrics operations administration router.
JA: テレメトリメトリクス運用管理ルーター。

Provides administrative endpoints for permission-scoped cross-server organization summaries,
data retention policy configuration and cleanup execution, and machine-readable privacy policies.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Annotated, Any, Dict, List, Optional

from core.dependencies import CurrentUser, DbSession
from core.security import require_permission
from fastapi import APIRouter, Depends, Request
from models import MetricRollup, MinecraftServer, ServerMetric, User
from services import audit_service, metrics_retention, metrics_retention_policy, privacy_service
from services import permission_service as perms
from services.app_settings_helper import get_app_setting_int
from services.server_order_service import server_order_clauses
from sqlalchemy import func, select

logger = logging.getLogger(__name__)

router = APIRouter()

# EN: Recent evaluation window in hours for server summary aggregation.
# JA: 組織サマリーで1サーバーあたり集計に使う直近ウィンドウ（時間）。
_ORG_SUMMARY_WINDOW_HOURS = 24


# ─── Cross-Server Organization Summary ──────────────────────────────
@router.get("/org/summary")
@router.get("/organization/summary")
async def get_org_summary(
    *,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("menu.metrics.read"))],
):
    """
    EN: Return aggregated metrics summary across all servers permitted for the current user.
    JA: 現在のユーザーに権限があるサーバーのみを対象にした組織横断メトリクス集計を返す。
    """
    is_admin = getattr(current_user, "role", "user") == "admin"
    allowed = await perms.allowed_server_ids(db, current_user)
    servers = (await db.execute(select(MinecraftServer).order_by(*server_order_clauses()))).scalars().all()

    now = datetime.now(timezone.utc)
    items: List[Dict[str, Any]] = []
    total_players = 0
    running_count = 0
    total_mem = 0.0
    cpu_vals: List[float] = []

    for s in servers:
        if not perms.server_scope_allows(allowed, s.id):
            continue  # スコープ外: レスポンスに一切含めない
        if not is_admin:
            ok = await perms.user_has_server_permission(db, current_user, "server.metrics.read", s.id)
            if not ok:
                continue  # メトリクス閲覧権限なし: 集計対象からも除外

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
            {
                "server_id": s.id,
                "name": s.name,
                "display_name": s.display_name or "",
                "running": is_running,
                "player_count": players,
                "cpu_percent": cpu,
                "memory_mb": mem,
                "tps": latest.tps if latest else None,
                "last_sampled_at": (latest.sampled_at.isoformat() if latest and latest.sampled_at else None),
            }
        )

    server_count = len(items)
    uptime_pct = round((running_count / server_count * 100.0), 1) if server_count > 0 else 0.0

    return {
        "generated_at": now.isoformat(),
        "server_count": server_count,
        "running_count": running_count,
        "overall_uptime_percent": uptime_pct,
        "total_online_players": total_players,
        "total_concurrent_players": total_players,
        "total_memory_mb": round(total_mem, 1),
        "avg_cpu_percent": round(sum(cpu_vals) / len(cpu_vals), 1) if cpu_vals else None,
        "total_cpu_percent": round(sum(cpu_vals), 1) if cpu_vals else None,
        "window_hours": _ORG_SUMMARY_WINDOW_HOURS,
        # 除外件数のみ (どのサーバーが除外されたかは返さない)
        "excluded_servers": len(servers) - len(items),
        "servers": items,
    }


# ─── Data Retention Policy Preview & Execution ─────────────────────
@router.get("/retention/policy")
async def get_retention_policy(
    *,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("menu.metrics.read"))],
):
    """
    EN: Return current metric retention settings and preview of rows scheduled for deletion.
    JA: 現在の保持設定と次回クリーンアップ時に削除対象となる行数のプレビューを返す。
    """
    now = datetime.now(timezone.utc)
    default_days = await get_app_setting_int("metrics_retention_days_default", 30)

    is_admin = getattr(current_user, "role", "user") == "admin"
    allowed = await perms.allowed_server_ids(db, current_user)
    servers = (await db.execute(select(MinecraftServer).order_by(*server_order_clauses()))).scalars().all()
    targets: List[metrics_retention_policy.RetentionTarget] = []

    # EN: Raw metric retention configuration scoped strictly to servers accessible to the user.
    # JA: ユーザーに閲覧権限があるサーバーのみを対象に生データの保持設定を解決する。
    for s in servers:
        if not perms.server_scope_allows(allowed, s.id):
            continue
        if not is_admin:
            ok = await perms.user_has_server_permission(db, current_user, "server.metrics.read", s.id)
            if not ok:
                continue
        days = metrics_retention_policy.resolve_raw_retention_days(s.metrics_retention_days, default_days)
        targets.append(metrics_retention_policy.plan_raw_retention(s.id, s.name, days, now))

    # EN: Rollup metric retention configuration per granularity tier.
    # JA: 集計データ (metric_rollups): 粒度別設定。
    for gran in metrics_retention_policy.ROLLUP_GRANULARITIES:
        conf = await get_app_setting_int(
            f"metrics_rollup_retention_days_{gran}",
            metrics_retention_policy.DEFAULT_ROLLUP_RETENTION_DAYS[gran],
        )
        targets.append(metrics_retention_policy.plan_rollup_retention(gran, conf, now))

    # EN: Compute deletable row counts for targets with resolved cutoffs.
    # JA: 削除予定件数 (cutoff が確定しているターゲットのみ算出)。
    plan = metrics_retention_policy.describe_targets(targets)
    for t, out in zip(targets, plan, strict=False):
        if t.cutoff is None:
            out["deletable_rows"] = 0
            continue
        if t.layer == "raw" and t.server_id is not None:
            n = (
                await db.execute(
                    select(func.count())
                    .select_from(ServerMetric)
                    .where(ServerMetric.server_id == t.server_id)
                    .where(ServerMetric.sampled_at < t.cutoff)
                )
            ).scalar() or 0
        else:
            n = (
                await db.execute(
                    select(func.count())
                    .select_from(MetricRollup)
                    .where(MetricRollup.granularity == t.granularity)
                    .where(MetricRollup.bucket_start < t.cutoff)
                )
            ).scalar() or 0
        out["deletable_rows"] = int(n)

    return {
        "generated_at": now.isoformat(),
        "zero_days_meaning": "keep_forever",
        "default_raw_days": default_days,
        "targets": plan,
        "privacy": privacy_service.retention_policy_document(),
    }


@router.post("/retention/run")
async def run_retention_now(
    *,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("menu.settings.write"))],
):
    """
    EN: Immediately execute metrics retention cleanup job, logging deleted row counts to audit trail.
    JA: メトリクス保持削除ジョブを即時実行し、削除行数を監査ログへ記録する。
    """
    deleted = await metrics_retention.run_retention_cleanup()
    audit_service.record(
        db,
        "metrics.retention.run",
        actor=current_user,
        target="metrics",
        detail={"deleted_rows": deleted},
        request=request,
    )
    await db.commit()
    return {"deleted_rows": deleted}


# ─── Machine-Readable Privacy Policy ────────────────────────────────
@router.get("/privacy/policy")
async def get_privacy_policy(
    *,
    lang: Optional[str] = None,
    current_user: CurrentUser,
):
    """
    EN: Return machine-readable privacy policy document regarding telemetry and player identity handling.
    JA: テレメトリおよびプレイヤー識別情報の取り扱い方針を機械可読な形式で返す。
    """
    lang_code = "ja_JP" if (lang or "").lower().startswith("ja") else "en_US"
    return privacy_service.retention_policy_document(lang_code)
