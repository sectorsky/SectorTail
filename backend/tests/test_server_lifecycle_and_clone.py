# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Unit and integration tests for boot auto-start, crash watchdog, server icon management, and server cloning.
JA: 起動時自動起動、クラッシュ監視、サーバーアイコン管理、およびサーバー複製機能の単体・統合テスト。
"""

from __future__ import annotations

import struct
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from models import MinecraftServer, ServerTag
from routers.servers import _process_and_validate_icon, _server_to_dict
from schemas import ServerOut
from services.automation_engine.describe import describe_task
from services.automation_engine.task_handlers import TaskExecContext, _h_clone_server
from services.automation_engine.task_normalize import normalize_task
from services.minecraft import MinecraftProcess
from services.server_clone_service import clone_server
from services.server_lifecycle_service import auto_start_servers_on_boot


def _create_minimal_png_bytes(width: int = 64, height: int = 64) -> bytes:
    """
    EN: Generate minimal valid PNG binary bytes with specific dimensions for test validation.
    JA: テスト検証用に指定された寸法の最小限の有効なPNGバイナリデータを生成する。
    """
    import zlib

    # EN: PNG file signature bytes. / JA: PNG シグネチャバイト列。
    sig = b"\x89PNG\r\n\x1a\n"

    # EN: IHDR chunk: width(4), height(4), bit_depth(1), color_type(1), comp(1), filter(1), interlace(1).
    # JA: IHDR チャンク: 幅(4), 高さ(4), ビット深度(1), カラータイプ(1), 圧縮(1), フィルタ(1), インターレース(1)。
    ihdr_data = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    ihdr_crc = struct.pack(">I", zlib.crc32(b"IHDR" + ihdr_data) & 0xFFFFFFFF)
    ihdr_chunk = struct.pack(">I", len(ihdr_data)) + b"IHDR" + ihdr_data + ihdr_crc

    # EN: Empty IDAT chunk with scanline filter bytes and transparent pixel data.
    # JA: 空の IDAT チャンク (RAW 行フィルタバイト 0 + ピクセルデータ)。
    raw_scanlines = b"".join(b"\x00" + b"\x00\x00\x00\x00" * width for _ in range(height))
    compressed = zlib.compress(raw_scanlines)
    idat_crc = struct.pack(">I", zlib.crc32(b"IDAT" + compressed) & 0xFFFFFFFF)
    idat_chunk = struct.pack(">I", len(compressed)) + b"IDAT" + compressed + idat_crc

    # EN: IEND trailing chunk. / JA: IEND 終端チャンク。
    iend_crc = struct.pack(">I", zlib.crc32(b"IEND") & 0xFFFFFFFF)
    iend_chunk = struct.pack(">I", 0) + b"IEND" + iend_crc

    return sig + ihdr_chunk + idat_chunk + iend_chunk


@pytest.mark.anyio
async def test_server_auto_start_and_restart_settings_persistence(db_session):
    """
    EN: Verify persistence and serialization of auto_start_on_boot, auto_restart_on_crash, and retry tuning settings.
    JA: 起動時自動起動、クラッシュ時自動再起動、および再試行設定の永続化とシリアライズを検証する。
    """
    server = MinecraftServer(
        id="srv-lifecycle-test-1",
        name="LifecycleServer",
        display_name="Lifecycle Display",
        server_type="paper",
        mc_version="1.21.1",
        port=25565,
        status="stopped",
        directory="/tmp/dummy-srv-lifecycle",
        auto_start_on_boot=True,
        auto_restart_on_crash=True,
        max_crash_restarts=5,
        crash_restart_delay_sec=15,
    )
    db_session.add(server)
    await db_session.commit()
    await db_session.refresh(server)

    d = _server_to_dict(server)
    assert d["auto_start_on_boot"] is True
    assert d["auto_restart_on_crash"] is True
    assert d["max_crash_restarts"] == 5
    assert d["crash_restart_delay_sec"] == 15

    out = ServerOut(**d)
    assert out.auto_start_on_boot is True
    assert out.auto_restart_on_crash is True
    assert out.max_crash_restarts == 5
    assert out.crash_restart_delay_sec == 15


@pytest.mark.anyio
async def test_boot_auto_start_conflict_safe_skip(db_session, monkeypatch):
    """
    EN: Verify that boot-time auto-start safely skips conflicting servers and records notifications without crashing.
    JA: 起動時自動起動においてポート競合サーバーが例外を起こさず安全にスキップされ通知が記録されることを検証する。
    """
    server1 = MinecraftServer(
        id="srv-boot-1",
        name="BootServer1",
        port=25580,
        server_type="vanilla",
        status="stopped",
        directory="/tmp/srv-boot-1",
        auto_start_on_boot=True,
    )
    db_session.add(server1)
    await db_session.commit()

    # EN: Mock active port conflict with running server. / JA: モックによる稼働中サーバーとのポート競合シミュレーション。
    fake_conflict = MinecraftServer(id="srv-active", name="ActiveServer", port=25580)
    monkeypatch.setattr(
        "services.server_lifecycle_service.find_active_port_conflict",
        AsyncMock(return_value=fake_conflict),
    )

    notif_mock = AsyncMock()
    monkeypatch.setattr("services.server_lifecycle_service.NotificationService.create", notif_mock)
    start_mock = AsyncMock()
    monkeypatch.setattr("services.server_lifecycle_service.perform_server_start", start_mock)

    await auto_start_servers_on_boot(db_session)

    # EN: Verify server startup is skipped and notification is emitted on port conflict.
    # JA: 競合時は起動が呼び出されずスキップ通知が発行されることを検証。
    assert not start_mock.called
    assert notif_mock.called


@pytest.mark.anyio
async def test_crash_watchdog_retry_limit_and_stability_reset(db_session):
    """
    EN: Verify crash watchdog respects consecutive crash limits, delays restarts, and resets counter upon stability.
    JA: クラッシュ監視が連続再起動上限を遵守し、遅延再起動を行い、安定稼働時にカウンタをリセットすることを検証する。
    """
    proc = MinecraftProcess("srv-watchdog-1", "/tmp", "server.jar", "java", "1G", "2G", "")
    proc.status = "crashed"

    # EN: Mock crash restart policy: enabled, 2 max retries, 0s delay.
    # JA: ポリシーモック: 有効、上限 2 回、待機 0 秒。
    proc._get_crash_restart_policy = AsyncMock(return_value=(True, 2, 0))  # type: ignore[method-assign]
    proc.start = AsyncMock(return_value=True)  # type: ignore[method-assign]
    proc._broadcast = AsyncMock()  # type: ignore[method-assign]

    # EN: First crash triggers restart. / JA: 1回目のクラッシュで再起動が試行されること。
    await proc._auto_restart_after_crash(returncode=1)
    assert proc.consecutive_crashes == 1
    assert proc.start.called

    # EN: Second crash triggers restart. / JA: 2回目のクラッシュで再起動が試行されること。
    proc.start.reset_mock()
    proc.status = "crashed"
    await proc._auto_restart_after_crash(returncode=1)
    assert proc.consecutive_crashes == 2
    assert proc.start.called

    # EN: Third crash exceeds max retry limit and suspends restarts.
    # JA: 3回目 (上限超過) では自動再起動が停止することを検証。
    proc.start.reset_mock()
    proc.status = "crashed"
    await proc._auto_restart_after_crash(returncode=1)
    assert proc.consecutive_crashes == 3
    assert not proc.start.called

    # EN: Stable runtime resets the consecutive crash counter.
    # JA: 安定稼働タイマーによってカウンタがリセットされることを検証。
    proc.status = "running"
    await proc._monitor_stability(seconds=0)
    assert proc.consecutive_crashes == 0


def test_server_icon_processing_and_validation():
    """
    EN: Verify validation of 64x64 PNG icons, rejection of oversized files, and fallback PNG parsing.
    JA: 64x64 PNG アイコンの厳格検証、サイズ超過ファイルの拒否、およびフォールバック解析を検証する。
    """
    # EN: Standard 64x64 PNG binary data. / JA: 正常な 64x64 PNG バイナリデータ。
    valid_png = _create_minimal_png_bytes(64, 64)
    processed = _process_and_validate_icon(valid_png)
    assert len(processed) > 0

    # EN: Non-standard 32x32 dimensions. / JA: 規格外の 32x32 寸法データ。
    invalid_png = _create_minimal_png_bytes(32, 32)
    # EN: Pillow environment resizes non-64x64 images to 64x64 RGBA PNG.
    # JA: Pillow 有効環境では 64x64 RGBA PNG へ自動リサイズされること。
    processed_resized = _process_and_validate_icon(invalid_png)
    assert len(processed_resized) > 0

    # EN: Reject binary payloads exceeding 1MB limit. / JA: 1MB 超過バイナリの拒否。
    oversized = b"P" * (1024 * 1024 + 1)
    with pytest.raises(HTTPException) as exc_info:
        _process_and_validate_icon(oversized)
    assert exc_info.value.status_code == 400


@pytest.mark.anyio
async def test_server_clone_service_full_workflow(db_session, tmp_path, monkeypatch):
    """
    EN: Verify end-to-end server cloning including file copies, lock file exclusion, port recalculation, and tag copying.
    JA: ファイル複製、ロックファイル除外、ポート再計算、およびタグ複製を含むサーバークローンの全工程を検証する。
    """
    monkeypatch.setattr("core.config.settings.SERVERS_DIR", str(tmp_path / "servers"))
    src_dir = tmp_path / "source_server"
    src_dir.mkdir(parents=True)
    (src_dir / "server.properties").write_text("server-port=25565\nmotd=Source MOTD\n", encoding="utf-8")
    (src_dir / "world").mkdir()
    (src_dir / "world" / "level.dat").write_bytes(b"dummy_world_data")
    (src_dir / "world" / "session.lock").write_bytes(b"lock_bytes")
    (src_dir / "active.lck").write_bytes(b"temp_lock")

    source = MinecraftServer(
        id="srv-source-clone",
        name="SourceServer",
        display_name="Source Server Display",
        server_type="paper",
        mc_version="1.21.1",
        port=25565,
        status="stopped",
        directory=str(src_dir),
        auto_start_on_boot=True,  # クローン先では False にリセットされるべき
        auto_restart_on_crash=True,
    )
    db_session.add(source)
    await db_session.commit()

    db_session.add(ServerTag(server_id=source.id, name="production", kind="user"))
    await db_session.commit()

    # EN: Execute cloning with automatic port allocation mode.
    # JA: 自動ポート採番モードでクローンを実行。
    cloned = await clone_server(
        db=db_session,
        source_server_id=source.id,
        new_name="ClonedServer",
        port_mode="auto",
        copy_tags=True,
        overwrite_existing_by_name=False,
    )

    assert cloned.name == "ClonedServer"
    assert cloned.status == "stopped"
    assert (
        cloned.auto_start_on_boot is False
    )  # EN: Always False for safety. / JA: 意図しない同時起動防止のため必ず False
    assert cloned.port != 25565  # EN: Distinct port allocated. / JA: 自動採番により異なるポートとなること

    # EN: Verify copied destination directory files. / JA: クローン先ファイルの検証。
    cloned_dir = Path(cloned.directory)
    assert cloned_dir.is_dir()
    assert (cloned_dir / "world" / "level.dat").exists()
    assert not (
        cloned_dir / "world" / "session.lock"
    ).exists()  # EN: Lock files excluded. / JA: ロックファイルが除外されていること
    assert not (cloned_dir / "active.lck").exists()

    # EN: Overwrite synchronization test in port inheritance mode.
    # JA: ポート引き継ぎモードでの上書き同期テスト。
    cloned_inherited = await clone_server(
        db=db_session,
        source_server_id=source.id,
        new_name="ClonedServer",
        port_mode="inherit",
        copy_tags=True,
        overwrite_existing_by_name=True,
    )
    assert cloned_inherited.id == cloned.id
    assert cloned_inherited.port == 25565


def test_automation_clone_task_normalization_and_describe():
    """
    EN: Verify automation task normalization defaults, alias resolution, and localized description generation for clone_server.
    JA: clone_server におけるオートメーションタスクの正規化既定値、エイリアス解決、および説明文生成を検証する。
    """
    # EN: Resolve legacy alias "clone" and apply defaults.
    # JA: エイリアス "clone" の解決と既定パラメータ付与。
    raw_task = {"type": "clone", "server_id": "srv-123"}
    norm = normalize_task(raw_task)
    assert norm["task_type"] == "clone_server"
    assert norm["params"]["name_template"] == "{server_name} - Clone"
    assert norm["params"]["port_mode"] == "inherit"
    assert norm["params"]["overwrite_existing"] is True

    # EN: Generate localized natural language description. / JA: 自然言語説明の生成。
    desc = describe_task(norm)
    assert desc["key"] == "automation.desc.task_clone_server"
    assert desc["params"]["port_mode"] == "inherit"


@pytest.mark.anyio
async def test_automation_clone_handler_execution(db_session, tmp_path, monkeypatch):
    """
    EN: Verify automation handler execution resolves name template placeholders and invokes clone service safely.
    JA: オートメーションハンドラ実行において名前テンプレートの変数が展開されクローンが正常実行されることを検証する。
    """
    monkeypatch.setattr("core.config.settings.SERVERS_DIR", str(tmp_path / "servers"))
    src_dir = tmp_path / "sched_src"
    src_dir.mkdir()
    (src_dir / "server.properties").write_text("server-port=25570\n", encoding="utf-8")

    source = MinecraftServer(
        id="srv-sched-src",
        name="TemplateSource",
        server_type="vanilla",
        port=25570,
        status="stopped",
        directory=str(src_dir),
    )
    db_session.add(source)
    await db_session.commit()

    ctx = TaskExecContext(
        db=db_session,
        profile=None,
        notif_id="notif-test-1",
        task={
            "task_type": "clone_server",
            "server_id": source.id,
            "params": {
                "name_template": "{server_name}-Backup-{date}",
                "port_mode": "inherit",
                "overwrite_existing": True,
            },
        },
        default_server=source.id,
    )

    res = await _h_clone_server(ctx)
    assert res.ok is True
    assert res.message == "clone_completed"
    assert "cloned_server_name" in res.detail
    assert "TemplateSource-Backup-" in res.detail["cloned_server_name"]


@pytest.mark.anyio
async def test_server_icon_api_endpoints(async_client, db_session, tmp_path, admin_token):
    """
    EN: Verify GET, PUT, and DELETE icon API endpoints including content-type and cache-control headers.
    JA: Content-Type および Cache-Control ヘッダーを含むアイコン取得・更新・削除 API エンドポイントを検証する。
    """
    headers = {"Authorization": f"Bearer {admin_token}"}
    srv_dir = tmp_path / "srv_icon_api"
    srv_dir.mkdir()

    server = MinecraftServer(
        id="srv-icon-endpoint",
        name="IconServer",
        server_type="paper",
        port=25590,
        status="stopped",
        directory=str(srv_dir),
    )
    db_session.add(server)
    await db_session.commit()

    # EN: Initial state (no icon -> 404). / JA: 初期状態 (アイコンなし -> 404)。
    r = await async_client.get(f"/api/servers/{server.id}/icon", headers=headers)
    assert r.status_code == 404

    # EN: Upload 64x64 PNG icon (PUT). / JA: 64x64 PNG アップロード (PUT)。
    png_data = _create_minimal_png_bytes(64, 64)
    files = {"file": ("server-icon.png", png_data, "image/png")}
    r = await async_client.put(f"/api/servers/{server.id}/icon", files=files, headers=headers)
    assert r.status_code == 200

    # EN: Retrieve uploaded icon (GET). / JA: アップロードされたアイコンの取得 (GET)。
    r = await async_client.get(f"/api/servers/{server.id}/icon", headers=headers)
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/png"
    assert "no-cache" in r.headers.get("cache-control", "")

    # EN: Delete custom server icon (DELETE). / JA: カスタムアイコンの削除 (DELETE)。
    r = await async_client.delete(f"/api/servers/{server.id}/icon", headers=headers)
    assert r.status_code == 200

    # EN: Verify icon returns 404 after deletion. / JA: 削除後に 404 が返ることを検証。
    r = await async_client.get(f"/api/servers/{server.id}/icon", headers=headers)
    assert r.status_code == 404


@pytest.mark.anyio
async def test_server_clone_api_endpoint(async_client, db_session, tmp_path, admin_token, monkeypatch):
    """
    EN: Verify POST /servers/{server_id}/clone API endpoint returns cloned ServerOut payload.
    JA: POST /servers/{server_id}/clone API エンドポイントが複製された ServerOut レスポンスを返却することを検証する。
    """
    monkeypatch.setattr("core.config.settings.SERVERS_DIR", str(tmp_path / "servers"))
    headers = {"Authorization": f"Bearer {admin_token}"}
    srv_dir = tmp_path / "srv_clone_api"
    srv_dir.mkdir()
    (srv_dir / "server.properties").write_text("server-port=25595\n", encoding="utf-8")

    server = MinecraftServer(
        id="srv-clone-endpoint",
        name="ApiCloneSource",
        server_type="paper",
        port=25595,
        status="stopped",
        directory=str(srv_dir),
    )
    db_session.add(server)
    await db_session.commit()

    payload = {
        "new_name": "ApiClonedTarget",
        "port_mode": "auto",
        "copy_tags": True,
        "overwrite_existing_by_name": False,
    }
    r = await async_client.post(f"/api/servers/{server.id}/clone", json=payload, headers=headers)
    assert r.status_code == 200
    data = r.json()
    assert data["name"] == "ApiClonedTarget"
    assert data["status"] == "stopped"
    assert data["auto_start_on_boot"] is False


@pytest.mark.anyio
async def test_boot_auto_start_conflict_persists_completed_notification(db_session, monkeypatch):
    """
    EN: Verify port conflict emits a completed failed notification with URL-encoded server metadata.
    JA: ポート競合スキップ時に完了済み failed 通知と URL エンコード済みメタ情報が永続化されることを検証する。
    """
    import json

    from models import Notification
    from services.minecraft_control import ServerControlResult
    from sqlalchemy import select

    s1 = MinecraftServer(
        id="srv-conflict-dst",
        name="Alpha & Beta",
        display_name="Alpha & Beta",
        port=25581,
        server_type="paper",
        status="stopped",
        directory="/tmp/srv-alpha",
        auto_start_on_boot=True,
    )
    s2 = MinecraftServer(
        id="srv-conflict-src",
        name="Running=One",
        display_name="Running=One",
        port=25581,
        server_type="paper",
        status="running",
        directory="/tmp/srv-running",
        auto_start_on_boot=False,
    )
    db_session.add_all([s1, s2])
    await db_session.commit()

    monkeypatch.setattr("services.server_lifecycle_service.perform_server_start", AsyncMock(return_value=ServerControlResult(ok=True)))
    await auto_start_servers_on_boot(db_session)

    rows = (await db_session.execute(select(Notification).where(Notification.server_id == s1.id))).scalars().all()
    assert len(rows) == 1
    n = rows[0]
    assert n.type == "server_auto_start"
    assert n.status == "failed"
    assert n.progress == 100
    assert n.completed_at is not None
    assert "Alpha+%26+Beta" in n.title or "Alpha%20%26%20Beta" in n.title
    assert "conflict=Running%3DOne" in n.message
    detail = json.loads(n.detail)
    assert detail["reason"] == "port_conflict"
    assert detail["server_name"] == "Alpha & Beta"
    assert detail["conflict_server_id"] == s2.id
    assert detail["port"] == 25581


@pytest.mark.anyio
async def test_boot_auto_start_busy_port_wait_and_holder_history(db_session, monkeypatch):
    """
    EN: Verify transient busy ports wait and start cleanly, while persistent holders record detailed failure history.
    JA: 一時使用中ポートの待機後の起動成功と、継続占有時の詳細通知および再起動履歴の蓄積を検証する。
    """
    import json

    from models import Notification
    from services.minecraft_control import ServerControlResult
    from services.server_orphan_recovery import PortHolderInfo
    from sqlalchemy import select

    srv = MinecraftServer(
        id="srv-busy-1",
        name="Paper",
        display_name="Paper",
        port=25582,
        server_type="paper",
        status="stopped",
        directory="/tmp/srv-busy-1",
        auto_start_on_boot=True,
    )
    db_session.add(srv)
    await db_session.commit()

    # EN: Case A: transient port busy releases during grace wait and starts normally.
    # JA: ケース A: 一過性のポート占有が待機中に解放され、スキップ通知なしで起動に成功する。
    monkeypatch.setattr("services.server_lifecycle_service.find_active_port_conflict", AsyncMock(return_value=None))
    monkeypatch.setattr("services.server_lifecycle_service.find_first_busy_port", lambda ports: 25582)
    monkeypatch.setattr("services.server_lifecycle_service.wait_for_ports_released", AsyncMock(return_value=None))
    start_mock = AsyncMock(return_value=ServerControlResult(ok=True))
    monkeypatch.setattr("services.server_lifecycle_service.perform_server_start", start_mock)

    await auto_start_servers_on_boot(db_session)
    assert start_mock.call_count == 1
    notifs = (await db_session.execute(select(Notification).where(Notification.server_id == srv.id))).scalars().all()
    assert notifs == []

    # EN: Case B: persistent external holder, then same-server holder, then unknown holder preserve history rows.
    # JA: ケース B: 外部プロセス・自サーバー残存・不明プロセスの各スキップが履歴として毎件保存される。
    monkeypatch.setattr("services.server_lifecycle_service.wait_for_ports_released", AsyncMock(return_value=25582))
    monkeypatch.setattr(
        "services.server_lifecycle_service.inspect_port_holder",
        lambda port, server=None: PortHolderInfo(pid=1234, name="java", is_same_server=False),
    )
    await auto_start_servers_on_boot(db_session)

    monkeypatch.setattr(
        "services.server_lifecycle_service.inspect_port_holder",
        lambda port, server=None: PortHolderInfo(pid=5678, name="java", is_same_server=True),
    )
    await auto_start_servers_on_boot(db_session)

    monkeypatch.setattr("services.server_lifecycle_service.inspect_port_holder", lambda port, server=None: None)
    await auto_start_servers_on_boot(db_session)

    rows = (
        await db_session.execute(
            select(Notification).where(Notification.server_id == srv.id).order_by(Notification.created_at.asc())
        )
    ).scalars().all()
    assert len(rows) == 3
    assert all(r.status == "failed" and r.progress == 100 and r.completed_at is not None for r in rows)
    assert "auto_start_skipped_port_in_use_by" in rows[0].message
    assert "auto_start_skipped_already_running" in rows[1].message
    assert "auto_start_skipped_port_in_use?" in rows[2].message
    assert json.loads(rows[1].detail)["same_server"] is True
    assert json.loads(rows[0].detail)["holder_pid"] == 1234


@pytest.mark.anyio
async def test_crash_limit_notification_terminal_status_and_server_name(tmp_path, monkeypatch):
    """
    EN: Verify crash-limit notification resolves server name and settles at failed / 100% progress.
    JA: クラッシュ再起動上限通知がサーバー名を解決し、failed・進捗 100% で保存されることを検証する。
    """
    import json

    from models import Base, Notification
    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'crash_notif.db'}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async with session_factory() as s:
        s.add(
            MinecraftServer(
                id="srv-crash-1",
                name="PaperCrash",
                display_name="My Paper",
                port=25583,
                server_type="paper",
                status="crashed",
                directory=str(tmp_path),
            )
        )
        await s.commit()

    monkeypatch.setattr("database.AsyncSessionLocal", session_factory)

    proc = MinecraftProcess("srv-crash-1", str(tmp_path), "server.jar", "java", "1G", "2G", "")
    proc.status = "crashed"
    proc.consecutive_crashes = 2
    proc._get_crash_restart_policy = AsyncMock(return_value=(True, 2, 0))  # type: ignore[method-assign]
    proc._broadcast = AsyncMock()  # type: ignore[method-assign]

    await proc._auto_restart_after_crash(returncode=1)

    async with session_factory() as s:
        rows = (await s.execute(select(Notification).where(Notification.server_id == "srv-crash-1"))).scalars().all()
        assert len(rows) == 1
        assert rows[0].type == "server_crash"
        assert rows[0].status == "failed"
        assert rows[0].progress == 100
        assert rows[0].completed_at is not None
        assert "My%20Paper" in rows[0].title
        assert json.loads(rows[0].detail)["server_name"] == "My Paper"
    await engine.dispose()

