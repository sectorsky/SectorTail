# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: API tests for import session creation, status inspection, pagination, and deletion.
JA: インポートセッションの作成、状態取得、ページング、および削除APIのテスト。
"""

import asyncio
import os
import sys

import pytest
from httpx import ASGITransport, AsyncClient

_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

import models  # noqa: E402, F401  (メタデータ登録)
from database import Base, get_db  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from models import AuditLog, ImportSession, User  # noqa: E402
from routers import import_sessions  # noqa: E402
from routers.import_sessions import _REQUIRE_CREATE  # noqa: E402
from services import import_session_service as svc  # noqa: E402
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine  # noqa: E402
from sqlalchemy.pool import NullPool  # noqa: E402


def _make_user(user_id: str, role: str = "user") -> User:
    return User(id=user_id, username=f"user-{user_id}", hashed_password="x", role=role, is_active=True)


@pytest.fixture()
def app_ctx(tmp_path, monkeypatch):
    """
    EN: Fixture setting up temporary DB and FastAPI test application.
    JA: 一時DBおよびFastAPIテストアプリケーションを構成するフィクスチャ。
    """
    db_path = tmp_path / "test_import_sessions.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}", poolclass=NullPool)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async def _create():
        async with engine.begin() as conn:
            await conn.run_sync(
                Base.metadata.create_all,
                tables=[
                    User.__table__,
                    AuditLog.__table__,
                    models.MinecraftServer.__table__,
                    ImportSession.__table__,
                    models.ImportTask.__table__,
                ],
            )

    asyncio.run(_create())

    owner = _make_user("owner-1")
    other = _make_user("other-1")
    admin = _make_user("admin-1", role="admin")

    async def _seed():
        async with session_factory() as db:
            db.add_all([owner, other, admin])
            await db.commit()

    asyncio.run(_seed())

    # ディスク容量を決定的にする (100GiB 空き扱い)
    monkeypatch.setattr(svc, "_free_disk_bytes", lambda: 100 * 1024**3)

    async def _get_db():
        async with session_factory() as session:
            yield session

    app = FastAPI()
    app.include_router(import_sessions.router, prefix="/api/v1/import", tags=["import"])
    app.dependency_overrides[get_db] = _get_db
    # 既定は「server.create 権限を持つ本人 (owner)」を返すスタブ。
    # ルータが使う依存関数オブジェクト (_REQUIRE_CREATE) と同一キーで上書きする。
    app.dependency_overrides[_REQUIRE_CREATE] = lambda: owner

    try:
        yield {"app": app, "sf": session_factory, "engine": engine, "owner": owner, "other": other, "admin": admin}
    finally:
        asyncio.run(engine.dispose())


def _client(app):
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


def _as_user(app_ctx, user):
    app_ctx["app"].dependency_overrides[_REQUIRE_CREATE] = lambda: user


_ARCHIVE_PAYLOAD = {"import_type": "archive", "file_name": "myserver.zip", "total_bytes": 1024 * 1024}
_FOLDER_PAYLOAD = {
    "import_type": "folder",
    "manifest": {
        "files": [{"path": "srv/world/level.dat", "size": 10, "last_modified": 1}],
        "empty_dirs": [],
        "total_files": 1,
        "total_bytes": 10,
    },
}


# ──────────────────────────────────────────────
# 作成 (archive / folder)
# ──────────────────────────────────────────────


def test_create_archive_session(app_ctx):
    """
    EN: Verify that creating an archive session returns 201 with UUID v7 and candidates.
    JA: アーカイブセッション作成が201ステータスとUUID v7および候補値を返すことを検証する。
    """

    async def _run():
        async with _client(app_ctx["app"]) as client:
            resp = await client.post("/api/v1/import/sessions", json=_ARCHIVE_PAYLOAD)
        return resp

    resp = asyncio.run(_run())
    assert resp.status_code == 201, resp.text
    body = resp.json()
    import uuid as _uuid

    assert _uuid.UUID(body["id"]).version == 7
    assert body["import_type"] == "archive"
    assert body["status"] == "created"
    assert body["suggested_name"] == "myserver"  # アーカイブ名から拡張子除去
    assert body["suggested_port"] in (25565, 25566)  # Java 起点ルール維持 (空きポート探索)
    assert body["port_secondary"] == body["suggested_port"]
    assert body["storage"]["sufficient"] is True
    assert body["limits"]["chunk_size_bytes"] == 8388608


def test_create_folder_session_suggested_name(app_ctx):
    """
    EN: Verify that folder session suggested name derives from top-level folder.
    JA: フォルダセッションの名前候補がトップレベルフォルダ名から導出されることを検証する。
    """

    async def _run():
        async with _client(app_ctx["app"]) as client:
            resp = await client.post("/api/v1/import/sessions", json=_FOLDER_PAYLOAD)
        return resp

    resp = asyncio.run(_run())
    assert resp.status_code == 201, resp.text
    assert resp.json()["suggested_name"] == "srv"


def test_create_persists_row_and_audit(app_ctx):
    """
    EN: Verify session creation persists created status row and records audit log.
    JA: セッション作成時にcreated行が永続化され監査ログが記録されることを検証する。
    """

    async def _run():
        async with _client(app_ctx["app"]) as client:
            resp = await client.post("/api/v1/import/sessions", json=_ARCHIVE_PAYLOAD)
        session_id = resp.json()["id"]
        async with app_ctx["sf"]() as db:
            row = await db.get(ImportSession, session_id)
            assert row is not None and row.status == "created"
            from sqlalchemy import select

            audits = (await db.execute(select(AuditLog).where(AuditLog.action == "import.create"))).scalars().all()
            assert any(session_id in a.detail for a in audits)

    asyncio.run(_run())


def test_create_rejects_invalid_type(app_ctx):
    """
    EN: Verify that invalid session types are rejected with 400 validation error.
    JA: 不正なセッション種別が400バリデーションエラーで拒否されることを検証する。
    """

    async def _run():
        async with _client(app_ctx["app"]) as client:
            # スキーマが Literal["archive","folder"] のため 422、
            # サービス層の型検証は directory を直接渡す経路で担保される。
            resp = await client.post("/api/v1/import/sessions", json={"import_type": "directory", "total_bytes": 1})
        return resp

    resp = asyncio.run(_run())
    assert resp.status_code == 422


def test_create_storage_exhausted(app_ctx, monkeypatch):
    """
    EN: Verify that insufficient storage space triggers 507 storage exhausted rejection.
    JA: ストレージ空き容量不足時に507エラーで拒否されることを検証する。
    """
    monkeypatch.setattr(svc, "_free_disk_bytes", lambda: 0)

    async def _run():
        async with _client(app_ctx["app"]) as client:
            resp = await client.post("/api/v1/import/sessions", json=_ARCHIVE_PAYLOAD)
        return resp

    resp = asyncio.run(_run())
    assert resp.status_code == 507
    assert resp.json()["detail"]["code"] == "IMPORT_STORAGE_EXHAUSTED"


# ──────────────────────────────────────────────
# GET / 権限 (本人 / 他人 / 管理者)
# ──────────────────────────────────────────────


def _create_session_sync(app_ctx) -> str:
    async def _run():
        async with _client(app_ctx["app"]) as client:
            resp = await client.post("/api/v1/import/sessions", json=_ARCHIVE_PAYLOAD)
        assert resp.status_code == 201, resp.text
        return resp.json()["id"]

    return asyncio.run(_run())


def test_get_owner_ok(app_ctx):
    """
    EN: Verify that owner GET request returns 200 and updates last heartbeat.
    JA: 所有者によるGETリクエストが200を返し最終ハートビートを更新することを検証する。
    """
    session_id = _create_session_sync(app_ctx)

    async def _run():
        async with _client(app_ctx["app"]) as client:
            resp = await client.get(f"/api/v1/import/sessions/{session_id}")
        return resp

    resp = asyncio.run(_run())
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["id"] == session_id
    assert body["last_heartbeat"] is not None
    assert body["progress"]["bytes_per_sec"] is None  # Part 05 で本実装


def test_get_other_user_404(app_ctx):
    """
    EN: Verify that accessing other users sessions returns 404 to avoid disclosure.
    JA: 他人のセッションへのアクセスが存在秘匿のため404を返すことを検証する。
    """
    session_id = _create_session_sync(app_ctx)
    _as_user(app_ctx, app_ctx["other"])

    async def _run():
        async with _client(app_ctx["app"]) as client:
            return await client.get(f"/api/v1/import/sessions/{session_id}")

    resp = asyncio.run(_run())
    assert resp.status_code == 404
    assert resp.json()["detail"]["code"] == "IMPORT_NOT_FOUND"


def test_get_admin_ok(app_ctx):
    """
    EN: Verify that administrator can retrieve import sessions belonging to any user.
    JA: 管理者は任意のユーザーに属するセッションを取得できることを検証する。
    """
    session_id = _create_session_sync(app_ctx)
    _as_user(app_ctx, app_ctx["admin"])

    async def _run():
        async with _client(app_ctx["app"]) as client:
            return await client.get(f"/api/v1/import/sessions/{session_id}")

    resp = asyncio.run(_run())
    assert resp.status_code == 200


# ──────────────────────────────────────────────
# PATCH (名前 409 / ポート 409 / 許可状態)
# ──────────────────────────────────────────────


def test_patch_rename_ok_and_audit(app_ctx):
    """
    EN: Verify renaming an import session succeeds and records rename audit log.
    JA: セッション改名が成功し改名監査ログが記録されることを検証する。
    """
    session_id = _create_session_sync(app_ctx)

    async def _run():
        async with _client(app_ctx["app"]) as client:
            resp = await client.patch(
                f"/api/v1/import/sessions/{session_id}", json={"target_server_name": "renamed-server"}
            )
        assert resp.status_code == 200, resp.text
        assert resp.json()["target_server_name"] == "renamed-server"
        async with app_ctx["sf"]() as db:
            from sqlalchemy import select

            audits = (await db.execute(select(AuditLog).where(AuditLog.action == "import.rename"))).scalars().all()
            assert any(session_id in a.detail for a in audits)

    asyncio.run(_run())


def test_patch_name_conflict_409(app_ctx):
    """
    EN: Verify renaming to an existing server name triggers 409 conflict.
    JA: 既存サーバー名への改名が409競合エラーとなることを検証する。
    """
    session_id = _create_session_sync(app_ctx)

    async def _run():
        # 既存サーバー名を登録
        async with app_ctx["sf"]() as db:
            db.add(models.MinecraftServer(name="existing-srv", server_type="vanilla", port=25600))
            await db.commit()
        async with _client(app_ctx["app"]) as client:
            return await client.patch(
                f"/api/v1/import/sessions/{session_id}", json={"target_server_name": "existing-srv"}
            )

    resp = asyncio.run(_run())
    assert resp.status_code == 409
    assert resp.json()["detail"]["code"] == "IMPORT_NAME_IN_USE"


def test_patch_port_conflict_409(app_ctx):
    """
    EN: Verify changing port to an in-use port triggers 409 conflict.
    JA: 使用中ポートへの変更が409競合エラーとなることを検証する。
    """
    session_id = _create_session_sync(app_ctx)
    other_id = None

    async def _run():
        nonlocal other_id
        # 別セッションがポートを予約済みの状態を作る
        async with _client(app_ctx["app"]) as client:
            resp = await client.post(
                "/api/v1/import/sessions", json={"import_type": "archive", "file_name": "b.zip", "total_bytes": 10}
            )
            other_id = resp.json()["id"]
            other_port = resp.json()["suggested_port"]
            resp2 = await client.patch(f"/api/v1/import/sessions/{session_id}", json={"assigned_port": other_port})
        return resp2

    resp = asyncio.run(_run())
    assert resp.status_code == 409
    assert resp.json()["detail"]["code"] == "IMPORT_PORT_UNAVAILABLE"
    assert other_id is not None


def test_patch_port_ok_and_audit(app_ctx):
    """
    EN: Verify updating to an available port succeeds and records audit log.
    JA: 空きポートへの変更が成功し監査ログが記録されることを検証する。
    """
    session_id = _create_session_sync(app_ctx)

    async def _run():
        async with _client(app_ctx["app"]) as client:
            resp = await client.patch(f"/api/v1/import/sessions/{session_id}", json={"assigned_port": 29999})
        assert resp.status_code == 200, resp.text
        assert resp.json()["assigned_port"] == 29999
        async with app_ctx["sf"]() as db:
            from sqlalchemy import select

            audits = (await db.execute(select(AuditLog).where(AuditLog.action == "import.port_change"))).scalars().all()
            assert any(session_id in a.detail for a in audits)

    asyncio.run(_run())


def test_patch_rejected_in_terminal_state(app_ctx):
    """
    EN: Verify that PATCH on cancelled or terminal session triggers 409 conflict.
    JA: キャンセル済みセッションへのPATCHが409競合となることを検証する。
    """
    session_id = _create_session_sync(app_ctx)

    async def _run():
        async with _client(app_ctx["app"]) as client:
            await client.delete(f"/api/v1/import/sessions/{session_id}")
            return await client.patch(f"/api/v1/import/sessions/{session_id}", json={"target_server_name": "x"})

    resp = asyncio.run(_run())
    assert resp.status_code == 409
    assert resp.json()["detail"]["code"] == "IMPORT_INVALID_STATE"


# ──────────────────────────────────────────────
# 一覧 (ページング / 権限)
# ──────────────────────────────────────────────


def test_list_paging(app_ctx):
    """
    EN: Verify that listing import sessions supports offset and limit pagination.
    JA: セッション一覧取得がオフセットとリミットによるページネーションをサポートすることを検証する。
    """

    async def _run():
        async with _client(app_ctx["app"]) as client:
            for i in range(3):
                resp = await client.post(
                    "/api/v1/import/sessions",
                    json={"import_type": "archive", "file_name": f"f{i}.zip", "total_bytes": 10},
                )
                assert resp.status_code == 201, resp.text
            page1 = await client.get("/api/v1/import/sessions", params={"offset": 0, "limit": 2})
            page2 = await client.get("/api/v1/import/sessions", params={"offset": 2, "limit": 2})
            over = await client.get("/api/v1/import/sessions", params={"limit": 101})
        return page1, page2, over

    page1, page2, over = asyncio.run(_run())
    assert page1.status_code == 200
    body1 = page1.json()
    assert body1["total"] == 3 and len(body1["items"]) == 2
    assert body1["limit"] == 2 and body1["offset"] == 0
    body2 = page2.json()
    assert len(body2["items"]) == 1 and body2["offset"] == 2
    assert over.status_code == 422  # limit 上限 100 超はバリデーションエラー


def test_list_only_own_for_non_admin(app_ctx):
    """
    EN: Verify that non-admin users only view their own sessions.
    JA: 一般ユーザーは自身のセッションのみ閲覧可能であることを検証する。
    """
    session_id = _create_session_sync(app_ctx)  # owner 作成

    async def _run():
        _as_user(app_ctx, app_ctx["other"])
        async with _client(app_ctx["app"]) as client:
            other_list = await client.get("/api/v1/import/sessions")
        _as_user(app_ctx, app_ctx["admin"])
        async with _client(app_ctx["app"]) as client:
            admin_list = await client.get("/api/v1/import/sessions")
        return other_list, admin_list

    other_list, admin_list = asyncio.run(_run())
    assert all(item["id"] != session_id for item in other_list.json()["items"])
    assert any(item["id"] == session_id for item in admin_list.json()["items"])


# ──────────────────────────────────────────────
# DELETE 冪等
# ──────────────────────────────────────────────


def test_delete_idempotent_and_releases(app_ctx):
    """
    EN: Verify that deleting an import session is idempotent and releases reserved ports.
    JA: セッション削除が冪等であり予約ポートが解放されることを検証する。
    """
    session_id = _create_session_sync(app_ctx)

    async def _run():
        async with _client(app_ctx["app"]) as client:
            first = await client.delete(f"/api/v1/import/sessions/{session_id}")
            second = await client.delete(f"/api/v1/import/sessions/{session_id}")
        async with app_ctx["sf"]() as db:
            row = await db.get(ImportSession, session_id)
            from sqlalchemy import select

            audits = (await db.execute(select(AuditLog).where(AuditLog.action == "import.cancel"))).scalars().all()
        return first, second, row, audits

    first, second, row, audits = asyncio.run(_run())
    assert first.status_code == 200 and second.status_code == 200
    assert first.json()["status"] == "cancelled"
    assert second.json()["status"] == "cancelled"  # 冪等
    assert row.assigned_port is None and row.port_secondary is None  # ポート解放
    assert any(session_id in a.detail for a in audits)


def test_delete_releases_port_for_reuse(app_ctx):
    """
    EN: Verify that released port becomes available for subsequent reservations.
    JA: 解放されたポートが後続のセッション予約で再利用可能になることを検証する。
    """

    async def _run():
        async with _client(app_ctx["app"]) as client:
            resp = await client.post("/api/v1/import/sessions", json=_ARCHIVE_PAYLOAD)
            session_id = resp.json()["id"]
            port = resp.json()["suggested_port"]
            await client.delete(f"/api/v1/import/sessions/{session_id}")
            resp2 = await client.post(
                "/api/v1/import/sessions", json={"import_type": "archive", "file_name": "c.zip", "total_bytes": 10}
            )
        return port, resp2

    port, resp2 = asyncio.run(_run())
    assert resp2.status_code == 201, resp2.text
    assert resp2.json()["suggested_port"] == port  # 解放された起点ポートが再利用される


def test_create_session_duplicate_archive_autonumbers(app_ctx):
    """
    EN: Verify that duplicate archive names are automatically numbered to avoid collisions.
    JA: 重複するアーカイブ名が自動採番され衝突を回避することを検証する。
    """

    async def _setup():
        async with app_ctx["sf"]() as db:
            srv1 = models.MinecraftServer(
                id="srv-dup-1",
                name="bedrock-server-1.26.51.1-3",
                directory="/tmp/bedrock-server-1.26.51.1-3",
                server_type="bedrock",
                port=19132,
                status="stopped",
            )
            srv2 = models.MinecraftServer(
                id="srv-dup-2",
                name="bedrock-server-1.26.51.1-3-2",
                directory="/tmp/bedrock-server-1.26.51.1-3-2",
                server_type="bedrock",
                port=19134,
                status="stopped",
            )
            db.add_all([srv1, srv2])
            await db.commit()

    asyncio.run(_setup())

    async def _run():
        async with _client(app_ctx["app"]) as client:
            resp = await client.post(
                "/api/v1/import/sessions",
                json={
                    "import_type": "archive",
                    "file_name": "bedrock-server-1.26.51.1-3.zip",
                    "total_bytes": 1000,
                },
            )
            session_id = resp.json()["id"]

            # 明示的に既存の名前を PATCH 指定した場合は 409
            patch_resp = await client.patch(
                f"/api/v1/import/sessions/{session_id}",
                json={
                    "target_server_name": "bedrock-server-1.26.51.1-3",
                },
            )
        async with app_ctx["sf"]() as db:
            # 既存サーバーが変更されていないことを確認
            s1 = await db.get(models.MinecraftServer, "srv-dup-1")
            s2 = await db.get(models.MinecraftServer, "srv-dup-2")
            assert s1.name == "bedrock-server-1.26.51.1-3"
            assert s2.name == "bedrock-server-1.26.51.1-3-2"
        return resp, patch_resp

    resp, patch_resp = asyncio.run(_run())
    assert resp.status_code == 201, resp.text
    # 既存の "bedrock-server-1.26.51.1-3" と "-2" が使用済みのため "-3" が候補になること
    assert resp.json()["suggested_name"] == "bedrock-server-1.26.51.1-3-3"
    assert patch_resp.status_code == 409
    assert patch_resp.json()["detail"]["code"] == "IMPORT_NAME_IN_USE"
