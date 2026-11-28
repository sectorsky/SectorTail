# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Statistical anomaly detection service calculating Z-scores, spike rates, and Bollinger bands.
JA: Zスコア、急変スパイク率、およびボリンジャーバンドを算出する統計的異常検知サービス。
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence, Tuple

# 統計計算に必要な最小実測サンプル数
MIN_SAMPLES = 5
# デフォルトの感度別 Z スコア閾値 (シグマ値)
SENSITIVITY_SIGMA_MAP = {
    "low": 3.5,  # 偽陽性抑制 (3.5σ)
    "medium": 3.0,  # 標準 (3.0σ: 3-sigma)
    "high": 2.0,  # 早期検知 (2.0σ)
}
# デフォルトの感度別急変率閾値 (相対比率)
SENSITIVITY_SPIKE_MAP = {
    "low": 0.80,  # 80% 急変
    "medium": 0.50,  # 50% 急変
    "high": 0.30,  # 30% 急変
}

# ゼロ除算・無変動時の過剰検知を防ぐ指標別最小標準偏差 (ε)
EPSILON_STD: Dict[str, float] = {
    "cpu_percent": 1.5,  # 1.5% 未満の微小変動はノイズ扱い
    "memory_mb": 16.0,  # 16 MB 未満
    "player_count": 0.8,  # 0.8 人 未満
    "tps": 0.15,  # 0.15 TPS 未満
    "mspt": 1.5,  # 1.5 ms 未満
    "disk_free_mb": 32.0,  # 32 MB 未満
    "uptime_percent": 1.0,  # 1.0% 未満
    "collection_delay_ms": 10.0,
    "missing_rate_percent": 2.0,
}

# 指標の異常方向定義 (high=上昇が異常, low=低下が異常, both=両方向が異常)
METRIC_ANOMALY_DIRECTION: Dict[str, str] = {
    "cpu_percent": "high",
    "memory_mb": "high",
    "tps": "low",  # TPS は低下が異常
    "mspt": "high",  # MSPT は上昇が異常
    "player_count": "both",  # プレイヤーは急増・急減ともに着目
    "disk_free_mb": "low",  # ディスク空きは減少が異常
    "uptime_percent": "low",
    "collection_delay_ms": "high",
    "missing_rate_percent": "high",
}


def _extract_sample_value(sample: Any, field: str) -> Optional[float]:
    """
    EN: Extract numeric float value for target metric from telemetry sample object.
    JA: テレメトリサンプルオブジェクトから対象指標の数値を抽出し、欠測時は None を返す。
    """
    if sample is None:
        return None
    # 停止中や非稼働状態のサンプルは統計計算から除外
    state = getattr(sample, "server_state", None)
    if state is None and isinstance(sample, dict):
        state = sample.get("server_state")
    if state is not None and state != "running":
        return None

    # 指標固有の not_measured / not_supported 判定
    if field == "tps":
        tps_st = getattr(sample, "tps_status", None) if not isinstance(sample, dict) else sample.get("tps_status")
        if tps_st in ("not_measured", "not_supported"):
            return None

    val = getattr(sample, field, None) if not isinstance(sample, dict) else sample.get(field)
    if val is None:
        return None
    try:
        f = float(val)
        return None if math.isnan(f) or math.isinf(f) else f
    except (TypeError, ValueError):
        return None


def calculate_series_stats(values: Sequence[float], metric: str = "") -> Dict[str, Any]:
    """
    EN: Compute mean, standard deviation, and effective standard deviation for sample values.
    JA: 実測値サンプル列から平均値、標準偏差、および実効標準偏差を算出する（純粋関数）。
    """
    n = len(values)
    eps = EPSILON_STD.get(metric, 0.1)
    if n < MIN_SAMPLES:
        return {
            "status": "insufficient_data",
            "count": n,
            "mean": (sum(values) / n) if n > 0 else 0.0,
            "std": 0.0,
            "effective_std": eps,
            "min": min(values) if n > 0 else 0.0,
            "max": max(values) if n > 0 else 0.0,
        }

    mean = sum(values) / n
    variance = sum((x - mean) ** 2 for x in values) / (n - 1 if n > 1 else 1)
    std = math.sqrt(max(0.0, variance))
    effective_std = max(std, eps)

    return {
        "status": "ok",
        "count": n,
        "mean": mean,
        "std": std,
        "effective_std": effective_std,
        "min": min(values),
        "max": max(values),
    }


def calculate_pooled_stats_from_rollups(
    rollups: Sequence[Any],
    field: str,
) -> Dict[str, Any]:
    """
    EN: Rapidly compute pooled mean and standard deviation from metric_rollups pre-aggregated rows.
    JA: 事前集計された metric_rollups 行からプールされた平均および標準偏差を高速算出する。
    """
    total_samples = 0
    sum_product = 0.0
    min_val = float("inf")
    max_val = float("-inf")
    bucket_means: List[Tuple[float, int]] = []

    for r in rollups:
        raw_json = getattr(r, "metrics_json", None) if not isinstance(r, dict) else r.get("metrics_json")
        if not raw_json:
            continue
        try:
            data = raw_json if isinstance(raw_json, dict) else __import__("json").loads(raw_json)
        except Exception:  # noqa: BLE001
            continue
        field_stat = data.get(field)
        if not field_stat or not isinstance(field_stat, dict):
            continue
        cnt = field_stat.get("measured_count") or field_stat.get("sample_count") or 0
        avg = field_stat.get("avg")
        if cnt <= 0 or avg is None:
            continue

        cnt = int(cnt)
        avg = float(avg)
        total_samples += cnt
        sum_product += avg * cnt
        bucket_means.append((avg, cnt))

        if field_stat.get("min") is not None:
            min_val = min(min_val, float(field_stat["min"]))
        if field_stat.get("max") is not None:
            max_val = max(max_val, float(field_stat["max"]))

    eps = EPSILON_STD.get(field, 0.1)
    if total_samples < MIN_SAMPLES:
        return {
            "status": "insufficient_data",
            "count": total_samples,
            "mean": (sum_product / total_samples) if total_samples > 0 else 0.0,
            "std": 0.0,
            "effective_std": eps,
            "min": min_val if min_val != float("inf") else 0.0,
            "max": max_val if max_val != float("-inf") else 0.0,
        }

    pooled_mean = sum_product / total_samples
    # バケット間分散 (Between-bucket variance)
    between_var = sum(cnt * ((avg - pooled_mean) ** 2) for avg, cnt in bucket_means) / total_samples
    std = math.sqrt(max(0.0, between_var))
    effective_std = max(std, eps)

    return {
        "status": "ok",
        "count": total_samples,
        "mean": pooled_mean,
        "std": std,
        "effective_std": effective_std,
        "min": min_val if min_val != float("inf") else pooled_mean,
        "max": max_val if max_val != float("-inf") else pooled_mean,
    }


def detect_zscore_anomaly(
    value: float,
    mean: float,
    effective_std: float,
    threshold_sigma: float = 3.0,
    direction: str = "both",
) -> Dict[str, Any]:
    """
    EN: Detect statistical outlier anomaly for single measurement value against baseline series.
    JA: ベースライン系列に対して単一の測定値の Z スコア外れ値異常を判定検出する。
    """
    z_score = (value - mean) / effective_std if effective_std > 0 else 0.0
    sign_str = f"+{z_score:.1f}σ" if z_score >= 0 else f"{z_score:.1f}σ"

    is_anomaly = False
    if direction == "high":
        is_anomaly = z_score >= threshold_sigma
    elif direction == "low":
        is_anomaly = z_score <= -threshold_sigma
    else:  # both
        is_anomaly = abs(z_score) >= threshold_sigma

    return {
        "is_anomaly": is_anomaly,
        "z_score": round(z_score, 2),
        "deviation_str": sign_str,
        "threshold_sigma": threshold_sigma,
        "direction": direction,
        "mean": round(mean, 2),
        "effective_std": round(effective_std, 2),
    }


def detect_spike_anomaly(
    current_value: float,
    reference_value: float,
    threshold_rate: float = 0.50,
    direction: str = "both",
    metric: str = "",
) -> Dict[str, Any]:
    """
    EN: Detect rapid percentage deviation or sudden spike against moving average or previous value.
    JA: 移動平均または直前値に対する急激な変化率・スパイク異常を判定検出する。
    """
    eps = EPSILON_STD.get(metric, 1.0)
    denominator = max(abs(reference_value), eps)
    delta = current_value - reference_value
    change_rate = delta / denominator
    rate_pct = round(change_rate * 100.0, 1)

    is_anomaly = False
    if direction == "high":
        is_anomaly = change_rate >= threshold_rate
    elif direction == "low":
        is_anomaly = change_rate <= -threshold_rate
    else:  # both
        is_anomaly = abs(change_rate) >= threshold_rate

    sign_str = f"+{rate_pct}%" if rate_pct >= 0 else f"{rate_pct}%"

    return {
        "is_anomaly": is_anomaly,
        "change_rate": round(change_rate, 4),
        "rate_percent": rate_pct,
        "deviation_str": sign_str,
        "current_value": current_value,
        "reference_value": reference_value,
        "threshold_rate": threshold_rate,
        "direction": direction,
    }


def detect_burst_missing(
    samples: Sequence[Any],
    metric: str = "",
    window_size: int = 10,
    burst_threshold: float = 0.50,
) -> Dict[str, Any]:
    """
    EN: Detect short-duration burst of missing telemetry samples within recent monitoring window.
    JA: 直近監視ウィンドウ内における短時間バースト欠測の発生を判定検出する。
    """
    if not samples:
        return {"is_anomaly": False, "missing_rate": 0.0, "missing_count": 0, "total": 0}

    window = samples[-window_size:] if len(samples) >= window_size else samples
    total = len(window)
    missing = 0

    for s in window:
        v = _extract_sample_value(s, metric) if metric else None
        if v is None:
            # メトリクス値がないか、collection_status が ok 以外
            st = getattr(s, "collection_status", None) if not isinstance(s, dict) else s.get("collection_status")
            if st != "ok" or v is None:
                missing += 1

    rate = missing / total if total > 0 else 0.0
    return {
        "is_anomaly": rate >= burst_threshold,
        "missing_rate": round(rate, 2),
        "rate_percent": round(rate * 100.0, 1),
        "missing_count": missing,
        "total": total,
        "burst_threshold": burst_threshold,
        "deviation_str": f"欠測率 {round(rate * 100.0, 1)}%",
    }


def evaluate_statistical_anomalies(
    samples: Sequence[Any],
    metric: str,
    operator: str,
    threshold: float,
    baseline_stats: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    EN: Evaluate comprehensive statistical anomalies across sample series for alerting engine.
    JA: アラート評価エンジン向けに、サンプル列に対する統合的な統計的異常判定を実行する。
    """
    if not samples:
        return {"breach": False, "eval_status": "no_data", "reason": "no_data"}

    last_val = _extract_sample_value(samples[-1], metric)
    if last_val is None:
        return {"breach": False, "eval_status": "missing", "reason": "last_sample_missing"}

    # 有効な過去の実測値を抽出
    valid_values = []
    for s in samples:
        v = _extract_sample_value(s, metric)
        if v is not None:
            valid_values.append(v)

    # ベースライン統計値の確定 (引数に渡されていなければサンプル列から計算)
    # 評価対象 (直近サンプル) による分散汚染 (マスキング効果) を防ぐため、
    # 十分なサンプル数がある場合は直近値を除いた過去系列からベースラインを算出
    baseline_values = valid_values[:-1] if len(valid_values) > MIN_SAMPLES else valid_values
    stats = (
        baseline_stats
        if baseline_stats and baseline_stats.get("status") == "ok"
        else calculate_series_stats(baseline_values, metric)
    )
    if stats.get("status") == "insufficient_data":
        return {
            "breach": False,
            "eval_status": "insufficient_data",
            "reason": "not_enough_samples",
            "current_value": last_val,
        }

    mean = stats["mean"]
    eff_std = stats["effective_std"]
    direction = METRIC_ANOMALY_DIRECTION.get(metric, "both")

    if operator == "anomaly_zscore":
        sigma_th = float(threshold) if threshold > 0 else 3.0
        res = detect_zscore_anomaly(last_val, mean, eff_std, threshold_sigma=sigma_th, direction=direction)
        return {
            "breach": res["is_anomaly"],
            "eval_status": "ok",
            "reason": "anomaly_detected" if res["is_anomaly"] else "normal",
            "current_value": last_val,
            "z_score": res["z_score"],
            "deviation_str": res["deviation_str"],
            "mean": res["mean"],
            "effective_std": res["effective_std"],
            "threshold": sigma_th,
            "anomaly_type": "zscore",
        }

    if operator == "anomaly_spike":
        # threshold は % (例: 50.0) を小数 (0.50) に変換
        rate_th = (float(threshold) / 100.0) if threshold > 1.0 else float(threshold)
        # 比較基準: 直近の短期移動平均 (直近 5 サンプルの平均) または過去平均
        recent_window = valid_values[-6:-1] if len(valid_values) >= 6 else valid_values[:-1]
        ref_val = (sum(recent_window) / len(recent_window)) if recent_window else mean

        res = detect_spike_anomaly(last_val, ref_val, threshold_rate=rate_th, direction=direction, metric=metric)
        return {
            "breach": res["is_anomaly"],
            "eval_status": "ok",
            "reason": "anomaly_detected" if res["is_anomaly"] else "normal",
            "current_value": last_val,
            "change_rate": res["change_rate"],
            "rate_percent": res["rate_percent"],
            "deviation_str": res["deviation_str"],
            "reference_value": res["reference_value"],
            "threshold": rate_th * 100.0,
            "anomaly_type": "spike",
        }

    return {"breach": False, "eval_status": "invalid_operator", "reason": "unsupported_operator"}


def compute_bollinger_bands(
    points: Sequence[Any],
    field: str,
    window_size: int = 15,
    k: float = 2.0,
) -> List[Dict[str, Any]]:
    """
    EN: Compute Bollinger Bands (Upper band, Lower band, Simple Moving Average) across series points.
    JA: 時系列データ点列に対してボリンジャーバンド（上限、下限、移動平均）を算出する。
    """
    results: List[Dict[str, Any]] = []
    values_buffer: List[float] = []
    eps = EPSILON_STD.get(field, 0.1)

    for p in points:
        at = getattr(p, "sampled_at", None) or (p.get("sampled_at") if isinstance(p, dict) else None)
        epoch = 0.0
        if isinstance(at, datetime):
            epoch = at.replace(tzinfo=timezone.utc).timestamp() if at.tzinfo is None else at.timestamp()
        elif isinstance(at, (int, float)):
            epoch = float(at)
        elif isinstance(p, dict) and "epoch" in p:
            epoch = float(p["epoch"])

        v = _extract_sample_value(p, field)
        entry: Dict[str, Any] = {
            "epoch": epoch,
            "epoch_ms": round(epoch * 1000),
            "value": v,
            "upper": None,
            "lower": None,
            "sma": None,
            "eff_std": None,
            "is_anomaly": False,
        }

        if v is not None:
            values_buffer.append(v)
            if len(values_buffer) > window_size:
                values_buffer.pop(0)

            if len(values_buffer) >= max(3, window_size // 2):
                w_len = len(values_buffer)
                w_mean = sum(values_buffer) / w_len
                w_var = sum((x - w_mean) ** 2 for x in values_buffer) / (w_len - 1 if w_len > 1 else 1)
                w_std = math.sqrt(max(0.0, w_var))
                eff_std = max(w_std, eps)

                upper = round(w_mean + k * eff_std, 2)
                lower = round(max(0.0, w_mean - k * eff_std), 2)
                entry["sma"] = round(w_mean, 2)
                entry["upper"] = upper
                entry["lower"] = lower
                entry["eff_std"] = round(eff_std, 6)

                # 帯域外れ判定
                direction = METRIC_ANOMALY_DIRECTION.get(field, "both")
                if direction == "high" and v > upper:
                    entry["is_anomaly"] = True
                elif direction == "low" and v < lower:
                    entry["is_anomaly"] = True
                elif direction == "both" and (v > upper or v < lower):
                    entry["is_anomaly"] = True

        results.append(entry)

    return results
