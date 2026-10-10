"""[第5回追加: 改修6 / 監査 F-38 系] 比較用ベースラインの純粋関数。

前日 / 前週 / 前月 / イベント前後の「同じ指標・同じ粒度・同じ長さの窓」を
比較し、差分・増減率・信頼できるサンプル数を返す。

設計:
  - ベースライン窓の実測サンプル数が MIN_BASELINE_SAMPLES 未満、または
    窓の期待サンプル数に対する充足率が MIN_COVERAGE 未満の場合は
    「推測値を表示しない」= status='insufficient_data' で差分自体を None にする。
  - avg が 0 のベースラインに対する増減率は定義不能のため None (0 除算回避)。
  - DB 非依存の純粋関数 (ルーターとテストで共有)。
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional, Sequence, Tuple

MIN_BASELINE_SAMPLES = 10
MIN_COVERAGE = 0.30  # 期待サンプル数に対する最低充足率

# ベースラインプリセット: 現在窓の開始時刻からのシフト量
BASELINE_PRESETS: Dict[str, timedelta] = {
    "prev_day": timedelta(days=1),
    "prev_week": timedelta(days=7),
    "prev_month": timedelta(days=30),  # 暦月ではなく固定 30 日 (仕様として明記)
}
SUPPORTED_BASELINES = tuple(BASELINE_PRESETS.keys()) + ("event",)


def resolve_baseline_window(
    baseline: str,
    since: datetime,
    until: datetime,
    event_at: Optional[datetime] = None,
) -> Tuple[Optional[datetime], Optional[datetime], Optional[str]]:
    """ベースライン比較窓 [b_since, b_until) を返す。

    event 指定時はイベント時刻を境界に「直前の同長窓」をベースラインとする
    (現在窓はイベント直後の同長窓に再設定される点に注意)。
    不明なプリセット / event 時刻欠落は (None, None, 理由コード)。
    """
    if since.tzinfo is None:
        since = since.replace(tzinfo=timezone.utc)
    if until.tzinfo is None:
        until = until.replace(tzinfo=timezone.utc)
    length = until - since
    if length.total_seconds() <= 0:
        return None, None, "invalid_range"
    if baseline in BASELINE_PRESETS:
        shift = BASELINE_PRESETS[baseline]
        return since - shift, until - shift, None
    if baseline == "event":
        if event_at is None:
            return None, None, "event_not_found"
        if event_at.tzinfo is None:
            event_at = event_at.replace(tzinfo=timezone.utc)
        return event_at - length, event_at, None
    return None, None, "unknown_baseline"


def _attr(sample: Any, field: str) -> Any:
    if isinstance(sample, dict):
        return sample.get(field)
    return getattr(sample, field, None)


def _values(samples: Sequence[Any], field: str) -> Tuple[list, int]:
    """実測値リストと欠測数を返す (None / NaN は欠測)。"""
    vals: list = []
    missing = 0
    for s in samples:
        v = _attr(s, field)
        try:
            fv = float(v) if v is not None else None
        except (TypeError, ValueError):
            fv = None
        if fv is None or fv != fv:
            missing += 1
        else:
            vals.append(fv)
    return vals, missing


def compare_windows(
    current_samples: Sequence[Any],
    baseline_samples: Sequence[Any],
    field: str,
    nominal_interval_seconds: float = 10.0,
) -> Dict[str, Any]:
    """現在窓とベースライン窓を同一指標で比較する。

    返り値:
      status: "ok" | "insufficient_data"
      current / baseline: {avg, min, max, measured_count, missing_count, coverage}
      diff / pct_change: status='ok' のみ数値。それ以外は None (推測値を出さない)。
    """
    cur_vals, cur_missing = _values(current_samples, field)
    base_vals, base_missing = _values(baseline_samples, field)

    def _pack(vals: list, missing: int, total: int) -> Dict[str, Any]:
        srt = sorted(vals)
        return {
            "avg": round(sum(vals) / len(vals), 2) if vals else None,
            "min": round(srt[0], 2) if vals else None,
            "max": round(srt[-1], 2) if vals else None,
            "measured_count": len(vals),
            "missing_count": missing,
            "sample_count": total,
        }

    current = _pack(cur_vals, cur_missing, len(current_samples))
    baseline = _pack(base_vals, base_missing, len(baseline_samples))

    # 充足率の推定 (名目間隔から期待サンプル数を割る)
    expected = max(1, int(len(baseline_samples) or 0))
    if len(baseline_samples) == 0 and nominal_interval_seconds > 0:
        expected = 1  # 窓そのものが空 = データなし
    coverage = (len(base_vals) / expected) if expected else 0.0

    if len(base_vals) < MIN_BASELINE_SAMPLES or coverage < MIN_COVERAGE:
        return {
            "status": "insufficient_data",
            "current": current,
            "baseline": baseline,
            "coverage": round(coverage, 4),
            "diff": None,
            "pct_change": None,
        }

    diff = None
    pct = None
    if current["avg"] is not None and baseline["avg"] is not None:
        diff = round(current["avg"] - baseline["avg"], 2)
        if baseline["avg"] != 0:
            pct = round(diff / baseline["avg"] * 100.0, 2)
    return {
        "status": "ok",
        "current": current,
        "baseline": baseline,
        "coverage": round(coverage, 4),
        "diff": diff,
        "pct_change": pct,
    }
