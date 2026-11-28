# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Telemetry rollup and downsampling service maintaining daily, hourly, and 5-minute aggregations.
JA: 日次、1時間、および5分足集計データを生成・管理するテレメトリロールアップサービス。
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from core.logging import get_logger
from sqlalchemy import delete, select

from services.app_settings_helper import get_app_setting_int
from services.metrics_aggregation import (
    AGGREGATABLE_FIELDS,
    aggregate_buckets,
    bucket_floor,
)

logger = get_logger("tasks.metrics.downsample")

# 既定保持期間 (日)。0 以下 = 無期限保持。
DEFAULT_RETENTION_5M = 90
DEFAULT_RETENTION_1H = 366
DEFAULT_RETENTION_1D = 1825

_INITIAL_DELAY_SECONDS = 90
_INTERVAL_SECONDS = 24 * 60 * 60
# 1 回の実行でサーバーごとに遡る最大日数 (バックフィル分割)
_BACKFILL_MAX_DAYS_PER_RUN = 31


def _retention_cutoff(days: int, now: datetime) -> Optional[datetime]:
    if days <= 0:
        return None
    return now - timedelta(days=days)


async def rollup_server(
    db,
    server_id: str,
    granularity: str,
    window_start: datetime,
    window_end: datetime,
) -> int:
    """
    EN: Recompute rollups for single server, granularity, and time range idempotently.
    JA: 単一サーバー、指定粒度、および期間に対する集計ロールアップを冪等に再計算する。
    """
    from models import MetricRollup, ServerMetric

    now = datetime.now(timezone.utc)
    # 現在進行中のバケットは対象外 (確定後に集計)
    current_bucket_start = bucket_floor(now, granularity)
    if window_end > current_bucket_start:
        window_end = current_bucket_start
    if window_end <= window_start:
        return 0

    rows = (
        (
            await db.execute(
                select(ServerMetric)
                .where(ServerMetric.server_id == server_id)
                .where(ServerMetric.sampled_at >= window_start)
                .where(ServerMetric.sampled_at < window_end)
                .order_by(ServerMetric.sampled_at)
            )
        )
        .scalars()
        .all()
    )
    if not rows:
        return 0

    result = aggregate_buckets(
        rows,
        AGGREGATABLE_FIELDS,
        granularity,
        "UTC",
        since=window_start,
        until=window_end,
    )
    buckets: List[Dict[str, Any]] = result["buckets"]
    if not buckets:
        return 0

    # 冪等: 既存バケットを消してから再挿入 (既存データの書き換えはしない)
    first = buckets[0]["bucket_start"]
    last = buckets[-1]["bucket_start"]
    await db.execute(
        delete(MetricRollup).where(
            MetricRollup.server_id == server_id,
            MetricRollup.granularity == granularity,
            MetricRollup.bucket_start >= first,
            MetricRollup.bucket_start <= last,
        )
    )
    written = 0
    for b in buckets:
        if b["sample_count"] == 0:
            continue  # 空バケットは保存しない (集計範囲は API 側で連続生成)
        db.add(
            MetricRollup(
                server_id=server_id,
                granularity=granularity,
                bucket_start=b["bucket_start"],
                sample_count=b["sample_count"],
                metrics_json=json.dumps(b["metrics"], ensure_ascii=False),
                quality=b["quality"],
                computed_at=now,
            )
        )
        written += 1
    return written


async def run_rollup_once(backfill_days: int = _BACKFILL_MAX_DAYS_PER_RUN) -> Dict[str, int]:
    """
    EN: Execute single rollup cycle across all servers and granularities in independent DB session.
    JA: 独立した DB セッションを用いて全サーバー・全粒度の集計ロールアップを1回実行する。
    """
    from database import AsyncSessionLocal
    from models import AppSetting, MinecraftServer

    from services.app_settings_helper import get_app_setting

    stats = {"5m": 0, "1h": 0, "1d": 0}
    now = datetime.now(timezone.utc)

    async with AsyncSessionLocal() as db:
        servers = (await db.execute(select(MinecraftServer.id))).scalars().all()
        for gran, default_ret in (
            ("5m", DEFAULT_RETENTION_5M),
            ("1h", DEFAULT_RETENTION_1H),
            ("1d", DEFAULT_RETENTION_1D),
        ):
            retention = await get_app_setting_int(f"metrics_rollup_retention_days_{gran}", default_ret)
            cutoff = _retention_cutoff(retention, now)

            cursor_key = f"metrics_rollup_cursor_{gran}"
            cursor_raw = await get_app_setting(cursor_key)
            try:
                cursor = datetime.fromisoformat(cursor_raw) if cursor_raw else None
            except ValueError:
                cursor = None
            if cursor is not None and cursor.tzinfo is None:
                cursor = cursor.replace(tzinfo=timezone.utc)
            if cursor is None:
                # 初回: 保持期間の起点 (無期限なら直近 backfill_days) から開始
                cursor = cutoff or (now - timedelta(days=backfill_days))
                cursor = bucket_floor(cursor, gran)
            window_end = min(bucket_floor(cursor, gran) + timedelta(days=backfill_days), now)

            for sid in servers:
                try:
                    stats[gran] += await rollup_server(db, sid, gran, cursor, window_end)
                except Exception as exc:  # noqa: BLE001
                    await db.rollback()
                    logger.warning("rollup failed (%s/%s): %s", sid, gran, exc)

            # カーソル前進 (冪等: 再実行しても同じ窓を再計算するだけ)。
            # merge で upsert し、2 回目以降の実行で主キー衝突しないようにする。
            await db.merge(AppSetting(key=cursor_key, value=window_end.isoformat()))
            await db.commit()

            # 保持期間超過分の集計行を削除 (集計層の retention)
            if cutoff is not None:
                from models import MetricRollup

                await db.execute(
                    delete(MetricRollup).where(
                        MetricRollup.granularity == gran,
                        MetricRollup.bucket_start < cutoff,
                    )
                )
                await db.commit()
    if any(stats.values()):
        logger.info("metrics rollup written: %s", stats)
    return stats


async def rollup_loop():
    """
    EN: Daily daemon task executing rollup calculation at startup and recurring 24-hour intervals.
    JA: 起動直後および以降24時間周期で集計計算を実行する日次バックグラウンド常駐ループ。
    """
    await asyncio.sleep(_INITIAL_DELAY_SECONDS)
    while True:
        try:
            await run_rollup_once()
        except Exception as exc:  # noqa: BLE001
            logger.warning("metrics rollup error: %s", exc)
        await asyncio.sleep(_INTERVAL_SECONDS)
