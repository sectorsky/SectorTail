# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Pure functions evaluating metric thresholds, anomaly detection, and hysteresis recovery conditions.
JA: メトリクス閾値、異常検知、およびヒステリシス復旧条件を評価する純粋関数群。
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

# EN: Metric definitions and breach directions (high or low).
# JA: 指標定義および異常判定方向（high または low）。
# 9 指標をサポートする。unit は通知文 / UI の単位表示に使う。
# direction は「高いほど悪い (high)」か「低いほど悪い (low)」か。
METRIC_DEFS: Dict[str, Dict[str, Any]] = {
    "cpu_percent": {"unit": "%", "direction": "high"},
    "memory_mb": {"unit": "MB", "direction": "high"},
    "tps": {"unit": "", "direction": "low"},
    "mspt": {"unit": "ms", "direction": "high"},
    "player_count": {"unit": "", "direction": "high"},
    "disk_free_mb": {"unit": "MB", "direction": "low"},
    "uptime_percent": {"unit": "%", "direction": "low"},
    "collection_delay_ms": {"unit": "ms", "direction": "high"},
    "missing_rate_percent": {"unit": "%", "direction": "high"},
}
SUPPORTED_METRICS: Tuple[str, ...] = tuple(METRIC_DEFS.keys())

# EN: Supported condition comparison operators.
# JA: サポート対象の条件比較演算子一覧。
OPERATORS: Tuple[str, ...] = (
    "gt",
    "ge",
    "lt",
    "le",
    "eq",
    "ne",
    "anomaly_zscore",
    "anomaly_spike",
)

# ── 重大度 ──────────────────────────────────────────────────────────
SEVERITIES: Tuple[str, ...] = ("info", "warning", "critical")

# EN: Evaluation status codes indicating sample breach or measurement state.
# JA: サンプルの閾値超過または計測状態を示す評価ステータスコード。
EVAL_OK = "ok"  # 条件を満たす (発火中 / 復旧未達)
EVAL_NOT_BREACHING = "not_breaching"  # 値はあるが条件を満たさない (正常)
EVAL_MISSING = "missing"  # 直近サンプルが欠測 (値 None)
EVAL_NOT_MEASURED = "not_measured"  # 指標が計測対象外 (tps_status 等)
EVAL_NO_DATA = "no_data"  # 期間内にサンプルが無い
EVAL_NOT_RUNNING = "not_running"  # サーバー停止中 (正常扱いしない)
EVAL_UNKNOWN = "unknown"  # 上記以外の不定状態


def compare(value: float, operator: str, threshold: float) -> bool:
    """
    EN: Compare value against threshold using operator with fail-safe False fallback.
    JA: 指定された演算子で値と閾値を比較する（未知の演算子は安全側に False を返す）。
    """
    if operator == "gt":
        return value > threshold
    if operator == "ge":
        return value >= threshold
    if operator == "lt":
        return value < threshold
    if operator == "le":
        return value <= threshold
    if operator == "eq":
        return value == threshold
    if operator == "ne":
        return value != threshold
    return False


def default_direction(metric: str) -> str:
    """
    EN: Return default breach direction for metric.
    JA: 指定されたメトリクスの既定の異常方向を返す。
    """
    return str(METRIC_DEFS.get(metric, {}).get("direction", "high"))


def default_recover_threshold(metric: str, operator: str, threshold: float) -> float:
    """
    EN: Calculate default hysteresis recovery threshold separated from breach threshold.
    JA: 発火閾値からヒステリシスを持たせた既定の復旧閾値を算出する。
    """
    if operator in ("gt", "ge"):
        return threshold * 0.95
    if operator in ("lt", "le"):
        return threshold * 1.05
    return threshold


def _metric_value(sample: Any, metric: str) -> Optional[float]:
    """
    EN: Extract numeric metric value from telemetry sample object, returning None if missing.
    JA: テレメトリサンプルオブジェクトから数値指標を取り出し、欠測時は None を返す。
    """
    derived = getattr(sample, "_derived", None)
    if isinstance(derived, dict) and metric in derived:
        v = derived.get(metric)
    else:
        # collection_delay_ms は ServerMetric.duration_ms に対応させる。
        attr = "duration_ms" if metric == "collection_delay_ms" else metric
        v = getattr(sample, attr, None)
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _sample_epoch(sample: Any) -> Optional[float]:
    """
    EN: Return sample timestamp as UTC epoch seconds or None if unavailable.
    JA: サンプルの計測時刻を UTC epoch 秒で取得し、取得不能時は None を返す。
    """
    ts = getattr(sample, "sampled_at", None) or getattr(sample, "timestamp", None)
    if ts is None:
        return None
    try:
        return float(ts.timestamp())
    except (AttributeError, TypeError, ValueError):
        return None


def _sample_status(sample: Any, metric: str) -> Tuple[Optional[float], str]:
    """
    EN: Resolve metric value and sample measurement status (e.g. ok, missing, not_running).
    JA: サンプルの指標値および計測ステータス（ok, missing, not_running 等）を判定して返す。
    """
    server_state = getattr(sample, "server_state", "running")
    if server_state not in ("running", "unreachable"):
        # unreachable は稼働中なのに到達不能 = 収集失敗として値評価は続行する
        # (missing 側で捕捉される)。それ以外の停止系は評価対象外。
        return None, EVAL_NOT_RUNNING

    # 指標固有の not_measured 判定
    if metric == "tps":
        if getattr(sample, "tps_status", "ok") in ("not_measured", "not_supported"):
            return None, EVAL_NOT_MEASURED
    elif metric in ("disk_free_mb",):
        if getattr(sample, "disk_status", "ok") in ("not_measured", "not_supported"):
            return None, EVAL_NOT_MEASURED
    elif metric in ("collection_delay_ms",):
        # duration_ms 未計測
        if getattr(sample, "duration_ms", None) is None:
            return None, EVAL_NOT_MEASURED

    value = _metric_value(sample, metric)
    if value is None:
        return None, EVAL_MISSING
    return value, EVAL_OK


def evaluate_samples(
    samples: List[Any],
    *,
    metric: str,
    operator: str,
    threshold: float,
    duration_seconds: int = 0,
    nominal_interval_seconds: int = 10,
    recover_threshold: Optional[float] = None,
    recover_operator: Optional[str] = None,
    baseline_stats: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    EN: Evaluate series of telemetry samples against threshold rule and duration requirements.
    JA: 一連のテレメトリサンプル列に対して閾値ルールおよび継続時間要件を評価する（純粋関数）。
    """
    now_count = len(samples)
    result: Dict[str, Any] = {
        "eval_status": EVAL_NO_DATA,
        "breach": False,
        "recovered": False,
        "current_value": None,
        "breach_started_at": None,
        "breach_elapsed": 0.0,
        "sample_count": now_count,
        "missing_count": 0,
        "reason": "no_data",
        "z_score": None,
        "deviation_str": "",
    }
    if not samples:
        return result

    duration = max(0, int(duration_seconds or 0))
    interval = max(1, int(nominal_interval_seconds or 1))

    # 直近サンプルの状態 (eval_status) を確定する
    last_value, last_status = _sample_status(samples[-1], metric)
    result["eval_status"] = last_status
    result["current_value"] = last_value

    # 欠測/未計測の総数 (データ品質の可視化用)
    missing = 0
    for s in samples:
        v, st = _sample_status(s, metric)
        if st in (EVAL_MISSING, EVAL_NOT_MEASURED):
            missing += 1
    result["missing_count"] = missing

    # 停止中 / 欠測 / 未計測は「正常」として扱わず、発火も復旧もしない。
    if last_status in (EVAL_NOT_RUNNING, EVAL_MISSING, EVAL_NOT_MEASURED, EVAL_UNKNOWN):
        result["reason"] = last_status
        return result

    # EN: Statistical anomaly operators (anomaly_zscore / anomaly_spike).
    # JA: 統計的異常検知演算子（anomaly_zscore / anomaly_spike）。
    if operator in ("anomaly_zscore", "anomaly_spike"):
        from services.metrics_anomaly import evaluate_statistical_anomalies

        anom = evaluate_statistical_anomalies(
            samples,
            metric=metric,
            operator=operator,
            threshold=threshold,
            baseline_stats=baseline_stats,
        )
        result["eval_status"] = anom.get("eval_status", EVAL_OK)
        result["z_score"] = anom.get("z_score")
        result["deviation_str"] = anom.get("deviation_str", "")
        result["reason"] = anom.get("reason", "anomaly_eval")

        if anom.get("breach"):
            # 持続時間がある場合は違反連鎖を末尾からカウント
            breach_start_idx = len(samples) - 1
            if duration > 0:
                for i in range(len(samples) - 1, -1, -1):
                    sub = evaluate_statistical_anomalies(
                        samples[: i + 1],
                        metric=metric,
                        operator=operator,
                        threshold=threshold,
                        baseline_stats=baseline_stats,
                    )
                    if sub.get("breach"):
                        breach_start_idx = i
                    else:
                        break
                t0 = _sample_epoch(samples[breach_start_idx])
                t1 = _sample_epoch(samples[-1])
                elapsed = ((t1 - t0) + interval) if (t0 is not None and t1 is not None) else interval
                result["breach_started_at"] = t0
                result["breach_elapsed"] = max(0.0, elapsed)
                if elapsed >= duration:
                    result["breach"] = True
                    result["reason"] = "breaching"
                else:
                    result["reason"] = "breach_pending"
            else:
                t0 = _sample_epoch(samples[-1])
                result["breach_started_at"] = t0
                result["breach_elapsed"] = float(interval)
                result["breach"] = True
                result["reason"] = "breaching"
        else:
            result["breach"] = False
            # 統計異常でなければ正常復旧
            result["recovered"] = True
            result["reason"] = "not_breaching"

        return result

    # EN: Detect breach chain by traversing backwards through contiguous violating samples.
    # JA: 末尾から過去へ遡り、連続して閾値を超過しているサンプル連鎖を検出する。
    # 持続時間判定: 連鎖の (最終 - 先頭) + interval >= duration で発火。
    breach_end_idx = -1
    breach_start_idx = -1
    for i in range(len(samples) - 1, -1, -1):
        v, st = _sample_status(samples[i], metric)
        if st != EVAL_OK or v is None:
            break  # 違反連鎖は途切れる (欠測/停止は正常ではないが違反でもない)
        if compare(v, operator, threshold):
            breach_end_idx = breach_end_idx if breach_end_idx >= 0 else i
            breach_start_idx = i
        else:
            break  # 正常値で連鎖終了

    if breach_end_idx >= 0:
        t0 = _sample_epoch(samples[breach_start_idx])
        t1 = _sample_epoch(samples[breach_end_idx])
        if t0 is not None and t1 is not None:
            elapsed = (t1 - t0) + interval
            result["breach_started_at"] = t0
            result["breach_elapsed"] = max(0.0, elapsed)
            if elapsed >= duration:
                result["breach"] = True
                result["reason"] = "breaching"
            else:
                result["reason"] = "breach_pending"  # 持続時間未達
        else:
            result["reason"] = "breach_no_timestamp"
    else:
        result["reason"] = "not_breaching"

    # EN: Evaluate recovery condition with hysteresis to confirm clearance of active breach.
    # JA: アクティブな発火状態を解消するため、ヒステリシスを持たせて復旧条件を評価する。
    # 発火中にのみ意味を持つ。復旧閾値は発火閾値と分離し、
    # 「復旧条件を満たす値が duration の間継続」した場合に復旧とみなす。
    if recover_operator is None:
        # 既定の復旧演算子: high 方向の発火 (gt/ge) → 復旧は lt/le 側、
        # low 方向の発火 (lt/le) → 復旧は gt/ge 側。
        if operator in ("gt", "ge"):
            recover_operator = "le"
        elif operator in ("lt", "le"):
            recover_operator = "ge"
        else:
            recover_operator = "ne"
    if recover_threshold is None:
        recover_threshold = default_recover_threshold(metric, operator, threshold)

    rec_end = -1
    rec_start = -1
    for i in range(len(samples) - 1, -1, -1):
        v, st = _sample_status(samples[i], metric)
        if st != EVAL_OK or v is None:
            break
        if compare(v, recover_operator, recover_threshold):
            rec_end = rec_end if rec_end >= 0 else i
            rec_start = i
        else:
            break
    if rec_end >= 0:
        t0 = _sample_epoch(samples[rec_start])
        t1 = _sample_epoch(samples[rec_end])
        if t0 is not None and t1 is not None and ((t1 - t0) + interval) >= max(0, duration // 2):
            result["recovered"] = True

    result["recover_threshold"] = recover_threshold
    result["recover_operator"] = recover_operator
    return result
