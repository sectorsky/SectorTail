# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests for Docker container detection, container-safe updater guards, entrypoint bootstrap, and compose configuration.
JA: Docker コンテナ環境判定、自己更新抑止ガード、エントリーポイント初期化、および Compose 設定の検証テスト。
"""

from __future__ import annotations

import asyncio
import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_REPO_ROOT = os.path.dirname(_BACKEND_DIR)
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

import database as db_module  # noqa: E402
import models  # noqa: E402, F401
from core.config import is_container_environment, settings  # noqa: E402
from core.security import get_current_user, require_admin  # noqa: E402
from database import Base, get_db  # noqa: E402
from models import AuditLog, ImportSession, MinecraftServer, Notification, User  # noqa: E402
from routers import system as system_router  # noqa: E402
from services import update_archive, update_service  # noqa: E402
from services.mfa_service import create_reauth_token  # noqa: E402
from services.minecraft import MinecraftManager  # noqa: E402
from services.task_manager import TaskManager  # noqa: E402

from scripts.startup_supervisor import decide_recovery_action  # noqa: E402


def test_container_detection_matrix(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """
    EN: Verify container environment detection honors env overrides, .dockerenv markers, and keeps Termux non-container.
    JA: コンテナ環境判定が環境変数上書き・.dockerenv 存在確認に従い、Termux 環境を誤判定しないことを検証する。
    """
    marker = tmp_path / ".dockerenv"
    marker.write_text("", encoding="utf-8")
    missing = tmp_path / "missing_dockerenv"

    monkeypatch.setattr(settings, "SECTOR_TAIL_CONTAINER", False)

    monkeypatch.setenv("SECTOR_TAIL_CONTAINER", "1")
    assert is_container_environment(dockerenv_path=missing) is True

    # EN: Explicit opt-out overrides even an existing /.dockerenv marker file.
    # JA: SECTOR_TAIL_CONTAINER=0 が明示された場合はマーカーファイル存在時でも非コンテナ扱いとする。
    monkeypatch.setenv("SECTOR_TAIL_CONTAINER", "0")
    assert is_container_environment(dockerenv_path=marker) is False

    monkeypatch.delenv("SECTOR_TAIL_CONTAINER", raising=False)
    assert is_container_environment(dockerenv_path=marker) is True
    assert is_container_environment(dockerenv_path=missing) is False

    # EN: Native Android Termux environment without container flags remains non-container.
    # JA: Android Termux ネイティブ環境ではコンテナフラグ未設定時に False を返すことを確認する。
    monkeypatch.setenv("TERMUX_VERSION", "0.118.0")
    monkeypatch.setenv("PREFIX", "/data/data/com.termux/files/usr")
    assert is_container_environment(dockerenv_path=missing) is False


def test_update_endpoints_allow_check_and_block_mutations_in_container_mode(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    """
    EN: Verify update checks report availability and container flag while mutating update endpoints return HTTP 409.
    JA: コンテナ稼働時は更新通知チェックのみ許可し、オンライン適用・ZIP検査/適用・ロールバックが 409 で拒否されることを検証する。
    """
    root = tmp_path / "container_upd_root"
    (root / "data").mkdir(parents=True, exist_ok=True)
    (root / "data" / "app-info.json").write_text(
        json.dumps(
            {
                "name": "SectorTail",
                "version": "0.0.1",
                "logo": "/images/logo.svg",
                "copyright": {"holder": "SectorSky", "year": 2026},
                "tagline": {"en": "MC", "ja": "MC"},
                "description": {"en": "Desc", "ja": "Desc"},
                "license": {
                    "spdx": "GPL-3.0-or-later",
                    "name": "GPLv3+",
                    "name_ja": "GPLv3+",
                    "url": "https://www.gnu.org/licenses/gpl-3.0.html",
                    "summary": {"en": "GPL", "ja": "GPL"},
                },
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    # EN: Seed a backup manifest to confirm can_rollback is still suppressed in container mode.
    # JA: スナップショットが存在してもコンテナ環境では can_rollback が False となることを検証する。
    snap_dir = root / "data" / "update_backups" / "backup_001"
    snap_dir.mkdir(parents=True, exist_ok=True)
    (snap_dir / "app_code.zip").write_bytes(b"PK\x05\x06" + b"\x00" * 18)
    (root / "data" / "update_backups" / "latest_backup.json").write_text(
        json.dumps({"backup_id": "backup_001", "version": "0.0.0", "backup_dir": "backup_001", "app_code_zip": "app_code.zip"}),
        encoding="utf-8",
    )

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
            admin_user = User(id="adm-c1", username="admin", hashed_password="x", role="admin", is_active=True)
            async with session_factory() as s:
                s.add(admin_user)
                await s.commit()

            from services import notification_service as notif_mod

            monkeypatch.setenv("SECTOR_TAIL_CONTAINER", "1")
            monkeypatch.setattr(settings, "DATABASE_URL", db_url)
            monkeypatch.setattr(settings, "GITHUB_REPO", "sectorsky/SectorTail")
            monkeypatch.setattr(settings, "GITHUB_API_BASE_URL", "https://api.github.com")
            monkeypatch.setattr(settings, "GITHUB_TOKEN", "")
            monkeypatch.setattr(settings, "UPDATE_CHECK_CACHE_TTL", 0)
            monkeypatch.setattr(update_service, "PROJECT_ROOT", root)
            monkeypatch.setattr(update_service, "AsyncSessionLocal", session_factory)
            monkeypatch.setattr(db_module, "AsyncSessionLocal", session_factory)
            monkeypatch.setattr(notif_mod, "AsyncSessionLocal", session_factory)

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

            def _github_200(_req: httpx.Request) -> httpx.Response:
                return httpx.Response(
                    200,
                    json={
                        "tag_name": "v0.2.0",
                        "name": "SectorTail v0.2.0",
                        "body": "Container check notes",
                        "published_at": "2026-11-27T00:00:00Z",
                        "html_url": "https://github.com/sectorsky/SectorTail/releases/tag/v0.2.0",
                        "assets": [
                            {"name": "SectorTail-v0.2.0.zip", "browser_download_url": dl_url},
                            {"name": "SectorTail-v0.2.0.zip.sha256", "browser_download_url": dl_url + ".sha256"},
                        ],
                    },
                )

            real_async_client = httpx.AsyncClient
            monkeypatch.setattr(
                update_service.httpx,
                "AsyncClient",
                lambda **kw: real_async_client(
                    transport=httpx.MockTransport(_github_200),
                    **{k: v for k, v in kw.items() if k != "transport"},
                ),
            )

            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                chk = await client.get("/api/system/update/check?force=true")
                assert chk.status_code == 200
                payload = chk.json()
                assert payload["is_container"] is True
                assert payload["has_update"] is True
                assert payload["latest_version"] == "0.2.0"
                assert payload["can_rollback"] is False

                reauth_headers = {"X-Reauth-Token": create_reauth_token("admin")[0]}

                r_apply = await client.post("/api/system/update/apply", headers=reauth_headers)
                assert r_apply.status_code == 409
                assert r_apply.json()["detail"] == "i18n:update.container.blocked_error"

                r_inspect = await client.post(
                    "/api/system/update/inspect-zip",
                    files={"file": ("SectorTail-v0.2.0.zip", b"PK\x05\x06" + b"\x00" * 18, "application/zip")},
                )
                assert r_inspect.status_code == 409
                assert r_inspect.json()["detail"] == "i18n:update.container.blocked_error"

                r_apply_zip = await client.post(
                    "/api/system/update/apply-zip",
                    json={"upload_token": "0" * 32, "stop_running_servers": False},
                    headers=reauth_headers,
                )
                assert r_apply_zip.status_code == 409
                assert r_apply_zip.json()["detail"] == "i18n:update.container.blocked_error"

                r_rollback = await client.post(
                    "/api/system/update/rollback",
                    json={"restore_db": True, "stop_running_servers": True},
                    headers=reauth_headers,
                )
                assert r_rollback.status_code == 409
                assert r_rollback.json()["detail"] == "i18n:update.container.blocked_error"
        finally:
            TaskManager._tasks.clear()
            MinecraftManager._processes.clear()
            update_service.invalidate_update_cache()
            await engine.dispose()

    asyncio.run(_run())


def test_docker_files_security_manifest_and_entrypoint_sandbox(tmp_path: Path):
    """
    EN: Verify Dockerfile, Compose, .dockerignore, .gitattributes, release manifest inclusion, and live entrypoint initialization.
    JA: Dockerfile・Compose・除外設定・改行属性・アーカイブ対象登録、およびエントリーポイントスクリプトの実動作を検証する。
    """
    repo = Path(_REPO_ROOT)

    dockerfile = (repo / "Dockerfile").read_text(encoding="utf-8")
    for required_token in (
        "FROM node:22-bookworm-slim AS frontend-builder",
        "AS frontend-builder",
        "AS backend-builder",
        "AS java-runtime",
        "AS runtime",
        "USER sectortail",
        "SECTOR_TAIL_CONTAINER=1",
        "/api/health",
        "/usr/bin/tini",
        "/app/deploy/docker-entrypoint.sh",
    ):
        assert required_token in dockerfile
    assert "FROM node:20-" not in dockerfile

    dockerignore = (repo / ".dockerignore").read_text(encoding="utf-8")
    for ignored_pattern in (
        ".git",
        ".env",
        "*.db",
        "servers/",
        "backups/",
        "logs/",
        "java_runtimes/",
        "node_modules/",
        "backend/tests/",
    ):
        assert ignored_pattern in dockerignore

    gitattributes = (repo / ".gitattributes").read_text(encoding="utf-8")
    assert "*.sh text eol=lf" in gitattributes
    assert "deploy/*.sh text eol=lf" in gitattributes

    compose = (repo / "docker-compose.yml").read_text(encoding="utf-8")
    for compose_token in (
        "./data:/app/data",
        "./servers:/app/servers",
        "./backups:/app/backups",
        "./logs:/app/logs",
        "./java_runtimes:/app/java_runtimes",
        "stop_grace_period: 90s",
        ":3000",
        ":11443",
        "25565-25575:25565-25575/tcp",
        "19132:19132/udp",
    ):
        assert compose_token in compose

    # EN: Verify container files are included in shared updater and release allowlist.
    # JA: コンテナ関連定義ファイルが共有ホワイトリストに収録されていることを確認する。
    for fname in ("Dockerfile", "docker-compose.yml", ".dockerignore", ".gitattributes"):
        assert fname in update_archive.APP_CODE_FILES
    released = {rel for rel, _ in update_archive.iter_release_archive_files(repo)}
    for rel in ("Dockerfile", "docker-compose.yml", ".dockerignore", ".gitattributes", "deploy/docker-entrypoint.sh"):
        assert rel in released

    # EN: Run docker-entrypoint.sh in an isolated sandbox directory as current non-root user.
    # JA: エントリーポイントスクリプトを非 root サンドボックス環境で実実行し、初期化と保護挙動を検証する。
    entrypoint = repo / "deploy" / "docker-entrypoint.sh"
    if os.name != "nt":
        mode = entrypoint.stat().st_mode
        assert bool(mode & stat.S_IXUSR)

        app_dir = tmp_path / "sandbox_app"
        defaults_dir = tmp_path / "sandbox_defaults" / "data"
        (app_dir / "data" / "lang").mkdir(parents=True, exist_ok=True)
        (defaults_dir / "lang").mkdir(parents=True, exist_ok=True)
        (defaults_dir / "license").mkdir(parents=True, exist_ok=True)
        (defaults_dir / "config").mkdir(parents=True, exist_ok=True)

        (app_dir / ".env.example").write_text(
            "APP_PORT=11443\nSECRET_KEY=change-me-to-a-random-secret-key-at-least-32-chars\n",
            encoding="utf-8",
        )
        custom_fr = app_dir / "data" / "lang" / "fr_FR.json"
        custom_fr.write_text('{"display_name": "Français"}\n', encoding="utf-8")

        (defaults_dir / "app-info.json").write_text('{"name": "SectorTail", "version": "0.0.1"}\n', encoding="utf-8")
        (defaults_dir / "lang" / "en_US.json").write_text('{"display_name": "English"}\n', encoding="utf-8")
        (defaults_dir / "lang" / "ja_JP.json").write_text('{"display_name": "日本語"}\n', encoding="utf-8")
        (defaults_dir / "license" / "node-licenses.json").write_text("[]\n", encoding="utf-8")
        (defaults_dir / "license" / "python-licenses.json").write_text("[]\n", encoding="utf-8")
        (defaults_dir / "config" / "executable_allowlist.default.json").write_text("{}\n", encoding="utf-8")

        env = {
            k: v
            for k, v in os.environ.items()
            if k not in {"SECRET_KEY", "SECTOR_TAIL_HOME", "SECTOR_TAIL_DEFAULTS_DIR", "SECTOR_TAIL_PYTHON"}
        }
        env.update(
            {
                "SECTOR_TAIL_HOME": str(app_dir),
                "SECTOR_TAIL_DEFAULTS_DIR": str(defaults_dir),
                "SECTOR_TAIL_PYTHON": sys.executable,
            }
        )
        proc = subprocess.run(
            ["bash", str(entrypoint), "echo", "entrypoint_ok"],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr
        assert "entrypoint_ok" in proc.stdout

        # Immutable system assets synced and custom user language preserved
        assert (app_dir / "data" / "app-info.json").is_file()
        assert (app_dir / "data" / "lang" / "en_US.json").is_file()
        assert json.loads(custom_fr.read_text(encoding="utf-8"))["display_name"] == "Français"

        # Persistent data/.env created with 0600 perms and strong SECRET_KEY, symlinked at app/.env
        persisted_env = app_dir / "data" / ".env"
        assert persisted_env.is_file()
        assert (persisted_env.stat().st_mode & 0o777) == 0o600
        env_text = persisted_env.read_text(encoding="utf-8")
        assert "change-me-to-a-random-secret-key-at-least-32-chars" not in env_text
        secret_line = next(line for line in env_text.splitlines() if line.startswith("SECRET_KEY="))
        assert len(secret_line.split("=", 1)[1]) >= 32
        assert (app_dir / ".env").is_symlink()

    # EN: Container supervisor recovery avoids self-modifying rebuilds or snapshot rollbacks.
    # JA: コンテナ稼働時のスーパーバイザー復旧判定が再ビルドやスナップショットロールバックを選択しないことを確認する。
    assert (
        decide_recovery_action(
            retry_count=0,
            max_retries=3,
            frontend_ok=False,
            build_valid=False,
            rebuild_attempted=True,
            rollback_available=False,
            rollback_attempted=False,
        )
        == "restart"
    )
    assert (
        decide_recovery_action(
            retry_count=3,
            max_retries=3,
            frontend_ok=False,
            build_valid=False,
            rebuild_attempted=True,
            rollback_available=False,
            rollback_attempted=False,
        )
        == "fatal_abort"
    )
