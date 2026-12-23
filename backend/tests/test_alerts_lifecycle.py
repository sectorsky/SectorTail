# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Alert engine statistical anomaly detection and evaluation unit tests.
JA: アラートエンジンの統計的異常検知および評価ロジックの単体テスト。
"""

from datetime import datetime, timezone
from types import SimpleNamespace

from services.alert_engine import (
    EVAL_MISSING,
    EVAL_NO_DATA,
    EVAL_NOT_MEASURED,
    EVAL_NOT_RUNNING,
    EVAL_OK,
    compare,
    default_recover_threshold,
    evaluate_samples,
)
from services.alert_events import _is_duplicate, _last_emitted
from services.alert_notify import _FALLBACK_TEMPLATES, mask_url
from services.alert_service import (
    is_valid_transition,
    parse_rule_action,
    parse_rule_channels,
    schedule_allows,
)
from services.audit_service import sanitize_detail

UTC = timezone.utc


def _sample(epoch: float, value, state: str = "running", status: str = "ok", tps_status: str = "ok", duration_ms=50):
    """
    EN: Helper to build a test metric sample object where value=None denotes missing data.
    JA: 欠測をNoneで表現するテスト用メトリクスサンプルオブジェクトを生成するヘルパー。
    """
    return SimpleNamespace(
        sampled_at=datetime.fromtimestamp(epoch, UTC),
        cpu_percent=value,
        memory_mb=value,
        player_count=None if value is None else int(value),
        tps=value,
        mspt=value,
        disk_free_mb=value,
        duration_ms=duration_ms,
        server_state=state,
        collection_status=status,
        tps_status=tps_status,
    )


# ── 閾値境界 ──────────────────────────────────────────────────
def test_compare_boundaries():
    assert compare(90.0, "ge", 90.0) is True  # 境界値を含む
    assert compare(90.0, "gt", 90.0) is False  # 境界値を含まない
    assert compare(90.0, "le", 90.0) is True
    assert compare(90.0, "lt", 90.0) is False
    assert compare(90.0, "eq", 90.0) is True
    assert compare(90.0, "ne", 90.0) is False
    assert compare(90.0, "??", 90.0) is False  # 未知の演算子は fail-safe


def test_threshold_boundary_exact_fires():
    base = datetime(2026, 9, 1, tzinfo=UTC).timestamp()
    samples = [_sample(base + i * 10, 90.0) for i in range(3)]
    res = evaluate_samples(
        samples, metric="cpu_percent", operator="ge", threshold=90.0, duration_seconds=0, nominal_interval_seconds=10
    )
    assert res["breach"] is True
    res2 = evaluate_samples(
        samples, metric="cpu_percent", operator="gt", threshold=90.0, duration_seconds=0, nominal_interval_seconds=10
    )
    assert res2["breach"] is False


# ── 欠測 / 未計測 / 停止を正常値として扱わない ────────────────
def test_missing_sample_is_not_normal():
    base = datetime(2026, 9, 1, tzinfo=UTC).timestamp()
    # 違反 → 欠測 → 違反: 欠測は正常値ではないので連鎖が途切れ、
    # 直近 1 サンプルのみの連鎖 = 持続時間 60 秒未達で発火しない。
    samples = [
        _sample(base, 95.0),
        _sample(base + 10, None),  # 欠測
        _sample(base + 20, 95.0),
    ]
    res = evaluate_samples(
        samples, metric="cpu_percent", operator="ge", threshold=90.0, duration_seconds=60, nominal_interval_seconds=10
    )
    assert res["breach"] is False
    assert res["eval_status"] == EVAL_OK


def test_last_sample_missing_does_not_fire_or_recover():
    base = datetime(2026, 9, 1, tzinfo=UTC).timestamp()
    samples = [_sample(base + i * 10, 95.0) for i in range(5)]
    samples.append(_sample(base + 50, None))  # 直近が欠測
    res = evaluate_samples(
        samples, metric="cpu_percent", operator="ge", threshold=90.0, duration_seconds=0, nominal_interval_seconds=10
    )
    assert res["eval_status"] == EVAL_MISSING
    assert res["breach"] is False
    assert res["recovered"] is False  # 欠測で復旧扱いにしない


def test_stopped_server_is_not_evaluated_as_normal():
    base = datetime(2026, 9, 1, tzinfo=UTC).timestamp()
    samples = [_sample(base, 95.0), _sample(base + 10, None, state="stopped")]
    res = evaluate_samples(
        samples, metric="cpu_percent", operator="ge", threshold=90.0, duration_seconds=0, nominal_interval_seconds=10
    )
    assert res["eval_status"] == EVAL_NOT_RUNNING
    assert res["breach"] is False
    assert res["recovered"] is False  # 停止を復旧として扱わない


def test_not_measured_tps_is_explicit():
    base = datetime(2026, 9, 1, tzinfo=UTC).timestamp()
    samples = [_sample(base, None, tps_status="not_supported")]
    res = evaluate_samples(
        samples, metric="tps", operator="lt", threshold=18.0, duration_seconds=0, nominal_interval_seconds=10
    )
    assert res["eval_status"] == EVAL_NOT_MEASURED
    assert res["breach"] is False


def test_no_data_is_explicit():
    res = evaluate_samples([], metric="cpu_percent", operator="ge", threshold=90.0)
    assert res["eval_status"] == EVAL_NO_DATA
    assert res["breach"] is False


# ── 持続時間条件 ──────────────────────────────────────────────
def test_duration_requires_continuous_breach():
    base = datetime(2026, 9, 1, tzinfo=UTC).timestamp()
    # 5 サンプル × 10 秒 = 連鎖幅 40 + interval 10 = 50 秒 < 60 秒 → 未発火
    samples = [_sample(base + i * 10, 95.0) for i in range(5)]
    res = evaluate_samples(
        samples, metric="cpu_percent", operator="ge", threshold=90.0, duration_seconds=60, nominal_interval_seconds=10
    )
    assert res["breach"] is False
    assert res["reason"] == "breach_pending"
    # 7 サンプル = 60 + 10 = 70 秒 >= 60 秒 → 発火
    samples7 = [_sample(base + i * 10, 95.0) for i in range(7)]
    res7 = evaluate_samples(
        samples7, metric="cpu_percent", operator="ge", threshold=90.0, duration_seconds=60, nominal_interval_seconds=10
    )
    assert res7["breach"] is True


def test_normal_value_breaks_breach_chain():
    base = datetime(2026, 9, 1, tzinfo=UTC).timestamp()
    samples = [_sample(base + i * 10, 95.0) for i in range(6)]
    samples[3] = _sample(base + 30, 10.0)  # 途中に正常値
    res = evaluate_samples(
        samples, metric="cpu_percent", operator="ge", threshold=90.0, duration_seconds=40, nominal_interval_seconds=10
    )
    # 連鎖は直近 2 サンプル (10+10=20 秒) のみ → 未発火
    assert res["breach"] is False


# ── ヒステリシス ──────────────────────────────────────────────
def test_hysteresis_separates_fire_and_recover():
    base = datetime(2026, 9, 1, tzinfo=UTC).timestamp()
    # 発火閾値 90 (ge) → 既定復旧閾値は 85.5 (le)
    assert default_recover_threshold("cpu_percent", "ge", 90.0) == 85.5
    # 値 87: 発火条件は満たさないが復旧条件 (<=85.5) も満たさない → 復旧しない
    samples = [_sample(base + i * 10, 87.0) for i in range(4)]
    res = evaluate_samples(
        samples, metric="cpu_percent", operator="ge", threshold=90.0, duration_seconds=0, nominal_interval_seconds=10
    )
    assert res["breach"] is False
    assert res["recovered"] is False
    # 値 80: 復旧条件を満たす → recovered=True
    samples2 = [_sample(base + i * 10, 80.0) for i in range(4)]
    res2 = evaluate_samples(
        samples2, metric="cpu_percent", operator="ge", threshold=90.0, duration_seconds=0, nominal_interval_seconds=10
    )
    assert res2["recovered"] is True
    # 低いほど悪い指標 (tps < 18) は復旧閾値が 18.9 (上側) になる
    assert abs(default_recover_threshold("tps", "lt", 18.0) - 18.9) < 1e-9


# ── スケジュール (UTC 基準 / DST 非依存) ─────────────────────
def _rule_with_schedule(cfg: dict):
    import json as _json

    return SimpleNamespace(schedule_config=_json.dumps(cfg))


def test_schedule_window_utc_minutes():
    # 09:00-17:00 UTC のウィンドウ。UTC の時刻のみで評価するため
    # DST (ローカルタイムゾーン) の影響を受けない。
    rule = _rule_with_schedule({"enabled": True, "start_minute": 540, "end_minute": 1020})
    inside = datetime(2026, 3, 8, 12, 0, tzinfo=UTC)  # 米国 DST 開始日の 12:00 UTC
    outside = datetime(2026, 3, 8, 18, 0, tzinfo=UTC)  # 同日 18:00 UTC
    assert schedule_allows(rule, inside) is True
    assert schedule_allows(rule, outside) is False


def test_schedule_overnight_window():
    # 22:00-06:00 の日跨ぎウィンドウ
    rule = _rule_with_schedule({"enabled": True, "start_minute": 1320, "end_minute": 360})
    assert schedule_allows(rule, datetime(2026, 9, 1, 23, 0, tzinfo=UTC)) is True
    assert schedule_allows(rule, datetime(2026, 9, 1, 3, 0, tzinfo=UTC)) is True
    assert schedule_allows(rule, datetime(2026, 9, 1, 12, 0, tzinfo=UTC)) is False


def test_schedule_weekday_filter():
    rule = _rule_with_schedule({"enabled": True, "weekdays": [0, 1, 2, 3, 4]})  # 月-金
    monday = datetime(2026, 8, 31, 12, 0, tzinfo=UTC)  # 月曜
    saturday = datetime(2026, 9, 5, 12, 0, tzinfo=UTC)  # 土曜
    assert schedule_allows(rule, monday) is True
    assert schedule_allows(rule, saturday) is False


def test_automation_disabled_or_invalid_is_open():
    assert schedule_allows(_rule_with_schedule({"enabled": False}), datetime.now(UTC)) is True
    assert schedule_allows(SimpleNamespace(schedule_config="not-json"), datetime.now(UTC)) is True
    assert schedule_allows(SimpleNamespace(schedule_config=""), datetime.now(UTC)) is True


# ── インシデント状態遷移 ──────────────────────────────────────
def test_incident_status_transitions():
    assert is_valid_transition("open", "acknowledged") is True
    assert is_valid_transition("open", "in_progress") is True
    assert is_valid_transition("open", "resolved") is True
    assert is_valid_transition("open", "suppressed") is True
    assert is_valid_transition("acknowledged", "in_progress") is True
    assert is_valid_transition("acknowledged", "open") is False
    assert is_valid_transition("in_progress", "acknowledged") is False
    # 終端状態からの再オープン不可
    assert is_valid_transition("resolved", "open") is False
    assert is_valid_transition("suppressed", "open") is False
    assert is_valid_transition("resolved", "resolved") is False


# ── 同一イベントの重複排除 ────────────────────────────────────
def test_event_dedup_window():
    _last_emitted.clear()
    assert _is_duplicate("srv1", "server.start", "") is False  # 1 回目は記録
    assert _is_duplicate("srv1", "server.start", "") is True  # 直後の同一イベントは重複
    assert _is_duplicate("srv1", "server.stop", "") is False  # 別種別は記録
    assert _is_duplicate("srv2", "server.start", "") is False  # 別サーバーは記録


# ── 秘密情報マスキング ────────────────────────────────────────
def test_mask_url_hides_credentials_and_path():
    masked = mask_url("https://user:pass@hooks.example.com/services/T00/B00/secret")
    assert "user" not in masked
    assert "pass" not in masked
    assert "secret" not in masked
    assert "hooks.example.com" in masked
    assert mask_url("") == "***"
    assert mask_url("not a url") == "***"


def test_audit_sanitize_masks_secrets():
    # sanitize_detail はキー名 (password/token/secret/credential 等) で値をマスクする
    # 仕様のため、秘匿フラグメントを含むキーの値が "***" になることを検証する。
    out = sanitize_detail(
        {
            "webhook_url": "https://x/hook",
            "password": "p",
            "api_secret": "s3cr3t",
            "note": "ok",
            "nested": {"access_token": "t0k3n"},
        }
    )
    assert '"p"' not in out  # password 値はマスク
    assert "s3cr3t" not in out  # secret を含むキーの値はマスク
    assert "t0k3n" not in out  # ネストした token 値もマスク
    assert "ok" in out  # 非秘匿の値は保持
    assert "https://x/hook" in out  # キー名に秘匿語を含まない値は保持 (仕様)
    assert "***" in out


def test_notification_templates_contain_no_secrets():
    # 通知テンプレートは i18n 化されており、秘密情報を埋め込む穴がないことを確認。
    for lang, templates in _FALLBACK_TEMPLATES.items():  # noqa: B007
        for key, text in templates.items():  # noqa: B007
            assert "{password" not in text
            assert "{token" not in text
            assert "{webhook" not in text


# ── 通知チャネル検証 ──────────────────────────────────────────
def test_parse_rule_channels_drops_unknown():
    rule = SimpleNamespace(channels='["web", "smtp2", "webhook"]')
    assert parse_rule_channels(rule) == ["web", "webhook"]
    assert parse_rule_channels(SimpleNamespace(channels="broken")) == ["web"]
    assert parse_rule_channels(SimpleNamespace(channels="[]")) == ["web"]


def test_parse_rule_action_whitelist():
    assert parse_rule_action(SimpleNamespace(action_config='{"action": "warning"}')) == "warning"
    assert parse_rule_action(SimpleNamespace(action_config='{"action": "auto_restart"}')) == "none"
    assert parse_rule_action(SimpleNamespace(action_config="broken")) == "none"


# ── 収集遅延指標の属性マッピング ──────────────────────────────
def test_collection_delay_maps_to_duration_ms():
    base = datetime(2026, 9, 1, tzinfo=UTC).timestamp()
    samples = [_sample(base + i * 10, None, duration_ms=9000) for i in range(3)]
    res = evaluate_samples(
        samples,
        metric="collection_delay_ms",
        operator="gt",
        threshold=5000.0,
        duration_seconds=0,
        nominal_interval_seconds=10,
    )
    assert res["breach"] is True
    assert res["current_value"] == 9000.0


# ── 統計的異常検知 (Zスコア / スパイク) / Statistical Anomaly Detection (Z-score / Spike) ───────────
def test_statistical_anomaly_zscore_evaluation():
    """
    EN: Verify that statistical z-score anomaly evaluation triggers on sharp metric spikes.
    JA: 統計的Zスコア異常検知が突発的なスパイクで発火しZスコアを記録することを検証する。
    """
    base = datetime(2026, 9, 1, tzinfo=UTC).timestamp()
    # 平常値系列 (平均 50.0 付近)
    normal_samples = [_sample(base + i * 10, 50.0 + (i % 3) * 1.0) for i in range(10)]
    res_norm = evaluate_samples(
        normal_samples,
        metric="cpu_percent",
        operator="anomaly_zscore",
        threshold=3.0,
        duration_seconds=0,
    )
    assert res_norm["breach"] is False
    assert res_norm["eval_status"] == EVAL_OK

    # 末尾に 90.0 の突発的外れ値を追加
    anom_samples = normal_samples + [_sample(base + 100, 95.0)]
    res_anom = evaluate_samples(
        anom_samples,
        metric="cpu_percent",
        operator="anomaly_zscore",
        threshold=3.0,
        duration_seconds=0,
    )
    assert res_anom["breach"] is True
    assert res_anom["z_score"] is not None
    assert res_anom["z_score"] >= 3.0
    assert "σ" in res_anom["deviation_str"]


def test_statistical_anomaly_spike_evaluation():
    """
    EN: Verify that spike anomaly evaluation detects sudden rates of change.
    JA: 急変率判定により急激な変動が正しく検知されることを検証する。
    """
    base = datetime(2026, 9, 1, tzinfo=UTC).timestamp()
    # 平常時 10 人前後
    samples = [_sample(base + i * 10, 10.0) for i in range(8)]
    # 直近で 25 人 (150% 急変 >= 50% 閾値)
    samples.append(_sample(base + 80, 25.0))
    res = evaluate_samples(
        samples,
        metric="player_count",
        operator="anomaly_spike",
        threshold=50.0,
        duration_seconds=0,
    )
    assert res["breach"] is True
    assert res["current_value"] == 25.0
    assert "%" in res["deviation_str"]


def test_statistical_anomaly_missing_and_stopped_handling():
    """
    EN: Verify that missing samples do not trigger false alerts and stopped samples are excluded.
    JA: 直近サンプルの欠測で誤検知せず、停止中サーバーのサンプルが除外されることを検証する。
    """
    base = datetime(2026, 9, 1, tzinfo=UTC).timestamp()
    samples = [
        _sample(base, 50.0),
        _sample(base + 10, 52.0),
        _sample(base + 20, None, state="stopped"),  # 停止中 (除外)
        _sample(base + 30, 48.0),
        _sample(base + 40, 51.0),
        _sample(base + 50, None),  # 直近欠測
    ]
    res = evaluate_samples(
        samples,
        metric="cpu_percent",
        operator="anomaly_zscore",
        threshold=3.0,
    )
    assert res["breach"] is False
    assert res["eval_status"] == EVAL_MISSING


# ──  サイドメニューアクティブ判定ロジック検証 ──
def is_nav_item_active(item_href: str, all_hrefs: list, pathname: str) -> bool:
    """Frontend isNavItemActive (Sidebar.tsx) と完全同等の純粋関数判定ロジック。"""
    if pathname == item_href:
        return True
    if not pathname.startswith(item_href + "/"):
        return False
    has_longer_match = any(
        other != item_href and (pathname == other or pathname.startswith(other + "/")) and len(other) > len(item_href)
        for other in all_hrefs
    )
    return not has_longer_match


def test_sidebar_active_path_matching():
    """
    EN: Verify that navigation active route matching resolves correctly without prefix collisions.
    JA: ナビゲーションのアクティブルート判定が前方一致衝突を起こさず解決されることを検証する。
    """
    nav_hrefs = ["/dashboard", "/servers", "/analytics", "/alerts", "/alerts/incidents", "/mods", "/files"]

    # 1. /alerts 閲覧時は /alerts のみがアクティブ
    assert is_nav_item_active("/alerts", nav_hrefs, "/alerts") is True
    assert is_nav_item_active("/alerts/incidents", nav_hrefs, "/alerts") is False

    # 2. /alerts/incidents 閲覧時は /alerts/incidents のみがアクティブ (/alerts は非アクティブ)
    assert is_nav_item_active("/alerts", nav_hrefs, "/alerts/incidents") is False
    assert is_nav_item_active("/alerts/incidents", nav_hrefs, "/alerts/incidents") is True

    # 3. /alerts/incidents/detail-123 閲覧時も子パス (/alerts/incidents) のみがアクティブ
    assert is_nav_item_active("/alerts", nav_hrefs, "/alerts/incidents/detail-123") is False
    assert is_nav_item_active("/alerts/incidents", nav_hrefs, "/alerts/incidents/detail-123") is True

    # 4. /alerts/rules/edit-456 閲覧時は /alerts がアクティブ (/alerts/incidents は非アクティブ)
    assert is_nav_item_active("/alerts", nav_hrefs, "/alerts/rules/edit-456") is True
    assert is_nav_item_active("/alerts/incidents", nav_hrefs, "/alerts/rules/edit-456") is False
