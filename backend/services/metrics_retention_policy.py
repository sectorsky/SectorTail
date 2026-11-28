# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Data retention policy planner resolving raw and rollup retention windows across servers.
JA: サーバーごとの生データおよび集計データ保持期間ウィンドウを解決・計画する保持ポリシー計画サービス。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

# 既定保持日数 (metrics_retention / metrics_downsample の既定値と一致させる)
DEFAULT_RAW_RETENTION_DAYS = 30
DEFAULT_ROLLUP_RETENTION_DAYS = {"5m": 90, "1h": 366, "1d": 1825}
ROLLUP_GRANULARITIES = ("5m", "1h", "1d")


def normalize_days(value: Any, default: int) -> int:
    """
    EN: Normalize retention days parameter into integer value treating negative numbers as indefinite.
    JA: 保持日数パラメータを整数値へ正規化し、負値は無期限（0）として扱う。
    """
    try:
        if value is None or (isinstance(value, str) and not value.strip()):
            return int(default)
        days = int(str(value).strip())
    except (TypeError, ValueError):
        return int(default)
    return max(0, days)


def retention_cutoff(days: int, now: datetime) -> Optional[datetime]:
    """
    EN: Return UTC cutoff timestamp for retention days parameter (returns None if indefinite).
    JA: 保持日数パラメータから UTC 削除境界時刻を算出し、無期限時は None を返す。
    """
    days = normalize_days(days, 0)
    if days <= 0:
        return None
    return now - timedelta(days=days)


def resolve_raw_retention_days(server_days: Optional[int], default_days: int) -> int:
    """
    EN: Resolve raw telemetry retention days preferring server-specific setting over system default.
    JA: 全体既定設定よりもサーバー個別設定を優先して生テレメトリ保持日数を解決する。
    """
    if server_days is None:
        return normalize_days(default_days, DEFAULT_RAW_RETENTION_DAYS)
    return normalize_days(server_days, DEFAULT_RAW_RETENTION_DAYS)


def resolve_rollup_retention_days(granularity: str, configured: Optional[int]) -> int:
    """
    EN: Resolve rollup telemetry retention days with granularity-specific default fallbacks.
    JA: 粒度別既定フォールバックを用いて集計ロールアップデータの保持日数を解決する。
    """
    default = DEFAULT_ROLLUP_RETENTION_DAYS.get(granularity, 90)
    return normalize_days(configured, default)


@dataclass(frozen=True)
class RetentionTarget:
    """
    EN: Container representing planned retention purge target parameters shared between UI and worker.
    JA: UI プレビュー表示および削除実行ワーカー間で共有される削除計画ターゲットコンテナ。
    """

    layer: str  # "raw" | "rollup"
    granularity: str  # raw は ""、rollup は "5m"/"1h"/"1d"
    server_id: Optional[str]  # None = 全サーバー共通の既定
    server_name: str
    days: int  # 実効保持日数 (0 = 無期限保持)
    cutoff: Optional[datetime]  # None = 削除しない


def plan_raw_retention(
    server_id: Optional[str],
    server_name: str,
    days: int,
    now: datetime,
) -> RetentionTarget:
    """
    EN: Construct retention purge execution plan for raw server_metrics table as pure function.
    JA: 生データ (server_metrics) テーブルに対する削除実行計画を純粋関数として構築する。
    """
    return RetentionTarget(
        layer="raw",
        granularity="",
        server_id=server_id,
        server_name=server_name,
        days=days,
        cutoff=retention_cutoff(days, now),
    )


def plan_rollup_retention(
    granularity: str,
    days: int,
    now: datetime,
) -> RetentionTarget:
    """
    EN: Construct retention purge execution plan for metric_rollups table as pure function.
    JA: 集計データ (metric_rollups) テーブルに対する削除実行計画を純粋関数として構築する。
    """
    return RetentionTarget(
        layer="rollup",
        granularity=granularity,
        server_id=None,
        server_name="",
        days=days,
        cutoff=retention_cutoff(days, now),
    )


def describe_targets(targets: List[RetentionTarget]) -> List[Dict[str, Any]]:
    """削除計画を API レスポンス向けの dict へ変換する (UTC ISO 文字列)。"""
    now = datetime.now(timezone.utc)
    out: List[Dict[str, Any]] = []
    for t in targets:
        out.append(
            {
                "layer": t.layer,
                "granularity": t.granularity,
                "server_id": t.server_id,
                "server_name": t.server_name,
                "days": t.days,
                "unlimited": t.cutoff is None,
                "cutoff_at": t.cutoff.isoformat() if t.cutoff else None,
                "effective_at": now.isoformat(),
            }
        )
    return out
