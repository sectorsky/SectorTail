"""[第6回追加: 指示4 / 監査 C-15 最終化] メトリクス保持ポリシーの解決と削除プレビュー。

保持日数の仕様を「表示・計算・削除」の 3 箇所で同一にするための純粋関数群。
- 0 日の意味: 「無期限保持 (削除しない)」。UI の説明文・バックエンドの実効値・
  プレビュー API の 3 者でこの意味を一致させる (旧実装の max(1, days) 補正は
  第1回で廃止済みであり、本モジュールで契約を固定する)。
- 削除対象:
    生データ (server_metrics)        : サーバー個別設定 → 全体既定 (30 日)。
    集計データ (metric_rollups)      : 粒度別 (5m=90 / 1h=366 / 1d=1825 日)。
  いずれも 0 以下は無期限保持。
- resolve_* / plan_* は DB・asyncio に依存しない純粋関数とし、
  テストと API と削除ジョブで同一ロジックを共有する。

OS 依存処理なし (標準ライブラリのみ。Windows / Ubuntu / Termux 共通)。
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
    """保持日数を整数へ正規化する。None/変換不能は default。負値は 0 (無期限) 扱い。"""
    try:
        if value is None or (isinstance(value, str) and not value.strip()):
            return int(default)
        days = int(str(value).strip())
    except (TypeError, ValueError):
        return int(default)
    return max(0, days)


def retention_cutoff(days: int, now: datetime) -> Optional[datetime]:
    """保持日数から削除境界時刻 (UTC) を返す。0 以下は None (無期限 = 削除しない)。

    0 日の意味を「即時削除」ではなく「無期限保持」に固定する契約。
    (UI ヒント・本関数・metrics_retention.resolve_retention_cutoff が同一仕様)
    """
    days = normalize_days(days, 0)
    if days <= 0:
        return None
    return now - timedelta(days=days)


def resolve_raw_retention_days(server_days: Optional[int], default_days: int) -> int:
    """生データ保持日数を解決する。サーバー個別設定が未設定 (None) なら全体既定。"""
    if server_days is None:
        return normalize_days(default_days, DEFAULT_RAW_RETENTION_DAYS)
    return normalize_days(server_days, DEFAULT_RAW_RETENTION_DAYS)


def resolve_rollup_retention_days(granularity: str, configured: Optional[int]) -> int:
    """集計データの保持日数を解決する (粒度別既定値付き)。"""
    default = DEFAULT_ROLLUP_RETENTION_DAYS.get(granularity, 90)
    return normalize_days(configured, default)


@dataclass(frozen=True)
class RetentionTarget:
    """削除対象 1 件分の計画 (表示と削除ジョブで共有する)。"""

    layer: str            # "raw" | "rollup"
    granularity: str      # raw は ""、rollup は "5m"/"1h"/"1d"
    server_id: Optional[str]  # None = 全サーバー共通の既定
    server_name: str
    days: int             # 実効保持日数 (0 = 無期限保持)
    cutoff: Optional[datetime]  # None = 削除しない


def plan_raw_retention(
    server_id: Optional[str],
    server_name: str,
    days: int,
    now: datetime,
) -> RetentionTarget:
    """生データ (server_metrics) の削除計画を作る (純粋関数)。"""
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
    """集計データ (metric_rollups) の削除計画を作る (純粋関数)。"""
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
