# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Unit and integration tests verifying recommended backup target resolution, safe glob expansion, and RBAC checks.
JA: 推奨バックアップ対象パスの実在解決、安全なグロブ展開、および RBAC 権限制御を検証する単体・統合テスト。
"""

from __future__ import annotations

import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

import pytest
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
from services import session_registry
from services.backup_archiver import collect_backup_items, resolve_recommended_backup_targets
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


@asynccontextmanager
async def _isolated_db(tmp_path: Path, monkeypatch):
    """
    EN: Create an isolated temporary SQLite async database and restore FastAPI dependency overrides on exit.
    JA: 一時 SQLite 非同期データベースを構築し、終了時に依存性オーバーライドを復元する。
    """
    import database as db_module

    db_file = tmp_path / f"rec_targets_{id(tmp_path)}_{time.time_ns()}.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_maker = async_sessionmaker(engine, expire_on_commit=False)
    prev_overrides = dict(app.dependency_overrides)

    async def _override_get_db():
        async with session_maker() as session:
            yield session

    monkeypatch.setattr(db_module, "AsyncSessionLocal", session_maker)
    monkeypatch.setattr(db_module, "get_db", _override_get_db)
    app.dependency_overrides[get_db] = _override_get_db
    try:
        yield session_maker
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(prev_overrides)
        await engine.dispose()


async def _create_scoped_user(
    db,
    username: str,
    perm_keys: list[str],
    *,
    role: str = "user",
    server_ids: list[str] | None = None,
    allow_all: bool = False,
) -> dict[str, str]:
    """
    EN: Create a user with optional server-scoped permissions and return Bearer headers.
    JA: 任意のサーバースコープ付き権限を持つユーザーを作成し、Bearer 認証ヘッダを返す。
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
        custom_role = Role(
            name=f"role_{username}_{uuid.uuid4().hex[:6]}",
            description="test role",
            is_system_role=False,
        )
        db.add(custom_role)
        await db.flush()
        for key in perm_keys:
            perm = (await db.execute(select(Permission).where(Permission.key == key))).scalar_one_or_none()
            if perm is None:
                perm = Permission(key=key, description=key)
                db.add(perm)
                await db.flush()
            db.add(RolePermission(role_id=custom_role.id, permission_id=perm.id))
        if allow_all:
            db.add(RoleServerScope(role_id=custom_role.id, server_id=None, allow_all=True))
        elif server_ids:
            for sid in server_ids:
                db.add(RoleServerScope(role_id=custom_role.id, server_id=sid, allow_all=False))
        db.add(UserRole(user_id=user.id, role_id=custom_role.id))

    token = create_access_token({"sub": user.username, "role": user.role, "tv": 0})
    claims = decode_access_token(token)
    await session_registry.register_session(db, user, claims["jti"])
    await db.commit()
    return {"Authorization": f"Bearer {token}"}


def test_resolve_recommended_targets_paper_server(tmp_path: Path):
    """
    EN: Verify Paper server directories return only existing concrete worlds/configs without wildcards or ghost paths.
    JA: Paper サーバー構成において、ワイルドカードや不存在パスを含まず実在するワールド・設定パスのみを返すことを検証する。
    """
    srv_dir = tmp_path / "paper_srv"
    for d in ("world", "world_nether", "world_the_end", "plugins", "backups"):
        (srv_dir / d).mkdir(parents=True, exist_ok=True)
    for f in ("server.properties", "ops.json", "whitelist.json", "session.lock", "server.jar"):
        (srv_dir / f).write_text("sample", encoding="utf-8")

    targets = resolve_recommended_backup_targets(str(srv_dir))
    assert targets == [
        "plugins",
        "world",
        "world_nether",
        "world_the_end",
        "ops.json",
        "server.properties",
        "whitelist.json",
    ]
    assert "world*" not in targets
    assert "allowlist.json" not in targets
    assert "mods" not in targets
    assert "config" not in targets
    assert "backups" not in targets
    assert "session.lock" not in targets
    assert "server.jar" not in targets


def test_resolve_recommended_targets_forge_and_bedrock(tmp_path: Path):
    """
    EN: Verify Forge and Bedrock server layouts resolve their respective mods/config or allowlist/worlds paths accurately.
    JA: Forge および Bedrock サーバー構成で、それぞれ mods/config や allowlist/worlds が実在に応じて解決されることを検証する。
    """
    forge_dir = tmp_path / "forge_srv"
    for d in ("world", "mods", "config"):
        (forge_dir / d).mkdir(parents=True, exist_ok=True)
    (forge_dir / "server.properties").write_text("motd=Forge\n", encoding="utf-8")
    assert resolve_recommended_backup_targets(str(forge_dir)) == [
        "config",
        "mods",
        "world",
        "server.properties",
    ]

    bedrock_dir = tmp_path / "bedrock_srv"
    (bedrock_dir / "worlds").mkdir(parents=True, exist_ok=True)
    for f in ("server.properties", "allowlist.json", "permissions.json"):
        (bedrock_dir / f).write_text("{}", encoding="utf-8")
    assert resolve_recommended_backup_targets(str(bedrock_dir)) == [
        "worlds",
        "allowlist.json",
        "permissions.json",
        "server.properties",
    ]


def test_resolve_recommended_targets_custom_level_name(tmp_path: Path):
    """
    EN: Verify server.properties level-name customization includes the custom world directory and dimension folders.
    JA: server.properties にカスタム level-name が設定されている場合も実在ワールドディレクトリを自動検出することを検証する。
    """
    srv_dir = tmp_path / "custom_world_srv"
    for d in ("survival_2026", "survival_2026_nether", "survival_2026_the_end", "unrelated_dir"):
        (srv_dir / d).mkdir(parents=True, exist_ok=True)
    (srv_dir / "server.properties").write_text(
        "# Minecraft properties\nlevel-name=survival_2026\nserver-port=25565\n",
        encoding="utf-8",
    )

    targets = resolve_recommended_backup_targets(str(srv_dir))
    assert targets == [
        "survival_2026",
        "survival_2026_nether",
        "survival_2026_the_end",
        "server.properties",
    ]


def test_resolve_recommended_targets_empty_or_missing_dir(tmp_path: Path):
    """
    EN: Verify empty or nonexistent server directories safely yield an empty list (full backup fallback).
    JA: 空または未作成のサーバーディレクトリに対して安全に空配列を返すことを検証する。
    """
    empty_dir = tmp_path / "empty_srv"
    empty_dir.mkdir(parents=True, exist_ok=True)
    assert resolve_recommended_backup_targets(str(empty_dir)) == []
    assert resolve_recommended_backup_targets(str(tmp_path / "does_not_exist")) == []
    assert resolve_recommended_backup_targets("") == []


def test_collect_backup_items_glob_and_traversal_safety(tmp_path: Path):
    """
    EN: Verify collect_backup_items safely expands legacy wildcard includes while rejecting traversal and skipped paths.
    JA: collect_backup_items が既存グロブ指定を安全に展開しつつ、パストラバーサルおよび除外対象を遮断することを検証する。
    """
    outside_file = tmp_path / "outside.txt"
    outside_file.write_text("secret", encoding="utf-8")

    srv_dir = tmp_path / "srv"
    (srv_dir / "world").mkdir(parents=True, exist_ok=True)
    (srv_dir / "world" / "level.dat").write_bytes(b"level")
    (srv_dir / "world" / "session.lock").write_bytes(b"lock")
    (srv_dir / "world_nether").mkdir(parents=True, exist_ok=True)
    (srv_dir / "world_nether" / "data.dat").write_bytes(b"nether")
    (srv_dir / "backups").mkdir(parents=True, exist_ok=True)
    (srv_dir / "backups" / "old.zip").write_bytes(b"zip")

    items = collect_backup_items(str(srv_dir), ["world*"], [])
    rels = [rel for _, rel in items]
    assert rels == ["world/level.dat", "world_nether/data.dat"]

    blocked = collect_backup_items(str(srv_dir), ["../outside.txt", "../*", "backups"], [])
    assert blocked == []


@pytest.mark.asyncio
async def test_recommended_targets_endpoint_rbac_and_404(tmp_path: Path, monkeypatch):
    """
    EN: Verify recommended-targets endpoint honors server.backup.create permission (even without server.file.read) and returns 404 on missing servers.
    JA: recommended-targets API が server.backup.create 権限のみで動作し、権限不足時は 403、不存在サーバー時は 404 を返すことを検証する。
    """
    srv_dir = tmp_path / "srv_api"
    (srv_dir / "world").mkdir(parents=True, exist_ok=True)
    (srv_dir / "plugins").mkdir(parents=True, exist_ok=True)
    (srv_dir / "server.properties").write_text("server-port=25565\n", encoding="utf-8")

    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        async with session_maker() as db:
            db.add(
                MinecraftServer(
                    id="srv-rec-1",
                    name="rec1",
                    display_name="Rec 1",
                    server_type="paper",
                    mc_version="1.21.1",
                    port=25565,
                    directory=str(srv_dir),
                )
            )
            ok_headers = await _create_scoped_user(
                db, "rec_creator", ["server.backup.create"], server_ids=["srv-rec-1"]
            )
            read_only_headers = await _create_scoped_user(
                db, "rec_reader", ["server.backup.read"], server_ids=["srv-rec-1"]
            )
            admin_headers = await _create_scoped_user(
                db, "rec_admin", [], role="admin"
            )

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp_ok = await client.get(
                "/api/backup/srv-rec-1/recommended-targets",
                headers=ok_headers,
            )
            assert resp_ok.status_code == 200
            assert resp_ok.json() == {"targets": ["plugins", "world", "server.properties"]}

            resp_forbidden = await client.get(
                "/api/backup/srv-rec-1/recommended-targets",
                headers=read_only_headers,
            )
            assert resp_forbidden.status_code == 403

            resp_out_of_scope = await client.get(
                "/api/backup/srv-missing/recommended-targets",
                headers=ok_headers,
            )
            assert resp_out_of_scope.status_code == 403

            resp_missing = await client.get(
                "/api/backup/srv-missing/recommended-targets",
                headers=admin_headers,
            )
            assert resp_missing.status_code == 404
