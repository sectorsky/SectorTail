"""[第5回追加: 改修8 / 監査 F-40 系] 容量予測の純粋関数。

ディスク増加率 (world_size_mb / disk_free_mb)、メモリ傾向 (memory_mb)、
プレイヤー増加傾向 (player_count) を単純線形回帰で予測する。

設計 (過剰な予測を出さないことを優先):
  - 実測点数が MIN_POINTS 未満、観測期間が MIN_SPAN_DAYS 未満なら
    status='insufficient_data' (予測不能)。
  - 決定係数 R² が MIN_R2 未満なら status='unstable' (傾向が不安定)。
  - 曜日ごとの平均値の分散比 (η²) が SEASONALITY_ETA2 超なら
    status='seasonal' (週次季節性が強く線形予測を信頼できない)。
  - 予測値には計算期間 (窓)、方法 ("linear_regression")、95% 信頼区間
    (lower / upper) を必ず付記する。
  - 外挿は MAX_HORIZON_DAYS まで。DB 非依存の純粋関数。
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Optional, Sequence

MIN_POINTS = 20
MIN_SPAN_DAYS = 3.0
MIN_R2 = 0.20
SEASONALITY_ETA2 = 0.30
MAX_HORIZON_DAYS = 90

SUPPORTED_FORECAST_METRICS = (
    "disk_free_mb",
    "world_size_mb",
    "memory_mb",
    "player_count",
    "disk_used_percent",
)


def _attr(sample: Any, field: str) -> Any:
    if isinstance(sample, dict):
        return sample.get(field)
    return getattr(sample, field, None)


def _ts(dt: datetime) -> float:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def forecast_trend(
    samples: Sequence[Any],
    field: str,
    horizon_days: float,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """線形回帰による傾向予測。

    返り値:
      status: ok / insufficient_data / unstable / seasonal / invalid_metric
      method: "linear_regression" (ok 時)
      window_days / points: 計算に使った期間と実測点数
      slope_per_day / intercept / r2: 回帰係数
      prediction: {at, value, lower, upper} (95% CI) ※ ok 時のみ
      reason: 予測不能の理由コード
    """
    if field not in SUPPORTED_FORECAST_METRICS:
        return {"status": "invalid_metric", "reason": "unsupported_metric", "metric": field}
    if now is None:
        now = datetime.now(timezone.utc)
    horizon_days = max(1.0, min(float(horizon_days or 30), float(MAX_HORIZON_DAYS)))

    pts = []
    for s in samples:
        at = _attr(s, "sampled_at")
        v = _attr(s, field)
        if not isinstance(at, datetime) or v is None:
            continue
        try:
            fv = float(v)
        except (TypeError, ValueError):
            continue
        if fv != fv:
            continue
        pts.append((_ts(at), fv))
    pts.sort()

    base: Dict[str, Any] = {
        "metric": field,
        "points": len(pts),
        "horizon_days": horizon_days,
        "generated_at": now.isoformat(),
    }
    if len(pts) < MIN_POINTS:
        return {**base, "status": "insufficient_data", "reason": "not_enough_points"}
    span_days = (pts[-1][0] - pts[0][0]) / 86400.0
    base["window_days"] = round(span_days, 2)
    if span_days < MIN_SPAN_DAYS:
        return {**base, "status": "insufficient_data", "reason": "window_too_short"}

    # 単純線形回帰 y = a + b*x (x = 先頭からの日数)
    x0 = pts[0][0]
    xs = [(t - x0) / 86400.0 for t, _ in pts]
    ys = [v for _, v in pts]
    n = len(xs)
    xbar = sum(xs) / n
    ybar = sum(ys) / n
    sxx = sum((x - xbar) ** 2 for x in xs)
    if sxx <= 0:
        return {**base, "status": "insufficient_data", "reason": "no_time_variance"}
    sxy = sum((x - xbar) * (y - ybar) for x, y in zip(xs, ys))  # noqa: B905
    slope = sxy / sxx
    intercept = ybar - slope * xbar

    residuals = [y - (intercept + slope * x) for x, y in zip(xs, ys)]  # noqa: B905
    sse = sum(r * r for r in residuals)
    sst = sum((y - ybar) ** 2 for y in ys)
    r2 = 1.0 - (sse / sst) if sst > 0 else 0.0
    rmse = (sse / max(1, n - 2)) ** 0.5

    base.update(
        {
            "method": "linear_regression",
            "slope_per_day": round(slope, 4),
            "intercept": round(intercept, 4),
            "r2": round(r2, 4),
            "rmse": round(rmse, 4),
        }
    )

    # 週次季節性の簡易検出: 曜日平均の分散比 η²
    groups: Dict[int, list] = {}
    for t, v in pts:
        wd = datetime.fromtimestamp(t, tz=timezone.utc).weekday()
        groups.setdefault(wd, []).append(v)
    if len(groups) >= 3:
        grand = ybar
        between = sum(len(g) * ((sum(g) / len(g)) - grand) ** 2 for g in groups.values())
        eta2 = between / sst if sst > 0 else 0.0
        base["seasonality_eta2"] = round(eta2, 4)
        # 季節性が強く、かつ長期傾向の説明力が弱い場合は予測不能
        if eta2 > SEASONALITY_ETA2 and r2 < 0.5:
            return {**base, "status": "seasonal", "reason": "strong_weekly_seasonality"}

    if r2 < MIN_R2:
        return {**base, "status": "unstable", "reason": "low_r2"}

    # 予測点 (horizon 後) と 95% 信頼区間
    xh = xs[-1] + horizon_days
    yhat = intercept + slope * xh
    ci = 1.96 * rmse * (1.0 + 1.0 / n + ((xh - xbar) ** 2) / sxx) ** 0.5
    at = datetime.fromtimestamp(x0 + xh * 86400.0, tz=timezone.utc)
    base["prediction"] = {
        "at": at.isoformat(),
        "value": round(yhat, 2),
        "lower": round(yhat - ci, 2),
        "upper": round(yhat + ci, 2),
    }
    base["status"] = "ok"
    return base


def days_until_threshold(
    samples: Sequence[Any],
    field: str,
    threshold: float,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """「現在傾向のままなら閾値へ到達するまでの日数」(例: ディスク残量 0)。

    予測不能な場合は status を引き継ぎ days=None (推測値を出さない)。
    """
    fc = forecast_trend(samples, field, MAX_HORIZON_DAYS, now=now)
    out: Dict[str, Any] = {
        k: fc.get(k)
        for k in (
            "metric",
            "points",
            "window_days",
            "method",
            "slope_per_day",
            "r2",
            "status",
            "reason",
            "seasonality_eta2",
        )
        if k in fc
    }
    out["threshold"] = threshold
    if fc.get("status") != "ok":
        out["days"] = None
        return out
    slope = fc["slope_per_day"]
    intercept = fc["intercept"]  # noqa: F841
    # 現在値 (最後の実測)
    pts = [
        (_attr(s, "sampled_at"), _attr(s, field))
        for s in samples
        if isinstance(_attr(s, "sampled_at"), datetime) and _attr(s, field) is not None
    ]
    if not pts or slope == 0:
        out["days"] = None
        out["status"] = "unstable"
        out["reason"] = "flat_trend"
        return out
    current = float(pts[-1][1])
    remaining = (threshold - current) / slope
    if remaining < 0:
        # 既に閾値超過、または遠ざかる方向
        out["days"] = 0.0 if (slope > 0) == (threshold > current) else None
        if out["days"] is None:
            out["status"] = "unstable"
            out["reason"] = "moving_away"
        return out
    out["days"] = round(remaining, 1)
    return out
