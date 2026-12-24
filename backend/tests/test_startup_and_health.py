# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Unit and integration tests for backend startup health state, gate HTTP server, and recovery supervisor.
JA: 起動ヘルス状態、一時待機 HTTP サーバー、および段階的自動復旧スーパーバイザーの検証テスト群。
"""

from __future__ import annotations

import asyncio
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from core.startup_state import (
    get_startup_snapshot,
    mark_ready,
    mark_shutting_down,
    reset_startup_state,
    set_startup_phase,
)
from httpx import ASGITransport, AsyncClient

from scripts import startup_gate_template
from scripts.startup_gate_server import StartupGateServer
from scripts.startup_supervisor import (
    decide_recovery_action,
    has_rollback_snapshot,
    is_frontend_build_valid,
    log_supervisor_event,
    probe_backend_health,
    probe_frontend_health,
)

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


def test_startup_state_transitions():
    """
    EN: Verify startup_state phase transitions between db_init, ready, and shutting_down.
    JA: startup_state の起動フェーズ遷移 (db_init -> ready -> shutting_down -> reset) を検証します。
    """
    try:
        set_startup_phase("db_init", database="starting", services="starting")
        snap = get_startup_snapshot()
        assert snap["phase"] == "db_init"
        assert snap["ready"] is False
        assert snap["checks"]["database"] == "starting"

        mark_ready()
        snap_ready = get_startup_snapshot()
        assert snap_ready["phase"] == "ready"
        assert snap_ready["ready"] is True
        assert snap_ready["checks"] == {"database": "ok", "services": "ok"}

        mark_shutting_down()
        snap_down = get_startup_snapshot()
        assert snap_down["phase"] == "shutting_down"
        assert snap_down["ready"] is False
    finally:
        reset_startup_state()


def test_health_endpoints_reflect_startup_and_db_checks(monkeypatch: pytest.MonkeyPatch):
    """
    EN: Verify /api/system/health and /api/health report starting phase, ready ok, and degraded DB states.
    JA: /api/system/health および /api/health が起動中・正常・DB 障害の各状態を正しく返すことを検証します。
    """
    from main import app as real_app
    from routers import system as system_router

    async def _run() -> None:
        async with AsyncClient(transport=ASGITransport(app=real_app), base_url="http://testserver") as client:
            try:
                set_startup_phase("seeding", database="ok", services="starting")
                res_starting = await client.get("/api/system/health")
                assert res_starting.status_code == 200
                assert res_starting.headers.get("cache-control") == "no-store"
                body_starting = res_starting.json()
                assert body_starting["status"] == "starting"
                assert body_starting["ready"] is False
                assert body_starting["phase"] == "seeding"

                res_root_starting = await client.get("/api/health")
                assert res_root_starting.status_code == 200
                assert res_root_starting.json()["status"] == "starting"
                assert res_root_starting.json()["ready"] is False

                mark_ready()
                res_ok = await client.get("/api/system/health")
                assert res_ok.status_code == 200
                body_ok = res_ok.json()
                assert body_ok["status"] == "ok"
                assert body_ok["ready"] is True
                assert body_ok["checks"]["database"] == "ok"

                # EN: Simulate failing database session to verify degraded status reporting.
                # JA: データベース疎通例外時に degraded へ遷移することを検証します。
                class _BrokenSession:
                    async def __aenter__(self):
                        raise RuntimeError("db unavailable")

                    async def __aexit__(self, *_args):
                        return False

                monkeypatch.setattr(system_router, "AsyncSessionLocal", lambda: _BrokenSession())
                res_deg = await client.get("/api/system/health")
                assert res_deg.status_code == 200
                body_deg = res_deg.json()
                assert body_deg["status"] == "degraded"
                assert body_deg["ready"] is False
                assert body_deg["checks"]["database"] == "error"
            finally:
                reset_startup_state()

    asyncio.run(_run())


def test_supervisor_build_rollback_and_recovery_decisions(tmp_path: Path):
    """
    EN: Verify build validation, path-safe snapshot detection, supervisor logs, and staged recovery matrix.
    JA: ビルド状態確認・パストラバーサル安全なロールバック検知・段階的復旧分岐マトリクスを検証します。
    """
    assert is_frontend_build_valid(tmp_path) is False
    server_dir = tmp_path / "frontend" / ".next" / "server"
    server_dir.mkdir(parents=True)
    (tmp_path / "frontend" / ".next" / "BUILD_ID").write_text("build-123\n", encoding="utf-8")
    assert is_frontend_build_valid(tmp_path) is True

    # EN: Validate path-traversal guard in rollback snapshot detection.
    # JA: 不正なディレクトリトラバーサル指定が拒否され、正常スナップショットのみ検知されることを確認します。
    backups_root = tmp_path / "data" / "update_backups"
    backups_root.mkdir(parents=True)
    (backups_root / "latest_backup.json").write_text(
        json.dumps({"backup_dir": "../escape", "app_code_zip": "app_code.zip"}),
        encoding="utf-8",
    )
    assert has_rollback_snapshot(tmp_path) is False

    snap_dir = backups_root / "backup_001"
    snap_dir.mkdir()
    (snap_dir / "app_code.zip").write_bytes(b"PK\x05\x06" + b"\x00" * 18)
    (backups_root / "latest_backup.json").write_text(
        json.dumps({"backup_dir": "backup_001", "app_code_zip": "app_code.zip"}),
        encoding="utf-8",
    )
    assert has_rollback_snapshot(tmp_path) is True

    assert (
        decide_recovery_action(
            retry_count=0,
            max_retries=3,
            frontend_ok=False,
            build_valid=False,
            rebuild_attempted=False,
            rollback_available=True,
            rollback_attempted=False,
        )
        == "rebuild_frontend"
    )
    assert (
        decide_recovery_action(
            retry_count=0,
            max_retries=3,
            frontend_ok=True,
            build_valid=True,
            rebuild_attempted=False,
            rollback_available=True,
            rollback_attempted=False,
        )
        == "restart"
    )
    assert (
        decide_recovery_action(
            retry_count=1,
            max_retries=3,
            frontend_ok=False,
            build_valid=True,
            rebuild_attempted=False,
            rollback_available=True,
            rollback_attempted=False,
        )
        == "rebuild_frontend"
    )
    assert (
        decide_recovery_action(
            retry_count=3,
            max_retries=3,
            frontend_ok=True,
            build_valid=True,
            rebuild_attempted=True,
            rollback_available=True,
            rollback_attempted=False,
        )
        == "rollback"
    )
    assert (
        decide_recovery_action(
            retry_count=3,
            max_retries=3,
            frontend_ok=True,
            build_valid=True,
            rebuild_attempted=True,
            rollback_available=True,
            rollback_attempted=True,
        )
        == "fatal_abort"
    )

    log_supervisor_event("FATAL", "test fatal log entry", tmp_path, log_dir="logs")
    log_files = list((tmp_path / "logs" / "app").glob("api_*.log"))
    assert len(log_files) == 1
    assert "FATAL" in log_files[0].read_text(encoding="utf-8")


def test_startup_gate_server_live_responses():
    """
    EN: Verify live HTTP responses from StartupGateServer across health JSON, API 503 guard, and waiting HTML.
    JA: StartupGateServer の起動中 HTML・ヘルス JSON・API 503 保護の実ソケット通信を検証します。
    """
    gate = StartupGateServer(host="127.0.0.1", port=0, version="0.0.1")
    started = gate.start()
    assert started is True
    assert isinstance(gate.bound_port, int) and gate.bound_port > 0
    try:
        gate.update_status("rebuilding_frontend", retry_count=2, max_retries=3, detail="step=build")
        port = gate.bound_port

        be_ready, phase = probe_backend_health(port, "127.0.0.1", timeout=2.0)
        assert be_ready is False
        assert phase == "rebuilding_frontend"
        assert probe_frontend_health(port, "127.0.0.1", timeout=2.0) is True

        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/system/health", timeout=2.0) as resp:
            assert resp.status == 200
            assert "no-store" in (resp.headers.get("Cache-Control") or "")
            data = json.loads(resp.read().decode("utf-8"))
            assert data["status"] == "starting"
            assert data["ready"] is False
            assert data["retry_count"] == 2

        with urllib.request.urlopen(f"http://127.0.0.1:{port}/dashboard", timeout=2.0) as html_resp:
            assert html_resp.status == 200
            html_body = html_resp.read().decode("utf-8")
            assert "SectorTail" in html_body
            assert "SectorTail を起動しています" in html_body
            assert "Starting SectorTail" in html_body

        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/api/servers", timeout=2.0)
        assert exc_info.value.code == 503
    finally:
        gate.stop()
        assert gate.bound_port is None


def test_startup_page_shows_the_application_logo_and_every_language(tmp_path, monkeypatch):
    """
    EN: The page embeds the real logo, follows dictionaries added by the user, and cannot be broken by their content.
    JA: 実際のロゴを埋め込み、利用者が追加した辞書にも対応し、その内容によって画面が壊れないことを検証する。
    """
    page = startup_gate_template.render_gate_html({"phase": "building_frontend", "version": "1.2.3"})
    assert 'class="logo" src="data:image/svg+xml;base64,' in page
    assert "画面を組み立てています" in page

    (tmp_path / "data" / "lang").mkdir(parents=True)
    custom = {"system_status": {"starting_title": "Démarrage</script><b>"}}
    (tmp_path / "data" / "lang" / "fr_FR.json").write_text(json.dumps(custom), encoding="utf-8")
    (tmp_path / "data" / "lang" / "broken.json").write_text("{", encoding="utf-8")
    monkeypatch.setattr(startup_gate_template, "_ROOT", tmp_path)
    startup_gate_template.load_logo_data_uri.cache_clear()
    startup_gate_template.load_texts.cache_clear()
    try:
        page = startup_gate_template.render_gate_html({"phase": "unknown", "detail": "<i>x</i>"})
        assert "fr_FR" in page and "Démarrage\\u003c/script>" in page
        assert "<b>" not in page and "&lt;i&gt;x" in page
        assert "<img" not in page
    finally:
        startup_gate_template.load_logo_data_uri.cache_clear()
        startup_gate_template.load_texts.cache_clear()
