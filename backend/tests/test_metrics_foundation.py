"""
EN: Unit tests for metrics foundation models, probes, and aggregation math.
JA: メトリクス基盤モデル、プローブ、および集約計算の単体テスト。
"""

from schemas import MetricOut  # noqa: E402

"""EN: Regression tests for metrics foundation.
JA: メトリクス基盤の回帰テスト。

テレメトリ基盤の受け入れ基準項目を検証する:
  - TPS が固定値ではなく実測値または未計測 (not_supported) として返ること
  - プレイヤー数取得失敗と実際の 0 人が区別されること
  - エラーメッセージに秘密情報 (パスワード等) が含まれないこと
  - 保持日数 0 が「無期限保持」を意味すること
  - API 入力検証が負数 / 0 / 過大値 / 未定義粒度を拒否すること
  - MetricOut の timestamp が UTC ISO-8601 で返ること
"""

import asyncio  # noqa: E402
import importlib.util  # noqa: E402
import pathlib  # noqa: E402
from datetime import datetime, timezone  # noqa: E402
from types import SimpleNamespace  # noqa: E402

import pytest  # noqa: E402
from fastapi import HTTPException  # noqa: E402
from services.metrics_probe import (  # noqa: E402
    ERR_NOT_SUPPORTED,
    ERR_TIMEOUT,
    SAFE_ERROR_MESSAGES,
    TPS_MEASURED,
    TPS_NOT_SUPPORTED,
    BedrockMetricsProbe,
    FabricMetricsProbe,
    ForgeMetricsProbe,
    PaperMetricsProbe,
    VanillaMetricsProbe,
    get_probe_for_server,
    safe_error_message,
)
from services.metrics_retention import resolve_retention_cutoff  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "metrics_router_under_test",
    pathlib.Path(__file__).resolve().parent.parent / "routers" / "metrics.py",
)
_mr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mr)
MAX_HOURS = _mr.MAX_HOURS
MAX_LIMIT = _mr.MAX_LIMIT
validate_metrics_query = _mr.validate_metrics_query


class _FakeProc:
    """
    EN: Fake process mock simulating log buffer and command response dispatch.
    JA: ログバッファおよびコマンド応答送信をシミュレートするモックプロセス。
    """

    def __init__(self, scripted_lines=None, send_ok=True):
        self.log_buffer = []
        self._scripted = list(scripted_lines or [])
        self._send_ok = send_ok

    async def send_command(self, command: str) -> bool:
        if not self._send_ok:
            return False
        self.log_buffer.extend(self._scripted)
        return True


def _run(coro):
    return asyncio.run(coro)


# ── TPS 実測パース ────────────────────────────────────────


def test_paper_tps_parsed_from_log():
    proc = _FakeProc(["[12:00:00 INFO]: TPS from last 1m, 5m, 15m: 19.85, 20.0, 20.0"])
    tps, mspt, lag, status, err = _run(PaperMetricsProbe().probe_tps(proc, timeout=1.0))
    assert status == TPS_MEASURED and err is None
    assert tps == pytest.approx(19.85)
    assert mspt is None and lag is None


def test_forge_tps_and_mspt_parsed_from_log():
    proc = _FakeProc(
        [
            "[12:00:00 INFO]: Overall: Mean tick time: 42.5 ms. Mean TPS: 20.0",
        ]
    )
    tps, mspt, lag, status, _ = _run(ForgeMetricsProbe().probe_tps(proc, timeout=1.0))
    assert status == TPS_MEASURED
    assert tps == pytest.approx(20.0)
    assert mspt == pytest.approx(42.5)
    assert lag == pytest.approx(0.0)


def test_tick_lag_is_mspt_over_50ms():
    proc = _FakeProc(
        [
            "[12:00:00 INFO]: Overall: Mean tick time: 80.0 ms. Mean TPS: 12.5",
        ]
    )
    tps, mspt, lag, _, _ = _run(ForgeMetricsProbe().probe_tps(proc, timeout=1.0))
    assert lag == pytest.approx(30.0)


def test_vanilla_tps_is_not_supported_never_fabricated():
    tps, mspt, lag, status, err = _run(VanillaMetricsProbe().probe_tps(_FakeProc(), timeout=1.0))
    assert tps is None and status == TPS_NOT_SUPPORTED
    assert err == ERR_NOT_SUPPORTED


def test_bedrock_tps_is_not_supported():
    _, _, _, status, err = _run(BedrockMetricsProbe().probe_tps(_FakeProc(), timeout=1.0))
    assert status == TPS_NOT_SUPPORTED and err == ERR_NOT_SUPPORTED


def test_unknown_command_maps_to_not_supported():
    proc = _FakeProc(["[12:00:00 INFO]: Unknown or incomplete command, see below for error"])
    _, _, _, status, err = _run(FabricMetricsProbe().probe_tps(proc, timeout=1.0))
    assert status == TPS_NOT_SUPPORTED and err == ERR_NOT_SUPPORTED


def test_tps_timeout_returns_no_value():
    proc = _FakeProc([])  # 応答なし
    tps, _, _, status, err = _run(PaperMetricsProbe().probe_tps(proc, timeout=0.3))
    assert tps is None and status != TPS_MEASURED and err == ERR_TIMEOUT


# ── プレイヤー数: 0 人と取得失敗の区別 ────────────────────


def test_player_count_zero_is_real_zero_not_failure():
    proc = _FakeProc(["[12:00:00 INFO]: There are 0 of a max of 20 players online"])
    count, status, err = _run(PaperMetricsProbe().probe_player_count(proc, timeout=1.0))
    assert count == 0 and status == "ok" and err is None


def test_player_count_bedrock_format():
    proc = _FakeProc(["There are 3/10 players online"])
    count, status, _ = _run(BedrockMetricsProbe().probe_player_count(proc, timeout=1.0))
    assert count == 3 and status == "ok"


def test_player_count_timeout_is_failure_not_zero():
    proc = _FakeProc([])  # 応答なし
    count, status, err = _run(PaperMetricsProbe().probe_player_count(proc, timeout=0.3))
    assert count is None and err == ERR_TIMEOUT


def test_player_count_send_failure_is_failure_not_zero():
    proc = _FakeProc(send_ok=False)
    count, status, err = _run(PaperMetricsProbe().probe_player_count(proc, timeout=1.0))
    assert count is None and err == "command_failed"


# ── 秘密情報の非含有 ─────────────────────────────────────


def test_safe_error_messages_contain_no_secrets():
    for code, message in SAFE_ERROR_MESSAGES.items():
        lowered = message.lower()
        for forbidden in ("password", "token", "secret", "passwd"):
            assert forbidden not in lowered
        # 固定文言以外 (例外文字列・パス) が混入しないことを確認
        assert message == safe_error_message(code)
    assert safe_error_message(None) == ""
    assert safe_error_message("unknown_code") == "metric collection failed"


# ── プローブ選択 ─────────────────────────────────────────


def test_probe_selection_by_server_type():
    assert isinstance(get_probe_for_server("paper"), PaperMetricsProbe)
    assert isinstance(get_probe_for_server("neoforge"), ForgeMetricsProbe)
    assert isinstance(get_probe_for_server("bedrock"), BedrockMetricsProbe)
    assert isinstance(get_probe_for_server(""), VanillaMetricsProbe)
    assert isinstance(get_probe_for_server("unknown-fork"), VanillaMetricsProbe)


# ── 保持日数の仕様 (0 = 無期限保持) ──────────────────────


def test_retention_zero_days_means_keep_forever():
    now = datetime(2026, 9, 1, tzinfo=timezone.utc)
    assert resolve_retention_cutoff(0, now) is None
    assert resolve_retention_cutoff(-5, now) is None
    assert resolve_retention_cutoff(None, now) is None


def test_retention_positive_days_returns_cutoff():
    now = datetime(2026, 9, 1, tzinfo=timezone.utc)
    cutoff = resolve_retention_cutoff(30, now)
    assert cutoff is not None and (now - cutoff).days == 30


# ── API 入力検証 ─────────────────────────────────────────


def _accepts(**kw):
    base = dict(hours=None, start=None, end=None, granularity="raw", limit=2000, offset=0)
    base.update(kw)
    validate_metrics_query(**base)


def _rejects(**kw):
    base = dict(hours=None, start=None, end=None, granularity="raw", limit=2000, offset=0)
    base.update(kw)
    with pytest.raises(HTTPException) as exc_info:
        validate_metrics_query(**base)
    assert exc_info.value.status_code == 422
    return exc_info.value.detail


def test_query_validation_accepts_defaults_and_valid_values():
    _accepts()
    _accepts(hours=1)
    _accepts(hours=MAX_HOURS, limit=MAX_LIMIT, offset=10)


def test_query_validation_rejects_invalid_values():
    assert "invalid_hours" in _rejects(hours=0)
    assert "invalid_hours" in _rejects(hours=-1)
    assert "invalid_hours" in _rejects(hours=MAX_HOURS + 1)
    assert "invalid_limit" in _rejects(limit=0)
    assert "invalid_limit" in _rejects(limit=MAX_LIMIT + 1)
    assert "invalid_offset" in _rejects(offset=-1)
    assert "invalid_granularity" in _rejects(granularity="1h")
    assert "invalid_range" in _rejects(
        start=datetime(2026, 9, 1, tzinfo=timezone.utc),
        end=datetime(2026, 8, 1, tzinfo=timezone.utc),
    )


# ── MetricOut スキーマの API 契約 ────────────────────────


def test_metric_out_serializes_utc_iso_and_nullable_fields():
    m = SimpleNamespace(
        id=1,
        server_id="srv",
        timestamp=datetime(2026, 9, 1, 12, 0, 0),  # naive (SQLite 由来)
        sampled_at=datetime(2026, 9, 1, 12, 0, 0),
        collected_at=datetime(2026, 9, 1, 12, 0, 1),
        duration_ms=250,
        cpu_percent=12.5,
        memory_mb=1024.0,
        player_count=None,  # 欠測
        tps=None,  # 未計測
        mspt=None,
        tick_lag_ms=None,
        server_state="running",
        collection_status="partial",
        error_code="timeout",
        error_message="metric collection timed out",
        tps_status="not_supported",
    )
    out = MetricOut.model_validate(m)
    payload = out.model_dump(mode="json")
    # naive datetime は UTC (+00:00) 付きでシリアライズされる
    assert payload["sampled_at"].endswith("+00:00")
    assert payload["collected_at"].endswith("+00:00")
    assert payload["player_count"] is None
    assert payload["tps"] is None
    assert payload["collection_status"] == "partial"
    assert payload["tps_status"] == "not_supported"
