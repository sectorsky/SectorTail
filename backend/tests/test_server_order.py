# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Regression and integration tests for persistent server card ordering, slot-preserving RBAC reorder, and system-wide propagation.
JA: サーバーカードの永続的並び順管理、権限・スコープを尊重した並べ替え更新、および関連機能への波及を検証する統合テストスイート。
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from core.security import get_current_user, hash_password
from database import Base, _initialize_server_sort_order
from main import app
from models import (
    AuditLog,
    MinecraftServer,
    Permission,
    Role,
    RolePermission,
    RoleServerScope,
    User,
    UserPermissionGrant,
    UserRole,
)
from services import permission_service as perms
from services.server_clone_service import clone_server
from services.server_lifecycle_service import auto_start_servers_on_boot
from services.server_order_service import next_server_sort_order
from services.sftp_service import build_sftp_server_scopes
from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine


async def _seed_ordering_servers(db_session, base_dir: Path) -> list[MinecraftServer]:
    """
    EN: Seed three server rows whose initial sort_order intentionally differs from alphabetical name order.
    JA: アルファベット順と異なる初期 sort_order を持つ3台のテスト用サーバーレコードを作成する。
    """
    specs = [
        ("srv-zeta", "Zeta", 25565, 0),
        ("srv-alpha", "Alpha", 25566, 1),
        ("srv-mid", "Mid", 25567, 2),
    ]
    base_ts = datetime(2026, 1, 1, tzinfo=timezone.utc)
    created: list[MinecraftServer] = []
    for idx, (sid, name, port, order) in enumerate(specs):
        sdir = base_dir / sid
        sdir.mkdir(parents=True, exist_ok=True)
        srv = MinecraftServer(
            id=sid,
            name=name,
            display_name=name,
            server_type="paper",
            mc_version="1.21.1",
            port=port,
            status="stopped",
            directory=str(sdir),
            auto_start_on_boot=True,
            sort_order=order,
            created_at=base_ts + timedelta(minutes=idx),
        )
        created.append(srv)
    db_session.add_all(created)
    await db_session.commit()
    return created


@pytest.mark.asyncio
async def test_reorder_servers_persists_and_audits(async_client, db_session, tmp_path: Path):
    """
    EN: Verify PUT /api/servers/reorder persists new ordering across reloads and records an audit trail entry.
    JA: PUT /api/servers/reorder による並び順更新が永続化され、一覧取得結果と監査ログへ記録されることを検証する。
    """
    await _seed_ordering_servers(db_session, tmp_path)

    initial_resp = await async_client.get("/api/servers")
    assert initial_resp.status_code == 200
    assert [row["id"] for row in initial_resp.json()] == ["srv-zeta", "srv-alpha", "srv-mid"]

    new_order = ["srv-mid", "srv-zeta", "srv-alpha"]
    reorder_resp = await async_client.put("/api/servers/reorder", json={"server_ids": new_order})
    assert reorder_resp.status_code == 200
    assert [row["id"] for row in reorder_resp.json()] == new_order
    assert [row["sort_order"] for row in reorder_resp.json()] == [0, 1, 2]

    persisted_resp = await async_client.get("/api/servers")
    assert persisted_resp.status_code == 200
    assert [row["id"] for row in persisted_resp.json()] == new_order

    audit_rows = (
        await db_session.execute(select(AuditLog).where(AuditLog.action == "server_reorder"))
    ).scalars().all()
    assert len(audit_rows) == 1
    assert audit_rows[0].target == "servers"
    assert "srv-mid" in audit_rows[0].detail


@pytest.mark.asyncio
async def test_reorder_servers_validation_errors(async_client, db_session, tmp_path: Path):
    """
    EN: Verify invalid, duplicate, empty, or unknown server IDs return expected 400 and 404 responses.
    JA: 空配列・空白・重複 ID に 400、存在しない ID に 404 が返却されることを検証する。
    """
    await _seed_ordering_servers(db_session, tmp_path)

    empty_resp = await async_client.put("/api/servers/reorder", json={"server_ids": []})
    assert empty_resp.status_code == 400
    assert "i18n:api.servers.reorder_invalid" in str(empty_resp.json())

    blank_resp = await async_client.put("/api/servers/reorder", json={"server_ids": ["srv-zeta", "  "]})
    assert blank_resp.status_code == 400
    assert "i18n:api.servers.reorder_invalid" in str(blank_resp.json())

    dup_resp = await async_client.put("/api/servers/reorder", json={"server_ids": ["srv-zeta", "srv-zeta"]})
    assert dup_resp.status_code == 400
    assert "i18n:api.servers.reorder_invalid" in str(dup_resp.json())

    missing_resp = await async_client.put("/api/servers/reorder", json={"server_ids": ["srv-zeta", "unknown-id"]})
    assert missing_resp.status_code == 404
    assert "i18n:api.servers.not_found" in str(missing_resp.json())


@pytest.mark.asyncio
async def test_reorder_servers_rbac_and_slot_preservation(async_client, db_session, tmp_path: Path):
    """
    EN: Verify non-admin RBAC enforcement and slot-preserving reorder around hidden or read-only servers.
    JA: 非管理者の権限・スコープ検査と、非表示または閲覧専用サーバーの位置を不変に保つスロット並べ替えを検証する。
    """
    await _seed_ordering_servers(db_session, tmp_path)
    await perms.seed_initial_permissions(db_session)
    p_map = {p.key: p for p in (await db_session.execute(select(Permission))).scalars().all()}

    # EN: Case 1 - User with no server.update permission receives 403 Forbidden.
    # JA: ケース1 - server.update 権限のないユーザーは 403 Forbidden となること。
    viewer = User(id="u-viewer", username="viewer_user", hashed_password=hash_password("Pass123!"), role="user")
    db_session.add(viewer)
    await db_session.commit()

    prev_override = app.dependency_overrides.get(get_current_user)
    try:
        app.dependency_overrides[get_current_user] = lambda: viewer
        denied = await async_client.put("/api/servers/reorder", json={"server_ids": ["srv-alpha", "srv-zeta"]})
        assert denied.status_code == 403
        assert "i18n:auth.forbidden" in str(denied.json())

        # EN: Case 2 - Scoped user with access and server.update on {Zeta, Mid} only; Alpha at slot 1 is hidden.
        # JA: ケース2 - {Zeta, Mid} のみスコープ許可・編集可能なユーザーで、不可視の Alpha が位置1のまま維持されること。
        scoped_role = Role(id="r-scoped", name="scoped_updater", description="", is_system_role=False)
        scoped_user = User(
            id="u-scoped", username="scoped_user", hashed_password=hash_password("Pass123!"), role="user"
        )
        db_session.add_all([scoped_role, scoped_user])
        await db_session.flush()
        db_session.add(RolePermission(role_id=scoped_role.id, permission_id=p_map["server.read"].id))
        db_session.add(RolePermission(role_id=scoped_role.id, permission_id=p_map["server.update"].id))
        db_session.add(RoleServerScope(role_id=scoped_role.id, server_id="srv-zeta"))
        db_session.add(RoleServerScope(role_id=scoped_role.id, server_id="srv-mid"))
        db_session.add(UserRole(user_id=scoped_user.id, role_id=scoped_role.id))
        await db_session.commit()

        app.dependency_overrides[get_current_user] = lambda: scoped_user
        out_of_scope = await async_client.put(
            "/api/servers/reorder", json={"server_ids": ["srv-alpha", "srv-zeta"]}
        )
        assert out_of_scope.status_code == 403

        scoped_ok = await async_client.put("/api/servers/reorder", json={"server_ids": ["srv-mid", "srv-zeta"]})
        assert scoped_ok.status_code == 200
        assert [row["id"] for row in scoped_ok.json()] == ["srv-mid", "srv-zeta"]

        # EN: Verify full order in DB places Mid at 0, preserves hidden Alpha at 1, and moves Zeta to 2.
        # JA: DB 全体では Mid=0、非表示だった Alpha=1 (不変)、Zeta=2 の順で保持されていること。
        all_rows = (
            await db_session.execute(select(MinecraftServer).order_by(MinecraftServer.sort_order.asc()))
        ).scalars().all()
        assert [r.id for r in all_rows] == ["srv-mid", "srv-alpha", "srv-zeta"]
        assert [r.sort_order for r in all_rows] == [0, 1, 2]

        # EN: Case 3 - User seeing all three servers via role scope with server.update only on {Mid, Zeta}.
        # JA: ケース3 - ロールスコープで全サーバー閲覧可能かつ {Mid, Zeta} のみ編集可能なユーザーで Alpha を含めると拒否されること。
        reader_role = Role(id="r-reader-all", name="reader_all", description="", is_system_role=False)
        mixed_user = User(
            id="u-mixed", username="mixed_user", hashed_password=hash_password("Pass123!"), role="user"
        )
        db_session.add_all([reader_role, mixed_user])
        await db_session.flush()
        db_session.add(RolePermission(role_id=reader_role.id, permission_id=p_map["server.read"].id))
        db_session.add(RoleServerScope(role_id=reader_role.id, allow_all=True))
        db_session.add(UserRole(user_id=mixed_user.id, role_id=reader_role.id))
        for sid in ("srv-mid", "srv-zeta"):
            db_session.add(
                UserPermissionGrant(
                    user_id=mixed_user.id, permission_id=p_map["server.update"].id, effect="allow", server_id=sid
                )
            )
        await db_session.commit()

        app.dependency_overrides[get_current_user] = lambda: mixed_user
        ro_denied = await async_client.put(
            "/api/servers/reorder", json={"server_ids": ["srv-alpha", "srv-mid", "srv-zeta"]}
        )
        assert ro_denied.status_code == 403

        mixed_ok = await async_client.put("/api/servers/reorder", json={"server_ids": ["srv-zeta", "srv-mid"]})
        assert mixed_ok.status_code == 200
        assert [row["id"] for row in mixed_ok.json()] == ["srv-zeta", "srv-alpha", "srv-mid"]
    finally:
        if prev_override is not None:
            app.dependency_overrides[get_current_user] = prev_override
        else:
            app.dependency_overrides.pop(get_current_user, None)


@pytest.mark.asyncio
async def test_server_order_propagates_to_endpoints_and_services(
    async_client,
    db_session,
    admin_user,
    tmp_path: Path,
    monkeypatch,
):
    """
    EN: Verify customized server ordering propagates across metrics, transfer, SFTP scopes, and boot auto-start.
    JA: 保存されたカスタム並び順がメトリクス・ファイル転送・SFTP スコープ・起動時自動起動へ波及することを検証する。
    """
    servers_dir = tmp_path / "servers"
    await _seed_ordering_servers(db_session, servers_dir)

    desired = ["srv-mid", "srv-zeta", "srv-alpha"]
    resp = await async_client.put("/api/servers/reorder", json={"server_ids": desired})
    assert resp.status_code == 200

    # EN: Metrics endpoints follow customized server sort_order.
    # JA: 各メトリクス API がカスタム順を保持して返却すること。
    summary_resp = await async_client.get("/api/metrics/summary")
    assert summary_resp.status_code == 200
    assert [item["server_id"] for item in summary_resp.json()] == desired

    org_resp = await async_client.get("/api/metrics/org/summary")
    assert org_resp.status_code == 200
    assert [item["server_id"] for item in org_resp.json()["servers"]] == desired

    org_alias_resp = await async_client.get("/api/metrics/organization/summary")
    assert org_alias_resp.status_code == 200
    assert [item["server_id"] for item in org_alias_resp.json()["servers"]] == desired

    retention_resp = await async_client.get("/api/metrics/retention/policy")
    assert retention_resp.status_code == 200
    raw_targets = [t for t in retention_resp.json()["targets"] if t.get("layer") == "raw"]
    assert [t["server_id"] for t in raw_targets] == desired

    # EN: Eligible transfer destination servers follow customized server sort_order.
    # JA: ファイル転送先候補 API がカスタム順で返却すること。
    transfer_resp = await async_client.get("/api/transfer/eligible-servers")
    assert transfer_resp.status_code == 200
    assert [item["id"] for item in transfer_resp.json()] == desired

    # EN: SFTP server directory scopes follow customized server sort_order.
    # JA: SFTP 仮想スコープ構築結果がカスタム順を保持すること。
    scopes = await build_sftp_server_scopes(db_session, admin_user, str(servers_dir))
    assert [sc.server_id for sc in scopes] == desired

    # EN: Boot-time auto-start launches servers sequentially in customized sort_order.
    # JA: 起動時自動起動がカスタム並び順に従って順次サーバーを起動すること。
    started_ids: list[str] = []

    async def _fake_start(_session, server_id: str, *, unattended: bool = False):
        started_ids.append(server_id)
        return SimpleNamespace(ok=True, message="started")

    monkeypatch.setattr("services.server_lifecycle_service.find_active_port_conflict", AsyncMock(return_value=None))
    monkeypatch.setattr("services.server_lifecycle_service.find_first_busy_port", lambda _ports: None)
    monkeypatch.setattr("services.server_lifecycle_service.perform_server_start", _fake_start)
    monkeypatch.setattr("services.server_lifecycle_service.asyncio.sleep", AsyncMock())

    await auto_start_servers_on_boot(db_session)
    assert started_ids == desired


@pytest.mark.asyncio
async def test_next_sort_order_clone_and_migration_initializer(db_session, tmp_path: Path, monkeypatch):
    """
    EN: Verify next_server_sort_order appends cleanly on new/cloned servers and _initialize_server_sort_order is idempotent.
    JA: 新規・複製サーバーが末尾の sort_order を取得することと、初期マイグレーション関数が冪等であることを検証する。
    """
    assert await next_server_sort_order(db_session) == 0

    servers_root = tmp_path / "servers"
    src_dir = servers_root / "src_srv"
    src_dir.mkdir(parents=True)
    (src_dir / "server.properties").write_text("server-port=25565\n", encoding="utf-8")

    s1 = MinecraftServer(
        id="srv-orig",
        name="Orig",
        server_type="paper",
        mc_version="1.21.1",
        port=25565,
        directory=str(src_dir),
        sort_order=4,
    )
    db_session.add(s1)
    await db_session.commit()

    assert await next_server_sort_order(db_session) == 5

    monkeypatch.setattr("services.server_clone_service.settings.SERVERS_DIR", str(servers_root))
    cloned = await clone_server(db_session, "srv-orig", "cloned_srv", port_mode="auto")
    assert cloned.sort_order == 5
    assert os.path.isdir(cloned.directory)

    # EN: Verify _initialize_server_sort_order initializes rows stuck at 0 once, then preserves custom ordering.
    # JA: DB 初期化時の _initialize_server_sort_order が全件0行を連番化し、再実行時は既存順を維持することを検証する。
    mig_engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'mig_order.db'}")
    try:
        async with mig_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            t0 = datetime(2026, 2, 1, tzinfo=timezone.utc)
            await conn.execute(
                MinecraftServer.__table__.insert(),
                [
                    {"id": "s-b", "name": "B", "server_type": "paper", "sort_order": 0, "created_at": t0 + timedelta(seconds=2)},
                    {"id": "s-a", "name": "A", "server_type": "paper", "sort_order": 0, "created_at": t0 + timedelta(seconds=1)},
                    {"id": "s-c", "name": "C", "server_type": "paper", "sort_order": 0, "created_at": t0 + timedelta(seconds=3)},
                ],
            )
            await _initialize_server_sort_order(conn)
            rows = (await conn.execute(select(MinecraftServer.id, MinecraftServer.sort_order).order_by(MinecraftServer.sort_order.asc()))).all()
            assert [(r[0], r[1]) for r in rows] == [("s-a", 0), ("s-b", 1), ("s-c", 2)]

            # EN: Re-running when customized values exist must not overwrite existing sort_order.
            # JA: 非ゼロの並び順が存在する状態で再実行しても既存値が上書きされないこと。
            await conn.execute(
                MinecraftServer.__table__.update().where(MinecraftServer.id == "s-c").values(sort_order=99)
            )
            await _initialize_server_sort_order(conn)
            c_order = (await conn.execute(select(MinecraftServer.sort_order).where(MinecraftServer.id == "s-c"))).scalar_one()
            assert c_order == 99
    finally:
        await mig_engine.dispose()
