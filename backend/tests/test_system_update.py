# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests for system online updates, offline zip packages, health check endpoints, and rollback actions.
JA: システムオンライン更新、オフラインzip手動更新、ヘルスチェック、およびロールバックのテスト。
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
from typing import Any

import httpx
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

import database as db_module  # noqa: E402
import models  # noqa: E402, F401
from core.config import settings  # noqa: E402
from core.security import get_current_user, require_admin  # noqa: E402
from database import Base, get_db  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from models import AuditLog, ImportSession, MinecraftServer, Notification, User  # noqa: E402
from routers import system as system_router  # noqa: E402
from services import update_archive, update_service  # noqa: E402
from services.audit_service import AuditAction  # noqa: E402
from services.mfa_service import create_reauth_token  # noqa: E402
from services.minecraft import MinecraftManager  # noqa: E402
from services.task_manager import TaskManager  # noqa: E402


def _build_app_info_json(version: str = "0.0.1") -> str:
    """
    EN: Build a valid app-info.json string with the specified version.
    JA: 指定されたバージョンを持つ有効な app-info.json 文字列を生成する。
    """
    data = {
        "name": "SectorTail",
        "version": version,
        "logo": "/images/logo.png",
        "copyright": {"holder": "SectorSky", "year": 2026},
        "tagline": {"ja": "テスト", "en": "Test"},
        "description": {"ja": "テスト説明", "en": "Test description"},
        "license": {
            "spdx": "GPL-3.0-or-later",
            "name": "GNU General Public License v3.0 or later",
            "name_ja": "GNU 一般公衆利用許諾契約書 バージョン3以降",
            "url": "https://www.gnu.org/licenses/gpl-3.0.html",
            "summary": {"ja": "要約", "en": "Summary"},
        },
    }
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def _make_zip_bytes(files: dict[str, str | bytes], *, prefix: str = "") -> bytes:
    """
    EN: Create an in-memory ZIP archive from a dictionary of relative paths and contents.
    JA: 相対パスとコンテンツの辞書からインメモリのZIPアーカイブを生成する。
    """
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel_path, content in files.items():
            arcname = f"{prefix.rstrip('/')}/{rel_path}" if prefix else rel_path
            raw = content.encode("utf-8") if isinstance(content, str) else content
            zf.writestr(arcname, raw)
    return buf.getvalue()


def _base_archive_files(
    version: str,
    *,
    requirements_txt: str = "fastapi==0.115.0\nuvicorn==0.30.0\n",
    package_lock: str = '{"name": "sector-tail-frontend", "lockfileVersion": 3}\n',
    extra_files: dict[str, str] | None = None,
) -> dict[str, str]:
    """
    EN: Assemble the baseline file map required for a valid SectorTail release archive.
    JA: 有効な SectorTail リリースアーカイブに必要な基本ファイルマップを構築する。
    """
    pkg_json = json.dumps({"name": "sector-tail-frontend", "version": "0.0.1", "private": True}, indent=2) + "\n"
    files = {
        "backend/main.py": f'# SectorTail backend v{version}\nAPP_VER = "{version}"\n',
        "backend/requirements.txt": requirements_txt,
        "backend/services/sample_mod.py": f'VERSION = "{version}"\n',
        "frontend/package.json": pkg_json,
        "frontend/package-lock.json": package_lock,
        "frontend/scripts/sync-app-info.js": "// sync script stub\n",
        "frontend/src/version_marker.ts": f'export const VER = "{version}";\n',
        "data/app-info.json": _build_app_info_json(version),
        "data/config/executable_allowlist.default.json": '{"defaults": []}\n',
        "data/lang/ja_JP.json": '{"app.title": "SectorTail"}\n',
        "data/lang/en_US.json": '{"app.title": "SectorTail"}\n',
        "data/license/node-licenses.json": "[]\n",
        "data/license/python-licenses.json": "[]\n",
        "LICENSE": "GNU GENERAL PUBLIC LICENSE Version 3\n",
        "NOTICE": "SectorTail Third-Party Notices\n",
        "README.md": "# SectorTail\n",
        "rollback.sh": "#!/usr/bin/env bash\necho rollback\n",
        "rollback.bat": "@echo off\r\necho rollback\r\n",
    }
    if extra_files:
        files.update(extra_files)
    return files


def _populate_project_tree(root: Path, version: str = "0.0.1") -> None:
    """
    EN: Populate a temporary project directory with application files and protected user data.
    JA: 一時プロジェクトディレクトリにアプリケーションファイルと保護対象のユーザーデータを配置する。
    """
    for rel, content in _base_archive_files(
        version,
        extra_files={"frontend/src/obsolete_component.tsx": "export const OLD = true;\n"},
    ).items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")

    # EN: Seed node_modules marker to satisfy the offline npm install skip precondition.
    # JA: オフラインで npm install をスキップするための前提となる既存 node_modules マーカーを作成する。
    nm_marker = root / "frontend" / "node_modules" / ".package-lock.json"
    nm_marker.parent.mkdir(parents=True, exist_ok=True)
    nm_marker.write_text("{}", encoding="utf-8")

    # EN: Populate protected user data (Minecraft worlds, Java runtime, .env, custom allowlist).
    # JA: 絶対保護対象（Minecraft サーバーデータ・Java・ユーザー .env・カスタム allowlist）を配置する。
    srv_level = root / "servers" / "my_survival" / "world" / "level.dat"
    srv_level.parent.mkdir(parents=True, exist_ok=True)
    srv_level.write_bytes(b"PRECIOUS_MINECRAFT_WORLD_DATA_DO_NOT_TOUCH")

    java_bin = root / "data" / "java" / "jdk-21" / "bin" / "java"
    java_bin.parent.mkdir(parents=True, exist_ok=True)
    java_bin.write_bytes(b"JAVA_RUNTIME_BINARY")

    (root / ".env").write_text("SECRET_KEY=super-secret-custom-production-key-9999\n", encoding="utf-8")
    custom_allow = root / "data" / "config" / "executable_allowlist.json"
    custom_allow.parent.mkdir(parents=True, exist_ok=True)
    custom_allow.write_text('{"user_customized": true}\n', encoding="utf-8")


@pytest.fixture()
def update_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """
    EN: Fixture assembling isolated temporary project root, SQLite DB, and FastAPI app.
    JA: 独立した一時プロジェクトルート、SQLite DB、およびFastAPIアプリを構築するフィクスチャ。
    """
    project_root = tmp_path / "sectortail_root"
    project_root.mkdir(parents=True, exist_ok=True)
    _populate_project_tree(project_root, version="0.0.1")

    db_file = project_root / "data" / "sector_tail.db"
    db_file.parent.mkdir(parents=True, exist_ok=True)
    db_url = f"sqlite+aiosqlite:///{db_file}"

    engine = create_async_engine(db_url)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async def _init_db() -> None:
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

    asyncio.run(_init_db())

    admin_user = User(id="admin-001", username="admin", hashed_password="x", role="admin", is_active=True)
    normal_user = User(id="user-001", username="player", hashed_password="x", role="user", is_active=True)

    async def _seed() -> None:
        async with session_factory() as session:
            session.add_all([admin_user, normal_user])
            await session.commit()

    asyncio.run(_seed())

    # EN: Override settings, paths, and database session factories for test isolation.
    # JA: テスト分離のため設定・パス・データベースセッションファクトリを差し替える。
    monkeypatch.setattr(settings, "DATABASE_URL", db_url)
    monkeypatch.setattr(settings, "GITHUB_REPO", "sectorsky/SectorTail")
    monkeypatch.setattr(settings, "GITHUB_API_BASE_URL", "https://api.github.com")
    monkeypatch.setattr(settings, "GITHUB_TOKEN", "")
    monkeypatch.setattr(settings, "UPDATE_CHECK_CACHE_TTL", 7200)
    monkeypatch.setattr(settings, "UPDATE_MAX_ZIP_SIZE_MB", 10)

    monkeypatch.setattr(update_service, "PROJECT_ROOT", project_root)
    monkeypatch.setattr(update_service, "AsyncSessionLocal", session_factory)
    monkeypatch.setattr(db_module, "AsyncSessionLocal", session_factory)
    # EN: Synchronize NotificationService session factory as well.
    # JA: NotificationService も database.AsyncSessionLocal を参照するため同期する。
    from services import notification_service as notif_mod

    monkeypatch.setattr(notif_mod, "AsyncSessionLocal", session_factory)

    monkeypatch.setattr(update_service, "RESTART_DELAY_SECONDS", 0.01)
    monkeypatch.setattr(update_service, "_resolve_build_tools", lambda: ("/usr/bin/node", "/usr/bin/npm"))
    monkeypatch.setattr(update_service, "_get_free_disk_bytes", lambda _p: 50 * 1024 * 1024 * 1024)

    exit_calls: list[int] = []
    monkeypatch.setattr(update_service, "_trigger_restart_exit", lambda code=42: exit_calls.append(code))

    # EN: Reset task registries, caches, and process tracking state before each test.
    # JA: 各テスト前にタスク管理・キャッシュ・MinecraftManager の状態をクリーン初期化する。
    TaskManager._tasks.clear()
    MinecraftManager._processes.clear()
    update_service.invalidate_update_cache()

    async def _override_get_db():
        async with session_factory() as session:
            yield session

    app = FastAPI()
    app.include_router(system_router.router, prefix="/api/system")
    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[require_admin] = lambda: admin_user
    app.dependency_overrides[get_current_user] = lambda: admin_user

    yield {
        "app": app,
        "root": project_root,
        "db_file": db_file,
        "sf": session_factory,
        "engine": engine,
        "admin": admin_user,
        "user": normal_user,
        "exit_calls": exit_calls,
    }

    TaskManager._tasks.clear()
    MinecraftManager._processes.clear()
    update_service.invalidate_update_cache()
    asyncio.run(engine.dispose())


def _client(app: FastAPI) -> AsyncClient:
    """
    EN: Create an httpx AsyncClient bound to the given FastAPI application.
    JA: 指定されたFastAPIアプリケーションに接続する httpx AsyncClient を生成する。
    """
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver")


def test_health_unauthenticated_and_admin_guard(update_env: dict[str, Any]):
    """
    EN: Verify unauthenticated health endpoint and admin protection on update routes.
    JA: 認証不要のヘルスチェックおよび更新エンドポイントの管理者保護を検証する。
    """
    from main import app as real_app

    async def _run() -> None:
        # EN: Verify unauthenticated requests against the real application instance.
        # JA: 実アプリで未認証リクエストを検証する。
        async with _client(real_app) as pub_client:
            h_res = await pub_client.get("/api/system/health")
            assert h_res.status_code == 200
            assert h_res.headers.get("cache-control") == "no-store"
            body = h_res.json()
            assert body["status"] == "ok"
            assert isinstance(body["version"], str) and len(body["version"]) > 0

            unauth_check = await pub_client.get("/api/system/update/check", follow_redirects=False)
            assert unauth_check.status_code == 401
            assert unauth_check.json()["detail"] == "i18n:auth.not_authenticated"

            unauth_slash = await pub_client.get("/api/system/update/check/", follow_redirects=False)
            assert unauth_slash.status_code == 401

    asyncio.run(_run())


def test_update_check_github_200_404_and_offline(update_env: dict[str, Any], monkeypatch: pytest.MonkeyPatch):
    """
    EN: Verify that GitHub API 200, 404, and ConnectError responses all produce valid 200 check payloads.
    JA: GitHub API が 200・404・ConnectError を返した際にすべて正常な 200 レスポンスを組み立てることを検証する。
    """
    app = update_env["app"]
    captured_headers: list[dict[str, str]] = []

    # EN: Configure GITHUB_TOKEN to verify Authorization header forwarding on HTTP 200.
    # JA: HTTP 200 応答時に GITHUB_TOKEN ヘッダーが付与されることを確認する。
    monkeypatch.setattr(settings, "GITHUB_TOKEN", "ghp_test_secret_token")

    def _handler_200(request: httpx.Request) -> httpx.Response:
        captured_headers.append(dict(request.headers))
        return httpx.Response(
            200,
            json={
                "tag_name": "v0.2.0",
                "name": "SectorTail v0.2.0",
                "body": "### Added\n- Offline ZIP update",
                "published_at": "2026-11-02T12:00:00Z",
                "html_url": "https://github.com/sectorsky/SectorTail/releases/tag/v0.2.0",
                "assets": [
                    {
                        "name": "SectorTail-v0.2.0.zip",
                        "browser_download_url": "https://github.com/sectorsky/SectorTail/releases/download/v0.2.0/SectorTail-v0.2.0.zip",
                    }
                ],
            },
        )

    def _handler_404(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"message": "Not Found"})

    def _handler_offline(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Temporary failure in name resolution", request=request)

    real_async_client = httpx.AsyncClient

    async def _run() -> None:
        # EN: Verify HTTP 200 response with a newer release available.
        # JA: 新リリースが存在する HTTP 200 応答を検証する。
        monkeypatch.setattr(
            update_service.httpx,
            "AsyncClient",
            lambda **kw: real_async_client(
                transport=httpx.MockTransport(_handler_200), **{k: v for k, v in kw.items() if k != "transport"}
            ),
        )
        async with _client(app) as client:
            res = await client.get("/api/system/update/check?force=true")
            assert res.status_code == 200
            data = res.json()
            assert data["current_version"] == "0.0.1"
            assert data["latest_version"] == "0.2.0"
            assert data["has_update"] is True
            assert data["release_published"] is True
            assert data["is_offline"] is False
            assert data["release_name"] == "SectorTail v0.2.0"
            assert "Offline ZIP update" in data["release_notes"]
            assert data["can_rollback"] is False
            assert data["running_servers_count"] == 0
            assert captured_headers[-1].get("authorization") == "Bearer ghp_test_secret_token"

        # EN: Verify HTTP 404 response when no release has been published yet.
        # JA: 未リリース時の HTTP 404 応答を検証する。
        monkeypatch.setattr(settings, "GITHUB_TOKEN", "")
        monkeypatch.setattr(
            update_service.httpx,
            "AsyncClient",
            lambda **kw: real_async_client(
                transport=httpx.MockTransport(_handler_404), **{k: v for k, v in kw.items() if k != "transport"}
            ),
        )
        async with _client(app) as client:
            res_404 = await client.get("/api/system/update/check?force=true")
            assert res_404.status_code == 200
            d404 = res_404.json()
            assert d404["has_update"] is False
            assert d404["latest_version"] == "0.0.1"
            assert d404["release_published"] is False
            assert d404["is_offline"] is False

        # EN: Verify ConnectError handling in an offline environment.
        # JA: オフライン環境での ConnectError 応答を検証する。
        monkeypatch.setattr(
            update_service.httpx,
            "AsyncClient",
            lambda **kw: real_async_client(
                transport=httpx.MockTransport(_handler_offline), **{k: v for k, v in kw.items() if k != "transport"}
            ),
        )
        async with _client(app) as client:
            res_off = await client.get("/api/system/update/check?force=true")
            assert res_off.status_code == 200
            doff = res_off.json()
            assert doff["has_update"] is False
            assert doff["latest_version"] == "0.0.1"
            assert doff["release_published"] is False
            assert doff["is_offline"] is True
            assert "ConnectError" in (doff["offline_reason"] or "")

    asyncio.run(_run())


def test_inspect_zip_valid_and_rejects_invalid_archives(
    update_env: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
):
    """
    EN: Verify that valid SectorTail ZIPs pass inspection while invalid or unsafe ZIPs are rejected and deleted.
    JA: 正常な SectorTail ZIP は検査通過し、Modpack ZIP・Zip Slip・サイズ超過は拒否されファイル削除されることを検証する。
    """
    app = update_env["app"]
    root: Path = update_env["root"]
    staging_dir = root / "data" / "update_staging"

    valid_wrapped_zip = _make_zip_bytes(_base_archive_files("0.2.0"), prefix="SectorTail-v0.2.0")
    valid_flat_zip = _make_zip_bytes(_base_archive_files("0.0.1"), prefix="")
    modpack_zip = _make_zip_bytes(
        {
            "manifest.json": '{"minecraft": {"version": "1.20.1"}, "name": "SomeModpack"}',
            "overrides/mods/sodium.jar": b"FAKEJAR",
        }
    )
    zipslip_zip = _make_zip_bytes(
        {
            **_base_archive_files("0.2.0"),
            "../../escaped_evil.py": "import os\n",
        }
    )
    abspath_zip = _make_zip_bytes(
        {
            **_base_archive_files("0.2.0"),
            "/etc/malicious.conf": "bad=1\n",
        }
    )

    async def _run() -> None:
        async with _client(app) as client:
            # EN: Verify a valid SectorTail archive wrapped in a top-level folder.
            # JA: 正常なトップフォルダ付き SectorTail アーカイブを検証する。
            r1 = await client.post(
                "/api/system/update/inspect-zip",
                files={"file": ("SectorTail-v0.2.0.zip", valid_wrapped_zip, "application/zip")},
            )
            assert r1.status_code == 200
            j1 = r1.json()
            token1 = j1["upload_token"]
            assert j1["valid"] is True
            assert j1["size_bytes"] == len(valid_wrapped_zip)
            assert j1["current_version"] == "0.0.1"
            assert j1["target_version"] == "0.2.0"
            assert j1["is_newer"] is True
            assert (staging_dir / f"uploaded_{token1}.zip").is_file()

            # EN: Verify that a second inspection cleans up the previous unapplied upload.
            # JA: 2回目の検査実行時に古い未適用アップロードZIPが自動クリーンアップされることを検証する。
            r2 = await client.post(
                "/api/system/update/inspect-zip",
                files={"file": ("SectorTail-flat.zip", valid_flat_zip, "application/zip")},
            )
            assert r2.status_code == 200
            j2 = r2.json()
            token2 = j2["upload_token"]
            assert j2["is_same_version"] is True
            assert not (staging_dir / f"uploaded_{token1}.zip").exists()
            assert (staging_dir / f"uploaded_{token2}.zip").is_file()

            # EN: Verify that an unrelated Modpack ZIP is rejected with HTTP 400 and cleaned up.
            # JA: 無関係な Modpack ZIP は 400 で拒否され残骸が残らないことを検証する。
            r_modpack = await client.post(
                "/api/system/update/inspect-zip",
                files={"file": ("BetterMC-Modpack.zip", modpack_zip, "application/zip")},
            )
            assert r_modpack.status_code == 400
            assert "SectorTail" in r_modpack.json()["detail"]
            assert list(staging_dir.glob("uploaded_*.zip")) == []

            # EN: Verify that an archive containing Zip Slip traversal is rejected and deleted.
            # JA: Zip Slip (`..`) を含む ZIP は 400 で拒否され削除されることを検証する。
            r_slip = await client.post(
                "/api/system/update/inspect-zip",
                files={"file": ("evil-slip.zip", zipslip_zip, "application/zip")},
            )
            assert r_slip.status_code == 400
            assert "traversal" in r_slip.json()["detail"].lower()
            assert list(staging_dir.glob("uploaded_*.zip")) == []

            # EN: Verify that an archive containing absolute paths is rejected and deleted.
            # JA: 絶対パスを含む ZIP も 400 で拒否され削除されることを検証する。
            r_abs = await client.post(
                "/api/system/update/inspect-zip",
                files={"file": ("evil-abs.zip", abspath_zip, "application/zip")},
            )
            assert r_abs.status_code == 400
            assert list(staging_dir.glob("uploaded_*.zip")) == []

            # EN: Verify that non-ZIP binary payloads are rejected with HTTP 400.
            # JA: 非ZIPバイナリは 400 で拒否されることを検証する。
            r_notzip = await client.post(
                "/api/system/update/inspect-zip",
                files={"file": ("broken.zip", b"not-a-zip-archive-at-all", "application/zip")},
            )
            assert r_notzip.status_code == 400

            # EN: Verify that archives exceeding UPDATE_MAX_ZIP_SIZE_MB are rejected with HTTP 413.
            # JA: サイズ上限超過時は 413 で拒否され削除されることを検証する。
            monkeypatch.setattr(settings, "UPDATE_MAX_ZIP_SIZE_MB", 1)
            oversized_payload = b"PK\x03\x04" + (b"A" * (1024 * 1024 + 2048))
            r_big = await client.post(
                "/api/system/update/inspect-zip",
                files={"file": ("huge.zip", oversized_payload, "application/zip")},
            )
            assert r_big.status_code == 413
            assert list(staging_dir.glob("uploaded_*.zip")) == []

    asyncio.run(_run())


def test_offline_zip_update_skips_pip_and_npm_and_protects_user_data(
    update_env: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
):
    """
    EN: Verify that unchanged dependency hashes skip pip/npm install while preserving protected user data.
    JA: 依存定義ハッシュ未変更時は pip/npm install をスキップしてビルド完走し、保護対象を一切傷つけないことを検証する。
    """
    app = update_env["app"]
    root: Path = update_env["root"]
    exit_calls: list[int] = update_env["exit_calls"]

    executed_cmds: list[tuple[list[str], str, dict[str, str] | None]] = []

    async def _fake_run_cmd(
        argv: list[str],
        *,
        cwd: Path,
        extra_env: dict[str, str] | None = None,
        timeout: int = 900,
    ) -> tuple[int, str]:
        executed_cmds.append((list(argv), str(cwd), extra_env))
        return 0, "ok"

    monkeypatch.setattr(update_service, "_run_cmd", _fake_run_cmd)

    # EN: Build a v0.2.0 update ZIP keeping requirements.txt and package-lock.json hashes identical to v0.0.1.
    # JA: requirements.txt と package-lock.json は 0.0.1 と完全同一ハッシュのまま 0.2.0 ZIP を作成する。
    update_zip_bytes = _make_zip_bytes(
        _base_archive_files(
            "0.2.0",
            extra_files={"frontend/src/new_update_page.tsx": "export const NEW_PAGE = true;\n"},
        ),
        prefix="SectorTail-v0.2.0",
    )

    async def _run() -> None:
        async with _client(app) as client:
            insp = await client.post(
                "/api/system/update/inspect-zip",
                files={"file": ("SectorTail-v0.2.0.zip", update_zip_bytes, "application/zip")},
            )
            assert insp.status_code == 200
            token = insp.json()["upload_token"]

            apply_res = await client.post(
                "/api/system/update/apply-zip",
                json={"upload_token": token, "stop_running_servers": False},
                headers={"X-Reauth-Token": create_reauth_token("admin")[0]},
            )
            assert apply_res.status_code == 202
            assert apply_res.json()["target_version"] == "0.2.0"

            final_state = await update_service.wait_for_active_job()
            assert final_state is not None
            assert final_state["status"] == "completed"
            assert final_state["target_version"] == "0.2.0"

        # EN: Confirm neither pip install nor npm install was invoked during the offline update.
        # JA: pip install と npm install が一度も呼ばれていないことを確認する。
        flat_cmd_strs = [" ".join(cmd) for cmd, _, _ in executed_cmds]
        assert not any("pip install" in s for s in flat_cmd_strs), f"Unexpected pip install: {flat_cmd_strs}"
        assert not any("npm install" in s for s in flat_cmd_strs), f"Unexpected npm install: {flat_cmd_strs}"

        # EN: Confirm sync-app-info.js and npm run build with NEXT_TELEMETRY_DISABLED=1 were executed.
        # JA: sync-app-info.js と NEXT_TELEMETRY_DISABLED=1 npm run build が実行されていることを確認する。
        assert any("sync-app-info.js" in s for s in flat_cmd_strs)
        build_calls = [(cmd, env) for cmd, _, env in executed_cmds if cmd[-2:] == ["run", "build"]]
        assert len(build_calls) == 1
        assert build_calls[0][1] is not None
        assert build_calls[0][1].get("NEXT_TELEMETRY_DISABLED") == "1"

        # EN: Confirm exit code 42 restart trigger fired.
        # JA: Exit code 42 再起動トリガーが発火したことを確認する。
        assert exit_calls == [42]

        # EN: Confirm version updated to 0.2.0 and obsolete files were removed cleanly.
        # JA: バージョンが 0.2.0 に更新され、廃止された obsolete_component.tsx がクリーン削除されていることを確認する。
        assert update_service.get_current_version(root) == "0.2.0"
        assert (root / "frontend" / "src" / "new_update_page.tsx").is_file()
        assert not (root / "frontend" / "src" / "obsolete_component.tsx").exists()
        assert not (root / "data" / "update_staging").exists()

        # EN: Confirm protected user files remain untouched and excluded from the backup archive.
        # JA: 保護対象ファイルが完全に無傷であり、かつバックアップ ZIP にも含まれていないことを確認する。
        assert (root / "servers" / "my_survival" / "world" / "level.dat").read_bytes() == (
            b"PRECIOUS_MINECRAFT_WORLD_DATA_DO_NOT_TOUCH"
        )
        assert (root / "data" / "java" / "jdk-21" / "bin" / "java").read_bytes() == b"JAVA_RUNTIME_BINARY"
        assert "super-secret-custom-production-key-9999" in (root / ".env").read_text(encoding="utf-8")
        assert '"user_customized": true' in (root / "data" / "config" / "executable_allowlist.json").read_text(
            encoding="utf-8"
        )

        manifest = update_archive.load_latest_backup_manifest(root)
        assert manifest is not None
        assert manifest["version"] == "0.0.1"
        backup_zip_path = root / "data" / "update_backups" / manifest["backup_dir"] / "app_code.zip"
        with zipfile.ZipFile(backup_zip_path, "r") as bzf:
            backed_up_names = set(bzf.namelist())
        assert not any(n.startswith("servers/") for n in backed_up_names)
        assert not any(n.startswith("data/java/") for n in backed_up_names)
        assert not any(n.startswith("frontend/node_modules/") for n in backed_up_names)
        assert ".env" not in backed_up_names
        assert "data/config/executable_allowlist.json" not in backed_up_names

        # EN: Confirm audit logs and notifications were persisted to the database.
        # JA: 監査ログと通知が DB に永続化されていることを確認する。
        async with update_env["sf"]() as session:
            audits = (await session.execute(select(AuditLog.action))).scalars().all()
            assert AuditAction.SYSTEM_UPDATE_START in audits
            assert AuditAction.SYSTEM_UPDATE_COMPLETED in audits

            notifs = (await session.execute(select(Notification))).scalars().all()
            assert any(n.type == "system_update" and n.status == "success" and n.progress == 100 for n in notifs)

    asyncio.run(_run())


def test_build_failure_triggers_auto_rollback_and_prunes_old_backups(
    update_env: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
):
    """
    EN: Verify that a build failure automatically restores app_code.zip and DB without exiting with code 42.
    JA: npm run build 失敗時に即座に app_code.zip と DB が自動復元され、プロセス終了(42)しないことを検証する。
    """
    app = update_env["app"]
    root: Path = update_env["root"]
    exit_calls: list[int] = update_env["exit_calls"]

    # EN: Seed two older snapshots to verify automatic pruning to the latest 2 generations.
    # JA: 事前に2世代分の古いスナップショットを作成し、最新2世代へ自動整理されることも同時に検証する。
    b1 = update_archive.create_lightweight_snapshot(root, "0.0.0-alpha1", keep_generations=2)
    b2 = update_archive.create_lightweight_snapshot(root, "0.0.0-alpha2", keep_generations=2)
    assert b1["backup_id"] != b2["backup_id"]

    async def _failing_build_on_v030(
        argv: list[str],
        *,
        cwd: Path,
        extra_env: dict[str, str] | None = None,
        timeout: int = 900,
    ) -> tuple[int, str]:
        if argv[-2:] == ["run", "build"]:
            curr_ver = update_service.get_current_version(root)
            if curr_ver == "0.3.0":
                return 1, "Type error: broken TypeScript syntax in v0.3.0"
        return 0, "ok"

    monkeypatch.setattr(update_service, "_run_cmd", _failing_build_on_v030)

    broken_v030_zip = _make_zip_bytes(
        _base_archive_files(
            "0.3.0",
            extra_files={"frontend/src/broken_v030.tsx": "BROKEN SYNTAX !!!\n"},
        ),
        prefix="SectorTail-v0.3.0",
    )

    async def _run() -> None:
        async with _client(app) as client:
            insp = await client.post(
                "/api/system/update/inspect-zip",
                files={"file": ("SectorTail-v0.3.0.zip", broken_v030_zip, "application/zip")},
            )
            token = insp.json()["upload_token"]

            res = await client.post(
                "/api/system/update/apply-zip",
                json={"upload_token": token},
                headers={"X-Reauth-Token": create_reauth_token("admin")[0]},
            )
            assert res.status_code == 202

            final_state = await update_service.wait_for_active_job()
            assert final_state is not None
            assert final_state["status"] == "failed"
            assert final_state["rolled_back"] is True

        # EN: Confirm process did not trigger restart exit code 42.
        # JA: プロセスは停止(42)せず稼働を継続していることを確認する。
        assert exit_calls == []

        # EN: Confirm code and version were restored to 0.0.1 and broken v0.3.0 files were removed.
        # JA: コードとバージョンが元の 0.0.1 に完全復元され、v0.3.0 の残骸ファイルも消えていることを確認する。
        assert update_service.get_current_version(root) == "0.0.1"
        assert not (root / "frontend" / "src" / "broken_v030.tsx").exists()
        assert (root / "frontend" / "src" / "obsolete_component.tsx").is_file()

        # EN: Confirm protected user data remains intact.
        # JA: 保護対象データが引き続き無傷であることを確認する。
        assert (root / "servers" / "my_survival" / "world" / "level.dat").read_bytes() == (
            b"PRECIOUS_MINECRAFT_WORLD_DATA_DO_NOT_TOUCH"
        )
        assert "super-secret-custom-production-key-9999" in (root / ".env").read_text(encoding="utf-8")

        # EN: Confirm backup generations were pruned to 2.
        # JA: バックアップ世代が直近 2 世代のみに制限されていることを確認する。
        backups_root = root / "data" / "update_backups"
        backup_dirs = [d for d in backups_root.iterdir() if d.is_dir() and d.name.startswith("backup_")]
        assert len(backup_dirs) == 2

        # EN: Confirm failure audit log and notification were persisted after DB restore.
        # JA: DB 復元後に失敗監査ログと失敗通知が確実に記録されていることを確認する。
        async with update_env["sf"]() as session:
            audits = (await session.execute(select(AuditLog.action))).scalars().all()
            assert AuditAction.SYSTEM_UPDATE_FAILED in audits

            notifs = (await session.execute(select(Notification))).scalars().all()
            assert any(n.type == "system_update" and n.status == "failed" for n in notifs)

    asyncio.run(_run())


def test_running_server_guard_and_manual_and_cli_rollback(
    update_env: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
):
    """
    EN: Verify running server conflict guard (409 vs Graceful Stop), API rollback, and CLI rollback_update.py.
    JA: 稼働中サーバー保護 (409 vs Graceful Stop)、API ロールバック、および CLI rollback_update.py を検証する。
    """
    app = update_env["app"]
    root: Path = update_env["root"]
    exit_calls: list[int] = update_env["exit_calls"]

    async def _ok_cmd(argv: list[str], *, cwd: Path, extra_env: dict[str, str] | None = None, timeout: int = 900):
        return 0, "ok"

    monkeypatch.setattr(update_service, "_run_cmd", _ok_cmd)

    # EN: Create a v0.0.1 snapshot first and advance the working tree to v0.2.0.
    # JA: まず 0.0.1 スナップショットを作成したうえで現在環境を 0.2.0 状態に進める。
    db_file: Path = update_env["db_file"]
    update_archive.create_lightweight_snapshot(root, "0.0.1", db_path=db_file, keep_generations=2)
    (root / "data" / "app-info.json").write_text(_build_app_info_json("0.2.0"), encoding="utf-8")
    (root / "frontend" / "src" / "only_in_020.ts").write_text("export const X = 2;\n", encoding="utf-8")
    assert update_service.get_current_version(root) == "0.2.0"

    # EN: Register a dummy running server instance.
    # JA: ダミー稼働中サーバーを登録する。
    class _DummyRunningProc:
        status = "running"

    MinecraftManager.set("srv-1", _DummyRunningProc())  # type: ignore[arg-type]
    stopped_servers: list[str] = []

    async def _fake_stop(_db: Any, server_id: str):
        stopped_servers.append(server_id)
        MinecraftManager.remove(server_id)
        from services.minecraft_control import ServerControlResult

        return ServerControlResult(ok=True, message="stopped", detail={"server_id": server_id})

    monkeypatch.setattr(update_service, "perform_server_stop", _fake_stop)

    async def _run() -> None:
        async with _client(app) as client:
            # EN: Verify HTTP 409 Conflict when stop_running_servers is False.
            # JA: stop_running_servers=False の場合は 409 Conflict でブロックされることを確認する。
            reauth_headers = {"X-Reauth-Token": create_reauth_token("admin")[0]}
            r_conflict = await client.post(
                "/api/system/update/rollback",
                json={"restore_db": True, "stop_running_servers": False},
                headers=reauth_headers,
            )
            assert r_conflict.status_code == 409

            # EN: Verify graceful server stop and rollback to 0.0.1 when stop_running_servers is True.
            # JA: stop_running_servers=True の場合はサーバーを安全停止した上で 0.0.1 へロールバック完了することを確認する。
            r_ok = await client.post(
                "/api/system/update/rollback",
                json={"restore_db": True, "stop_running_servers": True},
                headers=reauth_headers,
            )
            assert r_ok.status_code == 202

            state = await update_service.wait_for_active_job()
            assert state is not None
            assert state["status"] == "completed"

        assert stopped_servers == ["srv-1"]
        assert update_service.get_current_version(root) == "0.0.1"
        assert not (root / "frontend" / "src" / "only_in_020.ts").exists()
        assert exit_calls == [42]

    asyncio.run(_run())

    # EN: Verify standalone CLI emergency rollback script (scripts/rollback_update.py).
    # JA: CLI 緊急復旧スクリプト (scripts/rollback_update.py) の単体動作を検証する。
    (root / "data" / "app-info.json").write_text(_build_app_info_json("0.9.9-broken"), encoding="utf-8")
    (root / "frontend" / "src" / "corrupt_file.ts").write_text("bad", encoding="utf-8")

    cli_path = Path(_BACKEND_DIR).parent / "scripts" / "rollback_update.py"
    spec = importlib.util.spec_from_file_location("rollback_update_cli", cli_path)
    assert spec is not None and spec.loader is not None
    cli_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cli_mod)

    rc = cli_mod.main(["--project-root", str(root), "--skip-build"])
    assert rc == 0
    assert update_service.get_current_version(root) == "0.0.1"
    assert not (root / "frontend" / "src" / "only_in_020.ts").exists()
    assert not (root / "frontend" / "src" / "corrupt_file.ts").exists()


def test_online_update_apply_end_to_end(
    update_env: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
):
    """
    EN: Verify end-to-end online update pipeline fetching the release ZIP from GitHub Releases.
    JA: GitHub Releases から ZIP を自動取得し、オンライン更新パイプラインが完走することを検証する。
    """
    app = update_env["app"]
    root: Path = update_env["root"]
    exit_calls: list[int] = update_env["exit_calls"]

    release_zip = _make_zip_bytes(_base_archive_files("0.2.0"), prefix="SectorTail-v0.2.0")
    dl_url = "https://github.com/sectorsky/SectorTail/releases/download/v0.2.0/SectorTail-v0.2.0.zip"
    sha_url = dl_url + ".sha256"
    sha_hex = hashlib.sha256(release_zip).hexdigest()

    def _online_handler(request: httpx.Request) -> httpx.Response:
        if str(request.url).endswith("/releases/latest"):
            return httpx.Response(
                200,
                json={
                    "tag_name": "v0.2.0",
                    "name": "SectorTail v0.2.0",
                    "body": "Release notes",
                    "published_at": "2026-11-02T12:00:00Z",
                    "html_url": "https://github.com/sectorsky/SectorTail/releases/tag/v0.2.0",
                    "assets": [
                        {"name": "SectorTail-v0.2.0.zip", "browser_download_url": dl_url},
                        {"name": "SectorTail-v0.2.0.zip.sha256", "browser_download_url": sha_url},
                    ],
                },
            )
        if str(request.url) == dl_url:
            return httpx.Response(200, content=release_zip)
        if str(request.url) == sha_url:
            return httpx.Response(200, text=f"{sha_hex}  SectorTail-v0.2.0.zip\n")
        return httpx.Response(404)

    real_async_client = httpx.AsyncClient
    monkeypatch.setattr(
        update_service.httpx,
        "AsyncClient",
        lambda **kw: real_async_client(
            transport=httpx.MockTransport(_online_handler),
            **{k: v for k, v in kw.items() if k != "transport"},
        ),
    )

    async def _ok_cmd(argv: list[str], *, cwd: Path, extra_env: dict[str, str] | None = None, timeout: int = 900):
        return 0, "ok"

    monkeypatch.setattr(update_service, "_run_cmd", _ok_cmd)

    async def _run() -> None:
        async with _client(app) as client:
            res = await client.post(
                "/api/system/update/apply",
                headers={"X-Reauth-Token": create_reauth_token("admin")[0]},
            )
            assert res.status_code == 202
            assert res.json()["mode"] == "online"

            state = await update_service.wait_for_active_job()
            assert state is not None
            assert state["status"] == "completed"
            assert state["target_version"] == "0.2.0"

        assert update_service.get_current_version(root) == "0.2.0"
        assert exit_calls == [42]

    asyncio.run(_run())


def test_online_update_sync_running_state_and_concurrent_start_guard(update_env, monkeypatch):
    """
    EN: Verify update start initializes running status synchronously and rejects concurrent preflight calls.
    JA: 更新開始 API が 202 応答時点で即座に running 状態へ遷移し、プリフライト中の同時開始要求を 409 で拒否することを検証する。
    """
    app = update_env["app"]
    root: Path = update_env["root"]
    release_zip = _make_zip_bytes(_base_archive_files("0.2.0"), prefix="SectorTail-v0.2.0")
    sha_hex = hashlib.sha256(release_zip).hexdigest()

    # EN: Seed stale failed status from a previous run to verify immediate overwrite to running on 202.
    # JA: 前回失敗時の failed 状態が残っていても 202 応答時点で running へ上書きされることを確認する。
    update_service._set_job_state(status="failed", progress=100, step="failed", error="stale failure")

    orig_check = update_service.check_for_updates

    async def _slow_check_for_updates(*args, **kwargs):
        await asyncio.sleep(0.05)
        return {
            "current_version": "0.0.1",
            "latest_version": "0.2.0",
            "has_update": True,
            "release_published": True,
            "is_offline": False,
            "download_url": "https://github.com/sectorsky/SectorTail/releases/download/v0.2.0/SectorTail-v0.2.0.zip",
            "archive_name": "SectorTail-v0.2.0.zip",
            "checksum_url": "https://github.com/sectorsky/SectorTail/releases/download/v0.2.0/SectorTail-v0.2.0.zip.sha256",
        }

    monkeypatch.setattr(update_service, "check_for_updates", _slow_check_for_updates)
    monkeypatch.setattr(
        update_service,
        "_execute_update_pipeline",
        lambda **kw: asyncio.sleep(0.05),
    )

    async def _run() -> None:
        headers_a = {"X-Reauth-Token": create_reauth_token("admin")[0]}
        headers_b = {"X-Reauth-Token": create_reauth_token("admin")[0]}
        async with _client(app) as client:
            r1, r2 = await asyncio.gather(
                client.post("/api/system/update/apply", headers=headers_a),
                client.post("/api/system/update/apply", headers=headers_b),
            )
            statuses = sorted([r1.status_code, r2.status_code])
            assert statuses == [202, 409]

            # EN: Immediately after 202 response, status snapshot must report running with cleared error.
            # JA: 202 応答直後のステータス確認で stale failed ではなく running が返ることを検証する。
            snap = update_service.get_update_job_status()
            assert snap["status"] == "running"
            assert snap["error"] is None

            await update_service.wait_for_active_job()

    try:
        asyncio.run(_run())
    finally:
        monkeypatch.setattr(update_service, "check_for_updates", orig_check)
        update_service._set_job_state(
            status="idle",
            mode=None,
            task_id=None,
            notification_id=None,
            current_version=None,
            target_version=None,
            progress=0,
            step=None,
            detail="",
            error=None,
            rolled_back=False,
        )
        assert root.exists()
        assert len(sha_hex) == 64
