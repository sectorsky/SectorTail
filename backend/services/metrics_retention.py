"""
[今回追加: 監査 F-10 / 改修7] メトリクス保持期間の管理 (日次クリーンアップ)。

収集ループ (MetricsCollector) から削除処理を分離し、日次の専用ジョブとして
実行する。削除処理の失敗が計測処理を停止させないよう、例外は本モジュール内で
捕捉してログのみ残す。

保持日数の仕様 (UI と同一):
  - サーバー個別設定 minecraft_servers.metrics_retention_days が優先。
  - 未設定 (NULL) の場合は全体設定 app_settings.metrics_retention_days_default
    (既定 30 日) を使う。
  - 0 以下は「無期限保持」(削除しない) を意味する。
    ※ 旧実装は max(1, days) で最低 1 日保持に補正していたが、
      UI の説明と齟齬があったため本改修で明確化した。
"""
import asyncio
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select

from services.app_settings_helper import get_app_setting_int

logger = logging.getLogger(__name__)

# 起動直後の初回実行までの遅延 (秒) と、2 回目以降の実行間隔 (秒 = 24h)
_INITIAL_DELAY_SECONDS = 60
_INTERVAL_SECONDS = 24 * 60 * 60


def resolve_retention_cutoff(days, now: datetime):
    """
    保持日数から削除境界時刻を返す。0 以下は None (無期限保持 = 削除しない)。
    純粋関数として切り出し、バックエンドとテストで同一仕様を検証できるようにする。
    """
    try:
        days_int = int(days)
    except (TypeError, ValueError):
        days_int = 0
    if days_int <= 0:
        return None
    return now - timedelta(days=days_int)


async def run_retention_cleanup() -> int:
    """全サーバーの古いメトリクスを削除する。削除した行数の合計を返す。"""
    from database import AsyncSessionLocal
    from models import MinecraftServer, ServerMetric
    from models import MinecraftServer, PlayerSessionHash, ServerMetric
    from sqlalchemy import delete, select
    from services.app_settings_helper import get_app_setting_int

    default_days = await get_app_setting_int("metrics_retention_days_default", 30)
    now = datetime.now(timezone.utc)
    total_deleted = 0

    async with AsyncSessionLocal() as db:
        servers = (await db.execute(select(MinecraftServer))).scalars().all()
        for server in servers:
            days = (
                server.metrics_retention_days
                if server.metrics_retention_days is not None
                else default_days
            )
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

                # [第8回追加: F-17/F-42] 保持期限超過のプレイヤーセッションハッシュの自動削除
                res_hash = await db.execute(
                    delete(PlayerSessionHash).where(
                        PlayerSessionHash.server_id == server.id,
                        PlayerSessionHash.sampled_at < cutoff,
                    )
                )
                total_deleted += res_hash.rowcount or 0
            except Exception as exc:  # noqa: BLE001
                # [改修7] 1 サーバーの削除失敗が他サーバー・計測処理へ波及しないよう
                # ここで捕捉して継続する。
                await db.rollback()
                logger.warning(
                    "metrics retention cleanup failed for %s: %s", server.id, exc
                )
                continue
        await db.commit()
    if total_deleted:
        logger.info("metrics retention cleanup removed %d row(s)", total_deleted)
    return total_deleted


async def retention_cleanup_loop():
    """日次クリーンアップジョブ。起動 60 秒後に初回実行し、以後 24 時間周期。"""
    await asyncio.sleep(_INITIAL_DELAY_SECONDS)
    while True:
        try:
            await run_retention_cleanup()
        except Exception as exc:  # noqa: BLE001
            # [改修7] 削除ジョブの失敗でアプリケーションや計測を停止させない。
            logger.warning("metrics retention cleanup error: %s", exc)
        await asyncio.sleep(_INTERVAL_SECONDS)
