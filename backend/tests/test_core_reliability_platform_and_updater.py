# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Regression tests covering lifecycle reliability, streaming, platform safety, and updater integrity.
JA: サーバーライフサイクル信頼性、出力ストリーム復旧、プラットフォーム安全保護、および更新整合性の回帰テスト。
"""

from __future__ import annotations

import asyncio
import hashlib
import importlib.util
import io
import json
import os
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import psutil
import pytest
import yaml
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_REPO_ROOT = os.path.dirname(_BACKEND_DIR)
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

import database as db_module  # noqa: E402
import models  # noqa: E402, F401
from core.config import settings  # noqa: E402
from core.platform_utils import cpu_percent_safe  # noqa: E402
from core.security import get_current_user, require_admin  # noqa: E402
from database import Base, get_db  # noqa: E402
from models import AuditLog, ImportSession, MinecraftServer, Notification, User  # noqa: E402
from routers import player_item_icons  # noqa: E402
from routers import system as system_router  # noqa: E402
from services import (  # noqa: E402
    item_asset_service,
    item_icon_queue,
    java_manager,
    metrics_probe,
    server_download,
    server_upgrade,
    update_archive,
    update_service,
    world_manager,
)
from services.mfa_service import create_reauth_token  # noqa: E402
from services.minecraft import (  # noqa: E402
    _SUBPROCESS_STREAM_LIMIT,
    MinecraftManager,
    MinecraftProcess,
    _read_stdout_line,
)
from services.task_manager import TaskManager  # noqa: E402


def test_server_upgrade_rolls_back_metadata_and_jar_on_false_download(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    """
    EN: Verify failed upgrade downloads restore server metadata, original binary, and delete partial downloads.
    JA: アップグレード時のダウンロード失敗でメタデータ・元 JAR が復元され、未完了ファイルが削除されることを検証する。
    """
    srv_dir = tmp_path / "srv_upgrade"
    srv_dir.mkdir(parents=True, exist_ok=True)
    orig_jar = srv_dir / "paper-1.20.6.jar"
    orig_jar.write_bytes(b"ORIGINAL_JAR")

    server = SimpleNamespace(
        status="stopped",
        server_type="paper",
        directory=str(srv_dir),
        jar_file="paper-1.20.6.jar",
        launch_file="paper-1.20.6.jar",
        mc_version="1.20.6",
    )

    async def _fail_download(srv: Any) -> bool:
        (Path(srv.directory) / srv.jar_file).write_bytes(b"PARTIAL_NEW_JAR")
        return False

    monkeypatch.setattr(server_upgrade, "_download_jar_for_server", _fail_download)

    with pytest.raises(RuntimeError, match="Download failed"):
        asyncio.run(
            server_upgrade.upgrade_server_version(
                server,
                target_version="1.21.1",
                target_type="paper",
                target_build="55",
                download_now=True,
            )
        )

    assert server.mc_version == "1.20.6"
    assert server.server_type == "paper"
    assert server.jar_file == "paper-1.20.6.jar"
    assert server.launch_file == "paper-1.20.6.jar"
    assert orig_jar.read_bytes() == b"ORIGINAL_JAR"
    assert not (srv_dir / "paper-1.21.1-55.jar").exists()


def test_server_download_forge_does_not_treat_jvm_args_as_forge_version(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    """
    EN: Ensure Forge server download never passes jvm_args as forge_version when resolving installer URL.
    JA: Forge サーバーのダウンロード時に jvm_args が誤って forge_version として参照されないことを確認する。
    """
    captured: dict[str, Any] = {}

    async def _noop_notify(**_kwargs: Any) -> None:
        return None

    async def _fake_resolve(
        server_type: str,
        mc_version: str,
        *,
        forge_version: str | None = None,
        **_kwargs: Any,
    ) -> str:
        captured["server_type"] = server_type
        captured["mc_version"] = mc_version
        captured["forge_version"] = forge_version
        raise RuntimeError("captured_forge_lookup")

    monkeypatch.setattr(server_download, "_emit_server_setup_notification", _noop_notify)
    monkeypatch.setattr(server_download, "resolve_download_url", _fake_resolve)

    srv = SimpleNamespace(
        id="srv-forge-01",
        name="forge-test",
        display_name="Forge Test",
        directory=str(tmp_path / "forge_srv"),
        mc_version="1.20.1",
        server_type="forge",
        jar_file="server.jar",
        jvm_args="-XX:+UseG1GC -Xmx4G",
        status="stopped",
    )

    result = asyncio.run(server_download._download_jar_for_server(srv))  # type: ignore[arg-type]
    assert result is False
    assert captured["server_type"] == "forge"
    assert captured["mc_version"] == "1.20.1"
    assert captured["forge_version"] is None


def test_java_manager_single_stream_ga_and_ea_fallback(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    """
    EN: Verify Java download streams GA in a single HTTP request and falls back to EA cleanly on GA 404.
    JA: Java ダウンロードが GA 成功時は単一ストリームで完結し、GA 404 時のみ EA へフォールバックすることを検証する。
    """
    monkeypatch.setattr(java_manager, "get_os_arch", lambda: ("linux", "x64"))
    monkeypatch.setattr(java_manager, "_extract_java_archive_sync", lambda *_a, **_kw: None)

    requests_seen: list[str] = []

    def _ga_ok_handler(request: httpx.Request) -> httpx.Response:
        requests_seen.append(str(request.url))
        return httpx.Response(
            200,
            headers={"content-length": "12"},
            content=b"FAKE_JDK_TGZ",
        )

    real_async_client = httpx.AsyncClient
    monkeypatch.setattr(
        java_manager.httpx,
        "AsyncClient",
        lambda **kw: real_async_client(
            transport=httpx.MockTransport(_ga_ok_handler),
            **{k: v for k, v in kw.items() if k != "transport"},
        ),
    )

    ok_ga = asyncio.run(java_manager.download_java(21, str(tmp_path / "jdk21")))
    assert ok_ga is True
    assert len(requests_seen) == 1
    assert "/ga/" in requests_seen[0]

    requests_fallback: list[str] = []

    def _ga_404_ea_ok_handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        requests_fallback.append(url)
        if "/ga/" in url:
            return httpx.Response(404)
        return httpx.Response(
            200,
            headers={"content-length": "10"},
            content=b"EA_JDK_TGZ",
        )

    monkeypatch.setattr(
        java_manager.httpx,
        "AsyncClient",
        lambda **kw: real_async_client(
            transport=httpx.MockTransport(_ga_404_ea_ok_handler),
            **{k: v for k, v in kw.items() if k != "transport"},
        ),
    )

    ok_ea = asyncio.run(java_manager.download_java(25, str(tmp_path / "jdk25")))
    assert ok_ea is True
    assert len(requests_fallback) == 2
    assert "/ga/" in requests_fallback[0]
    assert "/ea/" in requests_fallback[1]


def test_minecraft_stream_reader_recovers_from_oversized_line(tmp_path: Path):
    """
    EN: Verify StreamReader limit expansion and safe recovery across lines exceeding the StreamReader buffer limit.
    JA: サブプロセス出力のバッファ上限値設定と、上限超過行でもリーダーが停止せず後続行を正常読取できることを検証する。
    """
    assert _SUBPROCESS_STREAM_LIMIT == 1024 * 1024

    async def _run() -> None:
        reader = asyncio.StreamReader(limit=1024)
        pending = bytearray()
        reader.feed_data((b"A" * 5000) + b"\nsecond-normal-line\n")
        reader.feed_eof()

        first = await _read_stdout_line(reader, pending, server_id=tmp_path.name)
        second = await _read_stdout_line(reader, pending, server_id=tmp_path.name)

        assert first is not None
        assert first.endswith(b"\n")
        assert b"AAAA" in first
        assert second == b"second-normal-line\n"

    asyncio.run(_run())


def test_minecraft_crash_detection_and_force_kill_restart_guard(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    """
    EN: Verify benign logs never trigger crashes, fatal crash keywords restart via watch, and force_kill suppresses restart.
    JA: 軽微な失敗文言での誤検知防止、致命的ログでの自動再起動連携、および force_kill 時の再起動抑止を検証する。
    """

    async def _run() -> None:
        proc = MinecraftProcess(
            server_id="srv-crash-test",
            server_dir=str(tmp_path),
            jar_file="server.jar",
            java_path="java",
            min_mem="512M",
            max_mem="1G",
            jvm_args="",
        )
        proc.status = "running"
        monkeypatch.setattr(proc, "_open_instance_log_stream", lambda: None)

        reader = asyncio.StreamReader(limit=4096)
        reader.feed_data(b"[12:00:00 INFO]: Failed to open optional settings file\n")
        reader.feed_eof()

        fake_child = SimpleNamespace(
            stdout=reader,
            stdin=None,
            returncode=None,
            kill=lambda: None,
            wait=asyncio.Future,
        )
        proc.process = fake_child  # type: ignore[assignment]
        await proc._read_output()

        assert proc._crash_detected_by_log is False
        assert proc.status == "running"

        killed: list[bool] = []
        crash_reader = asyncio.StreamReader(limit=4096)
        crash_reader.feed_data(b"[12:00:01 ERROR]: Crash report saved to crash-reports/crash.txt\n")
        crash_reader.feed_eof()

        async def _wait_minus_nine() -> int:
            return -9

        proc.process = SimpleNamespace(  # type: ignore[assignment]
            stdout=crash_reader,
            stdin=None,
            returncode=-9,
            kill=lambda: killed.append(True),
            wait=_wait_minus_nine,
        )
        await proc._read_output()

        assert killed == [True]
        assert proc._crash_detected_by_log is True
        assert proc.status == "crashed"

        auto_restart_calls: list[int] = []

        async def _fake_auto_restart(code: int) -> None:
            auto_restart_calls.append(code)

        monkeypatch.setattr(proc, "_auto_restart_after_crash", _fake_auto_restart)
        await proc._watch_process()
        if proc._auto_restart_task is not None:
            await proc._auto_restart_task

        assert auto_restart_calls == [-9]
        assert proc._crash_detected_by_log is False

    asyncio.run(_run())

    async def _run_force_kill_guard() -> None:
        proc2 = MinecraftProcess(
            server_id="srv-kill-test",
            server_dir=str(tmp_path),
            jar_file="server.jar",
            java_path="java",
            min_mem="512M",
            max_mem="1G",
            jvm_args="",
        )
        proc2.status = "running"
        proc2.pid = 42424

        async def _noop_clear() -> None:
            return None

        async def _fake_policy() -> tuple[bool, int, int]:
            return (True, 3, 0)

        start_calls: list[bool] = []

        async def _fake_start() -> bool:
            start_calls.append(True)
            return True

        monkeypatch.setattr("services.minecraft._kill_process_descendants", lambda _pid: None)
        monkeypatch.setattr("services.minecraft.release_process_cpu_quota", lambda _pid: None)
        monkeypatch.setattr(proc2, "_clear_runtime_pid", _noop_clear)
        monkeypatch.setattr(proc2, "_get_crash_restart_policy", _fake_policy)
        monkeypatch.setattr(proc2, "start", _fake_start)

        async def _wait_zero() -> int:
            return 0

        proc2.process = SimpleNamespace(  # type: ignore[assignment]
            returncode=None,
            kill=lambda: None,
            wait=_wait_zero,
        )

        await proc2.force_kill()
        assert proc2._stop_requested is True

        await proc2._auto_restart_after_crash(1)
        assert start_calls == []

    asyncio.run(_run_force_kill_guard())


def test_minecraft_resource_usage_handles_psutil_permission_denied(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    """
    EN: Confirm PermissionError / AccessDenied from psutil never falsely marks a running server as stopped.
    JA: psutil からの PermissionError / AccessDenied 送出時に稼働中サーバーのステータスが誤って stopped 化されないことを確認する。
    """
    proc = MinecraftProcess(
        server_id="srv-perm-test",
        server_dir=str(tmp_path),
        jar_file="server.jar",
        java_path="java",
        min_mem="512M",
        max_mem="1G",
        jvm_args="",
    )
    proc.status = "running"
    proc.pid = 99999
    proc.process = SimpleNamespace(returncode=None)  # type: ignore[assignment]

    def _raise_perm(_pid: int) -> bool:
        raise PermissionError("blocked /proc")

    def _raise_access_denied(_pid: int) -> Any:
        raise psutil.AccessDenied(_pid)

    monkeypatch.setattr(psutil, "pid_exists", _raise_perm)
    monkeypatch.setattr(psutil, "Process", _raise_access_denied)
    monkeypatch.setattr("services.minecraft.process_cpu_percent_safe", lambda *_a, **_kw: 0.0)

    usage = proc.get_resource_usage()
    assert usage["memory_mb"] == 0.0
    assert proc.status == "running"


def test_termux_and_psutil_permission_error_resilience(monkeypatch: pytest.MonkeyPatch):
    """
    EN: Verify cpu_percent_safe, icon render modules, and metrics_probe tolerate psutil errors and Termux constraints.
    JA: cpu_percent_safe・アイコン関連モジュール・metrics_probe が psutil 例外および Termux 制約下で安全動作することを検証する。
    """
    monkeypatch.setattr(psutil, "cpu_percent", lambda **_kw: (_ for _ in ()).throw(PermissionError("denied")))
    assert cpu_percent_safe(interval=0.0) == 0.0
    assert player_item_icons.cpu_percent_safe is cpu_percent_safe
    assert item_icon_queue.cpu_percent_safe is cpu_percent_safe

    monkeypatch.setattr(metrics_probe, "running_on_termux", lambda: True)
    monkeypatch.setattr(metrics_probe, "cpu_percent_safe", lambda interval=0.2: 12.5)
    monkeypatch.setattr(metrics_probe, "memory_percent_safe", lambda: 48.0)
    monkeypatch.setattr(
        metrics_probe.shutil,
        "disk_usage",
        lambda _p: SimpleNamespace(total=1000, used=250, free=750),
    )
    monkeypatch.setattr(
        metrics_probe.psutil,
        "disk_io_counters",
        lambda: (_ for _ in ()).throw(PermissionError("no /proc/diskstats")),
    )
    monkeypatch.setattr(
        metrics_probe.psutil,
        "net_io_counters",
        lambda: (_ for _ in ()).throw(PermissionError("no /proc/net/dev")),
    )

    host = metrics_probe._sample_host_sync(".")
    assert host.host_cpu_percent == 12.5
    assert host.host_memory_percent == 48.0
    assert host.host_status == metrics_probe.STATUS_OK
    assert host.io_status == metrics_probe.STATUS_NOT_SUPPORTED
    assert host.net_status == metrics_probe.STATUS_NOT_SUPPORTED


def test_dynamic_backup_and_item_cache_dirs_honor_settings(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    """
    EN: Verify reset backup and item cache helpers derive paths dynamically from settings.BACKUP_DIR and settings.DATA_DIR.
    JA: リセットバックアップ先とアイテムキャッシュ先が settings.BACKUP_DIR / settings.DATA_DIR を動的に参照することを検証する。
    """
    custom_backup = str(tmp_path / "custom_backups")
    custom_data = str(tmp_path / "custom_data")

    monkeypatch.setattr(world_manager, "_RESET_BACKUP_DIR", world_manager._DEFAULT_RESET_BACKUP_DIR)
    monkeypatch.setattr(settings, "BACKUP_DIR", custom_backup)
    assert world_manager._get_reset_backup_dir() == os.path.join(custom_backup, "dimension_resets")

    monkeypatch.setattr(item_asset_service, "_CACHE_BASE_DIR", item_asset_service._DEFAULT_CACHE_BASE_DIR)
    monkeypatch.setattr(item_icon_queue, "_CACHE_BASE_DIR", item_icon_queue._DEFAULT_CACHE_BASE_DIR)
    monkeypatch.setattr(settings, "DATA_DIR", custom_data)

    expected_cache = os.path.join(custom_data, "cache", "item_assets")
    assert item_asset_service._get_cache_base_dir() == expected_cache
    assert item_icon_queue._get_cache_base_dir() == expected_cache


def _build_local_archive_files(version: str) -> dict[str, str]:
    pkg_json = json.dumps({"name": "sector-tail-frontend", "version": version, "private": True}, indent=2) + "\n"
    app_info = json.dumps(
        {
            "name": "SectorTail",
            "version": version,
            "copyright": "Copyright (C) 2026 SectorSky",
            "license": "GPL-3.0-or-later",
        },
        indent=2,
    ) + "\n"
    return {
        "backend/main.py": f'APP_VER = "{version}"\n',
        "backend/requirements.txt": "fastapi==0.135.2\n",
        "frontend/package.json": pkg_json,
        "frontend/package-lock.json": '{"lockfileVersion": 3}\n',
        "frontend/scripts/sync-app-info.js": "// stub\n",
        "frontend/src/marker.ts": f'export const V = "{version}";\n',
        **{
            rel: f"export default function Page() {{ return null; }} // v{version}\n"
            for rel in update_archive.REQUIRED_FRONTEND_ROUTE_FILES
        },
        "data/app-info.json": app_info,
        "data/config/executable_allowlist.default.json": '{"defaults": []}\n',
        "data/lang/ja_JP.json": json.dumps({"app_version": version}) + "\n",
        "data/lang/en_US.json": json.dumps({"app_version": version}) + "\n",
        "data/license/node-licenses.json": "[]\n",
        "data/license/python-licenses.json": "[]\n",
        "LICENSE": "GPL-3.0-or-later\n",
        "NOTICE": "Notice\n",
        "README.md": "# SectorTail\n",
        "rollback.sh": "#!/usr/bin/env bash\n",
    }


def _make_local_zip_bytes(files: dict[str, str], prefix: str = "SectorTail-v0.2.0") -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel, content in files.items():
            arc = f"{prefix}/{rel}" if prefix else rel
            zf.writestr(arc, content.encode("utf-8"))
    return buf.getvalue()


def test_online_update_rejects_missing_or_mismatched_sha256(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    """
    EN: Verify online updates fail closed without modifying files or running rollback/build on missing or mismatched .sha256.
    JA: .sha256 欠落時またはハッシュ不一致時にオンライン更新が即座に失敗終了し、ファイル改変やビルド再実行が起きないことを検証する。
    """
    root = tmp_path / "upd_root"
    root.mkdir(parents=True, exist_ok=True)
    for rel, content in _build_local_archive_files("0.0.1").items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    nm = root / "frontend" / "node_modules" / ".package-lock.json"
    nm.parent.mkdir(parents=True, exist_ok=True)
    nm.write_text("{}", encoding="utf-8")

    db_file = root / "data" / "sector_tail.db"
    db_url = f"sqlite+aiosqlite:///{db_file}"
    engine = create_async_engine(db_url)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async def _run() -> None:
        try:
            async with engine.begin() as conn:
                await conn.run_sync(
                    Base.metadata.create_all,
                    tables=[
                        User.__table__,
                        AuditLog.__table__,
                        Notification.__table__,
                        MinecraftServer.__table__,
                        ImportSession.__table__,
                    ],
                )
            admin_user = User(id="adm-1", username="admin", hashed_password="x", role="admin", is_active=True)
            async with session_factory() as s:
                s.add(admin_user)
                await s.commit()

            from services import notification_service as notif_mod

            monkeypatch.setattr(settings, "DATABASE_URL", db_url)
            monkeypatch.setattr(settings, "GITHUB_REPO", "sectorsky/SectorTail")
            monkeypatch.setattr(settings, "GITHUB_API_BASE_URL", "https://api.github.com")
            monkeypatch.setattr(settings, "GITHUB_TOKEN", "")
            monkeypatch.setattr(settings, "UPDATE_CHECK_CACHE_TTL", 0)
            monkeypatch.setattr(settings, "UPDATE_MAX_ZIP_SIZE_MB", 10)
            monkeypatch.setattr(update_service, "PROJECT_ROOT", root)
            monkeypatch.setattr(update_service, "AsyncSessionLocal", session_factory)
            monkeypatch.setattr(db_module, "AsyncSessionLocal", session_factory)
            monkeypatch.setattr(notif_mod, "AsyncSessionLocal", session_factory)
            monkeypatch.setattr(update_service, "_resolve_build_tools", lambda: ("/usr/bin/node", "/usr/bin/npm"))
            monkeypatch.setattr(update_service, "_get_free_disk_bytes", lambda _p: 50 * 1024 * 1024 * 1024)

            TaskManager._tasks.clear()
            MinecraftManager._processes.clear()
            update_service.invalidate_update_cache()

            app = FastAPI()
            app.include_router(system_router.router, prefix="/api/system")

            async def _get_test_db():
                async with session_factory() as session:
                    yield session

            app.dependency_overrides[get_db] = _get_test_db
            app.dependency_overrides[require_admin] = lambda: admin_user
            app.dependency_overrides[get_current_user] = lambda: admin_user

            dl_url = "https://github.com/sectorsky/SectorTail/releases/download/v0.2.0/SectorTail-v0.2.0.zip"
            sha_url = dl_url + ".sha256"
            release_zip = _make_local_zip_bytes(_build_local_archive_files("0.2.0"), prefix="SectorTail-v0.2.0")
            real_async_client = httpx.AsyncClient

            # 1) Missing .sha256 asset must fail closed with HTTP 400
            def _no_sha_handler(_req: httpx.Request) -> httpx.Response:
                return httpx.Response(
                    200,
                    json={
                        "tag_name": "v0.2.0",
                        "name": "v0.2.0",
                        "assets": [{"name": "SectorTail-v0.2.0.zip", "browser_download_url": dl_url}],
                    },
                )

            monkeypatch.setattr(
                update_service.httpx,
                "AsyncClient",
                lambda **kw: real_async_client(
                    transport=httpx.MockTransport(_no_sha_handler),
                    **{k: v for k, v in kw.items() if k != "transport"},
                ),
            )
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                res_missing = await client.post(
                    "/api/system/update/apply",
                    headers={"X-Reauth-Token": create_reauth_token("admin")[0]},
                )
                assert res_missing.status_code == 400
                assert res_missing.json()["detail"] == "i18n:update.checksum_missing"

            # 2) Mismatched .sha256 must abort before modifying files and skip rollback/build
            cmd_calls: list[list[str]] = []
            rollback_calls: list[str] = []

            async def _track_cmd(argv: list[str], **_kw: Any) -> tuple[int, str]:
                cmd_calls.append(argv)
                return 0, "ok"

            def _track_restore(*_a: Any, **_kw: Any) -> dict[str, Any]:
                rollback_calls.append("restored")
                return {}

            monkeypatch.setattr(update_service, "_run_cmd", _track_cmd)
            monkeypatch.setattr(update_service, "restore_from_snapshot", _track_restore)

            wrong_sha = hashlib.sha256(b"corrupted-payload").hexdigest()

            def _bad_sha_handler(req: httpx.Request) -> httpx.Response:
                url = str(req.url)
                if url.endswith("/releases/latest"):
                    return httpx.Response(
                        200,
                        json={
                            "tag_name": "v0.2.0",
                            "name": "v0.2.0",
                            "assets": [
                                {"name": "SectorTail-v0.2.0.zip", "browser_download_url": dl_url},
                                {"name": "SectorTail-v0.2.0.zip.sha256", "browser_download_url": sha_url},
                            ],
                        },
                    )
                if url == dl_url:
                    return httpx.Response(200, content=release_zip)
                if url == sha_url:
                    return httpx.Response(200, text=f"{wrong_sha}  SectorTail-v0.2.0.zip\n")
                return httpx.Response(404)

            monkeypatch.setattr(
                update_service.httpx,
                "AsyncClient",
                lambda **kw: real_async_client(
                    transport=httpx.MockTransport(_bad_sha_handler),
                    **{k: v for k, v in kw.items() if k != "transport"},
                ),
            )

            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                res_bad = await client.post(
                    "/api/system/update/apply",
                    headers={"X-Reauth-Token": create_reauth_token("admin")[0]},
                )
                assert res_bad.status_code == 202
                state = await update_service.wait_for_active_job()
                assert state is not None
                assert state["status"] == "failed"
                assert "i18n:update.checksum_mismatch" in (state.get("error") or "")
                assert state["rolled_back"] is False

            assert update_service.get_current_version(root) == "0.0.1"
            assert cmd_calls == []
            assert rollback_calls == []
        finally:
            TaskManager._tasks.clear()
            MinecraftManager._processes.clear()
            update_service.invalidate_update_cache()
            await engine.dispose()

    asyncio.run(_run())


def test_custom_language_survival_and_release_archive_builder(tmp_path: Path):
    """
    EN: Verify custom user language packs survive updates/rollbacks and shared release builder excludes dev artifacts.
    JA: カスタム言語パックが更新・ロールバック双方で保持され、共有リリースビルダーが開発専用成果物を除外することを検証する。
    """
    proj = tmp_path / "repo_tree"
    src_tree = tmp_path / "src_tree"

    for rel, content in _build_local_archive_files("0.0.1").items():
        p = proj / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")

    # Add dev-only / excluded artifacts that must NOT be shipped in release archives
    for excluded_rel, content in {
        "AGENTS.md": "# agents\n",
        "DESIGN.md": "# design\n",
        "backend/tests/test_dummy.py": "assert True\n",
        "docs/release/v0.0.1/notes.md": "draft\n",
        "docs/assets/screenshots/screen.png": "png",
        "frontend/public/sw.js": "// generated sw\n",
        "frontend/public/sw.js.map": "{}",
    }.items():
        p = proj / excluded_rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")

    # Add custom user language pack and SQLite WAL sidecar
    custom_lang = proj / "data" / "lang" / "fr_FR.json"
    custom_lang.write_text('{"display_name": "Français"}\n', encoding="utf-8")
    wal_file = proj / "data" / "sectortail.sqlite-wal"
    wal_file.write_bytes(b"WAL")

    for rel, content in _build_local_archive_files("0.2.0").items():
        p = src_tree / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")

    # Build snapshot BEFORE clean sync update
    snap = update_archive.create_lightweight_snapshot(proj, "0.0.1", keep_generations=2)
    snap_zip = proj / "data" / "update_backups" / snap["backup_dir"] / snap["app_code_zip"]

    # Clean sync update to 0.2.0 must preserve fr_FR.json while updating en_US.json & ja_JP.json
    update_archive.apply_clean_sync(src_tree, proj)
    assert json.loads((proj / "data" / "lang" / "en_US.json").read_text(encoding="utf-8"))["app_version"] == "0.2.0"
    assert json.loads(custom_lang.read_text(encoding="utf-8"))["display_name"] == "Français"
    assert update_archive.is_protected_rel_path("data/sectortail.sqlite-wal") is True

    # CLI rollback restore must ALSO preserve custom fr_FR.json while rolling back en_US.json to 0.0.1
    cli_path = Path(_REPO_ROOT) / "scripts" / "rollback_update.py"
    spec = importlib.util.spec_from_file_location("rollback_update_custom_lang_test", cli_path)
    assert spec is not None and spec.loader is not None
    cli_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cli_mod)

    cli_mod._restore_code_archive(proj, snap_zip)
    assert json.loads((proj / "data" / "lang" / "en_US.json").read_text(encoding="utf-8"))["app_version"] == "0.0.1"
    assert json.loads(custom_lang.read_text(encoding="utf-8"))["display_name"] == "Français"

    # Build redistributable release ZIP and verify manifest inclusions & exclusions
    release_out = tmp_path / "dist" / "SectorTail-v0.0.1.zip"
    file_count, digest = update_archive.build_release_archive(proj, release_out, "0.0.1")
    assert file_count > 0
    assert len(digest) == 64
    assert digest == update_archive.compute_file_sha256(release_out)

    with zipfile.ZipFile(release_out, "r") as zf:
        names = set(zf.namelist())

    for req in (
        "SectorTail-v0.0.1/LICENSE",
        "SectorTail-v0.0.1/NOTICE",
        "SectorTail-v0.0.1/README.md",
        "SectorTail-v0.0.1/data/license/node-licenses.json",
        "SectorTail-v0.0.1/data/license/python-licenses.json",
    ):
        assert req in names

    for forbidden in (
        "SectorTail-v0.0.1/AGENTS.md",
        "SectorTail-v0.0.1/DESIGN.md",
        "SectorTail-v0.0.1/backend/tests/test_dummy.py",
        "SectorTail-v0.0.1/docs/release/v0.0.1/notes.md",
        "SectorTail-v0.0.1/docs/assets/screenshots/screen.png",
        "SectorTail-v0.0.1/frontend/public/sw.js",
        "SectorTail-v0.0.1/frontend/public/sw.js.map",
        "SectorTail-v0.0.1/data/lang/fr_FR.json",
    ):
        assert forbidden not in names


def test_setup_scripts_and_pyproject_version_requirements():
    """
    EN: Verify Windows/Ubuntu/Termux bootstrap scripts and pyproject.toml declare consistent Node 20.9.0 and Python 3.11+ rules.
    JA: Windows/Ubuntu/Termux セットアップスクリプトと pyproject.toml が Node 20.9.0+・Python 3.11+・Termux Pillow 要件で整合していることを確認する。
    """
    repo = Path(_REPO_ROOT)
    ps1 = (repo / "setup-windows.ps1").read_text(encoding="utf-8")
    ubuntu = (repo / "setup-ubuntu.sh").read_text(encoding="utf-8")
    termux = (repo / "setup-termux.sh").read_text(encoding="utf-8")
    termux_req = (repo / "backend" / "requirements-termux.txt").read_text(encoding="utf-8")
    pyproject = (repo / "pyproject.toml").read_text(encoding="utf-8")

    assert "Require-Version 'node' 20 'Node.js' 9" in ps1
    assert "maj > 20 || (maj === 20 && min >= 9)" in ubuntu
    assert "rollback.sh" in ubuntu
    assert "python-pillow" in termux
    assert "PYO3_USE_ABI3_FORWARD_COMPATIBILITY=1" in termux
    assert "rollback.sh" in termux
    assert "Pillow>=11.0.0" in termux_req
    assert "pydantic>=2.12.5" in termux_req
    assert 'requires-python = ">=3.11"' in pyproject
    assert 'target-version = "py311"' in pyproject


def test_ci_workflow_and_windows_npm_ci_isolation():
    """
    EN: Verify CI frontend workflow and Windows bootstrap script isolate npm ci cache safely without weakening lockfile enforcement.
    JA: CI のフロントエンドワークフローおよび Windows セットアップスクリプトが、ロックファイル検証を緩めずに npm ci キャッシュを安全に分離していることを検証する。
    """
    repo = Path(_REPO_ROOT)
    ci_workflow = yaml.safe_load((repo / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
    steps = ci_workflow["jobs"]["frontend"]["steps"]

    setup_node_steps = [s for s in steps if str(s.get("uses", "")).startswith("actions/setup-node@")]
    assert len(setup_node_steps) == 2

    linux_node = next(s for s in setup_node_steps if "!= 'Windows'" in str(s.get("if", "")))
    windows_node = next(s for s in setup_node_steps if "== 'Windows'" in str(s.get("if", "")))
    assert linux_node["with"].get("cache") == "npm"
    assert linux_node["with"].get("cache-dependency-path") == "frontend/package-lock.json"
    assert "cache" not in windows_node["with"]
    assert "cache-dependency-path" not in windows_node["with"]

    win_install = next(
        s
        for s in steps
        if s.get("working-directory") == "frontend" and "== 'Windows'" in str(s.get("if", ""))
    )
    win_run = str(win_install.get("run", ""))
    assert "npm ci" in win_run
    assert "RUNNER_TEMP" in win_run
    assert "--cache" in win_run
    assert "--maxsockets=4" in win_run
    assert "robocopy" in win_run
    assert "npm install" not in win_run
    assert "--force" not in win_run

    ps1 = (repo / "setup-windows.ps1").read_text(encoding="utf-8")
    assert "npm ci --maxsockets=4" in ps1
    assert "--cache" in ps1
    assert "robocopy" in ps1
    assert "npm install" not in ps1
    assert "--force" not in ps1
