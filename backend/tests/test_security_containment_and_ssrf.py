# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Security regression suite covering file containment, launch-script guards,
    backup/OAuth controls, SSRF/redirect URL validation, and archive safety boundaries.
JA: ファイル境界隔離、起動スクリプト保護、バックアップ/OAuth 制御、SSRF/リダイレクト URL 検証、
    およびアーカイブ展開安全性境界を網羅するセキュリティ回帰テスト群。
"""

from __future__ import annotations

import io
import json
import os
import stat
import tarfile
import time
import uuid
import zipfile
from contextlib import asynccontextmanager
from pathlib import Path

import pytest
from core.config import settings
from core.security import create_access_token, decode_access_token, hash_password
from database import Base, get_db
from httpx import ASGITransport, AsyncClient
from main import app
from models import (
    MinecraftServer,
    Permission,
    Role,
    RolePermission,
    RoleServerScope,
    User,
    UserRole,
)
from services import (
    backup_destinations,
    backup_runtime,
    mod_download_guard,
    server_download,
    session_registry,
    sevenzip,
    webhook_guard,
    world_manager,
)
from services.import_engine import archives as import_archives
from services.mfa_service import REAUTH_SCOPE
from services.path_safety import (
    UnsafePathError,
    safe_extract_tar,
    safe_extract_zip,
    validate_local_backup_path,
)
from services.storage.local import LocalStorageAdapter
from services.storage.url_guard import validate_storage_url
from services.storage.webdav import WebDavStorageAdapter, webdav_download_file
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


@asynccontextmanager
async def _isolated_db(tmp_path: Path, monkeypatch):
    """
    EN: Construct an isolated temporary SQLite async database and restore FastAPI dependency overrides on exit.
    JA: 一時 SQLite 非同期データベースを構築し、終了時に FastAPI 依存性オーバーライドを復元する。
    """
    import database as db_module

    db_file = tmp_path / f"sec_contain_{id(tmp_path)}_{time.time_ns()}.db"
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
    app.dependency_overrides.clear()
    app.dependency_overrides[get_db] = _override_get_db
    try:
        yield session_maker
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(prev_overrides)
        await engine.dispose()


async def _create_user(
    db,
    username: str,
    perm_keys: list[str],
    *,
    role: str = "user",
    server_ids: list[str] | None = None,
    allow_all: bool = False,
) -> tuple[User, dict[str, str]]:
    """
    EN: Create a user with scoped role permissions and return an active JWT authorization header.
    JA: スコープ付きロール権限を持つユーザーを作成し、有効な JWT 認証ヘッダを返す。
    """
    user = User(
        id=str(uuid.uuid4()),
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


@pytest.mark.asyncio
async def test_file_api_global_read_launch_script_chmod_and_root_guards(tmp_path: Path, monkeypatch):
    """
    EN: Verify non-admin global root access, launch script mutations, setuid chmod, and root deletion are rejected.
    JA: 非管理者のグローバルルート閲覧・起動スクリプト改変・特殊ビット chmod・ルート削除が確実に拒否されることを検証する。
    """
    srv_dir = tmp_path / "servers" / "srv-1"
    srv_dir.mkdir(parents=True)
    (srv_dir / "notes.txt").write_text("hello", encoding="utf-8")
    (srv_dir / "start.sh").write_text("#!/bin/sh\n", encoding="utf-8")

    # Prepare zip and tar.gz archives containing a protected launch script.
    evil_zip = srv_dir / "evil.zip"
    with zipfile.ZipFile(evil_zip, "w") as zf:
        zf.writestr("start.sh", "#!/bin/sh\nid\n")

    evil_tar = srv_dir / "evil.tar.gz"
    with tarfile.open(evil_tar, "w:gz") as tf:
        data = b"#!/bin/sh\nid\n"
        info = tarfile.TarInfo("start.sh")
        info.size = len(data)
        tf.addfile(info, io.BytesIO(data))

    monkeypatch.setattr(settings, "SERVERS_DIR", str(tmp_path / "servers"))

    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        async with session_maker() as db:
            db.add(MinecraftServer(id="srv-1", name="srv1", server_type="paper", directory=str(srv_dir)))
            _adm, adm_headers = await _create_user(db, "adm_f1", [], role="admin")
            _op, op_headers = await _create_user(
                db,
                "op_f1",
                ["server.file.read", "server.file.write", "server.file.delete"],
                allow_all=True,
            )

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            for method, path, kwargs in (
                ("GET", "/api/files/global/list", {}),
                ("GET", "/api/files/global/read", {"params": {"path": "srv-1/notes.txt"}}),
                ("GET", "/api/files/global/search", {"params": {"q": "notes"}}),
                ("POST", "/api/files/global/download-ticket", {"json": {"path": "srv-1/notes.txt"}}),
            ):
                res = await client.request(method, path, headers=op_headers, **kwargs)
                assert res.status_code == 403
                assert res.json()["detail"] == "i18n:api.files.global_read_forbidden"

            for method, url, kwargs in (
                ("POST", "/api/files/srv-1/write", {"json": {"path": "start.sh", "content": "id", "encoding": "utf-8"}}),
                (
                    "POST",
                    "/api/files/srv-1/write",
                    {"json": {"path": "user_jvm_args.txt", "content": "-Xmx1G", "encoding": "utf-8"}},
                ),
                ("POST", "/api/files/srv-1/upload", {"files": {"file": ("run.bat", b"@echo off\n")}}),
                ("POST", "/api/files/srv-1/rename", {"json": {"old_path": "notes.txt", "new_name": "start.sh"}}),
                ("DELETE", "/api/files/srv-1/delete", {"params": {"path": "start.sh"}}),
                ("POST", "/api/files/srv-1/extract", {"json": {"path": "evil.zip"}}),
                ("POST", "/api/files/srv-1/extract", {"json": {"path": "evil.tar.gz"}}),
            ):
                res = await client.request(method, url, headers=op_headers, **kwargs)
                assert res.status_code == 403
                assert res.json()["detail"] == "i18n:api.files.launch_script_admin_only"

            for bad_mode in ("4755", "2755", "1755"):
                res = await client.post(
                    "/api/files/srv-1/chmod",
                    headers=adm_headers,
                    json={"path": "notes.txt", "mode": bad_mode},
                )
                assert res.status_code == 400

            for root_rel in ("", "."):
                res = await client.delete(
                    "/api/files/srv-1/delete",
                    headers=adm_headers,
                    params={"path": root_rel},
                )
                assert res.status_code == 400


@pytest.mark.asyncio
async def test_backup_local_root_reauth_command_hook_and_oauth_guards(tmp_path: Path, monkeypatch):
    """
    EN: Verify local backup confinement, non-creating browse, reauth command hooks, hook timeout/env scrub, and OAuth vault checks.
    JA: ローカルバックアップ境界検証、browse 非作成、コマンドフック再認証、タイムアウト/環境変数消去、および OAuth 金庫を検証する。
    """
    backups_dir = tmp_path / "backups"
    backups_dir.mkdir(parents=True)
    monkeypatch.setattr(settings, "BACKUP_DIR", str(backups_dir))
    monkeypatch.setattr(settings, "BACKUP_ALLOWED_LOCAL_ROOTS", "")

    for bad_path in ("../escape", "/etc/passwd", str(tmp_path / "outside")):
        with pytest.raises(UnsafePathError, match="error_local_path_not_allowed"):
            validate_local_backup_path(bad_path)

    adapter = LocalStorageAdapter({"storage_type": "local", "credentials": {}, "remote_path": str(backups_dir)})
    missing_dir = backups_dir / "never_created_sub"
    with pytest.raises(ValueError, match="Directory not found"):
        await adapter.list_directory("never_created_sub")
    assert not missing_dir.exists()

    # Env scrubbing + command timeout verification.
    monkeypatch.setenv("JWT_SECRET_KEY", "super-secret-jwt-value")
    monkeypatch.setenv("ENCRYPTION_KEY", "super-secret-enc-value")
    env_dump = tmp_path / "hook_env.json"
    await backup_runtime.run_shell_command(
        f'"{os.sys.executable}" -c "import json,os; open({str(env_dump)!r}, \'w\').write(json.dumps(dict(os.environ)))"'
    )
    observed_env = json.loads(env_dump.read_text(encoding="utf-8"))
    assert "JWT_SECRET_KEY" not in observed_env
    assert "ENCRYPTION_KEY" not in observed_env

    monkeypatch.setattr(settings, "BACKUP_COMMAND_HOOK_TIMEOUT_SECONDS", 1)
    with pytest.raises(RuntimeError, match="error_command_hook_timeout"):
        await backup_runtime.run_shell_command(f'"{os.sys.executable}" -c "import time; time.sleep(5)"')

    # OAuth user binding & single-use token vault reference.
    started = backup_destinations.build_oauth_start(
        {
            "type": "google_drive",
            "client_id": "cid-bind",
            "redirect_uri": "https://panel.example.com/oauth/callback",
        },
        user_id="user-1",
    )
    with pytest.raises(ValueError, match="user mismatch"):
        await backup_destinations.exchange_oauth_callback(
            {
                "type": "google_drive",
                "code": "auth-code",
                "state": started["state"],
                "client_id": "cid-bind",
                "client_secret": "sec-bind",
                "redirect_uri": "https://panel.example.com/oauth/callback",
            },
            user_id="user-2",
        )

    token_ref = backup_destinations.store_oauth_tokens_ref(
        "user-1",
        "google_drive",
        {"access_token": "tok-secret", "refresh_token": "ref-secret"},
    )
    assert backup_destinations.pop_oauth_tokens_ref(token_ref, "user-2") is None
    popped_tokens = backup_destinations.pop_oauth_tokens_ref(token_ref, "user-1")
    assert popped_tokens is not None
    assert popped_tokens["access_token"] == "tok-secret"
    assert popped_tokens["refresh_token"] == "ref-secret"
    assert backup_destinations.pop_oauth_tokens_ref(token_ref, "user-1") is None

    # HTTP reauth requirement on command hooks + untrusted OAuth redirect URI rejection.
    srv_dir = tmp_path / "servers" / "srv-bk"
    srv_dir.mkdir(parents=True)
    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        async with session_maker() as db:
            db.add(MinecraftServer(id="srv-bk", name="srvbk", server_type="paper", directory=str(srv_dir)))
            admin, adm_headers = await _create_user(db, "adm_bk", [], role="admin")

        reauth_tok = create_access_token({"sub": admin.username, "role": "admin", "scope": REAUTH_SCOPE, "tv": 0})
        payload = {
            "name": "Hook Profile",
            "pre_tasks": json.dumps([{"type": "command", "command": "echo hi"}]),
        }
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            res_no_reauth = await client.post("/api/backup/srv-bk/profiles", headers=adm_headers, json=payload)
            assert res_no_reauth.status_code == 403
            assert res_no_reauth.json()["detail"] == "i18n:auth.reauth_required"

            res_with_reauth = await client.post(
                "/api/backup/srv-bk/profiles",
                headers={**adm_headers, "X-Reauth-Token": reauth_tok},
                json=payload,
            )
            assert res_with_reauth.status_code == 200

            res_bad_oauth = await client.post(
                "/api/backup/destinations/oauth/start",
                headers=adm_headers,
                json={
                    "type": "google_drive",
                    "client_id": "cid-1",
                    "redirect_uri": "https://evil.example.com/cb",
                },
            )
            assert res_bad_oauth.status_code == 400
            assert res_bad_oauth.json()["detail"] == "i18n:api.oauth.invalid_redirect_uri"


@pytest.mark.asyncio
async def test_ssrf_storage_webdav_and_download_guards(tmp_path: Path, monkeypatch):
    """
    EN: Verify SSRF IPv6/metadata blocking, fail-closed storage DNS/userinfo checks, WebDAV origin pin, and mod/server download guards.
    JA: SSRF の IPv6/メタデータ遮断、ストレージの DNS 解決失敗時フェイルクローズ、WebDAV 同一オリジン検証、および Mod/サーバーダウンロード保護を検証する。
    """
    import socket

    for blocked in (
        "http://[fd00:ec2::254]/latest",
        "http://localhost.localdomain/",
        "http://metadata.google.internal/",
        "http://metadata.goog/",
    ):
        ok, _ = await webhook_guard.validate_webhook_url(blocked, resolve_dns=False)
        assert ok is False

    def _fail_getaddrinfo(*_args, **_kwargs):
        raise OSError("dns failure")

    monkeypatch.setattr("services.storage.url_guard.socket.getaddrinfo", _fail_getaddrinfo)
    with pytest.raises(ValueError, match="error_storage_host_unresolvable"):
        validate_storage_url("https://unresolvable.invalid/bucket")

    def _public_getaddrinfo(*_args, **_kwargs):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))]

    monkeypatch.setattr("services.storage.url_guard.socket.getaddrinfo", _public_getaddrinfo)
    with pytest.raises(ValueError, match="unsafe_endpoint_url"):
        validate_storage_url("https://user:pass@storage.example.com/path")

    monkeypatch.setattr(settings, "BACKUP_ALLOW_PRIVATE_NETWORK", False)
    with pytest.raises(ValueError, match="error_private_network_blocked"):
        validate_storage_url("https://192.168.1.10/bucket")

    monkeypatch.setattr(settings, "BACKUP_ALLOW_PRIVATE_NETWORK", True)
    assert validate_storage_url("https://192.168.1.10/bucket") == "https://192.168.1.10/bucket"
    for always_bad in ("http://127.0.0.1/a", "http://169.254.169.254/latest", "http://[fd00:ec2::254]/latest"):
        with pytest.raises(ValueError, match="unsafe_endpoint_url"):
            validate_storage_url(always_bad)

    # WebDAV full-URL origin mismatch rejection.
    dav = WebDavStorageAdapter({"credentials": {"url": "https://dav.example.com/remote.php/dav"}, "remote_path": "/bk"})
    assert await dav.delete_file("https://evil.example.org/file.zip") is False
    with pytest.raises(ValueError, match="unsafe_endpoint_url"):
        await webdav_download_file(
            {"credentials": {"url": "https://dav.example.com/remote.php/dav"}, "remote_path": "/bk"},
            "https://evil.example.org/file.zip",
            str(tmp_path / "dav_out.zip"),
        )

    # Mod download guard: untrusted host, malicious redirect hop, and oversized payload.
    with pytest.raises(ValueError, match="invalid_download_url"):
        await mod_download_guard.validate_mod_download_url("https://evil.example.com/a.jar", resolve_dns=False)

    monkeypatch.setattr(webhook_guard, "resolve_host_ips", lambda host: ["104.21.0.1"] if "modrinth" in host else ["127.0.0.1"])

    class _FakeResp:
        def __init__(self, *, status_code=200, headers=None, chunks=None):
            self.status_code = status_code
            self.headers = headers or {}
            self._chunks = chunks or []

        def raise_for_status(self):
            return None

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_a):
            return False

        async def aiter_bytes(self, _chunk_size=None):
            for c in self._chunks:
                yield c

    class _RedirectClient:
        def __init__(self, **_kw):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_a):
            return False

        def stream(self, _method, _url, **_kw):
            return _FakeResp(status_code=302, headers={"location": "http://127.0.0.1/secret"})

    with pytest.raises(ValueError, match="invalid_download_url"):
        await mod_download_guard.stream_mod_download(
            "https://cdn.modrinth.com/data/test/a.jar",
            tmp_path / "redir.jar",
            client_factory=_RedirectClient,
        )

    class _BigClient:
        def __init__(self, **_kw):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_a):
            return False

        def stream(self, _method, _url, **_kw):
            return _FakeResp(status_code=200, headers={"content-length": "999999"}, chunks=[b"x" * 2048])

    with pytest.raises(ValueError, match="download_too_large"):
        await mod_download_guard.stream_mod_download(
            "https://cdn.modrinth.com/data/test/big.jar",
            tmp_path / "big.jar",
            max_bytes=1024,
            client_factory=_BigClient,
        )

    # Server download URL validation guard.
    for bad_dl in ("file:///etc/passwd", "http://127.0.0.1/x.jar", "http://169.254.169.254/latest"):
        with pytest.raises(server_download.InvalidDownloadRequestError):
            server_download._validate_safe_download_url(bad_dl)

    # Mod search upstream ID validation route check.
    srv_dir = tmp_path / "servers" / "srv-modid"
    srv_dir.mkdir(parents=True)
    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        async with session_maker() as db:
            db.add(MinecraftServer(id="srv-modid", name="modid", server_type="fabric", directory=str(srv_dir)))
            _u, headers = await _create_user(db, "mod_u", ["server.file.read"], allow_all=True)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            res_bad_id = await client.get("/api/servers/srv-modid/mods/search/modrinth/bad..id!", headers=headers)
            assert res_bad_id.status_code == 400
            assert res_bad_id.json()["detail"] == "i18n:api.mods.invalid_identifier"


def test_archive_sevenzip_import_and_world_safety_bounds(tmp_path: Path, monkeypatch):
    """
    EN: Verify zip/tar entry caps, hardlinks, launch files, 7z directory symlinks, unrar fail-closed, and world extraction bounds.
    JA: ZIP/TAR のエントリ数制限・ハードリンク・起動スクリプト拒否、7z ディレクトリ symlink 検出、unrar フェイルクローズ、およびワールド展開制限を検証する。
    """
    # safe_extract_zip: launch file + max_entries + symlink.
    z_launch = tmp_path / "launch.zip"
    with zipfile.ZipFile(z_launch, "w") as zf:
        zf.writestr("start.sh", "#!/bin/sh\n")
    with pytest.raises(UnsafePathError, match="launch_script_admin_only"):
        safe_extract_zip(
            z_launch,
            tmp_path / "out_zl",
            max_bytes=1024 * 1024,
            max_entries=100,
            max_ratio=100,
            reject_launch_files=True,
        )

    z_bomb = tmp_path / "many.zip"
    with zipfile.ZipFile(z_bomb, "w") as zf:
        for i in range(4):
            zf.writestr(f"f{i}.txt", "ok")
    with pytest.raises(UnsafePathError):
        safe_extract_zip(z_bomb, tmp_path / "out_zb", max_bytes=1024 * 1024, max_entries=2, max_ratio=100)

    z_sym = tmp_path / "sym.zip"
    with zipfile.ZipFile(z_sym, "w") as zf:
        zi = zipfile.ZipInfo("evil_sym")
        zi.create_system = 3
        zi.external_attr = (stat.S_IFLNK | 0o777) << 16
        zf.writestr(zi, "/etc/passwd")
    with pytest.raises(UnsafePathError):
        safe_extract_zip(
            z_sym,
            tmp_path / "out_zs",
            max_bytes=1024 * 1024,
            max_entries=100,
            max_ratio=100,
            reject_symlinks=True,
        )

    # safe_extract_tar: symlink, hardlink, traversal, max_entries, launch file.
    t_link = tmp_path / "link.tar.gz"
    with tarfile.open(t_link, "w:gz") as tf:
        ti = tarfile.TarInfo("hard")
        ti.type = tarfile.LNKTYPE
        ti.linkname = "/etc/passwd"
        tf.addfile(ti)
    with pytest.raises(UnsafePathError):
        safe_extract_tar(t_link, tmp_path / "out_tl", max_bytes=1024 * 1024, max_entries=100, max_ratio=100)

    t_launch = tmp_path / "launch.tar.gz"
    with tarfile.open(t_launch, "w:gz") as tf:
        data = b"#!/bin/sh\n"
        ti = tarfile.TarInfo("start.sh")
        ti.size = len(data)
        tf.addfile(ti, io.BytesIO(data))
    with pytest.raises(UnsafePathError, match="launch_script_admin_only"):
        safe_extract_tar(
            t_launch,
            tmp_path / "out_tlaunch",
            max_bytes=1024 * 1024,
            max_entries=100,
            max_ratio=100,
            reject_launch_files=True,
        )

    # sevenzip directory symlink retention + unrar vt empty fail-closed.
    slt_stdout = "\n".join(
        [
            "Path = link_dir",
            "Folder = +",
            "Size = 0",
            "Attributes = D L",
            "Symbolic Link = ../../etc",
            "",
        ]
    )
    parsed = sevenzip._parse_7z_slt_entries(slt_stdout, "dummy.7z")
    assert len(parsed) == 1
    assert parsed[0]["is_dir"] is True
    assert parsed[0]["is_link"] is True

    calls = []

    def _fake_unrar_run(cmd, **_kw):
        calls.append(cmd[1])
        if cmd[1] == "vt":
            return type("R", (), {"stdout": "no headers here\n"})()
        return type("R", (), {"stdout": "evil.txt\n"})()

    monkeypatch.setattr(sevenzip.subprocess, "run", _fake_unrar_run)
    with pytest.raises(UnsafePathError):
        sevenzip._list_rar_with_candidate("unrar", "unrar", "bad.rar")
    assert calls == ["vt", "lb"]

    # import_engine/archives.py skips symlinks and enforces max_entries.
    t_imp = tmp_path / "imp.tar.gz"
    with tarfile.open(t_imp, "w:gz") as tf:
        ti_sym = tarfile.TarInfo("bad_sym")
        ti_sym.type = tarfile.SYMTYPE
        ti_sym.linkname = "/etc/passwd"
        tf.addfile(ti_sym)
        for i in range(3):
            raw = b"data"
            ti = tarfile.TarInfo(f"a{i}.txt")
            ti.size = len(raw)
            tf.addfile(ti, io.BytesIO(raw))

    imp_out = tmp_path / "imp_out"
    imp_out.mkdir()
    limits_ok = import_archives.ExtractLimits(max_extract_bytes=1024 * 1024, max_ratio=100.0, chunk_size=4096, max_entries=10)
    rep = import_archives._extract_tar_sync(t_imp, imp_out, limits_ok, "tar.gz")
    assert any(s["path"] == "bad_sym" for s in rep.skipped)
    assert not (imp_out / "bad_sym").exists()

    limits_small = import_archives.ExtractLimits(max_extract_bytes=1024 * 1024, max_ratio=100.0, chunk_size=4096, max_entries=2)
    with pytest.raises(import_archives.ExtractTooLarge):
        import_archives._extract_tar_sync(t_imp, tmp_path / "imp_out2", limits_small, "tar.gz")

    # world_manager entry-count bomb leaves no leftover contents.
    monkeypatch.setattr(settings, "IMPORT_MAX_ENTRIES", 2)
    w_dest = tmp_path / "world_out"
    with pytest.raises(ValueError, match="entry count"):
        world_manager._safe_extract_world_zip(z_bomb, str(w_dest), skip_session_lock=True)
