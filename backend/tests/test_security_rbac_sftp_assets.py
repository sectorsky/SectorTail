# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Security regression suite covering JVM argument sanitization, server clone authorization,
    RBAC delegation/role/group boundaries, automation/discord/metrics/notification isolation,
    embedded SFTP launch-file & SCP protections, and item asset/icon authorization.
JA: JVM 引数サニタイズ、サーバー複製権限検証、RBAC 委任・ロール・グループ境界、
    オートメーション/Discord/メトリクス/通知隔離、組み込み SFTP 起動スクリプト・SCP 遮断、
    およびアイテムアセット/アイコン認可を検証するセキュリティ回帰テスト群。
"""

from __future__ import annotations

import asyncio
import io
import json
import os
import time
import uuid
import zipfile
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import asyncssh
import pytest
from core.config import Settings, settings
from core.crypto import encrypt_str
from core.security import create_access_token, decode_access_token, hash_password
from database import Base, get_db
from fastapi import HTTPException
from httpx import ASGITransport, AsyncClient
from main import app
from models import (
    DelegationRule,
    DiscordCredentialSet,
    GroupMember,
    MinecraftServer,
    Notification,
    Permission,
    Role,
    RolePermission,
    RoleServerScope,
    User,
    Usergroup,
    UserRole,
)
from PIL import Image
from routers.servers import _validate_safe_jvm_args
from services import delegation_service, launch_command, login_lockout_service, server_clone_service, session_registry
from services import permission_service as perms
from services.item_icon_queue import ItemIconQueue
from services.sftp_service import SectorTailSFTPServer, ServerFileScope, SFTPService
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


@asynccontextmanager
async def _isolated_db(tmp_path: Path, monkeypatch):
    """
    EN: Construct an isolated temporary SQLite async database and restore FastAPI dependency overrides on exit.
    JA: 一時 SQLite 非同期データベースを構築し、終了時に FastAPI 依存性オーバーライドを復元する。
    """
    import database as db_module

    db_file = tmp_path / f"sec_rbac_{id(tmp_path)}_{time.time_ns()}.db"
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
    permission_level: int = 50,
    server_ids: list[str] | None = None,
    allow_all: bool = False,
) -> tuple[User, dict[str, str], str | None]:
    """
    EN: Create a user with an assigned role and scoped permissions, returning user, headers, and role ID.
    JA: 指定された権限・サーバースコープのロールを持つユーザーを作成し、認証ヘッダとロール ID を返す。
    """
    user = User(
        id=str(uuid.uuid4()),
        username=username,
        display_name=username,
        hashed_password=hash_password("StrongPass123!"),
        role=role,
        permission_level=permission_level,
        is_active=True,
    )
    db.add(user)
    await db.flush()

    role_id: str | None = None
    if perm_keys:
        r = Role(name=f"role_{username}_{uuid.uuid4().hex[:6]}", description="test role", is_system_role=False)
        db.add(r)
        await db.flush()
        role_id = r.id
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
    return user, {"Authorization": f"Bearer {token}"}, role_id


@pytest.mark.asyncio
async def test_jvm_args_and_clone_authorization_and_symlink_skip(tmp_path: Path, monkeypatch):
    """
    EN: Verify JVM arg/@argfile filtering, clone target permission enforcement, and symlink stripping during clone.
    JA: JVM 引数・@argfile フィルタリング、クローン上書き時のターゲット権限検証、および複製時の symlink 除外を検証する。
    """
    for dangerous in ("@/etc/passwd", "-javaagent:/tmp/evil.jar", "-agentlib:jdwp=transport=dt_socket", "-XX:OnError=id"):
        with pytest.raises(HTTPException) as exc_info:
            _validate_safe_jvm_args(f"-Xmx2G {dangerous}")
        assert exc_info.value.status_code == 400
    _validate_safe_jvm_args("-Xmx2G -XX:+UseG1GC")

    argfile = tmp_path / "user_jvm_args.txt"
    argfile.write_text("-Xmx4G\n-javaagent:/evil.jar\n-XX:OnError=sh\n@nested.txt\n-XX:+UseG1GC\n", encoding="utf-8")
    assert launch_command._read_safe_argfile_tokens(str(argfile)) == ["-Xmx4G", "-XX:+UseG1GC"]

    # _copy_tree_safe skips outside symlinks cleanly.
    src_tree = tmp_path / "src_tree"
    dst_tree = tmp_path / "dst_tree"
    outside_secret = tmp_path / "outside.txt"
    outside_secret.write_text("SECRET", encoding="utf-8")
    src_tree.mkdir()
    (src_tree / "server.properties").write_text("server-port=25565\n", encoding="utf-8")
    try:
        os.symlink(outside_secret, src_tree / "leak.txt")
    except OSError:
        pass
    server_clone_service._copy_tree_safe(str(src_tree), str(dst_tree))
    assert (dst_tree / "server.properties").is_file()
    assert not (dst_tree / "leak.txt").exists()

    # Overwriting existing target server via clone requires server.settings.write and server.file.write on target.
    monkeypatch.setattr(settings, "SERVERS_DIR", str(tmp_path / "servers"))
    src_srv = tmp_path / "servers" / "srv-src"
    tgt_srv = tmp_path / "servers" / "srv-tgt"
    src_srv.mkdir(parents=True)
    tgt_srv.mkdir(parents=True)
    (src_srv / "server.properties").write_text("server-port=25565\n", encoding="utf-8")

    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        async with session_maker() as db:
            db.add_all(
                [
                    MinecraftServer(id="srv-src", name="SrcSrv", server_type="paper", port=25565, directory=str(src_srv)),
                    MinecraftServer(id="srv-tgt", name="TgtSrv", server_type="paper", port=25566, directory=str(tgt_srv)),
                ]
            )
            _u, headers, _ = await _create_user(
                db,
                "clone_op",
                ["server.create", "server.read"],
                server_ids=["srv-src"],
            )

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            res = await client.post(
                "/api/servers/srv-src/clone",
                headers=headers,
                json={"new_name": "TgtSrv", "overwrite_existing_by_name": True, "port_mode": "auto"},
            )
            assert res.status_code == 403


@pytest.mark.asyncio
async def test_rbac_role_group_and_delegation_self_and_scope_guards(tmp_path: Path, monkeypatch):
    """
    EN: Verify non-admin role/group/delegation APIs block system-role edits, self-privilege changes, unowned perms, and foreign rule tampering.
    JA: 非管理者のロール・グループ・委任操作でシステムロール改変、自己権限操作、未所持権限付与、および他者ルール改ざんが遮断されることを検証する。
    """
    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        async with session_maker() as db:
            await perms.seed_initial_permissions(db)
            await perms.seed_system_roles(db)
            db.add_all(
                [
                    MinecraftServer(id="srv-a", name="SrvA", server_type="paper", directory=str(tmp_path / "a")),
                    MinecraftServer(id="srv-b", name="SrvB", server_type="paper", directory=str(tmp_path / "b")),
                ]
            )
            sys_role = (await db.execute(select(Role).where(Role.name == "user"))).scalar_one()
            other_role = Role(id="role-other", name="other_role", description="", is_system_role=False)
            other_user = User(
                id="u-other",
                username="other_u",
                hashed_password=hash_password("StrongPass123!"),
                role="user",
                permission_level=90,
                is_active=True,
            )
            admin_granter = User(
                id="u-adm-g",
                username="adm_g",
                hashed_password=hash_password("StrongPass123!"),
                role="admin",
                permission_level=1,
                is_active=True,
            )
            db.add_all([other_role, other_user, admin_granter])
            await db.flush()

            grp = Usergroup(id="grp-1", name="OpsGroup", description="")
            db.add(grp)
            await db.flush()
            db.add(GroupMember(group_id=grp.id, user_id=other_user.id))

            actor, actor_headers, actor_role_id = await _create_user(
                db,
                "rbac_op",
                [
                    "role.read",
                    "role.write",
                    "group.read",
                    "group.write",
                    "delegation.read",
                    "delegation.write",
                    "server.read",
                ],
                permission_level=50,
                server_ids=["srv-a"],
            )
            async with session_maker() as db2:
                # Seed a delegation rule owned by another granter and one permitting actor to manage lvl >= 60.
                db2.add_all(
                    [
                        DelegationRule(
                            id="rule-foreign",
                            granter_id=admin_granter.id,
                            delegatee_id=actor.id,
                            max_permission_level=60,
                            allowed_role_ids=json.dumps([other_role.id]),
                            allowed_permission_keys=json.dumps(["server.read"]),
                            allowed_server_ids=json.dumps(["srv-a"]),
                        ),
                        DelegationRule(
                            id="rule-empty-fail-closed",
                            granter_id=admin_granter.id,
                            delegatee_id=other_user.id,
                            max_permission_level=60,
                            allowed_role_ids=json.dumps([]),
                            allowed_permission_keys=json.dumps([]),
                            allowed_server_ids=json.dumps(["srv-a"]),
                        ),
                    ]
                )
                await db2.commit()

            assert sys_role is not None
            assert actor_role_id is not None

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            # System role mutation blocked.
            r_sys = await client.patch(f"/api/roles/{sys_role.id}", headers=actor_headers, json={"name": "hacked"})
            assert r_sys.status_code == 403

            # Own role mutation blocked.
            r_own = await client.patch(f"/api/roles/{actor_role_id}", headers=actor_headers, json={"name": "self_edit"})
            assert r_own.status_code == 403

            # Adding unowned permission to another custom role blocked.
            r_unowned = await client.patch(
                f"/api/roles/{other_role.id}",
                headers=actor_headers,
                json={"permission_keys": ["menu.settings.write"]},
            )
            assert r_unowned.status_code == 403

            # Attaching out-of-scope server to role blocked.
            r_scope = await client.put(
                f"/api/roles/{other_role.id}/server-scope",
                headers=actor_headers,
                json={"allow_all": False, "server_ids": ["srv-b"]},
            )
            assert r_scope.status_code == 403

            # Group self-membership edit & unowned role assignment blocked.
            r_gmem = await client.put(
                f"/api/groups/{grp.id}/members",
                headers=actor_headers,
                json={"user_ids": [actor.id]},
            )
            assert r_gmem.status_code == 403

            # Foreign delegation rule modification/deletion blocked.
            r_del_patch = await client.patch(
                "/api/delegation/rules/rule-foreign",
                headers=actor_headers,
                json={"max_permission_level": 80},
            )
            assert r_del_patch.status_code == 403

            r_del_rm = await client.delete("/api/delegation/rules/rule-foreign", headers=actor_headers)
            assert r_del_rm.status_code == 403

        # Empty allowed_role_ids / allowed_permission_keys fail closed at service level.
        async with session_maker() as db3:
            ok_r, err_r = await delegation_service.validate_role_assignment(db3, other_user, [other_role.id])
            assert not ok_r and err_r == "delegation.error_role_not_allowed"
            ok_p, err_p = await delegation_service.validate_permission_grant(db3, other_user, "server.read", "srv-a")
            assert not ok_p and err_p == "delegation.error_permission_not_allowed"


@pytest.mark.asyncio
async def test_automation_discord_metrics_and_notifications_scope_isolation(tmp_path: Path, monkeypatch):
    """
    EN: Verify automation SSRF/scope checks, discord inherit isolation, metrics retention filtering, and notification scoping.
    JA: オートメーションの SSRF/スコープ検証、Discord 資格情報継承の境界制御、メトリクス保持ポリシー濾過、および通知スコープ隔離を検証する。
    """
    prev_sched = getattr(app.state, "automation", None)
    app.state.automation = SimpleNamespace(reload_from_db=AsyncMock())
    try:
        async with _isolated_db(tmp_path, monkeypatch) as session_maker:
            async with session_maker() as db:
                db.add_all(
                    [
                        MinecraftServer(id="srv-1", name="Srv1", server_type="paper", directory=str(tmp_path / "s1")),
                        MinecraftServer(id="srv-2", name="Srv2", server_type="paper", directory=str(tmp_path / "s2")),
                        DiscordCredentialSet(
                            id="cred-srv1",
                            name="Srv1Webhook",
                            kind="webhook",
                            scope="server",
                            server_id="srv-1",
                            secret_value=encrypt_str("https://discord.com/api/webhooks/1/a"),
                        ),
                        DiscordCredentialSet(
                            id="cred-global",
                            name="GlobalWebhook",
                            kind="webhook",
                            scope="global",
                            server_id=None,
                            secret_value=encrypt_str("https://discord.com/api/webhooks/2/b"),
                        ),
                        Notification(
                            id="n-srv1",
                            server_id="srv-1",
                            type="backup",
                            status="success",
                            title="Srv1 Notice",
                            message="visible",
                        ),
                        Notification(
                            id="n-srv2",
                            server_id="srv-2",
                            type="backup",
                            status="success",
                            title="Srv2 Notice",
                            message="hidden",
                        ),
                        Notification(
                            id="n-global",
                            server_id=None,
                            user_id=None,
                            type="system_update",
                            status="info",
                            title="Global Admin Notice",
                            message="hidden",
                        ),
                    ]
                )
                await perms.seed_initial_permissions(db)
                _u, op_headers, _ = await _create_user(
                    db,
                    "scoped_op",
                    [
                        "server.automation.read",
                        "server.automation.write",
                        "menu.settings.write",
                        "menu.metrics.read",
                        "menu.notifications.read",
                        "server.metrics.read",
                        "server.backup.read",
                    ],
                    server_ids=["srv-1"],
                )

            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                # Automation SSRF webhook target blocked.
                r_ssrf = await client.post(
                    "/api/automations?server_id=srv-1",
                    headers=op_headers,
                    json={
                        "name": "SSRF Hook",
                        "trigger": {"type": "schedule", "kind": "manual"},
                        "tasks": [{"task_type": "webhook", "params": {"url": "http://127.0.0.1:9000/hook"}}],
                    },
                )
                assert r_ssrf.status_code == 400
                assert "invalid_webhook_url" in r_ssrf.json()["detail"]

                # Cross-server automation event blocked & global event blocked for non-admin.
                r_ev_cross = await client.post(
                    "/api/automations/events",
                    headers=op_headers,
                    json={"kind": "backup.completed", "server_id": "srv-2"},
                )
                assert r_ev_cross.status_code == 403

                r_ev_glob = await client.post(
                    "/api/automations/events",
                    headers=op_headers,
                    json={"kind": "system.idle", "server_id": None},
                )
                assert r_ev_glob.status_code == 403

                # Discord credential inherit rejects non-global source and unauthorized target server.
                r_inh_nonglob = await client.post(
                    "/api/discord/credentials/cred-srv1/inherit",
                    headers=op_headers,
                    json={"new_name": "Cloned", "new_secret_value": "https://discord.com/api/webhooks/3/c", "scope": "server", "server_id": "srv-1"},
                )
                assert r_inh_nonglob.status_code == 403
                assert r_inh_nonglob.json()["detail"] == "credential_scope_mismatch"

                r_inh_unauth = await client.post(
                    "/api/discord/credentials/cred-global/inherit",
                    headers=op_headers,
                    json={"new_name": "Cloned2", "new_secret_value": "https://discord.com/api/webhooks/4/d", "scope": "server", "server_id": "srv-2"},
                )
                assert r_inh_unauth.status_code == 403

                # Metrics retention policy excludes unauthorized srv-2.
                r_ret = await client.get("/api/metrics/retention/policy", headers=op_headers)
                assert r_ret.status_code == 200
                raw_ids = [t["server_id"] for t in r_ret.json()["targets"] if t.get("layer") == "raw"]
                assert "srv-1" in raw_ids
                assert "srv-2" not in raw_ids

                # Notifications include only authorized srv-1 notices (not srv-2 or admin global notices).
                r_notifs = await client.get("/api/notifications", headers=op_headers)
                assert r_notifs.status_code == 200
                notif_ids = {n["id"] for n in r_notifs.json()}
                assert "n-srv1" in notif_ids
                assert "n-srv2" not in notif_ids
                assert "n-global" not in notif_ids
    finally:
        app.state.automation = prev_sched


@pytest.mark.asyncio
async def test_sftp_defaults_launch_file_lockout_and_scp_disabled(tmp_path: Path, monkeypatch):
    """
    EN: Verify SFTP default disabled config, shared DB lockout lifecycle, non-admin launch script blocks, and allow_scp=False.
    JA: SFTP の既定無効設定、DB 共有ログインロックアウト、非管理者の起動ファイル変更遮断、および SCP 無効化を検証する。
    """
    assert Settings.model_fields["SFTP_ENABLED"].default is False
    assert Settings.model_fields["SFTP_HOST"].default == "127.0.0.1"

    # Shared DB lockout verification.
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'lockout.db'}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with session_factory() as db:
            assert await login_lockout_service.is_login_locked(db, "alice", "10.0.0.1") is False
            for _ in range(login_lockout_service.LOGIN_FAIL_THRESHOLD):
                await login_lockout_service.record_login_failure_db(db, "alice", "10.0.0.1")
            await db.commit()
            assert await login_lockout_service.is_login_locked(db, "alice", "10.0.0.1") is True
            await login_lockout_service.clear_login_failures_db(db, "alice", "10.0.0.1")
            await db.commit()
            assert await login_lockout_service.is_login_locked(db, "alice", "10.0.0.1") is False
    finally:
        await engine.dispose()

    # Non-admin SFTP operations on launch scripts are denied.
    servers_dir = tmp_path / "servers"
    srv1 = servers_dir / "srv1"
    srv1.mkdir(parents=True)
    (srv1 / "notes.txt").write_text("ok", encoding="utf-8")
    (srv1 / "start.sh").write_text("#!/bin/sh\n", encoding="utf-8")

    conn_stub = SimpleNamespace(get_extra_info=lambda *_a, **_kw: None)
    scopes = [
        ServerFileScope(
            server_id="s1",
            virtual_name="srv1",
            root_real_path=os.path.realpath(srv1),
            can_read=True,
            can_write=True,
            can_delete=True,
        )
    ]
    sftp_srv = SectorTailSFTPServer(conn_stub, str(servers_dir), "op1", is_admin=False, server_scopes=scopes)
    with pytest.raises(asyncssh.SFTPPermissionDenied):
        sftp_srv.open(b"/srv1/start.sh", asyncssh.FXF_WRITE | asyncssh.FXF_CREAT, asyncssh.SFTPAttrs())
    with pytest.raises(asyncssh.SFTPPermissionDenied):
        sftp_srv.rename(b"/srv1/notes.txt", b"/srv1/user_jvm_args.txt")
    with pytest.raises(asyncssh.SFTPPermissionDenied):
        sftp_srv.remove(b"/srv1/start.sh")

    # SFTPService.start enforces disabled flag and passes allow_scp=False when enabled.
    svc = SFTPService()
    monkeypatch.setattr(settings, "DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setattr(settings, "SERVERS_DIR", str(servers_dir))
    (tmp_path / "data").mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(settings, "SFTP_ENABLED", False)
    assert await svc.start(auth_callback=AsyncMock(return_value=False)) is False
    assert svc.last_error == "i18n:sftp.disabled"

    captured_kwargs: dict = {}

    async def _fake_create_server(_factory, **kwargs):
        captured_kwargs.update(kwargs)
        return SimpleNamespace(close=lambda: None, wait_closed=AsyncMock())

    monkeypatch.setattr(settings, "SFTP_ENABLED", True)
    monkeypatch.setattr(asyncssh, "create_server", _fake_create_server)
    assert await svc.start(auth_callback=AsyncMock(return_value=False)) is True
    assert captured_kwargs.get("allow_scp") is False
    await svc.stop()

    # EN: Router status/restart endpoints return i18n:sftp.disabled in last_error when SFTP is disabled.
    # JA: SFTP 無効時のステータス・再起動エンドポイントは last_error に i18n:sftp.disabled を返すことを検証する。
    from services.sftp_service import restart_sftp, sftp_status

    monkeypatch.setattr(settings, "SFTP_ENABLED", False)
    fake_request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(sftp=None)))
    admin_stub = SimpleNamespace(id="u1", username="admin")
    status_res = await sftp_status(request=fake_request, current_user=admin_stub)
    assert status_res["enabled"] is False
    assert status_res["last_error"] == "i18n:sftp.disabled"
    restart_res = await restart_sftp(request=fake_request, current_user=admin_stub)
    assert restart_res == {
        "success": False,
        "running": False,
        "enabled": False,
        "last_error": "i18n:sftp.disabled",
    }


@pytest.mark.asyncio
async def test_item_assets_and_icons_auth_private_cache_canonical_hash_and_queue_cap(tmp_path: Path, monkeypatch):
    """
    EN: Verify item asset/icon endpoints require auth and server.player.read, set Cache-Control: private, ignore client hash, and cap queue size.
    JA: アイテムアセット・アイコンエンドポイントの認証/server.player.read 必須化、Cache-Control: private、ハッシュ改ざん無効化、およびキュー上限を検証する。
    """
    import services.item_icon_queue as queue_mod

    cache_dir = tmp_path / "item_cache"
    monkeypatch.setattr(queue_mod, "_CACHE_BASE_DIR", str(cache_dir))

    srv_dir = tmp_path / "servers" / "srv-icon"
    mods_dir = srv_dir / "mods"
    mods_dir.mkdir(parents=True)

    raw_png = io.BytesIO()
    Image.new("RGBA", (16, 16), (30, 120, 220, 255)).save(raw_png, format="PNG")
    png_bytes = raw_png.getvalue()
    with zipfile.ZipFile(mods_dir / "gear.jar", "w") as zf:
        zf.writestr(
            "assets/test_gear/models/item/sapphire_blade.json",
            json.dumps({"parent": "minecraft:item/generated", "textures": {"layer0": "test_gear:item/sapphire_blade"}}),
        )
        zf.writestr("assets/test_gear/textures/item/sapphire_blade.png", png_bytes)

    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        async with session_maker() as db:
            db.add(MinecraftServer(id="srv-icon", name="IconSrv", server_type="paper", directory=str(srv_dir)))
            _no_perm, no_perm_headers, _ = await _create_user(db, "no_player_perm", ["server.read"], server_ids=["srv-icon"])
            _ok_u, ok_headers, _ = await _create_user(db, "player_reader", ["server.player.read"], server_ids=["srv-icon"])

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            # 1. Unauthenticated requests return 401.
            assert (await client.get("/api/assets/items/srv-icon/test_gear/sapphire_blade")).status_code == 401
            assert (await client.get("/api/servers/srv-icon/players/item-icon/test_gear/sapphire_blade")).status_code == 401

            # 2. Missing server.player.read returns 403.
            assert (
                await client.get("/api/assets/items/srv-icon/test_gear/sapphire_blade", headers=no_perm_headers)
            ).status_code == 403
            assert (
                await client.get("/api/servers/srv-icon/players/item-icon/test_gear/sapphire_blade", headers=no_perm_headers)
            ).status_code == 403

            # 3. Valid user gets Cache-Control: private and canonical server-side cache key regardless of ?hash=.
            r_tex = await client.get("/api/assets/items/srv-icon/test_gear/sapphire_blade", headers=ok_headers)
            assert r_tex.status_code == 200
            assert "private" in r_tex.headers.get("cache-control", "")

            r_i1 = await client.get(
                "/api/servers/srv-icon/players/item-icon/test_gear/sapphire_blade?hash=attacker1",
                headers=ok_headers,
            )
            r_i2 = await client.get(
                "/api/servers/srv-icon/players/item-icon/test_gear/sapphire_blade?hash=attacker2",
                headers=ok_headers,
            )
            assert r_i1.status_code == 200 and r_i2.status_code == 200
            assert "private, max-age=86400" in r_i1.headers.get("cache-control", "")
            cached_pngs = list((cache_dir / "srv-icon" / "icons").glob("*.png"))
            assert len(cached_pngs) == 1

    # 4. ItemIconQueue enforces MAX_QUEUE_SIZE cap cleanly.
    orig_queue = ItemIconQueue._queue
    orig_hashes = ItemIconQueue._queued_hashes
    monkeypatch.setattr(ItemIconQueue, "MAX_QUEUE_SIZE", 2)
    ItemIconQueue._queue = asyncio.Queue()
    ItemIconQueue._queued_hashes = set()
    try:
        assert ItemIconQueue.enqueue(str(srv_dir), "srv-icon", "test_gear", "item0", "hash0") is True
        assert ItemIconQueue.enqueue(str(srv_dir), "srv-icon", "test_gear", "item1", "hash1") is True
        assert ItemIconQueue.enqueue(str(srv_dir), "srv-icon", "test_gear", "item2", "hash2") is False
    finally:
        ItemIconQueue._queue = orig_queue
        ItemIconQueue._queued_hashes = orig_hashes
