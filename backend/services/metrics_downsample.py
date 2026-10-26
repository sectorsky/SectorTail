"""[第5回追加: 改修4 / 監査 F-09] 長期データのダウンサンプリング基盤。

3 層の保持モデル:
  - 生データ (server_metrics)         : 既存の保持設定 (metrics_retention)。
  - 短期集計 (metric_rollups, 5m/1h)  : metrics_rollup_retention_days_5m / _1h。
  - 長期集計 (metric_rollups, 1d)     : metrics_rollup_retention_days_1d。

既定保持期間 (app_settings で変更可能、0 以下 = 無期限保持):
  metrics_rollup_retention_days_5m = 90
  metrics_rollup_retention_days_1h = 366
  metrics_rollup_retention_days_1d = 1825

再計算方針:
  - 集計は冪等: 既存バケットは DELETE 後に再計算 (同じ入力なら同じ結果)。
  - 計算は「完了済みバケット」のみ (現在進行中のバケットは次回実行で確定)。
  - バケット境界は UTC エポック整列 (5m/1h) / UTC 暦日 (1d)。
    boundary_basis をレスポンス・レポートに明記する。
  - 既存データは壊さない: 生データの削除は既存 retention ジョブのまま、
    集計テーブルは新設テーブルのみ (起動時の冪等マイグレーションで作成)。
  - 起動時に 1 回のバックフィル (過去分の集計作成) を実行し、以後は
    日次ループで追加分のみを集計する。失敗しても計測・保持処理を止めない。

OS 依存処理なし (標準ライブラリ + SQLAlchemy のみ)。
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
    """1 サーバー × 1 粒度 × 指定期間のロールアップを冪等に再計算する。

    完了済みバケットのみを対象とし、既存バケットは削除→再挿入 (冪等)。
    削除→再挿入は同一トランザクション内で行う (呼び出し側で commit)。
    返り値は書き込んだバケット数。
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
    """全サーバー × 全粒度のロールアップを 1 回実行する (独立セッション)。

    前回実行位置 (app_settings.metrics_rollup_cursor_<granularity>) から
    最大 backfill_days ずつ進めるため、初回の大量バックフィルでも
    1 回の実行時間が暴発しない。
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
    """日次ロールアップジョブ。起動直後に 1 回実行し、以後 24 時間周期。

    失敗してもアプリ本体・計測・保持ジョブを停止させない (例外は捕捉)。
    """
    await asyncio.sleep(_INITIAL_DELAY_SECONDS)
    while True:
        try:
            await run_rollup_once()
        except Exception as exc:  # noqa: BLE001
            logger.warning("metrics rollup error: %s", exc)
        await asyncio.sleep(_INTERVAL_SECONDS)
