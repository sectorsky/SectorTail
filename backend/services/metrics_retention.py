# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Telemetry data retention cleaner purging expired raw samples and rollups based on policy limits.
JA: 保持ポリシー制限に基づいて期限切れの生サンプルおよび集計データを削除するクリーンアップサービス。
"""

import asyncio
from datetime import datetime, timedelta, timezone

from core.logging import get_logger
from sqlalchemy import delete, select

from services.app_settings_helper import get_app_setting_int

logger = get_logger("tasks.metrics.retention")

# 起動直後の初回実行までの遅延 (秒) と、2 回目以降の実行間隔 (秒 = 24h)
_INITIAL_DELAY_SECONDS = 60
_INTERVAL_SECONDS = 24 * 60 * 60


def resolve_retention_cutoff(days, now: datetime):
    """
    EN: Calculate UTC cutoff timestamp from retention days integer (returns None if indefinite).
    JA: 保持日数数値から UTC 削除境界時刻を算出し、無期限設定（0以下）時は None を返す。
    """
    try:
        days_int = int(days)
    except (TypeError, ValueError):
        days_int = 0
    if days_int <= 0:
        return None
    return now - timedelta(days=days_int)


async def run_retention_cleanup() -> int:
    """
    EN: Execute single retention purge cycle across all servers returning total count of deleted rows.
    JA: 全サーバーの古いテレメトリデータを削除するクリーンアップサイクルを実行し削除行数を返す。
    """
    from database import AsyncSessionLocal
    from models import MetricRollup, MinecraftServer, PlayerSessionHash, ServerMetric

    from services import metrics_retention_policy

    default_days = await get_app_setting_int("metrics_retention_days_default", 30)
    now = datetime.now(timezone.utc)
    total_deleted = 0

    async with AsyncSessionLocal() as db:
        servers = (await db.execute(select(MinecraftServer))).scalars().all()
        for server in servers:
            days = server.metrics_retention_days if server.metrics_retention_days is not None else default_days
            cutoff = resolve_retention_cutoff(days, now)
            if cutoff is None:
                continue  # 0 日 = 無期限保持
            try:
                result = await db.execute(
                    delete(ServerMetric).where(
                        ServerMetric.server_id == server.id,
                        # sampled_at 優先、旧データは timestamp で判定する。
                        ServerMetric.sampled_at < cutoff,
                    )
                )
                total_deleted += result.rowcount or 0

                # EN: Automatically purge expired player session hashes past the retention cutoff.
                # JA: 保持期限を超過したプレイヤーセッションハッシュレコードを自動削除する。
                res_hash = await db.execute(
                    delete(PlayerSessionHash).where(
                        PlayerSessionHash.server_id == server.id,
                        PlayerSessionHash.sampled_at < cutoff,
                    )
                )
                total_deleted += res_hash.rowcount or 0
            except Exception as exc:  # noqa: BLE001
                # 1 サーバーの削除失敗が他サーバー・計測処理へ波及しないよう
                # ここで捕捉して継続する。
                await db.rollback()
                logger.warning("metrics retention cleanup failed for %s: %s", server.id, exc)
                continue

        # EN: Purge expired rollup buckets aligned with granularity retention policy.
        # JA: 粒度別の保持ポリシー設定に沿って期限切れの集計ロールアップデータを削除する。
        for gran in metrics_retention_policy.ROLLUP_GRANULARITIES:
            r_days = await get_app_setting_int(
                f"metrics_rollup_retention_days_{gran}",
                metrics_retention_policy.DEFAULT_ROLLUP_RETENTION_DAYS[gran],
            )
            r_cutoff = resolve_retention_cutoff(r_days, now)
            if r_cutoff is None:
                continue
            try:
                res_rollup = await db.execute(
                    delete(MetricRollup).where(
                        MetricRollup.granularity == gran,
                        MetricRollup.bucket_start < r_cutoff,
                    )
                )
                total_deleted += res_rollup.rowcount or 0
            except Exception as exc:  # noqa: BLE001
                await db.rollback()
                logger.warning("metrics rollup retention cleanup failed for %s: %s", gran, exc)
                continue
        await db.commit()
    if total_deleted:
        logger.info("metrics retention cleanup removed %d row(s)", total_deleted)
    return total_deleted


async def retention_cleanup_loop():
    """
    EN: Daily daemon task executing retention cleanup 60 seconds after startup and recurring daily.
    JA: 起動60秒後に初回実行し、以降24時間周期で実行される日次保持期間クリーンアップ常駐ループ。
    """
    await asyncio.sleep(_INITIAL_DELAY_SECONDS)
    while True:
        try:
            await run_retention_cleanup()
        except Exception as exc:  # noqa: BLE001
            # 削除ジョブの失敗でアプリケーションや計測を停止させない。
            logger.warning("metrics retention cleanup error: %s", exc)
        await asyncio.sleep(_INTERVAL_SECONDS)
