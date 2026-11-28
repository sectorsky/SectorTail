# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Comprehensive regression test suite covering power-user APIs, security guards,
    storage adapters, scheduler workflows, mod filtering, server tags, alerts, and world management.
JA: 高度なユーザー向けAPI、セキュリティ検証、ストレージアダプタ、スケジューラ運用、
    Mod検索フィルタ、サーバータグ、アラート、およびワールド管理を網羅する回帰テストスイート。
"""

from __future__ import annotations

import io
import json
import os
import stat
import sys
import tarfile
import time
import uuid
import zipfile
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from core import config as _config_mod
from core.security import create_access_token, decode_access_token, hash_password
from database import Base, get_db
from httpx import ASGITransport, AsyncClient
from main import app
from models import (
    AlertIncident,
    AlertRule,
    AuditLog,
    DelegationRule,
    MetricRollup,
    MinecraftServer,
    Permission,
    Role,
    RolePermission,
    RoleServerScope,
    SchedulerExecutionLog,
    SchedulerProfile,
    ServerMetric,
    ServerTag,
    User,
    UserRole,
)
from services import session_registry
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


@asynccontextmanager
async def _isolated_db(tmp_path: Path, monkeypatch):
    """
    EN: Construct an isolated temporary SQLite async database and restore FastAPI dependency overrides on exit.
    JA: 一時 SQLite 非同期データベースを構築し、終了時に FastAPI の依存性オーバーライドを復元する。
    """
    import database as db_module

    db_file = tmp_path / f"power_features_{id(tmp_path)}_{time.time_ns()}.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_maker = async_sessionmaker(engine, expire_on_commit=False)
    prev_overrides = dict(app.dependency_overrides)

    async def _override_get_db():
        async with session_maker() as s:
            yield s

    monkeypatch.setattr(db_module, "AsyncSessionLocal", session_maker)
    monkeypatch.setattr(db_module, "get_db", _override_get_db)
    app.dependency_overrides[get_db] = _override_get_db
    try:
        yield session_maker
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(prev_overrides)
        await engine.dispose()


async def _create_user_with_perms(
    db,
    username: str,
    perm_keys: list[str],
    *,
    role: str = "user",
    server_ids: list[str] | None = None,
    allow_all: bool = False,
) -> tuple[User, dict[str, str]]:
    """
    EN: Create a user record, attach optional scoped permissions, and return Bearer headers.
    JA: テスト用ユーザーと任意スコープ付き権限を作成し、Bearer 認証ヘッダを返す。
    """
    uid = str(uuid.uuid4())
    user = User(
        id=uid,
        username=username,
        display_name=username,
        hashed_password=hash_password("StrongPass123!"),
        role=role,
        is_active=True,
    )
    db.add(user)
    await db.flush()

    if perm_keys:
        r = Role(name=f"role_{username}_{uuid.uuid4().hex[:6]}", description="test role", is_system_role=False)
        db.add(r)
        await db.flush()
        for key in perm_keys:
            perm = (await db.execute(select(Permission).where(Permission.key == key))).scalar_one_or_none()
            if perm is None:
                perm = Permission(key=key, description=key)
                db.add(perm)
                await db.flush()
            db.add(RolePermission(role_id=r.id, permission_id=perm.id))
        if allow_all:
            db.add(RoleServerScope(role_id=r.id, server_id=None, allow_all=True))
        elif server_ids:
            for sid in server_ids:
                db.add(RoleServerScope(role_id=r.id, server_id=sid, allow_all=False))
        db.add(UserRole(user_id=user.id, role_id=r.id))
    token = create_access_token({"sub": user.username, "role": user.role, "tv": 0})
    claims = decode_access_token(token)
    await session_registry.register_session(db, user, claims["jti"])
    await db.commit()
    return user, {"Authorization": f"Bearer {token}"}


# ─────────────────────────────────────────────────────────────────────────────
# Area 1: Server Creation & Local Directory Import Guards
# ─────────────────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_area1_advanced_server_create_and_directory_import_guard(tmp_path: Path, monkeypatch):
    """
    EN: Verify server creation persists advanced fields and local directory import enforces admin-only access.
    JA: 高度な設定項目付きサーバー作成の永続化およびローカルディレクトリ取込の管理者限定ガードを検証する。
    """
    monkeypatch.setattr(_config_mod.settings, "SERVERS_DIR", str(tmp_path / "servers"))
    monkeypatch.setattr("routers.servers._download_jar_for_server", AsyncMock())
    monkeypatch.setattr("services.server_notification_service.notify_server_event", AsyncMock())

    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        async with session_maker() as db:
            _admin, admin_headers = await _create_user_with_perms(db, "admin_a1", [], role="admin")
            _user, user_headers = await _create_user_with_perms(db, "user_a1", ["server.create"], allow_all=True)

        local_dir = tmp_path / "existing_mc"
        local_dir.mkdir(parents=True)

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            create_res = await client.post(
                "/api/servers",
                json={
                    "name": "adv-srv",
                    "display_name": "Advanced Paper",
                    "server_type": "paper",
                    "mc_version": "1.21.4",
                    "metrics_retention_days": 45,
                    "maintenance_mode": True,
                    "dynmap_url": "https://dynmap.example.org/world",
                    "memory_max_mb": 4096,
                    "cpu_quota_percent": 150,
                },
                headers=admin_headers,
            )
            assert create_res.status_code == 200
            body = create_res.json()
            assert body["server_type"] == "paper"
            assert body["metrics_retention_days"] == 45
            assert body["maintenance_mode"] is True
            assert body["dynmap_url"] == "https://dynmap.example.org/world"
            assert body["memory_max_mb"] == 4096
            assert body["cpu_quota_percent"] == 150

            import_res = await client.post(
                "/api/v1/import/local",
                json={"import_type": "directory", "path": str(local_dir), "name": "blocked-dir"},
                headers=user_headers,
            )
            assert import_res.status_code == 403
            detail = import_res.json()["detail"]
            assert "api.import.directory_admin_only" in json.dumps(detail)


# ─────────────────────────────────────────────────────────────────────────────
# Area 2: Analytics, Forecast, Events, and Retention Cleanup
# ─────────────────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_area2_analytics_events_and_retention_cleanup(tmp_path: Path, monkeypatch):
    """
    EN: Verify anomalies, heatmap, forecast threshold, manual event lifecycle, and retention cleanup.
    JA: 異常検知・ヒートマップ・予測しきい値・変更イベントの作成削除・保持期間クリーンアップを検証する。
    """
    from services import metrics_retention

    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        now = datetime.now(timezone.utc)
        async with session_maker() as db:
            _admin, admin_headers = await _create_user_with_perms(db, "admin_a2", [], role="admin")
            srv_dir = tmp_path / "srv_a2"
            srv_dir.mkdir()
            srv = MinecraftServer(
                id="srv-a2",
                name="AnalyticsSrv",
                directory=str(srv_dir),
                server_type="paper",
                metrics_retention_days=7,
            )
            db.add(srv)
            await db.flush()
            for i in range(25):
                ts = now - timedelta(minutes=25 - i)
                db.add(
                    ServerMetric(
                        server_id=srv.id,
                        timestamp=ts,
                        sampled_at=ts,
                        cpu_percent=15.0 + (i % 3) + (80.0 if i == 24 else 0.0),
                        memory_mb=1024.0 + i * 8.0,
                        player_count=i % 5,
                        tps=20.0,
                        mspt=12.0,
                    )
                )
            db.add(
                MetricRollup(
                    server_id=srv.id,
                    granularity="5m",
                    bucket_start=now - timedelta(days=95),
                    sample_count=10,
                    metrics_json="{}",
                )
            )
            await db.commit()

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            anom = await client.get(
                "/api/metrics/srv-a2/anomalies",
                params={"metric": "cpu_percent", "hours": 24, "sensitivity": "medium"},
                headers=admin_headers,
            )
            assert anom.status_code == 200
            assert "anomalies" in anom.json()

            heat = await client.get(
                "/api/metrics/srv-a2/heatmap",
                params={"metric": "player_count", "hours": 24},
                headers=admin_headers,
            )
            assert heat.status_code == 200
            assert "cells" in heat.json()

            fc = await client.get(
                "/api/metrics/srv-a2/forecast",
                params={"metric": "memory_mb", "days": 14, "history_days": 30, "threshold": 4096},
                headers=admin_headers,
            )
            assert fc.status_code == 200
            assert fc.json()["threshold"] == 4096

            ev_create = await client.post(
                "/api/metrics/srv-a2/events",
                json={
                    "event_type": "config.settings",
                    "label": "Adjusted view-distance",
                    "detail": {"note": "Set to 10"},
                },
                headers=admin_headers,
            )
            assert ev_create.status_code == 201
            ev_id = ev_create.json()["id"]

            ev_del = await client.delete(f"/api/metrics/srv-a2/events/{ev_id}", headers=admin_headers)
            assert ev_del.status_code == 200
            assert ev_del.json()["deleted"] is True

        purged = await metrics_retention.run_retention_cleanup()
        assert purged >= 1
        async with session_maker() as db:
            remaining = (await db.execute(select(MetricRollup).where(MetricRollup.server_id == "srv-a2"))).scalars().all()
            assert len(remaining) == 0


# ─────────────────────────────────────────────────────────────────────────────
# Area 3: Audit Export & Server Log IP Redaction
# ─────────────────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_area3_audit_filtering_export_and_log_redaction(tmp_path: Path, monkeypatch):
    """
    EN: Verify audit multi-axis filters, BOM+formula-safe CSV export, JSON export, and IPv4/IPv6 log redaction.
    JA: 監査ログの多軸検索・BOM付きCSV数式無害化・JSON出力およびIPv4/IPv6アドレスマスク処理を検証する。
    """
    from services.server_logs_service import redact_log_ip_addresses

    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        now = datetime.now(timezone.utc)
        async with session_maker() as db:
            admin, admin_headers = await _create_user_with_perms(db, "audit_actor", [], role="admin")
            db.add(
                AuditLog(
                    user_id=admin.id,
                    action="server_update",
                    target="=cmd|'/C calc'!A0",
                    detail="+malicious_detail",
                    ip_address="203.0.113.42",
                    timestamp=now - timedelta(hours=1),
                )
            )
            db.add(
                AuditLog(
                    user_id=admin.id,
                    action="user_login",
                    target="audit_actor",
                    detail="normal login",
                    ip_address="198.51.100.7",
                    timestamp=now - timedelta(days=5),
                )
            )
            await db.commit()

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            res = await client.get(
                "/api/audit/",
                params={"actor": "audit_actor", "action": "server_update", "ip": "203.0.113", "detail_q": "malicious"},
                headers=admin_headers,
            )
            assert res.status_code == 200
            assert int(res.headers["X-Total-Count"]) == 1
            rows = res.json()
            assert len(rows) == 1
            assert rows[0]["action"] == "server_update"

            bad_range = await client.get(
                "/api/audit/",
                params={"date_from": "not-a-date"},
                headers=admin_headers,
            )
            assert bad_range.status_code == 400
            assert bad_range.json()["detail"] == "i18n:api.audit.invalid_date_range"

            empty_range = await client.get(
                "/api/audit/",
                params={"date_from": "2026-10-10", "date_to": "2026-10-01"},
                headers=admin_headers,
            )
            assert empty_range.status_code == 200
            assert empty_range.json() == []

            csv_res = await client.get("/api/audit/export", params={"format": "csv", "action": "server_update"}, headers=admin_headers)
            assert csv_res.status_code == 200
            csv_text = csv_res.content.decode("utf-8")
            assert csv_text.startswith("\ufeff")
            assert "'=cmd|'/C calc'!A0" in csv_text
            assert "'+malicious_detail" in csv_text

            json_res = await client.get("/api/audit/export", params={"format": "json", "action": "server_update"}, headers=admin_headers)
            assert json_res.status_code == 200
            exported = json.loads(json_res.content.decode("utf-8"))
            assert len(exported) == 1
            assert exported[0]["ip_address"] == "203.0.113.42"

    raw_log = (
        "[12:00:01] [Server thread/INFO]: Alice[/203.0.113.5:51234] logged in from [2001:db8::1] "
        "v1.21.4 node=fe80::1%eth0"
    )
    redacted = redact_log_ip_addresses(raw_log)
    assert "203.0.113.5" not in redacted
    assert "2001:db8::1" not in redacted
    assert "fe80::1" not in redacted
    assert "1.21.4" in redacted
    assert "[REDACTED_IP]" in redacted


# ─────────────────────────────────────────────────────────────────────────────
# Area 4: Player OP Levels (1-4), IP Bans, and Bedrock Rejection
# ─────────────────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_area4_players_op_levels_ip_bans_and_bedrock_guards(tmp_path: Path, monkeypatch):
    """
    EN: Verify Java OP level updates (1-4), IP ban/unban operations, validation errors, and Bedrock rejections.
    JA: Java 版 OP レベル (1〜4) 更新・IP BAN/解除・バリデーションエラー、および Bedrock 版の拒否応答を検証する。
    """
    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        java_dir = tmp_path / "srv_java"
        bedrock_dir = tmp_path / "srv_bedrock"
        java_dir.mkdir()
        bedrock_dir.mkdir()
        (java_dir / "ops.json").write_text(
            json.dumps(
                [
                    {
                        "uuid": "00000000-0000-4000-8000-000000000001",
                        "name": "BuilderOne",
                        "level": 4,
                        "bypassesPlayerLimit": False,
                    }
                ]
            ),
            encoding="utf-8",
        )
        (java_dir / "banned-ips.json").write_text("[]", encoding="utf-8")

        async with session_maker() as db:
            _admin, admin_headers = await _create_user_with_perms(db, "admin_a4", [], role="admin")
            db.add(MinecraftServer(id="srv-java-p", name="JavaSrv", directory=str(java_dir), server_type="paper"))
            db.add(MinecraftServer(id="srv-bed-p", name="BedrockSrv", directory=str(bedrock_dir), server_type="bedrock"))
            await db.commit()

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            lvl_res = await client.patch(
                "/api/players/srv-java-p/ops/level",
                json={"player": "BuilderOne", "level": 2, "bypasses_player_limit": True},
                headers=admin_headers,
            )
            assert lvl_res.status_code == 200
            assert lvl_res.json()["level"] == 2
            saved_ops = json.loads((java_dir / "ops.json").read_text(encoding="utf-8"))
            assert saved_ops[0]["level"] == 2
            assert saved_ops[0]["bypassesPlayerLimit"] is True

            bad_lvl = await client.patch(
                "/api/players/srv-java-p/ops/level",
                json={"player": "BuilderOne", "level": 9},
                headers=admin_headers,
            )
            assert bad_lvl.status_code == 400
            assert bad_lvl.json()["detail"] == "i18n:players_api.invalid_op_level"

            ban_res = await client.post(
                "/api/players/srv-java-p/ban-ip",
                json={"ip": "203.0.113.99", "reason": "Spamming"},
                headers=admin_headers,
            )
            assert ban_res.status_code == 200
            assert ban_res.json()["ip"] == "203.0.113.99"

            bad_ip = await client.post(
                "/api/players/srv-java-p/ban-ip",
                json={"ip": "not-an-ip"},
                headers=admin_headers,
            )
            assert bad_ip.status_code == 400
            assert bad_ip.json()["detail"] == "i18n:players_api.invalid_ip"

            unban_res = await client.post(
                "/api/players/srv-java-p/unban-ip",
                json={"ip": "203.0.113.99"},
                headers=admin_headers,
            )
            assert unban_res.status_code == 200
            assert json.loads((java_dir / "banned-ips.json").read_text(encoding="utf-8")) == []

            bed_op = await client.patch(
                "/api/players/srv-bed-p/ops/level",
                json={"player": "BedUser", "level": 2},
                headers=admin_headers,
            )
            assert bed_op.status_code == 400
            assert bed_op.json()["detail"] == "i18n:players_api.op_level_bedrock_unsupported"

            bed_ip = await client.post(
                "/api/players/srv-bed-p/ban-ip",
                json={"ip": "203.0.113.99"},
                headers=admin_headers,
            )
            assert bed_ip.status_code == 400
            assert bed_ip.json()["detail"] == "i18n:players_api.ip_ban_bedrock_unsupported"


# ─────────────────────────────────────────────────────────────────────────────
# Area 5: File Search/Read/Chmod/Compress & Storage SSRF/XXE/S3 Guards
# ─────────────────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_area5_file_operations_and_storage_security_guards(tmp_path: Path, monkeypatch):
    """
    EN: Verify file search, read 413/415 limits, POSIX chmod, tar.gz compression, SSRF guard, WebDAV XXE guard, and S3 options.
    JA: ファイル再帰検索・読込413/415制限・POSIX chmod・tar.gz圧縮、SSRF防御、WebDAV XXE防御、S3オプションを検証する。
    """
    from services import file_service
    from services.storage.cloud import build_s3_client
    from services.storage.url_guard import validate_storage_url
    from services.storage.webdav import parse_safe_dav_xml

    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        srv_dir = tmp_path / "srv_files"
        nested_dir = srv_dir / "config"
        nested_dir.mkdir(parents=True)
        (nested_dir / "paper-global.yml").write_text("version: 29\n", encoding="utf-8")
        (srv_dir / "binary.dat").write_bytes(b"\x00\x01\x02\xff\xfe\x00binary")
        script_file = srv_dir / "start.sh"
        script_file.write_text("#!/bin/sh\necho ok\n", encoding="utf-8")
        os.chmod(script_file, 0o644)
        (srv_dir / "huge.txt").write_bytes(b"A" * 64)

        async with session_maker() as db:
            _admin, admin_headers = await _create_user_with_perms(db, "admin_a5", [], role="admin")
            db.add(MinecraftServer(id="srv-files-1", name="FileSrv", directory=str(srv_dir), server_type="paper"))
            await db.commit()

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            search_res = await client.get(
                "/api/files/srv-files-1/search",
                params={"q": "paper-global"},
                headers=admin_headers,
            )
            assert search_res.status_code == 200
            names = [item["name"] for item in search_res.json()["items"]]
            assert "paper-global.yml" in names

            bin_res = await client.get("/api/files/srv-files-1/read", params={"path": "binary.dat"}, headers=admin_headers)
            assert bin_res.status_code == 415
            assert bin_res.json()["detail"] == "i18n:api.files.binary_file"

            monkeypatch.setattr(file_service, "MAX_EDITOR_READ_BYTES", 32)
            big_res = await client.get("/api/files/srv-files-1/read", params={"path": "huge.txt"}, headers=admin_headers)
            assert big_res.status_code == 413
            assert big_res.json()["detail"] == "i18n:api.files.file_too_large"

            if os.name == "posix":
                chmod_res = await client.post(
                    "/api/files/srv-files-1/chmod",
                    json={"path": "start.sh", "mode": "755"},
                    headers=admin_headers,
                )
                assert chmod_res.status_code == 200
                assert stat.S_IMODE(os.stat(script_file).st_mode) == 0o755

            bad_mode = await client.post(
                "/api/files/srv-files-1/chmod",
                json={"path": "start.sh", "mode": "999"},
                headers=admin_headers,
            )
            assert bad_mode.status_code == 400
            assert bad_mode.json()["detail"] == "i18n:api.files.invalid_mode"

            comp_res = await client.post(
                "/api/files/srv-files-1/compress",
                json={"paths": ["config/paper-global.yml"], "dest_name": "bundle.tar.gz", "format": "tar.gz"},
                headers=admin_headers,
            )
            assert comp_res.status_code == 200
            archive_path = srv_dir / "bundle.tar.gz"
            assert archive_path.is_file()
            with tarfile.open(archive_path, "r:gz") as tf:
                assert any(m.name.endswith("paper-global.yml") for m in tf.getmembers())

    for blocked in ("http://127.0.0.1:9000", "http://localhost:8080", "http://[::1]:9000", "http://169.254.169.254/latest", "ftp://files.example.org"):
        with pytest.raises(ValueError, match="unsafe_endpoint_url"):
            validate_storage_url(blocked)

    from core.config import settings

    with pytest.raises(ValueError, match="error_private_network_blocked"):
        validate_storage_url("https://192.168.10.20:9000/bucket")

    monkeypatch.setattr(settings, "BACKUP_ALLOW_PRIVATE_NETWORK", True)
    assert validate_storage_url("https://192.168.10.20:9000/bucket") == "https://192.168.10.20:9000/bucket"

    with pytest.raises(ValueError, match="DOCTYPE|ENTITY"):
        parse_safe_dav_xml(b'<?xml version="1.0"?><!DOCTYPE foo [<!ENTITY xxe "bad">]><D:multistatus xmlns:D="DAV:"/>')
    with pytest.raises(ValueError, match="size"):
        parse_safe_dav_xml(b"<D:multistatus/>" + b" " * (2 * 1024 * 1024 + 8))
    root = parse_safe_dav_xml(b'<?xml version="1.0"?><D:multistatus xmlns:D="DAV:"/>')
    assert root.tag.endswith("multistatus")

    captured: dict = {}

    class _FakeBoto3:
        @staticmethod
        def client(service_name, **kwargs):
            captured["service"] = service_name
            captured.update(kwargs)
            return SimpleNamespace(**kwargs)

    monkeypatch.setitem(sys.modules, "boto3", _FakeBoto3)
    build_s3_client(
        {
            "access_key_id": "AKIA_TEST",
            "secret_access_key": "SECRET_TEST",
            "region": "us-east-1",
            "endpoint_url": "https://192.168.1.50:9000",
            "force_path_style": True,
            "verify_ssl": False,
        }
    )
    assert captured["service"] == "s3"
    assert captured["verify"] is False
    assert captured["config"].s3["addressing_style"] == "path"


# ─────────────────────────────────────────────────────────────────────────────
# Area 6: Scheduler Draft Dry-Run / History / Clone / Porting & Delegation Lifecycle
# ─────────────────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_area6_scheduler_power_endpoints_and_delegation_lifecycle(tmp_path: Path, monkeypatch):
    """
    EN: Verify scheduler draft dry-run, execution history endpoints, duplicate/export/import, and delegation pause/expiry.
    JA: スケジューラ下書きドライラン・実行履歴取得・複製・エクスポート/インポートおよび委任一時停止/失効を検証する。
    """
    from services import delegation_service

    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        now = datetime.now(timezone.utc)
        async with session_maker() as db:
            admin, admin_headers = await _create_user_with_perms(db, "admin_a6", [], role="admin")
            delegatee, _ = await _create_user_with_perms(db, "delegate_a6", [])
            srv_dir = tmp_path / "srv_a6"
            srv_dir.mkdir()
            srv = MinecraftServer(id="srv-a6", name="SchedSrv", directory=str(srv_dir), server_type="paper")
            db.add(srv)
            await db.flush()

            prof = SchedulerProfile(
                id="prof-a6",
                server_id=srv.id,
                name="Nightly Save",
                trigger_type="cron",
                trigger_config=json.dumps({"cron": "0 3 * * *"}),
                tasks=json.dumps([{"type": "command", "command": "save-all"}]),
                is_enabled=True,
            )
            db.add(prof)
            await db.flush()
            db.add(
                SchedulerExecutionLog(
                    profile_id=prof.id,
                    server_id=srv.id,
                    profile_name=prof.name,
                    trigger_type="cron",
                    run_mode="normal",
                    status="success",
                    started_at=now - timedelta(minutes=2),
                    finished_at=now - timedelta(minutes=1),
                    duration_ms=1000,
                    task_results_json="[]",
                )
            )
            d_rule = DelegationRule(
                id="del-a6",
                granter_id=admin.id,
                delegatee_id=delegatee.id,
                max_permission_level=50,
                allowed_role_ids="[]",
                allowed_permission_keys=json.dumps(["server.console.read"]),
                allowed_server_ids=json.dumps([srv.id]),
                is_active=True,
                expires_at=now + timedelta(days=2),
            )
            db.add(d_rule)
            await db.commit()

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            draft_res = await client.post(
                "/api/scheduler/dry-run/draft",
                json={
                    "name": "Unsaved Draft",
                    "server_id": "srv-a6",
                    "trigger_type": "cron",
                    "trigger_config": json.dumps({"cron": "*/10 * * * *"}),
                    "tasks": json.dumps([{"type": "command", "command": "say hello"}]),
                    "dry_run": {"bypass_conditions": True, "mock_server_status": "running"},
                },
                headers=admin_headers,
            )
            assert draft_res.status_code == 200
            assert draft_res.json().get("side_effects_guaranteed_zero") is True

            execs = await client.get("/api/scheduler/executions", headers=admin_headers)
            assert execs.status_code == 200
            assert len(execs.json()) == 1

            p_execs = await client.get("/api/scheduler/profiles/prof-a6/executions", headers=admin_headers)
            assert p_execs.status_code == 200
            assert len(p_execs.json()) == 1

            dup_res = await client.post("/api/scheduler/profiles/prof-a6/duplicate", headers=admin_headers)
            assert dup_res.status_code == 200
            assert dup_res.json()["is_enabled"] is False
            assert "(Copy)" in dup_res.json()["name"]

            exp_res = await client.get("/api/scheduler/profiles/prof-a6/export", headers=admin_headers)
            assert exp_res.status_code == 200
            exp_data = exp_res.json()
            assert exp_data["format_version"] == 1

            imp_res = await client.post(
                "/api/scheduler/profiles/import",
                json={
                    "name": "Imported Schedule",
                    "server_id": "srv-a6",
                    "trigger_type": exp_data["trigger_type"],
                    "trigger_config": exp_data["trigger_config"],
                    "tasks": exp_data["tasks"],
                    "is_enabled": False,
                },
                headers=admin_headers,
            )
            assert imp_res.status_code == 200
            assert imp_res.json()["name"] == "Imported Schedule"

            patch_pause = await client.patch(
                "/api/delegation/rules/del-a6",
                json={"is_active": False},
                headers=admin_headers,
            )
            assert patch_pause.status_code == 200
            assert patch_pause.json()["is_active"] is False

        async with session_maker() as db:
            user_del = (await db.execute(select(User).where(User.id == delegatee.id))).scalar_one()
            limits_paused = await delegation_service.effective_limits(db, user_del)
            assert limits_paused.active is False

            row = (await db.execute(select(DelegationRule).where(DelegationRule.id == "del-a6"))).scalar_one()
            row.is_active = True
            row.expires_at = now - timedelta(minutes=5)
            await db.commit()
            assert delegation_service.is_rule_effective(row, now=now) is False
            limits_expired = await delegation_service.effective_limits(db, user_del)
            assert limits_expired.active is False

            row.expires_at = now + timedelta(days=5)
            await db.commit()
            assert delegation_service.is_rule_effective(row, now=now) is True
            limits_valid = await delegation_service.effective_limits(db, user_del)
            assert limits_valid.active is True
            assert "server.console.read" in limits_valid.allowed_permission_keys


# ─────────────────────────────────────────────────────────────────────────────
# Area 7: Mod Search Facets / Loader Toggle & Scoped Java Usage Details
# ─────────────────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_area7_mod_search_facets_and_scoped_java_usage(tmp_path: Path, monkeypatch):
    """
    EN: Verify Modrinth env_server=compatible facet, CurseForge loader filter toggle, proxy version bypass, and Java server scoping.
    JA: Modrinth互換環境ファセット・CurseForgeローダー絞り込み・プロキシバージョン省略・Java利用サーバーのスコープ分離を検証する。
    """
    from services import java_manager

    recorded_calls: list[dict] = []

    class _MockAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, url, params=None, headers=None):
            recorded_calls.append({"url": url, "params": dict(params or {}), "headers": dict(headers or {})})
            if "modrinth" in url:
                payload = {"hits": [], "total_hits": 0}
                if "/version" in url:
                    payload = []
            else:
                payload = {"data": [], "pagination": {"totalCount": 0}}
            req = httpx.Request("GET", url, params=params)
            return httpx.Response(200, json=payload, request=req)

    monkeypatch.setattr("routers.server_mods_search.httpx.AsyncClient", _MockAsyncClient)
    monkeypatch.setattr(_config_mod.settings, "CURSEFORGE_API_KEY", "cf-test-key")

    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        d1 = tmp_path / "srv_mod_fabric"
        d2 = tmp_path / "srv_mod_velocity"
        d1.mkdir()
        d2.mkdir()
        async with session_maker() as db:
            _admin, admin_headers = await _create_user_with_perms(db, "admin_a7", [], role="admin")
            db.add(
                MinecraftServer(
                    id="srv-fab",
                    name="FabricMod",
                    directory=str(d1),
                    server_type="fabric",
                    mc_version="1.21.1",
                    java_version="jdk-21",
                )
            )
            db.add(
                MinecraftServer(
                    id="srv-vel",
                    name="VelocityProxy",
                    directory=str(d2),
                    server_type="velocity",
                    mc_version="3.4.0",
                    java_version="jdk-21",
                )
            )
            await db.commit()

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            mr_res = await client.get(
                "/api/servers/srv-fab/mods/search",
                params={"provider": "modrinth", "env_server": "compatible", "query": "sodium"},
                headers=admin_headers,
            )
            assert mr_res.status_code == 200
            assert '["server_side:required","server_side:optional"]' in recorded_calls[-1]["params"]["facets"]

            cf_res = await client.get(
                "/api/servers/srv-fab/mods/search",
                params={"provider": "curseforge", "filter_loader": "true", "query": "iris"},
                headers=admin_headers,
            )
            assert cf_res.status_code == 200
            assert recorded_calls[-1]["params"].get("modLoaderType") == 4

            vel_res = await client.get(
                "/api/servers/srv-vel/mods/search/modrinth/test-proj",
                headers=admin_headers,
            )
            assert vel_res.status_code == 200
            assert "game_versions" not in recorded_calls[-1]["params"]

        async with session_maker() as db:
            full_counts = await java_manager.get_java_usage_counts(db)
            assert full_counts.get("21") == 2

            scoped = await java_manager.get_java_usage_details(db, allowed_server_ids={"srv-fab"})
            ids = {entry["id"] for entry in scoped.get("21", [])}
            assert ids == {"srv-fab"}


# ─────────────────────────────────────────────────────────────────────────────
# Area 8: Tags, Alerts Silence/Dry-Run/Incidents, and World Manager
# ─────────────────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_area8_tags_alerts_and_world_operations(tmp_path: Path, monkeypatch):
    """
    EN: Verify batched server tags, scoped tag listing, alert silence & dry-run, incident filters, and world export/backup restore.
    JA: サーバー一覧へのタグ一括付与・スコープ付きタグ一覧・アラートサイレンス＆ドライラン・ワールドZIP出力と復元を検証する。
    """
    from services import alert_service, world_manager

    monkeypatch.setattr(world_manager, "_RESET_BACKUP_DIR", str(tmp_path / "reset_backups"))

    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        w1 = tmp_path / "srv_w1"
        w2 = tmp_path / "srv_w2"
        (w1 / "world" / "region").mkdir(parents=True)
        (w2 / "world").mkdir(parents=True)
        (w1 / "server.properties").write_text("level-name=world\nlevel-seed=987654321\n", encoding="utf-8")
        (w1 / "world" / "session.lock").write_bytes(b"locked")
        (w1 / "world" / "region" / "r.0.0.mca").write_bytes(b"region-data")

        async with session_maker() as db:
            _admin, admin_headers = await _create_user_with_perms(db, "admin_a8", [], role="admin")
            s1 = MinecraftServer(id="srv-w1", name="WorldOne", directory=str(w1), server_type="paper", status="stopped")
            s2 = MinecraftServer(id="srv-w2", name="WorldTwo", directory=str(w2), server_type="paper", status="stopped")
            db.add_all([s1, s2])
            await db.flush()
            db.add(ServerTag(server_id=s1.id, name="survival", kind="user"))
            db.add(ServerTag(server_id=s2.id, name="secret-tag", kind="user"))

            _scoped_user, scoped_headers = await _create_user_with_perms(
                db,
                "scoped_a8",
                ["server.settings.read", "server.list.read"],
                server_ids=[s1.id],
                allow_all=False,
            )

            rule = AlertRule(
                id="rule-a8",
                server_id=s1.id,
                name="High CPU",
                metric="cpu_percent",
                operator="gt",
                threshold=80.0,
                duration_seconds=0,
                severity="critical",
                is_enabled=True,
                silenced_until=datetime.now(timezone.utc) + timedelta(hours=2),
            )
            db.add(rule)
            await db.flush()
            db.add(
                ServerMetric(
                    server_id=s1.id,
                    timestamp=datetime.now(timezone.utc) - timedelta(seconds=5),
                    sampled_at=datetime.now(timezone.utc) - timedelta(seconds=5),
                    cpu_percent=95.0,
                )
            )
            db.add(
                AlertIncident(
                    id="inc-a8-1",
                    rule_id=rule.id,
                    server_id=s1.id,
                    metric="cpu_percent",
                    severity="critical",
                    status="open",
                    fire_value=95.0,
                )
            )
            db.add(
                AlertIncident(
                    id="inc-a8-2",
                    rule_id=rule.id,
                    server_id=s2.id,
                    metric="memory_mb",
                    severity="warning",
                    status="open",
                    fire_value=2048.0,
                )
            )
            await db.commit()

        # Verify evaluation cycle skips silenced rules (0 new incidents created)
        await alert_service.run_evaluation_cycle()
        async with session_maker() as db:
            cnt = len((await db.execute(select(AlertIncident))).scalars().all())
            assert cnt == 2

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            srvs_res = await client.get("/api/servers/", headers=admin_headers)
            assert srvs_res.status_code == 200
            tags_by_id = {row["id"]: row["tags"] for row in srvs_res.json()}
            assert tags_by_id["srv-w1"] == ["survival"]

            tags_scoped = await client.get("/api/servers/tags", headers=scoped_headers)
            assert tags_scoped.status_code == 200
            assert tags_scoped.json() == ["survival"]

            dup_tag = await client.post("/api/servers/srv-w1/tags", json={"name": "survival"}, headers=admin_headers)
            assert dup_tag.status_code == 409
            assert dup_tag.json()["detail"].startswith("i18n:server_tags.error_duplicate_named?name=")

            sil_res = await client.post("/api/alerts/rules/rule-a8/silence", json={"clear": True}, headers=admin_headers)
            assert sil_res.status_code == 200
            assert sil_res.json()["silenced_until"] is None

            dry_saved = await client.post("/api/alerts/rules/rule-a8/dry-run", headers=admin_headers)
            assert dry_saved.status_code == 200
            assert dry_saved.json()["side_effects_guaranteed_zero"] is True
            assert dry_saved.json()["would_fire_count"] == 1

            dry_draft = await client.post(
                "/api/alerts/rules/dry-run",
                json={"server_id": "srv-w1", "metric": "cpu_percent", "operator": "gt", "threshold": 50.0},
                headers=admin_headers,
            )
            assert dry_draft.status_code == 200
            assert dry_draft.json()["would_fire_count"] == 1

            async with session_maker() as db:
                assert len((await db.execute(select(AlertIncident))).scalars().all()) == 2

            inc_res = await client.get(
                "/api/alerts/incidents",
                params={"severity": "critical", "metric": "cpu_percent"},
                headers=admin_headers,
            )
            assert inc_res.status_code == 200
            assert int(inc_res.headers["X-Total-Count"]) == 1
            assert len(inc_res.json()["incidents"]) == 1

            # World info, export (excludes session.lock), reset backup create, list, restore & live process guard
            info_res = await client.get("/api/servers/srv-w1/world", headers=admin_headers)
            assert info_res.status_code == 200
            assert info_res.json()["level_seed"] == "987654321"

            export_res = await client.get("/api/servers/srv-w1/world/export", headers=admin_headers)
            assert export_res.status_code == 200
            with zipfile.ZipFile(io.BytesIO(export_res.content), "r") as zf:
                names = zf.namelist()
                assert any(n.endswith("r.0.0.mca") for n in names)
                assert not any(n.endswith("session.lock") for n in names)

            reset_dir = Path(world_manager._RESET_BACKUP_DIR)
            reset_dir.mkdir(parents=True, exist_ok=True)
            backup_name = "srv-w1_overworld_20261122_010203.zip"
            with zipfile.ZipFile(reset_dir / backup_name, "w") as bzf:
                bzf.writestr("region/restored.mca", b"restored-content")

            list_bkp = await client.get("/api/servers/srv-w1/world/reset-backups", headers=admin_headers)
            assert list_bkp.status_code == 200
            assert any(item["filename"] == backup_name for item in list_bkp.json())

            from services.minecraft import MinecraftManager

            monkeypatch.setattr(MinecraftManager, "get", staticmethod(lambda _sid: SimpleNamespace(status="running")))
            blocked_restore = await client.post(
                "/api/servers/srv-w1/world/reset-backups/restore",
                json={"filename": backup_name},
                headers=admin_headers,
            )
            assert blocked_restore.status_code == 400

            monkeypatch.setattr(MinecraftManager, "get", staticmethod(lambda _sid: None))
            restored = await client.post(
                "/api/servers/srv-w1/world/reset-backups/restore",
                json={"filename": backup_name},
                headers=admin_headers,
            )
            assert restored.status_code == 200
            assert (w1 / "world" / "region" / "restored.mca").read_bytes() == b"restored-content"
