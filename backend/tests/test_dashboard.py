# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Comprehensive tests covering dashboard layout customization, overview aggregation, ring buffer, storage cache, and RBAC isolation.
JA: ダッシュボード配置カスタマイズ、集約概要 API、ホスト推移リングバッファ、ストレージキャッシュ、RBAC 防御を検証するテストスイート。
"""

from __future__ import annotations

import gc
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import AsyncMock

import database as db_module
import pytest
from core.security import get_current_user, hash_password
from main import app
from models import (
    AlertIncident,
    AlertRule,
    AppSetting,
    AuditLog,
    AutomationConfirmation,
    AutomationProfile,
    Backup,
    MinecraftServer,
    Notification,
    Permission,
    Role,
    RolePermission,
    RoleServerScope,
    User,
    UserRole,
)
from services import permission_service as perms
from services.app_settings_helper import get_app_setting, invalidate_app_settings_cache
from services.dashboard_storage_service import clear_storage_cache, get_storage_breakdown
from services.host_telemetry_buffer import (
    MAX_HOST_HISTORY_SAMPLES,
    append_host_snapshot,
    clear_host_history,
    get_host_history,
)
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


async def _seed_dashboard_servers(db_session, base_dir: Path) -> list[MinecraftServer]:
    """
    EN: Seed ordered test servers including a healthy server and a missing-directory ghost server.
    JA: カスタム sort_order を持つテスト用サーバー群（通常サーバーとディレクトリ欠損サーバー）を登録する。
    """
    dir_zeta = base_dir / "zeta"
    dir_alpha = base_dir / "alpha"
    dir_zeta.mkdir(parents=True, exist_ok=True)
    dir_alpha.mkdir(parents=True, exist_ok=True)

    servers = [
        MinecraftServer(
            id="srv-zeta",
            name="Zeta",
            display_name="Zeta Server",
            server_type="paper",
            port=25565,
            status="stopped",
            directory=str(dir_zeta),
            sort_order=0,
        ),
        MinecraftServer(
            id="srv-alpha",
            name="Alpha",
            display_name="Alpha Server",
            server_type="vanilla",
            port=25566,
            status="stopped",
            directory=str(dir_alpha),
            sort_order=1,
        ),
        MinecraftServer(
            id="srv-missing",
            name="GhostSrv",
            display_name="Ghost Server",
            server_type="paper",
            port=25565,
            status="stopped",
            directory=str(base_dir / "nonexistent_dir"),
            sort_order=2,
        ),
    ]
    db_session.add_all(servers)
    await db_session.commit()
    return servers


@pytest.mark.asyncio
async def test_dashboard_layout_defaults_save_presets_and_validation(async_client):
    """
    EN: Verify default layout, custom layout normalization/persistence, preset application, and validation errors.
    JA: 既定レイアウト返却、カスタム配置の正規化と永続化、プリセット適用、および異常系 400 応答を検証する。
    """
    init_resp = await async_client.get("/api/dashboard/layout")
    assert init_resp.status_code == 200
    body = init_resp.json()
    enabled_ids = [item["id"] for item in body["items"] if item["enabled"]]
    disabled_ids = [item["id"] for item in body["items"] if not item["enabled"]]
    assert enabled_ids == ["triage", "live_servers", "away_digest", "next_steps"]
    assert set(disabled_ids) == {
        "kpi_host",
        "backup_schedule",
        "activity_timeline",
        "quick_actions",
        "online_players",
        "storage_breakdown",
        "services_host",
        "port_map",
    }
    assert body["presets"] == ["home", "cockpit", "monitoring", "minimal", "all"]

    # EN: The former default stays available as a preset. JA: 以前の既定の配置は、プリセットとして残る。
    cockpit = await async_client.put("/api/dashboard/layout", json={"preset": "cockpit"})
    assert [item["id"] for item in cockpit.json()["items"] if item["enabled"]] == [
        "triage",
        "kpi_host",
        "live_servers",
        "backup_schedule",
        "activity_timeline",
        "quick_actions",
    ]

    # EN: Persist custom layout with duplicate/unknown entries removed cleanly and missing widgets appended disabled.
    # JA: 重複や未知 ID を自動除去し、未指定ウィジェットを無効として末尾補完しつつ永続化できることを検証する。
    save_resp = await async_client.put(
        "/api/dashboard/layout",
        json={
            "items": [
                {"id": "port_map", "enabled": True, "width": "full"},
                {"id": "port_map", "enabled": False, "width": "half"},
                {"id": "unknown_widget", "enabled": True, "width": "full"},
                {"id": "kpi_host", "enabled": True, "width": "half"},
            ]
        },
    )
    assert save_resp.status_code == 200
    saved_items = save_resp.json()["items"]
    assert saved_items[0] == {"id": "port_map", "enabled": True, "width": "full"}
    assert saved_items[1] == {"id": "kpi_host", "enabled": True, "width": "half"}
    assert len(saved_items) == 12

    reloaded = await async_client.get("/api/dashboard/layout")
    assert reloaded.status_code == 200
    assert [i["id"] for i in reloaded.json()["items"] if i["enabled"]] == ["port_map", "kpi_host"]

    # EN: Preset switch updates enabled set cleanly.
    # JA: プリセット指定で定義済みレイアウトへ即座に切り替えられることを検証する。
    preset_resp = await async_client.put("/api/dashboard/layout", json={"preset": "monitoring"})
    assert preset_resp.status_code == 200
    assert [i["id"] for i in preset_resp.json()["items"] if i["enabled"]] == [
        "triage",
        "kpi_host",
        "live_servers",
        "online_players",
        "storage_breakdown",
        "port_map",
    ]

    bad_preset = await async_client.put("/api/dashboard/layout", json={"preset": "nonexistent"})
    assert bad_preset.status_code == 400
    assert "i18n:dashboard.error_invalid_preset" in str(bad_preset.json())

    bad_layout = await async_client.put("/api/dashboard/layout", json={"items": [{"id": "bogus", "enabled": True}]})
    assert bad_layout.status_code == 400
    assert "i18n:dashboard.error_invalid_layout" in str(bad_layout.json())


@pytest.mark.asyncio
async def test_dashboard_overview_selective_execution(async_client, db_session, tmp_path: Path, monkeypatch):
    """
    EN: Ensure GET /api/dashboard/overview only executes builders for widgets requested in query params.
    JA: GET /api/dashboard/overview が指定ウィジェット以外の集計ビルダーを実行しないことを検証する。
    """
    await _seed_dashboard_servers(db_session, tmp_path)

    storage_spy = AsyncMock(return_value={"scope": "global", "total_bytes": 0, "servers_bytes": 0, "top_servers": []})
    players_spy = AsyncMock(return_value={"total_players": 0, "servers": []})
    triage_spy = AsyncMock(return_value={"issue_count": 0})
    monkeypatch.setattr("services.dashboard_overview_service.get_storage_breakdown", storage_spy)
    monkeypatch.setattr("services.dashboard_overview_service.build_online_players_widget", players_spy)
    monkeypatch.setattr("services.dashboard_overview_service.build_triage_widget", triage_spy)

    resp = await async_client.get("/api/dashboard/overview?widgets=kpi_host,port_map")
    assert resp.status_code == 200
    payload = resp.json()
    assert set(payload["requested_widgets"]) == {"kpi_host", "port_map"}
    assert "kpi_host" in payload
    assert "port_map" in payload
    assert "storage_breakdown" not in payload
    assert "online_players" not in payload
    assert "triage" not in payload
    assert not storage_spy.called
    assert not players_spy.called
    assert not triage_spy.called


@pytest.mark.asyncio
async def test_dashboard_overview_sort_order_and_triage_aggregation(
    async_client,
    db_session,
    tmp_path: Path,
    monkeypatch,
):
    """
    EN: Verify server sort_order propagation and accurate triage aggregation across issues and healthy state.
    JA: sort_order の波及とトリアージ異常集約（アラート/承認待ち/障害サーバー/更新通知）および正常時 0 件を検証する。
    """
    await _seed_dashboard_servers(db_session, tmp_path)
    now = datetime.now(timezone.utc)

    rule = AlertRule(id="rule-cpu", name="High CPU", metric="cpu", operator="gt", threshold=90.0)
    prof = AutomationProfile(id="prof-1", server_id="srv-zeta", name="Nightly Restart", trigger_type="cron")
    db_session.add_all([rule, prof])
    await db_session.flush()

    db_session.add(
        AlertIncident(id="inc-1", rule_id="rule-cpu", server_id="srv-zeta", metric="cpu", severity="critical", status="open")
    )
    db_session.add(
        AutomationConfirmation(
            id="conf-1",
            profile_id="prof-1",
            server_id="srv-zeta",
            status="pending",
            requested_at=now,
            expires_at=now + timedelta(hours=1),
        )
    )
    db_session.add(
        Notification(
            id="notif-fail-1",
            type="backup",
            status="failed",
            title="Backup Failed",
            message="Disk full",
            server_id="srv-alpha",
            created_at=now,
        )
    )
    await db_session.commit()

    monkeypatch.setattr(
        "services.dashboard_triage_service.get_cached_update_summary",
        lambda: {
            "has_update": True,
            "current_version": "0.0.1",
            "latest_version": "0.1.0",
            "release_url": "https://example.invalid/release",
            "checked_at": now.isoformat(),
        },
    )

    resp = await async_client.get(
        "/api/dashboard/overview?widgets=triage,live_servers,port_map,backup_schedule"
    )
    assert resp.status_code == 200
    data = resp.json()

    # EN: Server list ordering respects sort_order (Zeta -> Alpha -> GhostSrv).
    # JA: ライブ稼働・ポートマップ・バックアップが sort_order 順で返却されることを検証する。
    assert [row["id"] for row in data["live_servers"]] == ["srv-zeta", "srv-alpha", "srv-missing"]
    assert [row["server_id"] for row in data["port_map"]] == ["srv-zeta", "srv-alpha", "srv-missing"]
    assert [row["server_id"] for row in data["backup_schedule"]["backup_health"]] == [
        "srv-zeta",
        "srv-alpha",
        "srv-missing",
    ]
    assert 25565 in data["port_map"][0]["duplicate_ports"]

    triage = data["triage"]
    assert len(triage["open_alerts"]) == 1
    assert len(triage["pending_confirmations"]) == 1
    assert triage["pending_confirmations"][0]["can_decide"] is True
    assert len(triage["problem_servers"]) == 1
    assert len(triage["failed_notifications"]) == 1
    assert triage["system_update"]["has_update"] is True
    assert triage["issue_count"] == 5

    # EN: Clear all issues and verify issue_count returns cleanly to zero.
    # JA: 全問題を解消すると issue_count が 0 になり正常状態が返ることを検証する。
    monkeypatch.setattr("services.dashboard_triage_service.get_cached_update_summary", lambda: None)
    await db_session.execute(update(AlertIncident).values(status="resolved"))
    await db_session.execute(update(AutomationConfirmation).values(status="approved"))
    await db_session.execute(update(Notification).values(status="success"))
    fixed_dir = tmp_path / "fixed_ghost"
    fixed_dir.mkdir()
    await db_session.execute(
        update(MinecraftServer).where(MinecraftServer.id == "srv-missing").values(directory=str(fixed_dir))
    )
    await db_session.commit()

    healthy_resp = await async_client.get("/api/dashboard/overview?widgets=triage")
    assert healthy_resp.status_code == 200
    assert healthy_resp.json()["triage"]["issue_count"] == 0


@pytest.mark.asyncio
async def test_host_telemetry_buffer_and_storage_cache(db_session, tmp_path: Path, monkeypatch):
    """
    EN: Verify bounded host ring buffer eviction and 60s storage TTL cache with non-admin scope isolation.
    JA: ホスト推移リングバッファの上限保持・時系列返却およびストレージ内訳の TTL キャッシュ・権限分離を検証する。
    """
    clear_host_history()
    clear_storage_cache()

    for idx in range(MAX_HOST_HISTORY_SAMPLES + 12):
        append_host_snapshot({"ts": f"2026-01-01T00:00:{idx:03d}", "cpu_percent": float(idx)})

    tail = get_host_history(limit=5)
    assert len(tail) == 5
    assert [int(x["cpu_percent"]) for x in tail] == list(
        range(MAX_HOST_HISTORY_SAMPLES + 12 - 5, MAX_HOST_HISTORY_SAMPLES + 12)
    )
    clear_host_history()

    servers_root = tmp_path / "servers"
    backups_root = tmp_path / "backups"
    logs_root = tmp_path / "logs"
    srv_dir = servers_root / "zeta"
    srv_dir.mkdir(parents=True)
    backups_root.mkdir(parents=True)
    logs_root.mkdir(parents=True)
    (srv_dir / "world.dat").write_bytes(b"a" * 1024)
    (backups_root / "bk.zip").write_bytes(b"b" * 2048)
    (logs_root / "app.log").write_bytes(b"c" * 512)

    monkeypatch.setattr("services.dashboard_storage_service.settings.SERVERS_DIR", str(servers_root))
    monkeypatch.setattr("services.dashboard_storage_service.settings.BACKUP_DIR", str(backups_root))
    monkeypatch.setattr("services.dashboard_storage_service.settings.LOG_DIR", str(logs_root))

    srv = MinecraftServer(id="s-store-1", name="Zeta", server_type="paper", directory=str(srv_dir))
    admin_res = await get_storage_breakdown([srv], is_admin=True)
    assert admin_res["scope"] == "global"
    assert admin_res["servers_bytes"] == 1024
    assert admin_res["backups_bytes"] == 2048
    assert admin_res["logs_bytes"] == 512
    assert admin_res["total_bytes"] == 3584

    # EN: Writing an extra file before cache expires serves cached bytes until cache is invalidated.
    # JA: TTL 内の再呼び出しではキャッシュ値を返し、明示クリア後に再計算されることを検証する。
    (logs_root / "extra.log").write_bytes(b"d" * 256)
    cached_res = await get_storage_breakdown([srv], is_admin=True)
    assert cached_res["logs_bytes"] == 512

    clear_storage_cache()
    refreshed_res = await get_storage_breakdown([srv], is_admin=True)
    assert refreshed_res["logs_bytes"] == 768

    scoped_res = await get_storage_breakdown([srv], is_admin=False)
    assert scoped_res["scope"] == "scoped"
    assert scoped_res["servers_bytes"] == 1024
    assert scoped_res["backups_bytes"] is None
    assert scoped_res["logs_bytes"] is None
    clear_storage_cache()


@pytest.mark.asyncio
async def test_dashboard_rbac_and_scope_isolation(async_client, db_session, tmp_path: Path, monkeypatch):
    """
    EN: Verify strict RBAC checks and double-defense scope isolation across all dashboard overview widgets.
    JA: ダッシュボード閲覧権限・サーバースコープ・管理者限定情報（監査/SFTP/更新/全体容量）の厳格な隔離を検証する。
    """
    await _seed_dashboard_servers(db_session, tmp_path)
    await perms.seed_initial_permissions(db_session)
    p_map = {p.key: p for p in (await db_session.execute(select(Permission))).scalars().all()}

    # EN: Create a sensitive audit log and open alerts that must remain invisible to unprivileged/scoped users.
    # JA: 非権限ユーザーから遮断すべき監査ログおよび他サーバーのアラートを投入する。
    db_session.add(AuditLog(action="user_role_change", target="admin", detail="secret"))
    db_session.add(AlertIncident(id="inc-alpha", server_id="srv-alpha", metric="cpu", severity="high", status="open"))
    db_session.add(Backup(id="bk-alpha", server_id="srv-alpha", name="alpha.zip", path="/tmp/a.zip", status="completed", size_bytes=123))
    await db_session.commit()

    monkeypatch.setattr(
        "services.dashboard_triage_service.get_cached_update_summary",
        lambda: {"has_update": True, "current_version": "0.0.1", "latest_version": "0.2.0", "release_url": "", "checked_at": ""},
    )

    no_dash_user = User(id="u-no-dash", username="nodash", hashed_password=hash_password("Pw123!"), role="user")
    scoped_user = User(id="u-scoped-dash", username="scopeddash", hashed_password=hash_password("Pw123!"), role="user")
    scoped_role = Role(id="r-scoped-dash", name="dash_operator", description="", is_system_role=False)
    db_session.add_all([no_dash_user, scoped_user, scoped_role])
    await db_session.flush()

    db_session.add(RolePermission(role_id=scoped_role.id, permission_id=p_map["menu.dashboard.read"].id))
    db_session.add(RolePermission(role_id=scoped_role.id, permission_id=p_map["server.read"].id))
    db_session.add(RolePermission(role_id=scoped_role.id, permission_id=p_map["server.lifecycle.start"].id))
    db_session.add(RoleServerScope(role_id=scoped_role.id, server_id="srv-zeta"))
    db_session.add(UserRole(user_id=scoped_user.id, role_id=scoped_role.id))
    await db_session.commit()

    prev_override = app.dependency_overrides.get(get_current_user)
    try:
        app.dependency_overrides[get_current_user] = lambda: no_dash_user
        denied_layout = await async_client.get("/api/dashboard/layout")
        denied_overview = await async_client.get("/api/dashboard/overview")
        assert denied_layout.status_code == 403
        assert denied_overview.status_code == 403

        app.dependency_overrides[get_current_user] = lambda: scoped_user
        resp = await async_client.get(
            "/api/dashboard/overview?widgets=triage,live_servers,activity_timeline,storage_breakdown,services_host,port_map,backup_schedule"
        )
        assert resp.status_code == 200
        body = resp.json()

        # EN: Only srv-zeta is visible; lifecycle capability reflects start-only grant.
        # JA: 許可された srv-zeta のみが表示され、起動のみ可・停止不可の権限制御が一致すること。
        assert [row["id"] for row in body["live_servers"]] == ["srv-zeta"]
        assert body["live_servers"][0]["can_start"] is True
        assert body["live_servers"][0]["can_stop"] is False
        assert body["live_servers"][0]["can_console"] is False
        assert [row["server_id"] for row in body["port_map"]] == ["srv-zeta"]

        # EN: Restricted audit logs, hidden alerts, system update notices, SFTP/Java, and global storage are suppressed.
        # JA: 監査ログ・スコープ外アラート・更新通知・SFTP/Java・システム全体容量が露出しないこと。
        assert body["triage"]["open_alerts"] == []
        assert body["triage"]["system_update"] is None
        assert body["activity_timeline"]["can_view_audit"] is False
        assert body["activity_timeline"]["audit_logs"] == []
        assert body["services_host"]["sftp"] is None
        assert body["services_host"]["java_count"] is None
        assert body["storage_breakdown"]["scope"] == "scoped"
        assert body["storage_breakdown"]["backups_bytes"] is None
        assert body["backup_schedule"]["backup_health"] == []
    finally:
        if prev_override is not None:
            app.dependency_overrides[get_current_user] = prev_override
        else:
            app.dependency_overrides.pop(get_current_user, None)


@pytest.mark.asyncio
async def test_dashboard_triage_and_app_settings_clean_room_no_stale_cache(
    async_client,
    db_session,
    tmp_path: Path,
    monkeypatch,
    caplog,
):
    """
    EN: Verify clean-room app_settings fallback does not retain Exception tracebacks in logs and triage stays GC-independent.
    JA: クリーン環境での app_settings フォールバックが例外トレースバックをログ引数に保持せず、GC タイミングに依存せずトリアージ整合性を保つことを検証する。
    """
    eng = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'empty_global.db'}")
    monkeypatch.setattr(db_module, "AsyncSessionLocal", async_sessionmaker(eng, expire_on_commit=False))
    monkeypatch.setattr("services.dashboard_triage_service.get_cached_update_summary", lambda: None)
    invalidate_app_settings_cache()

    was_gc_enabled = gc.isenabled()
    try:
        with caplog.at_level(logging.DEBUG, logger="services.app_settings_helper"):
            fallback_val = await get_app_setting("metrics_interval_seconds")
        assert fallback_val.isdigit()
        for rec in caplog.records:
            args = rec.args if isinstance(rec.args, tuple) else (rec.args,)
            assert not any(isinstance(arg, BaseException) for arg in args)

        db_session.add(AppSetting(key="metrics_interval_seconds", value="15"))
        await db_session.commit()
        caplog.clear()
        invalidate_app_settings_cache()

        with caplog.at_level(logging.DEBUG, logger="services.app_settings_helper"):
            scoped_val = await get_app_setting("metrics_interval_seconds", db=db_session)
        assert scoped_val == "15"
        assert "no such table: app_settings" not in caplog.text
        invalidate_app_settings_cache()

        await _seed_dashboard_servers(db_session, tmp_path)
        gc.disable()

        unhealthy_resp = await async_client.get("/api/dashboard/overview?widgets=triage,live_servers")
        assert unhealthy_resp.status_code == 200
        assert unhealthy_resp.json()["triage"]["issue_count"] == 1

        fixed_dir = tmp_path / "fixed_ghost_clean"
        fixed_dir.mkdir()
        await db_session.execute(
            update(MinecraftServer).where(MinecraftServer.id == "srv-missing").values(directory=str(fixed_dir))
        )
        await db_session.commit()

        healthy_resp = await async_client.get("/api/dashboard/overview?widgets=triage")
        assert healthy_resp.status_code == 200
        assert healthy_resp.json()["triage"]["issue_count"] == 0
    finally:
        if was_gc_enabled:
            gc.enable()
        invalidate_app_settings_cache()
        await eng.dispose()


@pytest.mark.asyncio
async def test_dashboard_triage_excludes_read_and_superseded_failed_notifications(
    async_client,
    db_session,
    tmp_path: Path,
    monkeypatch,
):
    """
    EN: Verify Triage hides failed notifications once acknowledged (marked read) or superseded by retry.
    JA: 既読化した失敗通知および再試行で置き換え済みの失敗通知がダッシュボードの要確認から除外されることを検証する。
    """
    import json

    await _seed_dashboard_servers(db_session, tmp_path)
    monkeypatch.setattr("services.dashboard_triage_service.get_cached_update_summary", lambda: None)
    fixed_dir = tmp_path / "fixed_for_notif_test"
    fixed_dir.mkdir()
    await db_session.execute(
        update(MinecraftServer).where(MinecraftServer.id == "srv-missing").values(directory=str(fixed_dir))
    )

    now = datetime.now(timezone.utc)
    n_ack = Notification(
        id="notif-triage-ack",
        type="server",
        status="failed",
        title="Setup Failed",
        message="Timeout",
        server_id="srv-alpha",
        created_at=now,
    )
    n_superseded = Notification(
        id="notif-triage-sup",
        type="server",
        status="failed",
        title="Old Setup Failed",
        message="Interrupted",
        detail=json.dumps({"superseded_by_retry": True}),
        server_id="srv-alpha",
        created_at=now,
    )
    db_session.add_all([n_ack, n_superseded])
    await db_session.commit()

    before = (await async_client.get("/api/dashboard/overview?widgets=triage")).json()["triage"]
    assert [n["id"] for n in before["failed_notifications"]] == ["notif-triage-ack"]
    assert before["issue_count"] == 1

    read_resp = await async_client.post("/api/notifications/notif-triage-ack/read")
    assert read_resp.status_code == 200

    after = (await async_client.get("/api/dashboard/overview?widgets=triage")).json()["triage"]
    assert after["failed_notifications"] == []
    assert after["issue_count"] == 0
