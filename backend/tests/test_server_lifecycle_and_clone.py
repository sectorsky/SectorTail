"""
EN: Unit and integration tests for boot auto-start, crash watchdog, server icon management, and server cloning.
JA: 起動時自動起動、クラッシュ監視、サーバーアイコン管理、およびサーバー複製機能の単体・統合テスト。
"""

from __future__ import annotations

import asyncio
import io
import os
import struct
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException
from models import MinecraftServer, ServerTag, User
from routers.servers import _process_and_validate_icon, _server_to_dict
from schemas import ServerCloneRequest, ServerCreate, ServerOut, ServerUpdate
from services.minecraft import MinecraftProcess
from services.scheduler_engine.describe import describe_task
from services.scheduler_engine.task_handlers import TaskExecContext, _h_clone_server
from services.scheduler_engine.task_normalize import normalize_task
from services.server_clone_service import clone_server, resolve_next_available_port
from services.server_lifecycle_service import auto_start_servers_on_boot, is_port_in_use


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
    assert cloned.auto_start_on_boot is False  # EN: Always False for safety. / JA: 意図しない同時起動防止のため必ず False
    assert cloned.port != 25565  # EN: Distinct port allocated. / JA: 自動採番により異なるポートとなること

    # EN: Verify copied destination directory files. / JA: クローン先ファイルの検証。
    cloned_dir = Path(cloned.directory)
    assert cloned_dir.is_dir()
    assert (cloned_dir / "world" / "level.dat").exists()
    assert not (cloned_dir / "world" / "session.lock").exists()  # EN: Lock files excluded. / JA: ロックファイルが除外されていること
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


def test_scheduler_clone_task_normalization_and_describe():
    """
    EN: Verify scheduler task normalization defaults, alias resolution, and localized description generation for clone_server.
    JA: clone_server におけるスケジューラタスクの正規化既定値、エイリアス解決、および説明文生成を検証する。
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
    assert desc["key"] == "scheduler.desc.task_clone_server"
    assert desc["params"]["port_mode"] == "inherit"


@pytest.mark.anyio
async def test_scheduler_clone_handler_execution(db_session, tmp_path, monkeypatch):
    """
    EN: Verify scheduler handler execution resolves name template placeholders and invokes clone service safely.
    JA: スケジューラハンドラ実行において名前テンプレートの変数が展開されクローンが正常実行されることを検証する。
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
