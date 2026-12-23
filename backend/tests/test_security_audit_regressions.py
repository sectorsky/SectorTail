# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Security regression tests covering path safety, SSRF guards, archive extraction,
    RBAC/delegation checks, session revocation, OAuth state validation, and deploy script hardening.
JA: パス安全性、SSRF ガード、アーカイブ展開検証、RBAC/委任制御、セッション失効、
    OAuth state 検証、およびスクリプト堅牢化を網羅するセキュリティ回帰テスト。
"""

from __future__ import annotations

import io
import json
import os
import stat
import sys
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from core.config import settings
from core.crypto import encrypt_str
from core.security import create_access_token, get_current_user, hash_password
from fastapi import HTTPException
from main import app
from models import (
    BackupProfile,
    DiscordCredentialSet,
    MinecraftServer,
    Permission,
    User,
    UserPermissionGrant,
    UserSession,
)
from sqlalchemy import select

# ===========================================================================
# 1. Path safety & archive member checks
# ===========================================================================


def test_resolve_within_raises_unsafe_path_error(tmp_path: Path):
    """
    EN: Ensure `resolve_within` raises `UnsafePathError` (subclassing `ValueError`) on traversal and symlink escapes.
    JA: `resolve_within` がディレクトリトラバーサルとシンボリックリンク脱出で `UnsafePathError` (`ValueError` 継承) を送出することを検証する。
    """
    from services.path_safety import UnsafePathError, resolve_within

    root = tmp_path / "root"
    root.mkdir()
    outside = tmp_path / "outside.txt"
    outside.write_text("secret", encoding="utf-8")

    with pytest.raises(UnsafePathError):
        resolve_within(root, "../outside.txt")
    with pytest.raises(ValueError):
        resolve_within(root, "/etc/passwd")
    with pytest.raises((UnsafePathError, ValueError)):
        resolve_within(root, "sub\x00file.txt")

    link_path = root / "link.txt"
    try:
        os.symlink(outside, link_path)
    except OSError:
        pytest.skip("Symlinks not supported in this environment")
    with pytest.raises(UnsafePathError):
        resolve_within(root, "link.txt")

    valid = resolve_within(root, "nested/world/level.dat")
    assert str(valid).startswith(str(root.resolve()))


def test_validate_archive_members_rejects_traversal(tmp_path: Path):
    """
    EN: Verify `validate_archive_members` rejects traversal, absolute paths, and drive letters.
    JA: `validate_archive_members` がトラバーサル、絶対パス、ドライブレターを拒否することを検証する。
    """
    from services.path_safety import UnsafePathError, validate_archive_members

    dest = tmp_path / "dest"
    dest.mkdir()

    for bad in ("../evil.txt", "/etc/shadow", "C:\\Windows\\system.ini", "sub/../../escape"):
        with pytest.raises(UnsafePathError):
            validate_archive_members(dest, [bad])

    validate_archive_members(dest, ["world/level.dat", "plugins/config.yml"])


# ===========================================================================
# 2. Webhook SSRF guard (IPv6 mapped, NAT64, CGNAT, 6to4, Teredo)
# ===========================================================================


@pytest.mark.asyncio
async def test_webhook_guard_blocks_encapsulated_and_private_ips():
    """
    EN: Verify webhook SSRF validation blocks IPv4-mapped IPv6, NAT64, CGNAT, and non-HTTP schemes.
    JA: Webhook SSRF ガードが IPv4 射影 IPv6・NAT64・CGNAT・非 HTTP スキームを確実に拒否することを検証する。
    """
    from services import webhook_guard

    blocked = (
        "http://127.0.0.1/hook",
        "http://100.64.0.1/hook",
        "http://[::ffff:127.0.0.1]/hook",
        "http://[::ffff:10.0.0.1]/hook",
        "http://[::ffff:169.254.169.254]/latest/meta-data",
        "http://[64:ff9b::127.0.0.1]/hook",
        "http://[64:ff9b::192.168.1.1]/hook",
        "http://[2002:0a00:0001::1]/hook",
        "file:///etc/passwd",
        "ftp://8.8.8.8/file",
    )
    for url in blocked:
        ok, _ = await webhook_guard.validate_webhook_url(url, resolve_dns=False)
        assert not ok, f"Expected SSRF guard to block {url}"

    ok_pub, _ = await webhook_guard.validate_webhook_url("https://8.8.8.8/hook", resolve_dns=False)
    assert ok_pub


# ===========================================================================
# 3. World manager, server.properties, FTP, SevenZip, playerdata & asset routes
# ===========================================================================


def test_world_manager_rejects_traversal_level_name_and_skips_unsafe_zip(tmp_path: Path, monkeypatch):
    """
    EN: Ensure malicious `level-name` raises `ValueError` and `import_world_archive` skips zip-slip & symlink entries.
    JA: 不正な `level-name` で `ValueError` が送出され、`import_world_archive` が zip-slip と symlink をスキップすることを検証する。
    """
    from services import world_manager

    srv_dir = tmp_path / "srv1"
    srv_dir.mkdir()
    (srv_dir / "server.properties").write_text("level-name=../escape\n", encoding="utf-8")
    srv = SimpleNamespace(id="srv1", server_type="vanilla", directory=str(srv_dir), status="stopped")

    with pytest.raises(ValueError):
        world_manager.get_world_info(srv)

    (srv_dir / "server.properties").write_text("level-name=world\n", encoding="utf-8")
    monkeypatch.setattr(settings, "BACKUP_DIR", str(tmp_path / "backups"))

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("level.dat", b"ok-level")
        zf.writestr("../../outside.txt", b"pwn")
        link_info = zipfile.ZipInfo("sym_escape")
        link_info.create_system = 3
        link_info.external_attr = (stat.S_IFLNK | 0o777) << 16
        zf.writestr(link_info, "/etc/passwd")

    result = world_manager.import_world_archive(srv, buf.getvalue())
    assert result["level_name"] == "world"
    assert (srv_dir / "world" / "level.dat").is_file()
    assert not (tmp_path / "outside.txt").exists()
    assert not (srv_dir / "world" / "sym_escape").exists()


def test_sanitize_prop_line_and_ftp_arg_reject_control_chars():
    """
    EN: Confirm `_sanitize_prop_line` strips CR/LF/NUL and `_ensure_safe_ftp_arg` rejects FTP CRLF injection.
    JA: `_sanitize_prop_line` の改行・NUL 除去および `_ensure_safe_ftp_arg` の CRLF 拒否を検証する。
    """
    from services.server_properties import _sanitize_prop_line
    from services.storage.remote import _ensure_safe_ftp_arg

    sanitized = _sanitize_prop_line("Hello\nrcon.port=9999\r\n\x00World")
    assert "\n" not in sanitized
    assert "\r" not in sanitized
    assert "\x00" not in sanitized

    for bad in ("dir\r\nDELE /important", "file\n", "path\x00.zip"):
        with pytest.raises(ValueError):
            _ensure_safe_ftp_arg(bad, "path")
    assert _ensure_safe_ftp_arg("/backups/world.zip") == "/backups/world.zip"


def test_player_history_skips_unsafe_playerdata_paths(tmp_path: Path):
    """
    EN: Verify `_list_all_playerdata_files` skips traversal `level-name` entries safely.
    JA: `_list_all_playerdata_files` がトラバーサルを含む `level-name` を安全に無視することを検証する。
    """
    from services.player_history import _list_all_playerdata_files

    srv_dir = tmp_path / "srv"
    srv_dir.mkdir()
    outside_pd = tmp_path / "playerdata"
    outside_pd.mkdir()
    (outside_pd / "00000000-0000-0000-0000-000000000001.dat").write_bytes(b"nbt")
    (srv_dir / "server.properties").write_text("level-name=..\n", encoding="utf-8")

    found = _list_all_playerdata_files(str(srv_dir))
    assert found == []


def test_sevenzip_extract_blocks_symlinks_and_option_injection(tmp_path: Path, monkeypatch):
    """
    EN: Ensure `sevenzip.extract` raises `UnsafePathError` for symlink members and flag/listfile target injection.
    JA: `sevenzip.extract` がシンボリックリンクエントリや先頭 `-`/`@` ターゲット注入に対し `UnsafePathError` を送出することを検証する。
    """
    from services import sevenzip
    from services.path_safety import UnsafePathError

    dest = tmp_path / "extract_dest"
    dest.mkdir()
    archive = tmp_path / "dummy.7z"
    archive.write_bytes(b"7z")

    monkeypatch.setattr(
        sevenzip,
        "list_entries",
        lambda _p: [{"name": "evil_link", "size": 0, "is_dir": False, "is_link": True}],
    )
    with pytest.raises(UnsafePathError):
        sevenzip.extract(str(archive), str(dest))

    monkeypatch.setattr(
        sevenzip,
        "list_entries",
        lambda _p: [{"name": "-tzip", "size": 10, "is_dir": False, "is_link": False}],
    )
    with pytest.raises(UnsafePathError):
        sevenzip.extract(str(archive), str(dest), targets=["-o/tmp/pwn"])
    with pytest.raises(UnsafePathError):
        sevenzip.extract(str(archive), str(dest), targets=["@/etc/passwd"])


@pytest.mark.asyncio
async def test_item_asset_and_icon_routes_reject_invalid_tokens(async_client, db_session, tmp_path: Path):
    """
    EN: Verify item asset model and item icon routes reject invalid traversal-like namespace/item tokens with 400.
    JA: アイテムモデルおよびアイコン配信エンドポイントが不正トークンを 400 で拒否することを検証する。
    """
    srv_dir = tmp_path / "srv_assets"
    srv_dir.mkdir()
    srv = MinecraftServer(
        id="srv-assets-1",
        name="srv-assets",
        server_type="vanilla",
        directory=str(srv_dir),
    )
    db_session.add(srv)
    await db_session.commit()

    r1 = await async_client.get("/api/assets/models/srv-assets-1/bad..ns/diamond_sword")
    assert r1.status_code == 400

    r2 = await async_client.get("/api/assets/models/srv-assets-1/minecraft/bad..item")
    assert r2.status_code == 400

    r3 = await async_client.get("/api/servers/srv-assets-1/item-icon/bad..ns/diamond_sword")
    assert r3.status_code == 400

    r4 = await async_client.get("/api/servers/srv-assets-1/item-icon/minecraft/bad..item")
    assert r4.status_code == 400


# ===========================================================================
# 4. Deploy & env scripts hardening
# ===========================================================================


def test_rollback_update_snapshot_and_protected_guards(tmp_path: Path):
    """
    EN: Verify `rollback_update` rejects traversal/symlink snapshot IDs and shields protected user data during archive restore.
    JA: `rollback_update` が不正スナップショット ID やシンボリックリンクを拒否し、リストア時にユーザーデータを保護することを検証する。
    """
    scripts_dir = Path(__file__).resolve().parents[2] / "scripts"
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))
    import rollback_update

    backups_root = tmp_path / "backups"
    backups_root.mkdir()
    valid_snap = backups_root / "snap_2026"
    valid_snap.mkdir()
    outside = tmp_path / "outside_dir"
    outside.mkdir()

    assert rollback_update._safe_snapshot_dir(backups_root, "../outside_dir") is None
    assert rollback_update._safe_snapshot_dir(backups_root, "..") is None
    assert rollback_update._safe_snapshot_dir(backups_root, ".") is None
    assert rollback_update._safe_snapshot_dir(backups_root, "a/b") is None
    assert rollback_update._safe_snapshot_dir(backups_root, "a\\b") is None
    assert rollback_update._safe_snapshot_dir(backups_root, "snap_2026") == valid_snap.resolve()

    sym_snap = backups_root / "sym_snap"
    try:
        os.symlink(outside, sym_snap)
    except OSError:
        sym_snap = None
    if sym_snap is not None:
        assert rollback_update._safe_snapshot_dir(backups_root, "sym_snap") is None

    for prot in (
        ".env",
        "servers/s1/world/level.dat",
        "backups/b1.zip",
        "data/java/jdk-21/bin/java",
        "java_runtimes/j21",
        ".venv/bin/python",
        "frontend/node_modules/next/package.json",
    ):
        assert rollback_update._is_protected(prot) is True
    assert rollback_update._is_protected("backend/main.py") is False

    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / ".env").write_text("SECRET_KEY=keep-me\n", encoding="utf-8")
    (proj / "backend").mkdir()
    (proj / "backend" / "main.py").write_text("# current\n", encoding="utf-8")

    code_zip = tmp_path / "app_code.zip"
    with zipfile.ZipFile(code_zip, "w") as zf:
        zf.writestr(".env", "SECRET_KEY=overwritten\n")
        zf.writestr("servers/s1/pwn.txt", "bad\n")
        zf.writestr("backend/main.py", "# restored\n")

    copied, _removed = rollback_update._restore_code_archive(proj, code_zip)
    assert copied == 1
    assert (proj / ".env").read_text(encoding="utf-8") == "SECRET_KEY=keep-me\n"
    assert not (proj / "servers" / "s1" / "pwn.txt").exists()
    assert (proj / "backend" / "main.py").read_text(encoding="utf-8") == "# restored\n"


def test_init_env_creates_restrictive_permissions(tmp_path: Path, monkeypatch):
    """
    EN: Confirm `init_env.ensure_env_file` writes `.env` with `0o600` file permissions on POSIX.
    JA: `init_env.ensure_env_file` が POSIX 環境で `.env` を `0o600` 権限で作成することを検証する。
    """
    scripts_dir = Path(__file__).resolve().parents[2] / "scripts"
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))
    import init_env

    env_example = tmp_path / ".env.example"
    env_example.write_text("SECRET_KEY=change-this-in-production\n", encoding="utf-8")
    env_target = tmp_path / ".env"

    monkeypatch.setattr(init_env, "ENV_EXAMPLE_FILE", env_example)
    monkeypatch.setattr(init_env, "ENV_FILE", env_target)

    created = init_env.ensure_env_file(quiet=True)
    assert created is True
    assert env_target.is_file()
    if os.name == "posix":
        mode = stat.S_IMODE(env_target.stat().st_mode)
        assert mode == 0o600


# ===========================================================================
# 5. OAuth state & redirect_uri enforcement
# ===========================================================================


@pytest.mark.asyncio
async def test_backup_destination_oauth_enforces_state_and_redirect_uri(db_session, monkeypatch):
    """
    EN: Ensure `exchange_oauth_callback` enforces single-use valid `state`, provider `type`, and exact `redirect_uri`.
    JA: `exchange_oauth_callback` がワンタイム `state`、プロバイダ `type`、および `redirect_uri` の厳密一致を検証することを確かめる。
    """
    from services import backup_destinations, oauth_client_store

    async def _fake_get_secret(_db, _stype, _cid):
        return "test-client-secret"

    monkeypatch.setattr(oauth_client_store, "get_secret", _fake_get_secret)

    class _FakeResp:
        status_code = 200
        is_success = True

        @staticmethod
        def json():
            return {"access_token": "tok", "refresh_token": "ref", "expires_in": 3600}

    class _FakeClient:
        def __init__(self, **_kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return False

        async def post(self, *_args, **_kwargs):
            return _FakeResp()

    monkeypatch.setattr("services.backup_destinations.httpx.AsyncClient", _FakeClient)

    started = backup_destinations.build_oauth_start(
        {
            "type": "google_drive",
            "client_id": "cid-1",
            "redirect_uri": "https://panel.example.com/oauth/callback",
        }
    )
    state = started["state"]

    with pytest.raises(ValueError, match="redirect_uri mismatch"):
        backup_destinations._OAUTH_STATES[state] = {
            "type": "google_drive",
            "created_at": backup_destinations.time.time(),
            "redirect_uri": "https://panel.example.com/oauth/callback",
        }
        await backup_destinations.exchange_oauth_callback(
            {
                "type": "google_drive",
                "code": "auth-code",
                "state": state,
                "client_id": "cid-1",
                "redirect_uri": "https://evil.example.com/steal",
            },
            db=db_session,
        )

    backup_destinations._OAUTH_STATES[state] = {
        "type": "google_drive",
        "created_at": backup_destinations.time.time(),
        "redirect_uri": "https://panel.example.com/oauth/callback",
    }
    res = await backup_destinations.exchange_oauth_callback(
        {
            "type": "google_drive",
            "code": "auth-code",
            "state": state,
            "client_id": "cid-1",
            "redirect_uri": "https://panel.example.com/oauth/callback",
        },
        db=db_session,
    )
    assert res["access_token"] == "tok"

    # Reusing the same state must fail after single-use consumption.
    with pytest.raises(ValueError, match="invalid or expired state"):
        await backup_destinations.exchange_oauth_callback(
            {
                "type": "google_drive",
                "code": "auth-code",
                "state": state,
                "client_id": "cid-1",
                "redirect_uri": "https://panel.example.com/oauth/callback",
            },
            db=db_session,
        )


# ===========================================================================
# 6. Auth MFA bootstrap/dismiss, backup hooks/upload, server creation & tasks IDOR
# ===========================================================================


@pytest.mark.asyncio
async def test_mfa_bootstrap_and_dismiss_block_bypass(async_client, db_session):
    """
    EN: Verify `mfa_bootstrap` blocks already-enrolled users and `mfa_dismiss` blocks non-optional policies.
    JA: 既に MFA 有効なユーザーの `mfa_bootstrap` および必須ポリシー下での `mfa_dismiss` が 400 で拒否されることを検証する。
    """
    from services import mfa_service

    user_req = User(
        username="mfa_req_user",
        hashed_password=hash_password("Passw0rd!123"),
        role="user",
        is_active=True,
        mfa_enabled=False,
        mfa_policy="required",
    )
    user_enrolled = User(
        username="mfa_enrolled_user",
        hashed_password=hash_password("Passw0rd!123"),
        role="user",
        is_active=True,
        mfa_enabled=True,
        mfa_policy="optional",
    )
    db_session.add_all([user_req, user_enrolled])
    await db_session.commit()

    tok_req = create_access_token({"sub": user_req.username, "scope": mfa_service.MFA_PENDING_SCOPE})
    tok_enrolled = create_access_token({"sub": user_enrolled.username, "scope": mfa_service.MFA_PENDING_SCOPE})

    r_boot = await async_client.post("/api/auth/mfa/bootstrap", json={"token": tok_enrolled})
    assert r_boot.status_code == 400

    r_dismiss_req = await async_client.post("/api/auth/mfa/dismiss", json={"token": tok_req})
    assert r_dismiss_req.status_code == 400

    r_dismiss_enrolled = await async_client.post("/api/auth/mfa/dismiss", json={"token": tok_enrolled})
    assert r_dismiss_enrolled.status_code == 400


def test_backup_command_hook_blocked_for_non_admin_and_upload_filename_validated():
    """
    EN: Confirm `_enforce_admin_command_tasks` blocks non-admin shell command hooks (403) and `_safe_upload_filename` rejects traversal/control names (400).
    JA: 非管理者の command フック設定が 403 で拒否され、不正アップロードファイル名が 400 で拒否されることを検証する。
    """
    from routers.backup import _enforce_admin_command_tasks, _safe_upload_filename

    non_admin = SimpleNamespace(id="u1", role="user")
    with pytest.raises(HTTPException) as exc_cmd:
        _enforce_admin_command_tasks(
            non_admin,
            {"pre_tasks": json.dumps([{"type": "command", "command": "whoami"}])},
        )
    assert exc_cmd.value.status_code == 403

    admin = SimpleNamespace(id="a1", role="admin")
    _enforce_admin_command_tasks(admin, {"pre_tasks": json.dumps([{"type": "command", "command": "say hi"}])})

    for bad in ("", ".", "..", "bad\nname.zip", "bad\rname.zip", "bad\x00.zip"):
        with pytest.raises(HTTPException) as exc_fn:
            _safe_upload_filename(bad)
        assert exc_fn.value.status_code == 400

    assert _safe_upload_filename("../../nested/world.zip") == "world.zip"


@pytest.mark.asyncio
async def test_backup_upload_and_destination_upload_reject_invalid_filenames(async_client, db_session, tmp_path: Path):
    """
    EN: Verify HTTP backup upload endpoints return 400 for unsafe filenames such as `..`.
    JA: バックアップアップロード API が `..` などの不正ファイル名を 400 で拒否することを検証する。
    """
    srv_dir = tmp_path / "srv_bak"
    srv_dir.mkdir()
    srv = MinecraftServer(
        id="srv-bak-1",
        name="srv-bak",
        server_type="vanilla",
        directory=str(srv_dir),
    )
    prof = BackupProfile(
        id="prof-1",
        server_id="srv-bak-1",
        name="Daily",
        storage_targets=json.dumps([{"id": "t1", "type": "local", "path": str(tmp_path / "dst")}]),
    )
    db_session.add_all([srv, prof])
    await db_session.commit()

    r_up = await async_client.post(
        "/api/backup/srv-bak-1/upload",
        files={"file": ("..", b"abc", "application/zip")},
    )
    assert r_up.status_code == 400

    r_dst = await async_client.post(
        "/api/backup/srv-bak-1/profiles/prof-1/destinations/t1/upload",
        files={"file": ("..", b"abc", "application/zip")},
    )
    assert r_dst.status_code == 400


@pytest.mark.asyncio
async def test_create_server_rejects_path_traversal_names(async_client):
    """
    EN: Ensure `POST /api/servers` rejects directory traversal, slash, and NUL server names with 400.
    JA: `POST /api/servers` がトラバーサル・スラッシュ・NUL を含むサーバー名を 400 で拒否することを検証する。
    """
    for bad_name in ("../escape", "foo/bar", "foo\\bar", "..", "."):
        res = await async_client.post(
            "/api/servers",
            json={"name": bad_name, "server_type": "vanilla"},
        )
        assert res.status_code == 400, f"Expected 400 for server name {bad_name!r}"


@pytest.mark.asyncio
async def test_tasks_list_filters_disallowed_and_update_tasks_for_non_admin(async_client, db_session, monkeypatch):
    """
    EN: Verify `GET /api/tasks` enforces per-server scope filtering and hides `update` tasks from non-admin users.
    JA: `GET /api/tasks` が非管理者に対して許可外サーバーおよび `update` 種別タスクを秘匿することを検証する。
    """
    from services import permission_service as perms
    from services.task_manager import TaskManager

    non_admin = User(
        id="u-task-reader",
        username="task_reader",
        hashed_password=hash_password("Passw0rd!123"),
        role="user",
        is_active=True,
    )
    db_session.add(non_admin)
    await db_session.commit()

    saved_tasks = dict(TaskManager._tasks)
    try:
        TaskManager._tasks.clear()
        TaskManager.create("Allowed Download", "download", server_id="srv-allowed")
        TaskManager.create("Forbidden Download", "download", server_id="srv-secret")
        TaskManager.create("System Self Update", "update", server_id=None)

        async def _allowed_servers(_db, _user):
            return {"srv-allowed"}

        async def _has_perm(_db, _user, _key):
            return True

        monkeypatch.setattr(perms, "allowed_server_ids", _allowed_servers)
        monkeypatch.setattr(perms, "user_has_permission", _has_perm)
        prev_user = app.dependency_overrides.get(get_current_user)
        app.dependency_overrides[get_current_user] = lambda: non_admin
        try:
            res = await async_client.get("/api/tasks")
            assert res.status_code == 200
            labels = [t["label"] for t in res.json()["tasks"]]
            assert labels == ["Allowed Download"]
        finally:
            if prev_user is not None:
                app.dependency_overrides[get_current_user] = prev_user
            else:
                app.dependency_overrides.pop(get_current_user, None)
    finally:
        TaskManager._tasks.clear()
        TaskManager._tasks.update(saved_tasks)


# ===========================================================================
# 7. Users delegation boundaries & session revocation
# ===========================================================================


@pytest.mark.asyncio
async def test_non_admin_user_delegation_blocks_and_grant_delete_revokes_sessions(db_session, monkeypatch):
    """
    EN: Verify non-admin creators cannot mint admin users or reset higher-rank passwords, and grant deletion revokes active sessions.
    JA: 非管理者が admin 作成や上位ユーザーのパスワードリセットを行えず、個別権限削除時に対象セッションが失効されることを検証する。
    """
    from routers.users import admin_reset_password, create_user, delete_user_permission_grant
    from schemas import PasswordChangeAdmin, UserCreate
    from services import delegation_service as deleg

    sub_admin = User(
        id="u-subadmin",
        username="subadmin",
        hashed_password=hash_password("Passw0rd!123"),
        role="user",
        permission_level=20,
        is_active=True,
    )
    target_admin = User(
        id="u-target-admin",
        username="target_admin",
        hashed_password=hash_password("Passw0rd!123"),
        role="admin",
        permission_level=1,
        is_active=True,
    )
    target_low = User(
        id="u-target-low",
        username="target_low",
        hashed_password=hash_password("Passw0rd!123"),
        role="user",
        permission_level=80,
        is_active=True,
    )
    perm = Permission(id="p-srv-read", key="server.read", description="Read server")
    grant = UserPermissionGrant(
        id="g-target-1",
        user_id="u-target-low",
        permission_id="p-srv-read",
        effect="allow",
        server_id=None,
    )
    sess = UserSession(
        id="s-target-1",
        user_id="u-target-low",
        jti="jti-revoke-me",
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
    )
    db_session.add_all([sub_admin, target_admin, target_low, perm, grant, sess])
    await db_session.commit()

    fake_req = SimpleNamespace(client=SimpleNamespace(host="127.0.0.1"))

    with pytest.raises(HTTPException) as exc_create:
        await create_user(
            payload=UserCreate(username="rogue_admin", password="Str0ngPassword!", role="admin"),
            request=fake_req,
            db=db_session,
            current_user=sub_admin,
        )
    assert exc_create.value.status_code == 403

    with pytest.raises(HTTPException) as exc_reset:
        await admin_reset_password(
            user_id=target_admin.id,
            payload=PasswordChangeAdmin(new_password="Str0ngPassword!2"),
            request=fake_req,
            db=db_session,
            current_user=sub_admin,
        )
    assert exc_reset.value.status_code == 403

    async def _allow_target(*_args, **_kwargs):
        return True, ""

    monkeypatch.setattr(deleg, "can_manage_target", _allow_target)
    monkeypatch.setattr(deleg, "validate_permission_grant", _allow_target)

    out = await delete_user_permission_grant(
        user_id=target_low.id,
        grant_id=grant.id,
        request=fake_req,
        db=db_session,
        current_user=sub_admin,
    )
    assert out == {"message": "Deleted"}

    remaining_sess = (
        (await db_session.execute(select(UserSession).where(UserSession.user_id == target_low.id))).scalars().all()
    )
    assert remaining_sess == []


# ===========================================================================
# 8. Discord secret decryption, webhook SSRF & credential IDOR guards
# ===========================================================================


@pytest.mark.asyncio
async def test_discord_secret_decrypt_ssrf_and_idor_guards(async_client, db_session, monkeypatch):
    """
    EN: Verify encrypted Discord secret decryption, SSRF blocking across delivery paths, and credential scope IDOR checks.
    JA: 暗号化 Discord 認証情報の復号、全送信経路の SSRF ブロック、および資格情報スコープ IDOR 検証を確かめる。
    """
    from routers.discord_credentials import _ensure_server_match
    from services import alert_notify, discord_credentials
    from services.automation_engine import task_handler_discord
    from services.discord_service import DiscordService

    secret_plain = "https://discord.com/api/webhooks/123456/abcdef"
    cred_srv_a = DiscordCredentialSet(
        id="cred-srv-a",
        name="webhook-a",
        kind="webhook",
        scope="server",
        server_id="srv-a",
        secret_value=encrypt_str(secret_plain),
        is_enabled=True,
    )
    assert discord_credentials.decrypt_secret(cred_srv_a) == secret_plain
    assert task_handler_discord._decrypt_secret(cred_srv_a) == secret_plain

    with pytest.raises(ValueError, match="invalid_webhook_url"):
        await discord_credentials._validate_webhook_secret_if_needed("webhook", "http://127.0.0.1:8000/hook")

    # Cross-server and global-vs-server IDOR checks.
    with pytest.raises(HTTPException) as exc_idor:
        _ensure_server_match(cred_srv_a, "srv-b")
    assert exc_idor.value.status_code == 403
    with pytest.raises(HTTPException) as exc_scope:
        _ensure_server_match(cred_srv_a, None)
    assert exc_scope.value.status_code == 403

    # Router webhook-test rejects loopback targets cleanly with 400.
    r_test = await async_client.post(
        "/api/discord/srv-a/webhook-test",
        json={"webhook_url": "http://127.0.0.1:9999/hook"},
    )
    assert r_test.status_code == 400

    # DiscordService and alert_notify block SSRF targets without issuing HTTP calls.
    called_urls: list[str] = []

    class _TrapAsyncClient:
        def __init__(self, **_kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return False

        async def post(self, url, **_kwargs):
            called_urls.append(url)
            return SimpleNamespace(status_code=204, text="")

    monkeypatch.setattr("services.discord_service.httpx.AsyncClient", _TrapAsyncClient)
    monkeypatch.setattr("services.alert_notify.httpx.AsyncClient", _TrapAsyncClient)

    svc = DiscordService()
    await svc.send_webhook("http://[::ffff:127.0.0.1]/hook", content="blocked")

    async def _fake_get_secret_setting(_key: str) -> str:
        return "http://100.64.0.10/hook"

    monkeypatch.setattr(alert_notify, "_get_secret_setting", _fake_get_secret_setting)
    res_alert = await alert_notify._send_generic_webhook("Title", "Body", {"event": "test"})
    assert res_alert == "delivery_error"
    assert called_urls == []
