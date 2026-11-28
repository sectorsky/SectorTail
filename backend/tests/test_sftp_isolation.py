# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Regression tests covering SFTP per-server virtual root isolation, symlink realpath containment,
    permission enforcement, cross-server rename/link blocking, and SSH/SFTP MFA recovery fallback.
JA: SFTP のサーバー単位仮想ルート隔離、realpath による symlink 脱出防止、ファイル操作権限検証、
    サーバー横断リネーム/リンク禁止、および SSH/SFTP での MFA リカバリコード認証を検証するテスト。
"""

from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace

import asyncssh
import pytest
from core.security import hash_password
from database import Base
from models import MinecraftServer, Permission, Role, RolePermission, RoleServerScope, User, UserRole
from services import mfa_service
from services import permission_service as perms
from services.sftp_service import SectorTailSFTPServer, SectorTailSSHServer, ServerFileScope, build_sftp_server_scopes
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


class _DummySFTPConn:
    """
    EN: Minimal stub connection object satisfying asyncssh.SFTPServer initialization in unit tests.
    JA: 単体テストで asyncssh.SFTPServer 初期化要件を満たす最小限のダミー接続オブジェクト。
    """

    def get_extra_info(self, *_args, **_kwargs):
        return None


def _setup_server_fs(tmp_path: Path):
    servers_dir = tmp_path / "servers"
    srv_a = servers_dir / "alpha"
    srv_b = servers_dir / "beta"
    outside = tmp_path / "outside_secret"
    srv_a.mkdir(parents=True)
    srv_b.mkdir(parents=True)
    outside.mkdir(parents=True)
    (srv_a / "notes.txt").write_text("alpha-notes", encoding="utf-8")
    (srv_b / "config.yml").write_text("beta-cfg", encoding="utf-8")
    (outside / "host.key").write_text("TOP_SECRET", encoding="utf-8")
    return servers_dir, srv_a, srv_b, outside


@pytest.mark.asyncio
async def test_build_sftp_server_scopes_enforces_roles_and_server_scopes(tmp_path: Path):
    """
    EN: Verify build_sftp_server_scopes returns only authorized servers and resolves read/write/delete flags.
    JA: build_sftp_server_scopes が許可されたサーバーのみを抽出し read/write/delete フラグを解決することを検証する。
    """
    servers_dir, srv_a, srv_b, _ = _setup_server_fs(tmp_path)
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'sftp_scopes.db'}")
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        session_factory = async_sessionmaker(engine, expire_on_commit=False)

        async with session_factory() as db:
            await perms.seed_initial_permissions(db)
            p_map = {p.key: p for p in (await db.execute(select(Permission))).scalars().all()}

            role_rw = Role(id="r-rw", name="file_rw", description="", is_system_role=False)
            role_empty = Role(id="r-empty", name="no_files", description="", is_system_role=False)
            s_a = MinecraftServer(id="s-alpha", name="Alpha", server_type="vanilla", directory=str(srv_a))
            s_b = MinecraftServer(id="s-beta", name="Beta", server_type="vanilla", directory=str(srv_b))
            db.add_all([role_rw, role_empty, s_a, s_b])
            await db.flush()

            db.add(RolePermission(role_id=role_rw.id, permission_id=p_map["server.file.read"].id))
            db.add(RolePermission(role_id=role_rw.id, permission_id=p_map["server.file.write"].id))
            db.add(RoleServerScope(role_id=role_rw.id, server_id=s_a.id))

            u_rw = User(
                id="u-sftp-rw",
                username="sftp_rw",
                hashed_password=hash_password("Pass123!"),
                role="user",
                is_active=True,
            )
            u_none = User(
                id="u-sftp-none",
                username="sftp_none",
                hashed_password=hash_password("Pass123!"),
                role="user",
                is_active=True,
            )
            db.add_all([u_rw, u_none])
            await db.flush()
            db.add(UserRole(user_id=u_rw.id, role_id=role_rw.id))
            db.add(UserRole(user_id=u_none.id, role_id=role_empty.id))
            await db.commit()

            scopes = await build_sftp_server_scopes(db, u_rw, str(servers_dir))
            assert len(scopes) == 1
            assert scopes[0].server_id == "s-alpha"
            assert scopes[0].virtual_name == "alpha"
            assert scopes[0].can_read is True
            assert scopes[0].can_write is True
            assert scopes[0].can_delete is False

            empty_scopes = await build_sftp_server_scopes(db, u_none, str(servers_dir))
            assert empty_scopes == []
    finally:
        await engine.dispose()


def test_sftp_virtual_root_permissions_and_cross_server_blocks(tmp_path: Path):
    """
    EN: Verify non-admin virtual root isolation, per-server permission checks, root protection, and cross-server blocks.
    JA: 非管理者の仮想ルート隔離、サーバー別権限チェック、サーバールート削除禁止、およびサーバー間移動禁止を検証する。
    """
    servers_dir, srv_a, srv_b, _ = _setup_server_fs(tmp_path)
    scopes = [
        ServerFileScope(
            server_id="s-alpha",
            virtual_name="alpha",
            root_real_path=os.path.realpath(srv_a),
            can_read=True,
            can_write=True,
            can_delete=False,
        ),
        ServerFileScope(
            server_id="s-beta",
            virtual_name="beta",
            root_real_path=os.path.realpath(srv_b),
            can_read=True,
            can_write=False,
            can_delete=False,
        ),
    ]
    srv = SectorTailSFTPServer(_DummySFTPConn(), str(servers_dir), "op1", is_admin=False, server_scopes=scopes)

    # Virtual root lists only authorized server names and exposes read-only attrs.
    root_entries = srv.listdir(b"/")
    assert b"alpha" in root_entries
    assert b"beta" in root_entries
    assert srv.stat(b"/").permissions == (0o040000 | 0o555)
    assert srv.realpath(b"/") == b"/"

    # Unlisted/unknown server directory must fail.
    with pytest.raises(asyncssh.SFTPNoSuchFile):
        srv.listdir(b"/gamma")

    # Deleting virtual root or a server root itself is forbidden.
    with pytest.raises(asyncssh.SFTPPermissionDenied):
        srv.rmdir(b"/alpha")
    with pytest.raises(asyncssh.SFTPPermissionDenied):
        srv.remove(b"/alpha")

    # Writing is allowed in alpha (super().open opens a real file handle cleanly) and denied in read-only beta.
    handle = srv.open(b"/alpha/created.txt", asyncssh.FXF_WRITE | asyncssh.FXF_CREAT, asyncssh.SFTPAttrs())
    handle.write(b"ok")
    handle.close()
    assert (srv_a / "created.txt").read_text(encoding="utf-8") == "ok"

    # Overwriting existing file succeeds via rename only when target doesn't exist; existing raises SFTPFileAlreadyExists.
    with pytest.raises(asyncssh.SFTPFileAlreadyExists):
        srv.rename(b"/alpha/created.txt", b"/alpha/notes.txt")

    srv.rename(b"/alpha/created.txt", b"/alpha/renamed.txt")
    assert (srv_a / "renamed.txt").exists()

    # Alpha has can_delete=False -> remove/rmdir/FXF_DELETE_ON_CLOSE denied.
    with pytest.raises(asyncssh.SFTPPermissionDenied):
        srv.remove(b"/alpha/renamed.txt")
    with pytest.raises(asyncssh.SFTPPermissionDenied):
        srv.open56(
            b"/alpha/renamed.txt",
            asyncssh.ACE4_READ_DATA,
            asyncssh.FXF_OPEN_EXISTING | asyncssh.FXF_DELETE_ON_CLOSE,
            asyncssh.SFTPAttrs(),
        )

    # Beta has can_write=False -> open for write and mkdir denied; read is allowed.
    r_handle = srv.open(b"/beta/config.yml", asyncssh.FXF_READ, asyncssh.SFTPAttrs())
    assert r_handle.read(32) == b"beta-cfg"
    r_handle.close()
    with pytest.raises(asyncssh.SFTPPermissionDenied):
        srv.open(b"/beta/hack.txt", asyncssh.FXF_WRITE | asyncssh.FXF_CREAT, asyncssh.SFTPAttrs())
    with pytest.raises(asyncssh.SFTPPermissionDenied):
        srv.mkdir(b"/beta/subdir", asyncssh.SFTPAttrs())

    # Cross-server rename, posix_rename, and hardlink must always fail.
    with pytest.raises(asyncssh.SFTPPermissionDenied):
        srv.rename(b"/alpha/renamed.txt", b"/beta/moved.txt")
    with pytest.raises(asyncssh.SFTPPermissionDenied):
        srv.posix_rename(b"/alpha/renamed.txt", b"/beta/moved.txt")
    with pytest.raises(asyncssh.SFTPPermissionDenied):
        srv.link(b"/alpha/renamed.txt", b"/beta/linked.txt")


def test_sftp_blocks_symlink_escapes_for_both_non_admin_and_admin(tmp_path: Path):
    """
    EN: Verify symlinks escaping server or servers directories are rejected for both non-admin and admin users.
    JA: 非管理者・管理者いずれの場合も、サーバーまたは全体ルート外を指す symlink へのアクセスが遮断されることを検証する。
    """
    servers_dir, srv_a, srv_b, outside = _setup_server_fs(tmp_path)
    escape_link = srv_a / "escape_host.key"
    cross_link = srv_a / "cross_beta_cfg"
    try:
        os.symlink(outside / "host.key", escape_link)
        os.symlink(srv_b / "config.yml", cross_link)
    except OSError:
        pytest.skip("Symlinks not supported in this environment")

    scopes = [
        ServerFileScope(
            server_id="s-alpha",
            virtual_name="alpha",
            root_real_path=os.path.realpath(srv_a),
            can_read=True,
            can_write=True,
            can_delete=True,
        ),
        ServerFileScope(
            server_id="s-beta",
            virtual_name="beta",
            root_real_path=os.path.realpath(srv_b),
            can_read=True,
            can_write=True,
            can_delete=True,
        ),
    ]
    user_srv = SectorTailSFTPServer(_DummySFTPConn(), str(servers_dir), "op1", is_admin=False, server_scopes=scopes)
    admin_srv = SectorTailSFTPServer(_DummySFTPConn(), str(servers_dir), "admin", is_admin=True, server_scopes=[])

    # Non-admin: neither outside-root symlink nor cross-server symlink may be opened, stat'd, or readlink'd.
    for path in (b"/alpha/escape_host.key", b"/alpha/cross_beta_cfg"):
        with pytest.raises(asyncssh.SFTPPermissionDenied):
            user_srv.open(path, asyncssh.FXF_READ, asyncssh.SFTPAttrs())
        with pytest.raises(asyncssh.SFTPPermissionDenied):
            user_srv.stat(path)
        with pytest.raises(asyncssh.SFTPPermissionDenied):
            user_srv.readlink(path)

    # Symlink creation is denied for non-admin, and escaping symlink creation is denied for admin.
    with pytest.raises(asyncssh.SFTPPermissionDenied):
        user_srv.symlink(b"/alpha/notes.txt", b"/alpha/new_link")
    with pytest.raises(asyncssh.SFTPPermissionDenied):
        admin_srv.open(b"/alpha/escape_host.key", asyncssh.FXF_READ, asyncssh.SFTPAttrs())
    with pytest.raises(asyncssh.SFTPPermissionDenied):
        admin_srv.symlink(b"../../outside_secret/host.key", b"/alpha/bad_link")


@pytest.mark.asyncio
async def test_sftp_ssh_server_kbdint_recovery_code_binds_connection_identity(tmp_path: Path):
    """
    EN: Verify SectorTailSSHServer supports MFA recovery code fallback via keyboard-interactive and binds conn identity.
    JA: SectorTailSSHServer が Keyboard-Interactive 経由の MFA リカバリコード認証と接続先属性の紐付けを行うことを検証する。
    """
    codes = mfa_service.generate_recovery_codes()
    codes_json = mfa_service.hash_recovery_codes(codes)
    state = {"codes_json": codes_json}
    scope = ServerFileScope(
        server_id="s1",
        virtual_name="alpha",
        root_real_path=str(tmp_path),
        can_read=True,
        can_write=False,
        can_delete=False,
    )

    async def _auth_cb(username: str, password: str):
        if username == "alice" and password == "secret":
            return {
                "is_admin": False,
                "mfa_required": True,
                "language": "ja",
                "server_scopes": [scope],
            }
        return False

    async def _mfa_cb(username: str, code: str):
        if username != "alice":
            return False
        ok, new_json = mfa_service.verify_and_consume_recovery_code(state["codes_json"], code)
        if ok:
            state["codes_json"] = new_json
        return ok

    conn = SimpleNamespace(get_extra_info=lambda *_a: ("127.0.0.1", 2222))
    ssh = SectorTailSSHServer(_auth_cb, _mfa_cb)
    ssh.connection_made(conn)

    # Password alone transitions into MFA pending state (returns False so asyncssh prompts kbdint).
    assert await ssh.validate_password("alice", "secret") is False
    assert ssh._mfa_pending is True
    challenge = ssh.get_kbdint_challenge("alice", "ja", "")
    assert challenge is not None and "リカバリー" in challenge[1]

    # Wrong code fails; valid recovery code succeeds, consumes code, and binds _username/_is_admin/_server_scopes.
    assert await ssh.validate_kbdint_response("alice", ["ZZZZ-ZZZZ"]) is False
    assert await ssh.validate_kbdint_response("alice", [codes[0]]) is True
    assert ssh._mfa_pending is False
    assert conn._username == "alice"
    assert conn._is_admin is False
    assert conn._server_scopes == [scope]
    assert mfa_service.count_remaining_recovery_codes(state["codes_json"]) == 9
