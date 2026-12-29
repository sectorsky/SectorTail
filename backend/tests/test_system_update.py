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
from sqlalchemy import select, text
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
        **{
            rel: f"export default function Page() {{ return null; }} // v{version}\n"
            for rel in update_archive.REQUIRED_FRONTEND_ROUTE_FILES
        },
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


def test_node_manifest_hash_ignores_app_version_and_strips_node_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """
    EN: Verify Node dependency hashing ignores app version bumps and _run_cmd_sync strips NODE_ENV when None.
    JA: Node 依存ハッシュがアプリ version 変更を無視し、_run_cmd_sync が None 指定時に NODE_ENV を除去することを検証する。
    """
    pkg = tmp_path / "package.json"
    lock = tmp_path / "package-lock.json"

    pkg.write_text(
        json.dumps(
            {
                "name": "sector-tail-frontend",
                "version": "0.0.4",
                "dependencies": {"next": "16.4.6"},
                "devDependencies": {"@tailwindcss/postcss": "4.2.2"},
            }
        ),
        encoding="utf-8",
    )
    lock.write_text(
        json.dumps(
            {
                "name": "sector-tail-frontend",
                "version": "0.0.4",
                "lockfileVersion": 3,
                "packages": {
                    "": {"name": "sector-tail-frontend", "version": "0.0.4", "devDependencies": {"@tailwindcss/postcss": "4.2.2"}},
                    "node_modules/next": {"version": "16.4.6"},
                },
            }
        ),
        encoding="utf-8",
    )
    h_pkg_v4 = update_archive.compute_node_manifest_deps_sha256(pkg)
    h_lock_v4 = update_archive.compute_node_manifest_deps_sha256(lock)

    # EN: Bump only app version strings (0.0.4 -> 0.0.5); normalized dependency hashes must stay identical.
    # JA: アプリ自身の version のみを 0.0.4 -> 0.0.5 へ変更しても正規化ハッシュが一致することを確認する。
    pkg.write_text(pkg.read_text(encoding="utf-8").replace("0.0.4", "0.0.5"), encoding="utf-8")
    lock.write_text(lock.read_text(encoding="utf-8").replace("0.0.4", "0.0.5"), encoding="utf-8")
    assert update_archive.compute_node_manifest_deps_sha256(pkg) == h_pkg_v4
    assert update_archive.compute_node_manifest_deps_sha256(lock) == h_lock_v4

    # EN: Adding a devDependency changes both normalized hashes.
    # JA: devDependencies が変化した場合は双方のハッシュが変化することを確認する。
    pkg.write_text(
        json.dumps(
            {
                "name": "sector-tail-frontend",
                "version": "0.0.5",
                "dependencies": {"next": "16.4.6"},
                "devDependencies": {"@tailwindcss/postcss": "4.2.2", "typescript": "6.0.2"},
            }
        ),
        encoding="utf-8",
    )
    assert update_archive.compute_node_manifest_deps_sha256(pkg) != h_pkg_v4

    # EN: Verify _run_cmd_sync removes NODE_ENV, NPM_CONFIG_PRODUCTION, and NPM_CONFIG_OMIT even if inherited.
    # JA: 親プロセスから NODE_ENV=production 等を継承していても None 指定で確実に除去されることを検証する。
    monkeypatch.setenv("NODE_ENV", "production")
    monkeypatch.setenv("NPM_CONFIG_PRODUCTION", "true")
    monkeypatch.setenv("NPM_CONFIG_OMIT", "dev")
    rc, out = update_service._run_cmd_sync(
        [
            sys.executable,
            "-c",
            (
                "import os; print("
                "os.environ.get('NODE_ENV', 'UNSET'), "
                "os.environ.get('NPM_CONFIG_PRODUCTION', 'UNSET'), "
                "os.environ.get('NPM_CONFIG_OMIT', 'UNSET'))"
            ),
        ],
        cwd=tmp_path,
        extra_env=dict(update_service._NPM_INSTALL_ENV_SANITIZE),
    )
    assert rc == 0
    assert out.strip() == "UNSET UNSET UNSET"


def test_update_version_bump_skips_npm_and_repairs_missing_dev_deps_with_sanitized_env(
    update_env: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
):
    """
    EN: Verify version-only manifest bumps skip npm install while missing build devDependencies trigger npm ci --include=dev.
    JA: バージョン番号のみの変化では npm 実行をスキップし、必須 devDependencies 欠損時は NODE_ENV 解除＋--include=dev で自動修復することを検証する。
    """
    app = update_env["app"]
    root: Path = update_env["root"]

    base_pkg = {
        "name": "sector-tail-frontend",
        "version": "0.0.4",
        "private": True,
        "dependencies": {"next": "16.4.6"},
        "devDependencies": {"@tailwindcss/postcss": "4.2.2"},
    }
    base_lock = {
        "name": "sector-tail-frontend",
        "version": "0.0.4",
        "lockfileVersion": 3,
        "packages": {
            "": {
                "name": "sector-tail-frontend",
                "version": "0.0.4",
                "dependencies": {"next": "16.4.6"},
                "devDependencies": {"@tailwindcss/postcss": "4.2.2"},
            },
            "node_modules/@tailwindcss/postcss": {"version": "4.2.2", "dev": True},
        },
    }
    (root / "frontend" / "package.json").write_text(json.dumps(base_pkg, indent=2) + "\n", encoding="utf-8")
    (root / "frontend" / "package-lock.json").write_text(json.dumps(base_lock, indent=2) + "\n", encoding="utf-8")

    # EN: Seed only next at first so @tailwindcss/postcss is missing (simulating pruned devDependencies).
    # JA: 初回は next のみ配置し @tailwindcss/postcss を欠損させて、更新時の自動修復を検証する。
    next_pkg_json = root / "frontend" / "node_modules" / "next" / "package.json"
    next_pkg_json.parent.mkdir(parents=True, exist_ok=True)
    next_pkg_json.write_text('{"name":"next"}\n', encoding="utf-8")

    executed: list[tuple[list[str], dict[str, str | None] | None]] = []

    async def _fake_cmd(
        argv: list[str],
        *,
        cwd: Path,
        extra_env: dict[str, str | None] | None = None,
        timeout: int = 900,
    ) -> tuple[int, str]:
        executed.append((list(argv), extra_env))
        if len(argv) >= 2 and argv[1] == "ci":
            tw_pkg = root / "frontend" / "node_modules" / "@tailwindcss" / "postcss" / "package.json"
            tw_pkg.parent.mkdir(parents=True, exist_ok=True)
            tw_pkg.write_text('{"name":"@tailwindcss/postcss"}\n', encoding="utf-8")
        return 0, "ok"

    monkeypatch.setattr(update_service, "_run_cmd", _fake_cmd)

    pkg_v5 = dict(base_pkg, version="0.0.5")
    lock_v5 = json.loads(json.dumps(base_lock))
    lock_v5["version"] = "0.0.5"
    lock_v5["packages"][""]["version"] = "0.0.5"
    files_v5 = _base_archive_files(
        "0.0.5",
        package_lock=json.dumps(lock_v5, indent=2) + "\n",
        extra_files={"frontend/package.json": json.dumps(pkg_v5, indent=2) + "\n"},
    )
    zip_v5 = _make_zip_bytes(files_v5, prefix="SectorTail-v0.0.5")

    async def _run_first() -> None:
        async with _client(app) as client:
            insp = await client.post(
                "/api/system/update/inspect-zip",
                files={"file": ("SectorTail-v0.0.5.zip", zip_v5, "application/zip")},
            )
            assert insp.status_code == 200
            res = await client.post(
                "/api/system/update/apply-zip",
                json={"upload_token": insp.json()["upload_token"]},
                headers={"X-Reauth-Token": create_reauth_token("admin")[0]},
            )
            assert res.status_code == 202
            state = await update_service.wait_for_active_job()
            assert state is not None and state["status"] == "completed"

    asyncio.run(_run_first())

    npm_calls = [call for call in executed if len(call[0]) >= 2 and call[0][1] in {"ci", "install"}]
    assert len(npm_calls) == 1
    assert npm_calls[0][0][1] == "ci"
    assert "--include=dev" in npm_calls[0][0]
    assert npm_calls[0][1] is not None
    assert "NODE_ENV" in npm_calls[0][1] and npm_calls[0][1]["NODE_ENV"] is None
    assert "NPM_CONFIG_PRODUCTION" in npm_calls[0][1] and npm_calls[0][1]["NPM_CONFIG_PRODUCTION"] is None
    assert "NPM_CONFIG_OMIT" in npm_calls[0][1] and npm_calls[0][1]["NPM_CONFIG_OMIT"] is None

    # EN: Second update bumps version 0.0.5 -> 0.0.6 with all build packages now intact: npm ci must be skipped.
    # JA: 必須パッケージが復旧済みの 0.0.5 -> 0.0.6（version のみ変更）では npm ci がスキップされることを確認する。
    executed.clear()
    pkg_v6 = dict(base_pkg, version="0.0.6")
    lock_v6 = json.loads(json.dumps(base_lock))
    lock_v6["version"] = "0.0.6"
    lock_v6["packages"][""]["version"] = "0.0.6"
    files_v6 = _base_archive_files(
        "0.0.6",
        package_lock=json.dumps(lock_v6, indent=2) + "\n",
        extra_files={"frontend/package.json": json.dumps(pkg_v6, indent=2) + "\n"},
    )
    zip_v6 = _make_zip_bytes(files_v6, prefix="SectorTail-v0.0.6")

    async def _run_second() -> None:
        async with _client(app) as client:
            insp = await client.post(
                "/api/system/update/inspect-zip",
                files={"file": ("SectorTail-v0.0.6.zip", zip_v6, "application/zip")},
            )
            assert insp.status_code == 200
            res = await client.post(
                "/api/system/update/apply-zip",
                json={"upload_token": insp.json()["upload_token"]},
                headers={"X-Reauth-Token": create_reauth_token("admin")[0]},
            )
            assert res.status_code == 202
            state = await update_service.wait_for_active_job()
            assert state is not None and state["status"] == "completed"

    asyncio.run(_run_second())
    assert not [call for call in executed if len(call[0]) >= 2 and call[0][1] in {"ci", "install"}]


def test_build_failure_diagnostics_and_auto_rollback_rc_and_repair(
    update_env: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
):
    """
    EN: Verify failure summary extracts root module errors before stack frames and auto-rollback checks build rc/repairs devDependencies.
    JA: ビルド失敗時のエラー要約が長いスタックトレースより前の原因行を保持し、自動ロールバックが build 失敗検知と devDependencies 修復を行うことを検証する。
    """
    app = update_env["app"]
    root: Path = update_env["root"]

    base_pkg = {
        "name": "sector-tail-frontend",
        "version": "0.0.4",
        "private": True,
        "dependencies": {"next": "16.4.6"},
        "devDependencies": {"@tailwindcss/postcss": "4.2.2"},
    }
    (root / "frontend" / "package.json").write_text(json.dumps(base_pkg, indent=2) + "\n", encoding="utf-8")
    next_pkg_json = root / "frontend" / "node_modules" / "next" / "package.json"
    next_pkg_json.parent.mkdir(parents=True, exist_ok=True)
    next_pkg_json.write_text('{"name":"next"}\n', encoding="utf-8")
    tw_pkg_json = root / "frontend" / "node_modules" / "@tailwindcss" / "postcss" / "package.json"
    tw_pkg_json.parent.mkdir(parents=True, exist_ok=True)
    tw_pkg_json.write_text('{"name":"@tailwindcss/postcss"}\n', encoding="utf-8")

    stack_padding = "\n".join(f"    at async Span.traceAsyncFn (/opt/sectortail/frame_{i}.js:10:20)" for i in range(25))
    long_postcss_err = (
        "Error: Cannot find module '@tailwindcss/postcss'\n"
        f"{stack_padding}\n"
        "> Build failed because of webpack errors"
    )

    # EN: Part 1 — During rollback rebuild, npm run build still fails -> rolled_back must be False (never masked as success).
    # JA: パート 1 — 自動ロールバック中の npm run build も失敗した場合は rolled_back=False と失敗詳細を返却する。
    async def _always_fail_build(
        argv: list[str],
        *,
        cwd: Path,
        extra_env: dict[str, str | None] | None = None,
        timeout: int = 900,
    ) -> tuple[int, str]:
        if argv[-2:] == ["run", "build"]:
            return 1, long_postcss_err
        return 0, "ok"

    monkeypatch.setattr(update_service, "_run_cmd", _always_fail_build)
    pkg_v5 = dict(base_pkg, version="0.0.5")
    zip_fail = _make_zip_bytes(
        _base_archive_files("0.0.5", extra_files={"frontend/package.json": json.dumps(pkg_v5, indent=2) + "\n"}),
        prefix="SectorTail-v0.0.5",
    )

    caplog.clear()

    async def _run_part1() -> None:
        async with _client(app) as client:
            insp = await client.post(
                "/api/system/update/inspect-zip",
                files={"file": ("SectorTail-v0.0.5.zip", zip_fail, "application/zip")},
            )
            res = await client.post(
                "/api/system/update/apply-zip",
                json={"upload_token": insp.json()["upload_token"]},
                headers={"X-Reauth-Token": create_reauth_token("admin")[0]},
            )
            assert res.status_code == 202
            state = await update_service.wait_for_active_job()
            assert state is not None
            assert state["status"] == "failed"
            assert state["rolled_back"] is False
            assert "Cannot find module '@tailwindcss/postcss'" in (state["error"] or "")
            assert "Auto-rollback error:" in (state["error"] or "")

    asyncio.run(_run_part1())
    assert any("Cannot find module '@tailwindcss/postcss'" in rec.message for rec in caplog.records)

    # EN: Part 2 — If update deleted @tailwindcss/postcss, auto-rollback restores it with --include=dev before building.
    # JA: パート 2 — 更新途中に @tailwindcss/postcss が消えていた場合、自動ロールバック時に --include=dev で再導入してからビルドする。
    rb_calls: list[list[str]] = []

    async def _fail_update_then_repair_on_rollback(
        argv: list[str],
        *,
        cwd: Path,
        extra_env: dict[str, str | None] | None = None,
        timeout: int = 900,
    ) -> tuple[int, str]:
        rb_calls.append(list(argv))
        if argv[-2:] == ["run", "build"]:
            if not tw_pkg_json.is_file():
                return 1, "Error: Cannot find module '@tailwindcss/postcss'"
            return 0, "ok"
        if len(argv) >= 2 and argv[1] == "ci":
            if update_service.get_current_version(root) == "0.0.5":
                # EN: Simulate devDependency removal during failed update step before snapshot restore.
                # JA: 失敗した更新側で devDependencies が消えた状態を模擬する。
                if tw_pkg_json.is_file():
                    tw_pkg_json.unlink()
                return 0, "simulated prune"
            # EN: Rollback restore step reinstalls @tailwindcss/postcss.
            # JA: ロールバック側の修復実行で @tailwindcss/postcss を復元する。
            tw_pkg_json.parent.mkdir(parents=True, exist_ok=True)
            tw_pkg_json.write_text('{"name":"@tailwindcss/postcss"}\n', encoding="utf-8")
            return 0, "restored"
        return 0, "ok"

    monkeypatch.setattr(update_service, "_run_cmd", _fail_update_then_repair_on_rollback)
    rb_pkg_v5 = dict(base_pkg, version="0.0.5", devDependencies={"@tailwindcss/postcss": "4.3.0"})
    zip_repair = _make_zip_bytes(
        _base_archive_files("0.0.5", extra_files={"frontend/package.json": json.dumps(rb_pkg_v5, indent=2) + "\n"}),
        prefix="SectorTail-v0.0.5",
    )

    async def _run_part2() -> None:
        async with _client(app) as client:
            insp = await client.post(
                "/api/system/update/inspect-zip",
                files={"file": ("SectorTail-v0.0.5.zip", zip_repair, "application/zip")},
            )
            res = await client.post(
                "/api/system/update/apply-zip",
                json={"upload_token": insp.json()["upload_token"]},
                headers={"X-Reauth-Token": create_reauth_token("admin")[0]},
            )
            assert res.status_code == 202
            state = await update_service.wait_for_active_job()
            assert state is not None
            assert state["status"] == "failed"
            assert state["rolled_back"] is True

    asyncio.run(_run_part2())
    assert tw_pkg_json.is_file()
    assert sum(1 for c in rb_calls if len(c) >= 2 and c[1] == "ci" and "--include=dev" in c) == 2

    # EN: Part 3 — CLI scripts/rollback_update.py repairs missing build package with NODE_ENV stripped before building.
    # JA: パート 3 — CLI scripts/rollback_update.py もビルド依存欠損時のみ NODE_ENV 除去で修復し、完備時はスキップする。
    cli_path = Path(_BACKEND_DIR).parent / "scripts" / "rollback_update.py"
    spec = importlib.util.spec_from_file_location("rollback_cli_repair_test", cli_path)
    assert spec is not None and spec.loader is not None
    cli_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cli_mod)

    cli_invocations: list[tuple[list[str], dict[str, str] | None]] = []

    def _fake_cli_subproc(cmd, *, cwd=None, env=None, check=False):
        cli_invocations.append((list(cmd), dict(env) if env is not None else None))

        class _R:
            returncode = 0

        if len(cmd) >= 2 and cmd[1] == "ci":
            tw_pkg_json.parent.mkdir(parents=True, exist_ok=True)
            tw_pkg_json.write_text('{"name":"@tailwindcss/postcss"}\n', encoding="utf-8")
        return _R()

    monkeypatch.setattr(cli_mod.subprocess, "run", _fake_cli_subproc)
    monkeypatch.setenv("NODE_ENV", "production")

    # Missing @tailwindcss/postcss -> must trigger npm ci --include=dev with NODE_ENV removed.
    tw_pkg_json.unlink()
    rc_cli = cli_mod.run_cli_rollback(root, restore_db=False, skip_build=False)
    assert rc_cli == 0
    ci_calls = [c for c in cli_invocations if len(c[0]) >= 2 and c[0][1] == "ci"]
    assert len(ci_calls) == 1
    assert "--include=dev" in ci_calls[0][0]
    assert ci_calls[0][1] is not None and "NODE_ENV" not in ci_calls[0][1]

    # Now intact -> second CLI rollback must skip npm ci/install cleanly.
    cli_invocations.clear()
    rc_cli_2 = cli_mod.run_cli_rollback(root, restore_db=False, skip_build=False)
    assert rc_cli_2 == 0
    assert not [c for c in cli_invocations if len(c[0]) >= 2 and c[0][1] in {"ci", "install"}]


def test_release_archive_includes_all_repo_app_routes_and_zero_unexpected_drops(tmp_path: Path):
    """
    EN: Verify the real repository release archive contains every Next.js page.tsx route,
        all components/logs files, and drops zero unexpected git-tracked source files.
    JA: 実リポジトリから生成した配布アーカイブが全 Next.js page.tsx ルートおよび
        components/logs 一式を漏れなく収録し、想定外の Git 追跡ファイル欠落が 0 件であることを検証する。
    """
    import subprocess

    repo_root = Path(_BACKEND_DIR).parent
    archive_files = {rel for rel, _ in update_archive.iter_release_archive_files(repo_root)}
    expected_pages = {
        p.relative_to(repo_root).as_posix()
        for p in (repo_root / "frontend" / "src" / "app").rglob("page.tsx")
    }
    expected_log_components = {
        p.relative_to(repo_root).as_posix()
        for p in (repo_root / "frontend" / "src" / "components" / "logs").glob("*.tsx")
    }

    assert len(expected_pages) >= 39
    assert len(expected_log_components) >= 5
    assert expected_pages <= archive_files
    assert expected_log_components <= archive_files

    git_files = set(
        subprocess.check_output(["git", "ls-files"], cwd=repo_root, text=True).splitlines()
    )
    in_scope_git = {
        f
        for f in git_files
        if f in update_archive.APP_CODE_FILES
        or any(f.startswith(d + "/") for d in update_archive.APP_CODE_DIRS)
    }
    unexpected_drops = sorted(
        f
        for f in (in_scope_git - archive_files)
        if not update_archive.is_release_excluded_rel_path(f)
        and not update_archive.is_protected_rel_path(f)
    )
    assert unexpected_drops == []

    version = json.loads((repo_root / "data" / "app-info.json").read_text(encoding="utf-8-sig"))["version"]
    zip_path = tmp_path / f"SectorTail-v{version}.zip"
    file_count, digest = update_archive.build_release_archive(repo_root, zip_path, version)
    assert file_count == len(archive_files)
    assert len(digest) == 64
    meta = update_archive.inspect_archive_file(zip_path)
    assert meta["entries_count"] == file_count


def test_clean_sync_and_snapshot_preserve_nested_servers_and_logs_sources_while_protecting_runtime_dirs(
    tmp_path: Path,
):
    """
    EN: Verify snapshots, clean sync, and rollback preserve nested frontend servers/logs source trees
        while still excluding and protecting root and backend runtime directories.
    JA: スナップショット・クリーン同期・復元が frontend/src 配下の servers/logs ソース群を完全保全しつつ、
        ルートおよび backend/ 直下の実行時ディレクトリを確実に除外・保護することを検証する。
    """
    proj = tmp_path / "proj"
    src = tmp_path / "src"

    nested_files = (
        "frontend/src/app/servers/page.tsx",
        "frontend/src/app/servers/[id]/logs/page.tsx",
        "frontend/src/app/admin/logs/page.tsx",
        "frontend/src/components/logs/AdminLogPreviewPanel.tsx",
    )
    for rel, content in _base_archive_files("0.0.1").items():
        p = proj / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    for rel in nested_files:
        p = proj / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(f"// v0.0.1 {rel}\n", encoding="utf-8")

    # Protected root and backend-top runtime data that must never enter snapshots or be overwritten.
    runtime_paths = {
        "servers/survival/level.dat": b"WORLD_LEVEL_DATA",
        "logs/app/api.log": b"RUNTIME_LOG_LINE",
        "backups/b1.zip": b"BACKUP_DATA",
        "java_runtimes/jdk21/bin/java": b"JDK_BIN",
        "backend/servers/stray.txt": b"BACKEND_STRAY_SERVER",
        "backend/logs/stray.log": b"BACKEND_STRAY_LOG",
    }
    for rel, raw in runtime_paths.items():
        p = proj / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(raw)

    for rel, content in _base_archive_files("0.0.8").items():
        p = src / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    for rel in nested_files:
        p = src / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(f"// v0.0.8 {rel}\n", encoding="utf-8")

    snap = update_archive.create_lightweight_snapshot(proj, "0.0.1", keep_generations=2)
    snap_zip = proj / "data" / "update_backups" / snap["backup_dir"] / snap["app_code_zip"]
    with zipfile.ZipFile(snap_zip, "r") as zf:
        snap_names = set(zf.namelist())
    for rel in nested_files:
        assert rel in snap_names
    for rel in runtime_paths:
        assert rel not in snap_names

    update_archive.apply_clean_sync(src, proj)
    for rel in nested_files:
        assert (proj / rel).read_text(encoding="utf-8") == f"// v0.0.8 {rel}\n"
    for rel, raw in runtime_paths.items():
        assert (proj / rel).read_bytes() == raw

    update_archive.restore_from_snapshot(proj, snap, restore_db=False)
    for rel in nested_files:
        assert (proj / rel).read_text(encoding="utf-8") == f"// v0.0.1 {rel}\n"
    for rel, raw in runtime_paths.items():
        assert (proj / rel).read_bytes() == raw


def test_update_pipeline_rejects_missing_routes_and_rolls_back_on_incomplete_route_manifest(
    update_env: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
):
    """
    EN: Verify ZIPs missing core frontend routes are rejected before extraction, and incomplete
        built .next route manifests trigger automatic rollback to the previous snapshot.
    JA: 主要フロントエンドページ欠落 ZIP が展開前に拒否され、ビルド後ルートマニフェストが不完全な場合に
        自動ロールバックが起動して旧スナップショットへ復帰することを検証する。
    """
    for missing_rel in (
        "frontend/src/app/servers/page.tsx",
        "frontend/src/app/admin/logs/page.tsx",
    ):
        broken_files = _base_archive_files("0.0.8")
        broken_files.pop(missing_rel)
        bad_zip = tmp_path / f"missing_{missing_rel.replace('/', '_')}.zip"
        bad_zip.write_bytes(_make_zip_bytes(broken_files, prefix="SectorTail-v0.0.8"))
        with pytest.raises(update_archive.UpdateValidationError):
            update_archive.inspect_archive_file(bad_zip)

    root: Path = update_env["root"]
    app: FastAPI = update_env["app"]
    manifest_path = root / "frontend" / ".next" / "app-path-routes-manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    # Seed valid manifest so rollback rebuild passes once restored.
    valid_manifest = {f"{r.rstrip('/') or ''}/page": r for r in update_archive.REQUIRED_BUILT_APP_ROUTES}

    async def _fake_build_drops_routes(
        argv: list[str],
        *,
        cwd: Path,
        extra_env: dict[str, str | None] | None = None,
        timeout: int = 900,
    ) -> tuple[int, str]:
        if argv[-2:] == ["run", "build"]:
            cur_ver = update_service.get_current_version(root)
            if cur_ver == "0.0.8":
                incomplete = {k: v for k, v in valid_manifest.items() if v not in {"/servers", "/admin/logs"}}
                manifest_path.write_text(json.dumps(incomplete), encoding="utf-8")
            else:
                manifest_path.write_text(json.dumps(valid_manifest), encoding="utf-8")
        return 0, "ok"

    monkeypatch.setattr(update_service, "_run_cmd", _fake_build_drops_routes)
    pkg_v8 = _make_zip_bytes(_base_archive_files("0.0.8"), prefix="SectorTail-v0.0.8")

    async def _run() -> None:
        async with _client(app) as client:
            insp = await client.post(
                "/api/system/update/inspect-zip",
                files={"file": ("SectorTail-v0.0.8.zip", pkg_v8, "application/zip")},
            )
            assert insp.status_code == 200
            res = await client.post(
                "/api/system/update/apply-zip",
                json={"upload_token": insp.json()["upload_token"]},
                headers={"X-Reauth-Token": create_reauth_token("admin")[0]},
            )
            assert res.status_code == 202
            state = await update_service.wait_for_active_job()
            assert state is not None
            assert state["status"] == "failed"
            assert state["rolled_back"] is True
            assert "/servers" in (state.get("error") or "")
            assert "/admin/logs" in (state.get("error") or "")

    asyncio.run(_run())
    assert update_service.get_current_version(root) == "0.0.1"


def test_v008_to_v009_upgrade_migration_legacy_token_and_rollback(tmp_path: Path):
    """
    EN: Verify v0.0.9 release archive contents, v0.0.8 -> v0.0.9 clean sync preserving custom lang/runtime data,
        idempotent discord_bot_credential_id DB migration with legacy direct token compatibility, and rollback.
    JA: v0.0.9 リリースアーカイブ構成、v0.0.8→v0.0.9 クリーン同期時のカスタム言語・実行時データ保護、
        discord_bot_credential_id 冪等マイグレーションと旧個別トークン後方互換性、およびロールバック復元を検証する。
    """
    repo_root = Path(__file__).resolve().parents[2]
    out_zip = tmp_path / "SectorTail-v0.0.9.zip"
    count, digest = update_archive.build_release_archive(repo_root, out_zip, "0.0.9")
    assert count > 0 and len(digest) == 64

    info = update_archive.inspect_archive_file(out_zip)
    assert info["root_prefix"] == "SectorTail-v0.0.9/"
    with zipfile.ZipFile(out_zip, "r") as zf:
        names = set(zf.namelist())
    prefix = "SectorTail-v0.0.9/"
    expected_pages = [
        p.relative_to(repo_root).as_posix() for p in (repo_root / "frontend" / "src" / "app").rglob("page.tsx")
    ]
    expected_logs = [
        p.relative_to(repo_root).as_posix() for p in (repo_root / "frontend" / "src" / "components" / "logs").glob("*.tsx")
    ]
    for rel in (
        "frontend/src/components/discord/DiscordBotTokenSourceField.tsx",
        "frontend/src/hooks/useBotCredentialOptions.ts",
        "data/lang/en_US.json",
        "data/lang/ja_JP.json",
        *expected_pages,
        *expected_logs,
    ):
        assert f"{prefix}{rel}" in names, f"Missing expected v0.0.9 archive file: {rel}"
    for excluded in (
        "backend/tests/",
        "frontend/src/__tests__/",
        "frontend/e2e/",
        "docs/release/",
        "AGENTS.md",
        "DESIGN.md",
    ):
        assert not any(n.startswith(f"{prefix}{excluded}") for n in names), f"Unexpected dev path: {excluded}"

    # Simulate v0.0.8 -> v0.0.9 clean sync + snapshot rollback
    proj = tmp_path / "proj"
    for rel, content in _base_archive_files("0.0.8").items():
        p = proj / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    protected = {
        "servers/s1/level.dat": b"WORLD_V8",
        "backups/b1.zip": b"BK_V8",
        "logs/app.log": b"LOG_V8",
        ".env": b"SECRET_KEY=keep-me\n",
        "data/lang/custom_XX.json": b'{"hello":"custom"}',
    }
    for rel, raw in protected.items():
        p = proj / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(raw)

    extract_dir = tmp_path / "extracted_v009"
    update_archive.safe_extract_archive(out_zip, extract_dir)
    snap = update_archive.create_lightweight_snapshot(proj, "0.0.8", keep_generations=2)
    update_archive.apply_clean_sync(extract_dir, proj)

    synced_info = json.loads((proj / "data" / "app-info.json").read_text(encoding="utf-8-sig"))
    assert synced_info["version"] == update_service.get_current_version(repo_root)
    assert (proj / "frontend/src/components/discord/DiscordBotTokenSourceField.tsx").is_file()
    assert (proj / "frontend/src/hooks/useBotCredentialOptions.ts").is_file()
    for rel, raw in protected.items():
        assert (proj / rel).read_bytes() == raw

    # Verify idempotent SQLite migration from v0.0.8 schema preserves legacy direct Bot token
    async def _verify_migration() -> None:
        from core.crypto import encrypt_str
        from database import _ensure_column
        from services.discord_credentials import resolve_server_bot_auth
        from sqlalchemy import text
        from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

        eng = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'v008_legacy.db'}", echo=False)
        sf = async_sessionmaker(eng, expire_on_commit=False)
        try:
            async with eng.begin() as conn:
                await conn.execute(
                    text(
                        "CREATE TABLE minecraft_servers ("
                        "id VARCHAR PRIMARY KEY, "
                        "name VARCHAR(128), "
                        "discord_bot_token TEXT DEFAULT '', "
                        "discord_channel_id VARCHAR(64) DEFAULT ''"
                        ")"
                    )
                )
                await conn.execute(
                    text(
                        "INSERT INTO minecraft_servers (id, name, discord_bot_token, discord_channel_id) "
                        "VALUES (:id, :name, :tok, :ch)"
                    ),
                    {
                        "id": "srv-v8",
                        "name": "legacy-srv",
                        "tok": encrypt_str("v008-legacy-bot-token"),
                        "ch": "123456789012345678",
                    },
                )
                await _ensure_column(conn, "minecraft_servers", "discord_bot_credential_id", "VARCHAR(64)")
                await _ensure_column(conn, "minecraft_servers", "discord_bot_credential_id", "VARCHAR(64)")
                await conn.execute(
                    text(
                        "CREATE INDEX IF NOT EXISTS ix_minecraft_servers_discord_bot_credential_id "
                        "ON minecraft_servers(discord_bot_credential_id)"
                    )
                )
                cols = {row[1] for row in (await conn.execute(text("PRAGMA table_info(minecraft_servers)"))).fetchall()}
                idxs = {row[1] for row in (await conn.execute(text("PRAGMA index_list(minecraft_servers)"))).fetchall()}
            assert "discord_bot_credential_id" in cols
            assert "ix_minecraft_servers_discord_bot_credential_id" in idxs

            async with sf() as session:
                row = (
                    await session.execute(
                        text(
                            "SELECT id, discord_bot_token, discord_channel_id, discord_bot_credential_id "
                            "FROM minecraft_servers WHERE id = 'srv-v8'"
                        )
                    )
                ).mappings().one()
                fake_srv = type("FakeSrv", (), dict(row))()
                auth = await resolve_server_bot_auth(session, fake_srv)
                assert auth["source"] == "direct"
                assert auth["token"] == "v008-legacy-bot-token"
                assert auth["channel_id"] == "123456789012345678"
        finally:
            await eng.dispose()

    asyncio.run(_verify_migration())

    # Rollback restores v0.0.8 cleanly without touching runtime data
    update_archive.restore_from_snapshot(proj, snap, restore_db=False)
    restored_info = json.loads((proj / "data" / "app-info.json").read_text(encoding="utf-8-sig"))
    assert restored_info["version"] == "0.0.8"
    for rel, raw in protected.items():
        assert (proj / rel).read_bytes() == raw


def test_v009_to_v010_update_is_detected_and_replaces_scheduler_sources(tmp_path: Path):
    """
    EN: Verify the two-digit patch version counts as newer, and that syncing the real archive over v0.0.9 removes
        scheduler sources that would break the build, while the snapshot restores them.
    JA: 2 桁のパッチ版が新しいと判定されること、および実際の配布物を v0.0.9 へ同期するとビルドを妨げる旧スケジューラーの
        ソースが除去され、スナップショットからは復元できることを検証する。
    """
    assert update_service.compare_versions("v0.0.10", "0.0.9") == 1
    assert update_service.compare_versions("0.0.9", "0.0.10") == -1

    repo_root = Path(__file__).resolve().parents[2]
    out_zip = tmp_path / "SectorTail-v0.0.10.zip"
    update_archive.build_release_archive(repo_root, out_zip, "0.0.10")
    proj = tmp_path / "proj"
    former = (
        "backend/routers/scheduler.py",
        "backend/services/scheduler_service.py",
        "backend/services/scheduler_engine/normalize.py",
        "frontend/src/app/admin/scheduler/page.tsx",
        "frontend/src/app/servers/[id]/scheduler/test/page.tsx",
        "frontend/src/components/scheduler/SchedulerProfileCard.tsx",
    )
    for rel, content in {**_base_archive_files("0.0.9"), **{rel: f"// v0.0.9 {rel}\n" for rel in former}}.items():
        target = proj / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

    extracted = tmp_path / "extracted_v010"
    update_archive.safe_extract_archive(out_zip, extracted)
    snapshot = update_archive.create_lightweight_snapshot(proj, "0.0.9", keep_generations=2)
    update_archive.apply_clean_sync(extracted, proj)
    assert [rel for rel in former if (proj / rel).exists()] == []
    for rel in (
        "backend/services/automation_migration.py",
        "frontend/src/app/admin/automation/page.tsx",
        "frontend/src/app/servers/[id]/automation/test/page.tsx",
    ):
        assert (proj / rel).is_file()

    update_archive.restore_from_snapshot(proj, snapshot, restore_db=False)
    assert [rel for rel in former if not (proj / rel).is_file()] == []
    assert not (proj / "backend/services/automation_migration.py").exists()


def test_v010_to_v011_update_adds_new_packages_and_rollback_removes_them(tmp_path: Path):
    """
    EN: Verify that syncing the real archive over v0.0.10 adds the new backend package and modules without touching
        runtime data, and that restoring the snapshot removes everything the update added.
    JA: 実際の配布物を v0.0.10 へ同期すると、実行時データに触れずに新しいパッケージとモジュールが追加されること、
        およびスナップショットからの復元で、更新が追加したものがすべて取り除かれることを検証する。
    """
    assert update_service.compare_versions("v0.0.11", "0.0.10") == 1
    assert update_service.compare_versions("0.0.10", "0.0.11") == -1

    repo_root = Path(__file__).resolve().parents[2]
    out_zip = tmp_path / "SectorTail-v0.0.11.zip"
    update_archive.build_release_archive(repo_root, out_zip, "0.0.11")
    package = sorted(
        p.relative_to(repo_root).as_posix() for p in (repo_root / "backend/services/world_reset").glob("*.py")
    )
    added = (
        *package,
        "backend/routers/world_resets.py",
        "backend/services/backup_scope.py",
        "backend/services/crash_analysis_service.py",
        "backend/services/crash_guard_service.py",
        "frontend/src/components/server/WorldResetScheduleSection.tsx",
        "frontend/src/components/server/detail/ServerCrashCard.tsx",
    )
    assert "backend/services/world_reset/__init__.py" in package

    runtime = {
        "servers/s1/world/level.dat": b"WORLD_V10",
        "backups/s1/b1.zip": b"BACKUP_V10",
        "backups/dimension_resets/s1/b2.zip": b"RESET_BACKUP_V10",
        ".env": b"SECRET_KEY=keep-me\n",
        "data/lang/custom_XX.json": b'{"hello":"custom"}',
    }
    proj = tmp_path / "proj"
    for rel, content in {**_base_archive_files("0.0.10"), **runtime}.items():
        target = proj / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))

    extracted = tmp_path / "extracted_v011"
    update_archive.safe_extract_archive(out_zip, extracted)
    snapshot = update_archive.create_lightweight_snapshot(proj, "0.0.10", keep_generations=2)
    update_archive.apply_clean_sync(extracted, proj)
    assert [rel for rel in added if not (proj / rel).is_file()] == []
    assert {rel: (proj / rel).read_bytes() for rel in runtime} == runtime

    update_archive.restore_from_snapshot(proj, snapshot, restore_db=False)
    assert [rel for rel in added if (proj / rel).exists()] == []
    assert {rel: (proj / rel).read_bytes() for rel in runtime} == runtime
    assert update_service.get_current_version(proj) == "0.0.10"


def test_v011_to_v012_update_replaces_the_former_screens_and_rollback_restores_them(tmp_path: Path):
    """
    EN: Verify that syncing the real archive over v0.0.11 adds the new modules, removes the screens they replace, and
        leaves runtime data alone, and that restoring the snapshot brings the former version back completely.
    JA: 実際の配布物を v0.0.11 へ同期すると、新しいモジュールが追加され、置き換えられた画面が除去され、実行時データは
        変わらないこと、およびスナップショットからの復元で元の版へ完全に戻ることを検証する。
    """
    assert update_service.compare_versions("v0.0.12", "0.0.11") == 1
    assert update_service.compare_versions("0.0.11", "0.0.12") == -1

    repo_root = Path(__file__).resolve().parents[2]
    out_zip = tmp_path / "SectorTail-v0.0.12.zip"
    update_archive.build_release_archive(repo_root, out_zip, "0.0.12")
    added = (
        "backend/routers/server_groups.py",
        "backend/services/server_group_runner.py",
        "backend/services/ui_preferences_service.py",
        "frontend/src/app/settings/page.tsx",
        "frontend/src/components/ui/SectionNav.tsx",
    )
    former = {
        rel: f"// v0.0.11 {rel}\n".encode()
        for rel in (
            "frontend/src/components/layout/SidebarAdminGroups.tsx",
            "frontend/src/components/onboarding/FirstRunSetupWizard.tsx",
            "frontend/src/components/server/ServerFilterBulkBar.tsx",
        )
    }
    runtime = {
        "servers/s1/world/level.dat": b"WORLD_V11",
        "backups/s1/b1.zip": b"BACKUP_V11",
        ".env": b"SECRET_KEY=keep-me\n",
        "data/lang/custom_XX.json": b'{"hello":"custom"}',
    }
    proj = tmp_path / "proj"
    for rel, content in {**_base_archive_files("0.0.11"), **former, **runtime}.items():
        target = proj / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))

    extracted = tmp_path / "extracted_v012"
    update_archive.safe_extract_archive(out_zip, extracted)
    snapshot = update_archive.create_lightweight_snapshot(proj, "0.0.11", keep_generations=2)
    update_archive.apply_clean_sync(extracted, proj)
    assert [rel for rel in added if not (proj / rel).is_file()] == []
    assert [rel for rel in former if (proj / rel).exists()] == []
    # EN: The build fails without the bundled typeface. JA: 同梱の書体がないと、ビルドに失敗する。
    assert (proj / "frontend/src/app/fonts/rounded-ui-500.woff2").is_file()
    assert {rel: (proj / rel).read_bytes() for rel in runtime} == runtime

    update_archive.restore_from_snapshot(proj, snapshot, restore_db=False)
    assert [rel for rel in added if (proj / rel).exists()] == []
    assert {rel: (proj / rel).read_bytes() for rel in {**former, **runtime}} == {**former, **runtime}
    assert update_service.get_current_version(proj) == "0.0.11"


def test_v013_to_v014_update_keeps_unfinished_uploads_and_rollback_restores_the_code(tmp_path: Path):
    """
    EN: Verify that syncing the real archive over v0.0.13 adds the file upload modules, removes the ones they replace,
        and leaves servers, partly received data, and a .env with retired settings alone.
    JA: 実際の配布物を v0.0.13 へ同期すると、アップロードのモジュールが追加され、置き換えられた古いものは削除される。
        サーバー、受信途中のデータ、廃止した設定の残る .env は変わらないことを検証する。
    """
    assert update_service.compare_versions("v0.0.14", "0.0.13") == 1
    assert update_service.compare_versions("0.0.13", "0.0.14") == -1

    repo_root = Path(__file__).resolve().parents[2]
    out_zip = tmp_path / "SectorTail-v0.0.14.zip"
    update_archive.build_release_archive(repo_root, out_zip, "0.0.14")
    added = (
        "backend/routers/file_uploads.py",
        "backend/services/file_placement.py",
        "backend/services/file_upload_service.py",
        "frontend/src/lib/upload/uploadJob.ts",
    )
    removed = {
        "frontend/src/lib/import/folderUpload.ts": b"// v0.0.13",
        "frontend/src/components/import/FolderUploadStatus.tsx": b"// v0.0.13",
    }
    runtime = {
        "servers/s1/world/level.dat": b"WORLD_V13",
        "servers/.import-staging/new/payload/srv/a": b"PARTIAL_V13",
        ".import-staging/old/srv/a": b"PARTIAL_V12",
        "backups/s1/b1.zip": b"BACKUP_V13",
        ".env": b"SECRET_KEY=keep-me\nIMPORT_MAX_SESSIONS=3\nIMPORT_UPLOAD_RATE_LIMIT_BYTES=0\n",
        "data/lang/custom_XX.json": b'{"hello":"custom"}',
    }
    proj = tmp_path / "proj"
    for rel, content in {**_base_archive_files("0.0.13"), **removed, **runtime}.items():
        target = proj / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))

    extracted = tmp_path / "extracted_v014"
    update_archive.safe_extract_archive(out_zip, extracted)
    snapshot = update_archive.create_lightweight_snapshot(proj, "0.0.13", keep_generations=2)
    update_archive.apply_clean_sync(extracted, proj)
    assert [rel for rel in added if not (proj / rel).is_file()] == []
    assert [rel for rel in removed if (proj / rel).exists()] == []
    assert {rel: (proj / rel).read_bytes() for rel in runtime} == runtime

    update_archive.restore_from_snapshot(proj, snapshot, restore_db=False)
    assert [rel for rel in added if (proj / rel).exists()] == []
    assert {rel: (proj / rel).read_bytes() for rel in removed} == removed
    assert {rel: (proj / rel).read_bytes() for rel in runtime} == runtime
    assert update_service.get_current_version(proj) == "0.0.13"


def test_v014_to_v015_update_adds_app_settings_and_keeps_env_file(tmp_path: Path):
    """
    EN: Verify that syncing the real archive over v0.0.14 adds the modules for settings changed in the app, leaves a
        .env with retired settings alone, needs no package installation, and can be undone.
    JA: 実際の配布物を v0.0.14 へ同期すると、アプリ上での設定変更のモジュールが追加されることを検証する。廃止した設定の
        残る .env は変わらず、パッケージの導入も不要で、元に戻せる。
    """
    assert update_service.compare_versions("v0.0.15", "0.0.14") == 1
    assert update_service.compare_versions("0.0.14", "0.0.15") == -1

    repo_root = Path(__file__).resolve().parents[2]
    out_zip = tmp_path / "SectorTail-v0.0.15.zip"
    update_archive.build_release_archive(repo_root, out_zip, "0.0.15")
    added = (
        "backend/core/setting_registry.py",
        "backend/services/runtime_settings.py",
        "frontend/src/hooks/useRuntimeSettings.tsx",
        "frontend/src/components/admin/settings/RuntimeSettingField.tsx",
    )
    runtime = {
        "servers/s1/world/level.dat": b"WORLD_V14",
        "backups/s1/b1.zip": b"BACKUP_V14",
        ".env": b"SECRET_KEY=keep-me\nMETRICS_RETENTION_DAYS=7\nDISCORD_BOT_TOKEN=x\nDISCORD_GUILD_ID=1\n",
        "data/lang/custom_XX.json": b'{"hello":"custom"}',
    }
    # EN: The former version of the package definitions differs from the new one only in the application version.
    # JA: 以前の版のパッケージ定義は、アプリのバージョンだけが新しい版と異なる。
    packages = {
        rel: json.dumps(json.loads((repo_root / rel).read_text(encoding="utf-8")) | {"version": "0.0.14"}).encode()
        for rel in ("frontend/package.json", "frontend/package-lock.json")
    }
    proj = tmp_path / "proj"
    for rel, content in {**_base_archive_files("0.0.14"), **packages, **runtime}.items():
        target = proj / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))
    before = {rel: update_archive.compute_node_manifest_deps_sha256(proj / rel) for rel in packages}

    extracted = tmp_path / "extracted_v015"
    update_archive.safe_extract_archive(out_zip, extracted)
    snapshot = update_archive.create_lightweight_snapshot(proj, "0.0.14", keep_generations=2)
    update_archive.apply_clean_sync(extracted, proj)
    assert [rel for rel in added if not (proj / rel).is_file()] == []
    assert {rel: (proj / rel).read_bytes() for rel in runtime} == runtime
    assert {rel: update_archive.compute_node_manifest_deps_sha256(proj / rel) for rel in packages} == before

    update_archive.restore_from_snapshot(proj, snapshot, restore_db=False)
    assert [rel for rel in added if (proj / rel).exists()] == []
    assert {rel: (proj / rel).read_bytes() for rel in runtime} == runtime
    assert update_service.get_current_version(proj) == "0.0.14"


def test_v015_to_v016_update_adds_backup_modules_and_can_be_undone(tmp_path: Path):
    """
    EN: Verify that syncing the real archive over v0.0.15 adds the backup modules, keeps worlds, backups, and settings,
        needs no package installation, and can be undone.
    JA: 実際の配布物を v0.0.15 へ同期すると、バックアップのモジュールが追加されることを検証する。ワールド・バックアップ・
        設定は変わらず、パッケージの導入も不要で、元に戻せる。
    """
    assert update_service.compare_versions("v0.0.16", "0.0.15") == 1
    assert update_service.compare_versions("0.0.15", "0.0.16") == -1

    repo_root = Path(__file__).resolve().parents[2]
    out_zip = tmp_path / "SectorTail-v0.0.16.zip"
    update_archive.build_release_archive(repo_root, out_zip, "0.0.16")
    added = (
        "backend/services/backup_connections.py",
        "backend/services/backup_direct.py",
        "backend/services/storage/cloud_transfer.py",
        "frontend/src/components/backup/BackupLocationTab.tsx",
    )
    runtime = {
        "servers/s1/world/level.dat": b"WORLD_V15",
        "backups/s1/b1.zip": b"BACKUP_V15",
        ".env": b"SECRET_KEY=keep-me\nBACKUP_ALLOWED_LOCAL_ROOTS=/mnt/usb\n",
        "data/lang/custom_XX.json": b'{"hello":"custom"}',
    }
    # EN: The former version of the package definitions differs from the new one only in the application version.
    # JA: 以前の版のパッケージ定義は、アプリのバージョンだけが新しい版と異なる。
    packages = {
        rel: json.dumps(json.loads((repo_root / rel).read_text(encoding="utf-8")) | {"version": "0.0.15"}).encode()
        for rel in ("frontend/package.json", "frontend/package-lock.json")
    }
    proj = tmp_path / "proj"
    for rel, content in {**_base_archive_files("0.0.15"), **packages, **runtime}.items():
        target = proj / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))
    before = {rel: update_archive.compute_node_manifest_deps_sha256(proj / rel) for rel in packages}

    extracted = tmp_path / "extracted_v016"
    update_archive.safe_extract_archive(out_zip, extracted)
    snapshot = update_archive.create_lightweight_snapshot(proj, "0.0.15", keep_generations=2)
    update_archive.apply_clean_sync(extracted, proj)
    assert update_service.get_current_version(proj) == "0.0.16"
    assert [rel for rel in added if not (proj / rel).is_file()] == []
    assert {rel: (proj / rel).read_bytes() for rel in runtime} == runtime
    assert {rel: update_archive.compute_node_manifest_deps_sha256(proj / rel) for rel in packages} == before

    update_archive.restore_from_snapshot(proj, snapshot, restore_db=False)
    assert [rel for rel in added if (proj / rel).exists()] == []
    assert {rel: (proj / rel).read_bytes() for rel in runtime} == runtime
    assert update_service.get_current_version(proj) == "0.0.15"


@pytest.mark.asyncio
async def test_completed_rollback_is_recorded_in_the_restored_database(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """
    EN: Verify that the end of a rollback is recorded in the audit log and notifications even though the restored
        database lacks the columns that this version added to accounts.
    JA: 復元したデータベースに、この版でアカウントへ追加した列がなくても、ロールバックの完了が監査ログと通知に
        記録されることを検証する。
    """
    engine = create_async_engine(f"sqlite+aiosqlite:///{(tmp_path / 'restored.db').as_posix()}")
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with sessions() as session:
        session.add(User(id="u1", username="admin", hashed_password="x", role="admin"))
        await session.commit()
    async with engine.begin() as conn:
        await conn.execute(text("ALTER TABLE users DROP COLUMN ui_preferences_json"))
    monkeypatch.setattr(update_service, "AsyncSessionLocal", sessions)
    await update_service._record_audit_and_notification_final(
        actor_id="u1",
        actor_username="admin",
        ip_address="127.0.0.1",
        action="system.rollback.completed",
        target="0.0.12->0.0.11",
        detail={"restore_db": True},
        notif_id="created-before-the-database-was-restored",
        notif_type="system_update",
        notif_title="Rollback",
        notif_status="success",
        notif_message="done",
        notif_progress=100,
    )
    async with engine.connect() as conn:
        assert (await conn.execute(text("SELECT user_id, action FROM audit_logs"))).all() == [("u1", "system.rollback.completed")]
        assert (await conn.execute(text("SELECT user_id, status FROM notifications"))).all() == [("u1", "success")]
    await engine.dispose()
