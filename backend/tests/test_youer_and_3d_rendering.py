# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Integration and regression tests covering hybrid mod/plugin routing, Bedrock OP/ban files,
    3D item projection and asset packs, metrics resampling/reporting, alert proposal approval,
    administrator log management, and unified audit logging.
JA: ハイブリッドサーバー Mod/Plugin ルーティング、Bedrock OP/BAN ファイル管理、
    3D アイテム投影とアセットパック解決、メトリクス再集計・レポート、アラート承認とチャネル疎通、
    管理者ログ管理、および一元監査ログ記録を検証する統合テストスイート。
"""

from __future__ import annotations

import ast
import json
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from core import config as _config_mod
from core.logging import DailyCategoryFileHandler
from models import AlertIncident, AlertIncidentEntry, AlertRule, AuditLog, MinecraftServer, ServerMetric
from PIL import Image
from routers import server_mods_search
from services import (
    alert_notify,
    item_asset_service,
    metrics_export,
    metrics_report,
    mfa_service,
    mod_destination,
    player_files_service,
)
from services.audit_service import AuditAction
from services.item_assets.types import ModelElement, ModelFace
from services.item_rendering import projection
from services.metrics_analysis import AGGREGATED_FIELDS
from sqlalchemy import select


def test_youer_and_hybrid_search_loaders():
    """
    EN: Verify Modrinth and CurseForge loader mappings and artifact routing for Youer hybrid servers.
    JA: Youer ハイブリッドサーバーにおける Modrinth / CurseForge ローダー定義および成果物配置先判定を検証する。
    """
    loaders = server_mods_search.get_modrinth_loaders("youer")
    assert "neoforge" in loaders
    assert "paper" in loaders
    assert server_mods_search.get_modrinth_project_type("youer") == "mod"
    assert server_mods_search.get_curseforge_modloader_type("youer") == 6
    assert mod_destination.classify_artifact_subdir("youer", project_type="plugin") == "plugins"
    assert mod_destination.classify_artifact_subdir("youer", loaders=["neoforge"]) == "mods"
    dirs = mod_destination.get_artifact_search_dirs(SimpleNamespace(server_type="youer", directory="/tmp/srv-youer"))
    assert len(dirs) == 2


@pytest.mark.asyncio
async def test_bedrock_multi_op_and_unified_ban(async_client, db_session, tmp_path: Path):
    """
    EN: Verify offline Bedrock multi-operator persistence, removal, and unified ban management.
    JA: 停止中 Bedrock サーバーにおける複数 OP 永続化・解除、および統合 BAN ファイル・API 動作を検証する。
    """
    srv_dir = tmp_path / "bedrock_srv"
    srv_dir.mkdir(parents=True)
    whitelist = [
        {"name": "Alice", "xuid": "2533274811111111", "ignoresPlayerLimit": False},
        {"name": "Bob Stone", "xuid": "2533274822222222", "ignoresPlayerLimit": False},
    ]
    (srv_dir / "whitelist.json").write_text(json.dumps(whitelist), encoding="utf-8")

    assert await player_files_service.add_op(srv_dir, True, "Alice", level=4) is True
    assert await player_files_service.add_op(srv_dir, True, "Bob Stone", level=4) is True

    ops = player_files_service.list_ops(srv_dir, True)
    assert len(ops) == 2
    assert {entry["name"] for entry in ops} == {"Alice", "Bob Stone"}
    assert all(entry["permission"] == "operator" for entry in ops)

    assert player_files_service.remove_op(srv_dir, True, "Alice") is True
    assert player_files_service.remove_op(srv_dir, True, "Alice") is False
    remaining = player_files_service.list_ops(srv_dir, True)
    assert [entry["name"] for entry in remaining] == ["Bob Stone"]

    await player_files_service.add_ban(srv_dir, True, "Alice", reason="griefing")
    banned = json.loads((srv_dir / "banned-players.json").read_text(encoding="utf-8"))
    assert len(banned) == 1
    assert banned[0]["name"] == "Alice"
    assert banned[0]["xuid"] == "2533274811111111"

    srv = MinecraftServer(
        id="srv-bedrock-ops",
        name="Bedrock Ops Test",
        server_type="bedrock",
        mc_version="1.21.50",
        directory=str(srv_dir),
    )
    db_session.add(srv)
    await db_session.commit()

    ops_res = await async_client.get("/api/players/srv-bedrock-ops/ops")
    assert ops_res.status_code == 200
    assert [row["name"] for row in ops_res.json()["ops"]] == ["Bob Stone"]

    ban_res = await async_client.get("/api/players/srv-bedrock-ops/banned")
    assert ban_res.status_code == 200
    assert len(ban_res.json()["banned"]) == 1

    player_files_service.remove_ban(srv_dir, True, "Alice")
    assert json.loads((srv_dir / "banned-players.json").read_text(encoding="utf-8")) == []


def test_3d_rotation_obj_unpacked_pack_tga_and_bedrock_atlas(tmp_path: Path, monkeypatch):
    """
    EN: Verify 3D element rotation math, Forge OBJ/MTL parsing, unpacked folder packs,
        TGA-to-PNG conversion, and Bedrock item_texture.json atlas resolution.
    JA: 3D 要素回転投影、Forge OBJ/MTL モデル解決、展開フォルダリソースパック、TGA から PNG 変換、
        および Bedrock の item_texture.json アトラス解決を検証する。
    """
    cuboid = ModelElement(
        from_pos=[4.0, 0.0, 4.0],
        to_pos=[12.0, 12.0, 12.0],
        faces={"north": ModelFace(texture="#all"), "up": ModelFace(texture="#all")},
        rotation=None,
    )
    rotated = ModelElement(
        from_pos=[4.0, 0.0, 4.0],
        to_pos=[12.0, 12.0, 12.0],
        faces={"north": ModelFace(texture="#all"), "up": ModelFace(texture="#all")},
        rotation={"origin": [8.0, 8.0, 8.0], "axis": "y", "angle": 45.0},
    )
    unrotated_faces = projection.project_cuboid_elements([cuboid], auto_fit=False)
    rotated_faces = projection.project_cuboid_elements([rotated], auto_fit=False)
    unrotated_pts = {f.face_name: f.screen_pts for f in unrotated_faces}
    rotated_pts = {f.face_name: f.screen_pts for f in rotated_faces}
    assert unrotated_pts and rotated_pts
    assert unrotated_pts != rotated_pts

    cache_root = tmp_path / "asset_cache"
    monkeypatch.setattr(item_asset_service, "_CACHE_BASE_DIR", str(cache_root))

    srv_dir = tmp_path / "pack_srv"
    java_pack = srv_dir / "resource_packs" / "unpacked_java"
    (java_pack / "assets" / "my_mod" / "models" / "item").mkdir(parents=True)
    (java_pack / "assets" / "my_mod" / "textures" / "item").mkdir(parents=True)

    (java_pack / "assets" / "my_mod" / "models" / "item" / "custom_wand.json").write_text(
        json.dumps({"loader": "forge:obj", "model": "my_mod:models/item/wand.obj"}),
        encoding="utf-8",
    )
    (java_pack / "assets" / "my_mod" / "models" / "item" / "wand.mtl").write_text(
        "newmtl wand_mat\nmap_Kd my_mod:item/wand_tex\n",
        encoding="utf-8",
    )
    (java_pack / "assets" / "my_mod" / "models" / "item" / "wand.obj").write_text(
        "\n".join(
            [
                "mtllib wand.mtl",
                "usemtl wand_mat",
                "v 0.0 0.0 0.0",
                "v 1.0 0.0 0.0",
                "v 1.0 1.0 0.0",
                "v 0.0 1.0 0.0",
                "vt 0.0 0.0",
                "vt 1.0 0.0",
                "vt 1.0 1.0",
                "vt 0.0 1.0",
                "vn 0.0 0.0 1.0",
                "f 1/1/1 2/2/1 3/3/1 4/4/1",
            ]
        ),
        encoding="utf-8",
    )
    tga_path = java_pack / "assets" / "my_mod" / "textures" / "item" / "wand_tex.tga"
    Image.new("RGBA", (8, 8), (30, 140, 230, 255)).save(tga_path, format="TGA")

    bedrock_pack = srv_dir / "resource_packs" / "unpacked_bedrock"
    (bedrock_pack / "textures" / "items").mkdir(parents=True)
    (bedrock_pack / "textures" / "item_texture.json").write_text(
        json.dumps({"texture_data": {"ruby_sword": {"textures": "textures/items/ruby_sword"}}}),
        encoding="utf-8",
    )
    ruby_tga = bedrock_pack / "textures" / "items" / "ruby_sword.tga"
    Image.new("RGBA", (4, 4), (210, 30, 60, 255)).save(ruby_tga, format="TGA")

    svc = item_asset_service.ItemAssetService
    resolved = svc.resolve_item_model(str(srv_dir), "srv-pack-test", "my_mod", "custom_wand")
    assert resolved.model_type == "obj"
    assert resolved.loader == "forge:obj"
    assert len(resolved.elements) >= 1
    assert resolved.primary_texture is not None
    assert "wand_tex" in resolved.primary_texture.texture_path

    wand_png = svc.get_texture_bytes_by_ref(str(srv_dir), "srv-pack-test", "my_mod:item/wand_tex")
    assert wand_png is not None
    assert wand_png.startswith(b"\x89PNG\r\n\x1a\n")

    bedrock_model = svc.resolve_item_model(str(srv_dir), "srv-pack-test", "minecraft", "ruby_sword")
    assert bedrock_model.primary_texture is not None
    assert bedrock_model.primary_texture.texture_path == "textures/items/ruby_sword"
    ruby_png = svc.get_texture_bytes_by_ref(str(srv_dir), "srv-pack-test", "textures/items/ruby_sword")
    assert ruby_png is not None
    assert ruby_png.startswith(b"\x89PNG\r\n\x1a\n")


@pytest.mark.asyncio
async def test_metrics_p95_latest_resample_and_report_aggregates(async_client, db_session, tmp_path: Path):
    """
    EN: Verify summary endpoint computes p95 and latest values, 1-minute resampling averages buckets,
        and report collection populates all 23 telemetry metrics.
    JA: メトリクスサマリー API が p95 と最新値を算出し、1 分バケット再集計と 23 項目レポート集計が正しく動作することを検証する。
    """
    srv_dir = tmp_path / "metrics_srv"
    srv_dir.mkdir(parents=True)
    srv = MinecraftServer(
        id="srv-metrics-w7",
        name="Metrics Coverage Server",
        server_type="paper",
        mc_version="1.21.1",
        directory=str(srv_dir),
    )
    db_session.add(srv)

    base = datetime(2026, 11, 15, 10, 0, 0, tzinfo=timezone.utc)
    raw_samples = [
        ServerMetric(
            server_id="srv-metrics-w7",
            timestamp=base + timedelta(seconds=10),
            sampled_at=base + timedelta(seconds=10),
            cpu_percent=10.0,
            memory_mb=512.0,
            player_count=2,
            tps=20.0,
            mspt=15.0,
            disk_free_mb=10000.0,
            server_state="running",
            collection_status="ok",
            tps_status="ok",
        ),
        ServerMetric(
            server_id="srv-metrics-w7",
            timestamp=base + timedelta(seconds=40),
            sampled_at=base + timedelta(seconds=40),
            cpu_percent=30.0,
            memory_mb=1024.0,
            player_count=4,
            tps=19.0,
            mspt=25.0,
            disk_free_mb=9990.0,
            server_state="running",
            collection_status="ok",
            tps_status="ok",
        ),
        ServerMetric(
            server_id="srv-metrics-w7",
            timestamp=base + timedelta(minutes=1, seconds=10),
            sampled_at=base + timedelta(minutes=1, seconds=10),
            cpu_percent=50.0,
            memory_mb=1536.0,
            player_count=6,
            tps=18.0,
            mspt=35.0,
            disk_free_mb=9980.0,
            server_state="running",
            collection_status="ok",
            tps_status="ok",
        ),
    ]
    for s in raw_samples:
        db_session.add(s)
    await db_session.commit()

    summary_res = await async_client.get(
        "/api/metrics/srv-metrics-w7/summary",
        params={"start": (base - timedelta(minutes=5)).isoformat(), "end": (base + timedelta(minutes=5)).isoformat()},
    )
    assert summary_res.status_code == 200
    cpu_agg = summary_res.json()["aggregates"]["cpu_percent"]
    assert cpu_agg["latest"] == 50.0
    assert cpu_agg["p95"] is not None

    resampled = metrics_export.resample_raw_mean_1m(raw_samples, ["cpu_percent", "memory_mb", "tps"])
    assert len(resampled) == 2
    assert resampled[0]["cpu_percent"] == pytest.approx(20.0)
    assert resampled[0]["memory_mb"] == pytest.approx(768.0)
    assert resampled[1]["cpu_percent"] == pytest.approx(50.0)

    report = metrics_report.collect_report_data(raw_samples, [], kind="daily", interval_seconds=10, now=base + timedelta(minutes=2))
    assert set(report["aggregates"].keys()) == set(AGGREGATED_FIELDS)
    assert len(report["aggregates"]) == 23


@pytest.mark.asyncio
async def test_alert_proposal_approval_and_channel_test(async_client, db_session, admin_user, tmp_path: Path, monkeypatch):
    """
    EN: Verify incident proposal approval/rejection endpoints enforce re-authentication on approval,
        execute approved remediation, record audit logs, and test alert notification channels.
    JA: インシデント提案の承認・却下 API における再認証要件、アクション実行、監査ログ記録、および通知チャネルテスト送信を検証する。
    """
    srv_dir = tmp_path / "alert_srv"
    srv_dir.mkdir(parents=True)
    srv = MinecraftServer(
        id="srv-alert-approve",
        name="Alert Target",
        server_type="paper",
        mc_version="1.21.1",
        directory=str(srv_dir),
    )
    rule = AlertRule(
        id="rule-prop-1",
        server_id="srv-alert-approve",
        name="High CPU",
        metric="cpu_percent",
        operator="ge",
        threshold=90.0,
        action_config=json.dumps({"action": "backup_proposal"}),
        created_by=admin_user.username,
    )
    inc = AlertIncident(
        id="inc-prop-1",
        rule_id="rule-prop-1",
        server_id="srv-alert-approve",
        metric="cpu_percent",
        severity="warning",
        status="open",
        fire_value=95.0,
    )
    entry = AlertIncidentEntry(
        incident_id="inc-prop-1",
        entry_type="action",
        actor="system",
        detail=json.dumps({"action": "backup_proposal"}),
    )
    db_session.add_all([srv, rule, inc, entry])
    await db_session.commit()

    monkeypatch.setattr("services.alert_service.execute_approved_action", AsyncMock(return_value={"executed": True, "ok": True}))

    missing_reauth = await async_client.post(
        "/api/alerts/incidents/inc-prop-1/approve",
        json={"decision": "approve", "action": "backup_proposal"},
    )
    assert missing_reauth.status_code == 403
    assert "reauth_required" in str(missing_reauth.json().get("detail", ""))

    reauth_token, _ = mfa_service.create_reauth_token(admin_user.username)
    approved_res = await async_client.post(
        "/api/alerts/incidents/inc-prop-1/approve",
        headers={"X-Reauth-Token": reauth_token},
        json={"decision": "approve", "action": "backup_proposal"},
    )
    assert approved_res.status_code == 200
    assert approved_res.json()["decision"] == "approved"
    assert approved_res.json()["action"] == "backup"

    inc2 = AlertIncident(
        id="inc-prop-2",
        rule_id="rule-prop-1",
        server_id="srv-alert-approve",
        metric="cpu_percent",
        severity="warning",
        status="open",
        fire_value=92.0,
    )
    entry2 = AlertIncidentEntry(
        incident_id="inc-prop-2",
        entry_type="action",
        actor="system",
        detail=json.dumps({"action": "restart_proposal"}),
    )
    db_session.add_all([inc2, entry2])
    await db_session.commit()

    reject_res = await async_client.post(
        "/api/alerts/incidents/inc-prop-2/approve",
        json={"decision": "reject", "action": "restart_proposal"},
    )
    assert reject_res.status_code == 200
    assert reject_res.json()["decision"] == "rejected"

    monkeypatch.setattr(alert_notify, "send_test_channel", AsyncMock(return_value="unconfigured"))
    unconf_res = await async_client.post("/api/alerts/channels/test", json={"channel": "webhook"})
    assert unconf_res.status_code == 200
    assert unconf_res.json()["ok"] is False
    assert unconf_res.json()["status"] == "unconfigured"

    monkeypatch.setattr(alert_notify, "send_test_channel", AsyncMock(return_value="ok"))
    ok_res = await async_client.post("/api/alerts/channels/test", json={"channel": "email"})
    assert ok_res.status_code == 200
    assert ok_res.json()["ok"] is True

    audit_actions = (await db_session.execute(select(AuditLog.action))).scalars().all()
    assert AuditAction.ALERT_ACTION_APPROVE in audit_actions
    assert AuditAction.ALERT_ACTION_REJECT in audit_actions
    assert AuditAction.ALERT_CHANNEL_TEST in audit_actions


@pytest.mark.asyncio
async def test_admin_logs_tail_settings_and_security(async_client, db_session, tmp_path: Path, monkeypatch):
    """
    EN: Verify administrator log category listing, tail inspection, zip/traversal rejection,
        and validated runtime log settings updates with clean restoration.
    JA: 管理者用システムログのカテゴリ絞り込み、末尾取得、ZIP/パストラバーサル拒否、およびログ設定更新・検証をテストする。
    """
    log_dir = tmp_path / "sys_logs"
    (log_dir / "app").mkdir(parents=True)
    (log_dir / "archive").mkdir(parents=True)
    log_file = log_dir / "app" / "api_2026-11-15.log"
    log_file.write_text("line1\nline2\nline3\nline4\n", encoding="utf-8")
    zip_file = log_dir / "archive" / "app_2026-11-01.log.zip"
    zip_file.write_bytes(b"PK\x05\x06" + b"\x00" * 18)

    orig_log_dir = _config_mod.settings.LOG_DIR
    orig_level = _config_mod.settings.LOG_LEVEL
    orig_ret = _config_mod.settings.LOG_RETENTION_DAYS
    orig_max = _config_mod.settings.LOG_MAX_BYTES
    root_logger = logging.getLogger()
    orig_root_level = root_logger.level
    orig_handler_states = [
        (
            h,
            h.level,
            getattr(h, "retention_days", None),
            getattr(h, "maxBytes", None),
        )
        for h in root_logger.handlers
    ]
    monkeypatch.setattr(_config_mod.settings, "LOG_DIR", str(log_dir))

    try:
        list_res = await async_client.get("/api/admin/logs", params={"category": "app"})
        assert list_res.status_code == 200
        filenames = [f["filename"] for f in list_res.json()["files"]]
        assert filenames == ["app/api_2026-11-15.log"]

        tail_res = await async_client.get(
            "/api/admin/logs/tail",
            params={"filename": "app/api_2026-11-15.log", "lines": 2},
        )
        assert tail_res.status_code == 200
        assert tail_res.json()["lines"] == ["line3", "line4"]
        assert tail_res.json()["line_count"] == 2

        zip_tail = await async_client.get(
            "/api/admin/logs/tail",
            params={"filename": "archive/app_2026-11-01.log.zip"},
        )
        assert zip_tail.status_code == 400

        trav_tail = await async_client.get(
            "/api/admin/logs/tail",
            params={"filename": "../.env"},
        )
        assert trav_tail.status_code == 400

        bad_lvl = await async_client.patch("/api/admin/logs/settings", json={"log_level": "VERBOSE"})
        assert bad_lvl.status_code == 422

        bad_size = await async_client.patch("/api/admin/logs/settings", json={"log_max_bytes": 512})
        assert bad_size.status_code == 422

        ok_patch = await async_client.patch(
            "/api/admin/logs/settings",
            json={"log_level": "WARN", "log_retention_days": 30, "log_max_bytes": 2097152},
        )
        assert ok_patch.status_code == 200
        assert ok_patch.json() == {
            "log_level": "WARN",
            "log_retention_days": 30,
            "log_max_bytes": 2097152,
        }

        get_set = await async_client.get("/api/admin/logs/settings")
        assert get_set.status_code == 200
        assert get_set.json()["log_retention_days"] == 30

        audit_actions = (await db_session.execute(select(AuditLog.action))).scalars().all()
        assert AuditAction.ADMIN_LOGS_SETTINGS_UPDATE in audit_actions
    finally:
        _config_mod.settings.LOG_DIR = orig_log_dir
        _config_mod.settings.LOG_LEVEL = orig_level
        _config_mod.settings.LOG_RETENTION_DAYS = orig_ret
        _config_mod.settings.LOG_MAX_BYTES = orig_max
        root_logger.setLevel(orig_root_level)
        for handler, h_level, h_ret, h_max in orig_handler_states:
            handler.setLevel(h_level)
            if isinstance(handler, DailyCategoryFileHandler):
                if h_ret is not None:
                    handler.retention_days = h_ret
                if h_max is not None:
                    handler.maxBytes = h_max


def test_no_direct_auditlog_instantiation_in_routers():
    """
    EN: Verify no API router instantiates AuditLog directly outside audit_service.record.
    JA: 全 API ルーター内で audit_service.record を介さずに直接 AuditLog(...) を生成していないことを AST 検証する。
    """
    routers_dir = Path(__file__).resolve().parents[1] / "routers"
    violations: list[str] = []
    for py_file in sorted(routers_dir.glob("*.py")):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                func = node.func
                if isinstance(func, ast.Name) and func.id == "AuditLog":
                    violations.append(f"{py_file.name}:{node.lineno}")
    assert violations == []
