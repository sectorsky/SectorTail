"""[第6回追加: 指示1, 3, 4 / 監査 F-41, F-42, C-15] メトリクス運用管理 API。

「複数ユーザー・複数サーバーで安全に運用できる最終品質」のための管理系 API を集約する。

エンドポイント:
  - GET  /api/metrics/org/summary      : 組織横断の権限スコープ済み集計 (F-41)
  - GET  /api/metrics/retention/policy : 保持方針と削除プレビュー (C-15 / 指示4)
  - GET  /api/metrics/privacy/policy   : 個人情報方針の機械可読な記述 (F-42 / 指示3)
  - POST /api/metrics/retention/run    : 保持削除の即時実行 (冪等・監査記録)

権限の最終強制はすべてバックエンドで行う:
  - org/summary は menu.metrics.read + サーバーごとの server.metrics.read。
    権限を持たないサーバーは一覧から完全に除外し (403 ではなくフィルタ)、
    サーバーの存在自体を漏らさない (excluded_servers で件数のみ示す)。
  - retention/run は menu.settings.write (保持設定の変更と同等の管理操作)。
    権限変更・拒否は FastAPI 側の require_permission が 403 を返し、
    本ルーターは実行結果を監査ログへ記録する。

OS 依存処理なし (標準ライブラリ + SQLAlchemy のみ。Windows / Ubuntu / Termux 共通)。
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.security import get_current_user, require_permission
from database import get_db
from models import MetricRollup, MinecraftServer, ServerMetric
from services import audit_service
from services import permission_service as perms
from services import privacy_service
from services.app_settings_helper import get_app_setting_int
from services import metrics_retention, metrics_retention_policy

logger = logging.getLogger(__name__)

router = APIRouter()

# 組織サマリーで 1 サーバーあたり集計に使う直近ウィンドウ (時間)
_ORG_SUMMARY_WINDOW_HOURS = 24


# ──────────────────────────────────────────────────────────────
# [指示1 / F-41] 組織横断サマリー (権限スコープ済み)
# ──────────────────────────────────────────────────────────────
@router.get("/org/summary")
@router.get("/organization/summary")
async def get_org_summary(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_permission("menu.metrics.read")),
):
    """権限を持つサーバーのみを対象にした組織横断メトリクス集計を返す。

    複数ユーザー・複数サーバー環境で「自分が見てよい範囲の全体像」を提供する。
    権限の無いサーバーは集計・件数の双方から除外し、存在を推測させない
    (除外件数は excluded_servers で示すが、どのサーバーかは返さない)。
    """
    is_admin = getattr(current_user, "role", "user") == "admin"
    allowed = await perms.allowed_server_ids(db, current_user)
    servers = (await db.execute(select(MinecraftServer))).scalars().all()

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
            ok = await perms.user_has_server_permission(
                db, current_user, "server.metrics.read", s.id
            )
            if not ok:
                continue  # メトリクス閲覧権限なし: 集計対象からも除外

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
            {
                "server_id": s.id,
                "name": s.name,
                "display_name": s.display_name or "",
                "running": is_running,
                "player_count": players,
                "cpu_percent": latest.cpu_percent if latest else None,
                "memory_mb": latest.memory_mb if latest else None,
                "cpu_percent": cpu,
                "memory_mb": mem,
                "tps": latest.tps if latest else None,
                "last_sampled_at": (
                    latest.sampled_at.isoformat() if latest and latest.sampled_at else None
                ),
            }
        )

    server_count = len(items)
    uptime_pct = round((running_count / server_count * 100.0), 1) if server_count > 0 else 0.0

    return {
        "generated_at": now.isoformat(),
        "server_count": len(items),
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


# ──────────────────────────────────────────────────────────────
# [指示4 / C-15] 保持ポリシー + 削除プレビュー + 即時実行
# ──────────────────────────────────────────────────────────────
@router.get("/retention/policy")
async def get_retention_policy(
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_permission("menu.metrics.read")),
):
    """現在の保持設定と「変更後にいつ何が削除されるか」のプレビューを返す。

    UI の保持日数入力と同じ実効値 (0 = 無期限保持) をここで解決し、
    各層 (生データ / 粒度別集計) ごとに cutoff 時刻と削除予定件数を返す。
    バックエンドの実効値と UI の説明が一致することを API で保証する。
    """
    now = datetime.now(timezone.utc)
    default_days = await get_app_setting_int("metrics_retention_days_default", 30)

    servers = (await db.execute(select(MinecraftServer))).scalars().all()
    targets: List[metrics_retention_policy.RetentionTarget] = []

    # 生データ (server_metrics): サーバー個別設定 → 全体既定。
    for s in servers:
        days = metrics_retention_policy.resolve_raw_retention_days(
            s.metrics_retention_days, default_days
        )
        targets.append(
            metrics_retention_policy.plan_raw_retention(s.id, s.name, days, now)
        )

    # 集計データ (metric_rollups): 粒度別設定。
    for gran in metrics_retention_policy.ROLLUP_GRANULARITIES:
        conf = await get_app_setting_int(
            f"metrics_rollup_retention_days_{gran}",
            metrics_retention_policy.DEFAULT_ROLLUP_RETENTION_DAYS[gran],
        )
        targets.append(metrics_retention_policy.plan_rollup_retention(gran, conf, now))

    # 削除予定件数 (cutoff が確定しているターゲットのみ)
    plan = metrics_retention_policy.describe_targets(targets)
    for t, out in zip(targets, plan):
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
        "zero_days_meaning": "keep_forever",  # 0 日 = 無期限保持 (削除しない)
        "default_raw_days": default_days,
        "targets": plan,
        "privacy": privacy_service.retention_policy_document(),
    }


@router.post("/retention/run")
async def run_retention_now(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_permission("menu.settings.write")),
):
    """保持削除ジョブを即時実行する (冪等)。

    実行結果 (削除行数) を監査ログへ記録し、削除処理を監査可能にする。
    削除ロジック自体は metrics_retention.run_retention_cleanup が
    サーバー単位で例外を隔離する冪等設計のため、再実行しても安全。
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


# ──────────────────────────────────────────────────────────────
# [指示3 / F-42] 個人情報方針の公開 (設定画面の説明表示用)
# ──────────────────────────────────────────────────────────────
@router.get("/privacy/policy")
async def get_privacy_policy(
    lang: Optional[str] = None,
    current_user=Depends(get_current_user),
):
    """プレイヤー識別情報の取り扱い方針を機械可読な dict で返す。

    UI は返り値の数値 (保持日数・ローテーション周期) と i18n キーを組み合わせて
    方針説明を表示する。ポリシー値の単一ソースは services/privacy_service.py。
    """
    lang_code = "ja_JP" if (lang or "").lower().startswith("ja") else "en_US"
    return privacy_service.retention_policy_document(lang_code)
