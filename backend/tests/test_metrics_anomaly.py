"""[第8回追加: 監査 F-30] 統計的異常検知エンジン (metrics_anomaly.py) 単体テスト。

テスト対象:
  - 基本統計量計算 (calculate_series_stats) とゼロ除算防止 (effective_std)
  - Zスコア外れ値検知 (detect_zscore_anomaly) と方向別判定 (high/low/both)
  - 急変率・スパイク検知 (detect_spike_anomaly)
  - 短時間バースト欠測検知 (detect_burst_missing)
  - metric_rollups からのプール統計量算出 (calculate_pooled_stats_from_rollups)
  - ボリンジャーバンド計算 (compute_bollinger_bands)
  - 欠測 (None) および非稼働期間 (server_state != 'running') の除外
"""
from datetime import datetime, timezone
import json
from types import SimpleNamespace
import unittest

from services import metrics_anomaly
from services.metrics_anomaly import (
    calculate_pooled_stats_from_rollups,
    calculate_series_stats,
    compute_bollinger_bands,
    detect_burst_missing,
    detect_spike_anomaly,
    detect_zscore_anomaly,
    evaluate_statistical_anomalies,
)

UTC = timezone.utc


def _make_sample(val, state="running", status="ok", tps_st="ok", ts=1700000000.0):
    return SimpleNamespace(
        cpu_percent=val,
        memory_mb=val,
        tps=val,
        player_count=None if val is None else int(val),
        server_state=state,
        collection_status=status,
        tps_status=tps_st,
        sampled_at=datetime.fromtimestamp(ts, UTC),
    )


class TestMetricsAnomaly(unittest.TestCase):
    def test_series_stats_insufficient_samples(self):
        """サンプル数が MIN_SAMPLES (5) 未満の場合は insufficient_data を返す。"""
        res = calculate_series_stats([10.0, 12.0], metric="cpu_percent")
        self.assertEqual(res["status"], "insufficient_data")
        self.assertEqual(res["count"], 2)

    def test_series_stats_zero_variance_protection(self):
        """全サンプルが同一値 (分散 0) でもゼロ除算せず、effective_std >= epsilon を維持する。"""
        values = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
        res = calculate_series_stats(values, metric="player_count")
        self.assertEqual(res["status"], "ok")
        self.assertEqual(res["std"], 0.0)
        self.assertGreaterEqual(res["effective_std"], metrics_anomaly.EPSILON_STD["player_count"])

    def test_series_stats_normal_calculation(self):
        """正常なサンプル列で平均・標準偏差が正確に計算される。"""
        values = [10.0, 20.0, 30.0, 40.0, 50.0]
        res = calculate_series_stats(values, metric="cpu_percent")
        self.assertEqual(res["status"], "ok")
        self.assertAlmostEqual(res["mean"], 30.0)
        self.assertAlmostEqual(res["std"], 15.811, places=3)

    def test_detect_zscore_normal_and_anomaly(self):
        """Z スコア判定: 正常値は False、3-sigma 超過は True。"""
        mean = 50.0
        std = 5.0
        # 正常値: 52.0 (Z = +0.4σ)
        norm = detect_zscore_anomaly(52.0, mean, std, threshold_sigma=3.0, direction="high")
        self.assertFalse(norm["is_anomaly"])
        self.assertEqual(norm["deviation_str"], "+0.4σ")

        # 異常値: 70.0 (Z = +4.0σ >= 3.0σ)
        anom = detect_zscore_anomaly(70.0, mean, std, threshold_sigma=3.0, direction="high")
        self.assertTrue(anom["is_anomaly"])
        self.assertEqual(anom["deviation_str"], "+4.0σ")

    def test_detect_zscore_low_direction_tps(self):
        """TPS などの低下が異常な指標 (direction='low') で、急落が正しく検知される。"""
        mean = 20.0
        std = 0.5
        # TPS 19.8 -> Z = -0.4σ (正常)
        norm = detect_zscore_anomaly(19.8, mean, std, threshold_sigma=3.0, direction="low")
        self.assertFalse(norm["is_anomaly"])

        # TPS 18.0 -> Z = -4.0σ (異常急落)
        anom = detect_zscore_anomaly(18.0, mean, std, threshold_sigma=3.0, direction="low")
        self.assertTrue(anom["is_anomaly"])
        self.assertEqual(anom["deviation_str"], "-4.0σ")

    def test_detect_spike_anomaly(self):
        """急変率判定: 緩やかな変化は False、閾値超過は True。"""
        # 基準 10 人 -> 現在 12 人 (20% 増 < 50%)
        norm = detect_spike_anomaly(12.0, 10.0, threshold_rate=0.50, direction="high", metric="player_count")
        self.assertFalse(norm["is_anomaly"])
        self.assertEqual(norm["rate_percent"], 20.0)

        # 基準 10 人 -> 現在 20 人 (100% 増 >= 50%)
        spike = detect_spike_anomaly(20.0, 10.0, threshold_rate=0.50, direction="high", metric="player_count")
        self.assertTrue(spike["is_anomaly"])
        self.assertEqual(spike["rate_percent"], 100.0)

    def test_detect_burst_missing(self):
        """短時間バースト欠測判定: 正常稼働は False、急増時は True。"""
        # 10サンプル中 1サンプル欠測 (10% < 50%)
        samples_ok = [_make_sample(20.0) for _ in range(9)] + [_make_sample(None, status="failed")]
        res_ok = detect_burst_missing(samples_ok, metric="cpu_percent", window_size=10, burst_threshold=0.50)
        self.assertFalse(res_ok["is_anomaly"])
        self.assertEqual(res_ok["missing_rate"], 0.1)

        # 10サンプル中 6サンプル欠測 (60% >= 50%)
        samples_burst = [_make_sample(20.0) for _ in range(4)] + [_make_sample(None, status="failed") for _ in range(6)]
        res_burst = detect_burst_missing(samples_burst, metric="cpu_percent", window_size=10, burst_threshold=0.50)
        self.assertTrue(res_burst["is_anomaly"])
        self.assertEqual(res_burst["rate_percent"], 60.0)

    def test_evaluate_statistical_anomalies_excludes_stopped_and_null(self):
        """停止中サンプルや欠測サンプルが除外され、有効値のみで正しく判定される。"""
        samples = [
            _make_sample(50.0, ts=100),
            _make_sample(52.0, ts=110),
            _make_sample(None, state="stopped", ts=120),  # 停止中 (除外)
            _make_sample(None, status="failed", ts=130),  # 欠測 (除外)
            _make_sample(48.0, ts=140),
            _make_sample(51.0, ts=150),
            _make_sample(49.0, ts=160),
            _make_sample(80.0, ts=170),  # 突発外れ値
        ]
        res = evaluate_statistical_anomalies(
            samples,
            metric="cpu_percent",
            operator="anomaly_zscore",
            threshold=3.0,
        )
        self.assertTrue(res["breach"])
        self.assertEqual(res["eval_status"], "ok")
        self.assertEqual(res["anomaly_type"], "zscore")
        self.assertGreater(res["z_score"], 3.0)

    def test_pooled_stats_from_rollups(self):
        """metric_rollups の集計データからプールされた平均・分散を正しく計算する。"""
        rollups = [
            SimpleNamespace(
                metrics_json=json.dumps({
                    "cpu_percent": {"avg": 30.0, "min": 20.0, "max": 40.0, "measured_count": 60}
                })
            ),
            SimpleNamespace(
                metrics_json=json.dumps({
                    "cpu_percent": {"avg": 40.0, "min": 30.0, "max": 50.0, "measured_count": 60}
                })
            ),
        ]
        stats = calculate_pooled_stats_from_rollups(rollups, "cpu_percent")
        self.assertEqual(stats["status"], "ok")
        self.assertEqual(stats["count"], 120)
        self.assertAlmostEqual(stats["mean"], 35.0)
        self.assertAlmostEqual(stats["min"], 20.0)
        self.assertAlmostEqual(stats["max"], 50.0)

    def test_compute_bollinger_bands(self):
        """ボリンジャーバンド計算で Upper, Lower, SMA, is_anomaly が正しく生成される。"""
        pts = [_make_sample(50.0, ts=100 + i * 10) for i in range(15)]
        pts.append(_make_sample(95.0, ts=250))  # バンド上限突破

        bands = compute_bollinger_bands(pts, "cpu_percent", window_size=10, k=2.0)
        self.assertEqual(len(bands), 16)
        last_band = bands[-1]
        self.assertEqual(last_band["value"], 95.0)
        self.assertIsNotNone(last_band["upper"])
        self.assertIsNotNone(last_band["lower"])
        self.assertIsNotNone(last_band["sma"])
        self.assertTrue(last_band["is_anomaly"])


if __name__ == "__main__":
    unittest.main()

