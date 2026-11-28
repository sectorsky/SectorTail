# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests for import commit transitions, recovery, garbage collection, and progress tracking.
JA: インポートコミット状態遷移、障害復旧、ガベージコレクション、および進捗追跡のテスト。
"""

import asyncio
import hashlib
import json
import os
import sys
from datetime import datetime, timedelta, timezone

import pytest
from httpx import ASGITransport, AsyncClient

_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

import models  # noqa: E402, F401  (メタデータ登録)
from core.config import settings  # noqa: E402
from core.ids import new_uuid7  # noqa: E402
from database import Base, get_db  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from models import AuditLog, ImportSession, ImportTask, Notification, User  # noqa: E402
from routers import import_sessions  # noqa: E402
from routers.import_sessions import _REQUIRE_CREATE  # noqa: E402
from services import import_execution_worker  # noqa: E402
from services import import_session_service as svc  # noqa: E402
from sqlalchemy import select  # noqa: E402
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine  # noqa: E402
from sqlalchemy.pool import NullPool  # noqa: E402

_TABLES = [
    User.__table__,
    AuditLog.__table__,
    models.MinecraftServer.__table__,
    ImportSession.__table__,
    ImportTask.__table__,
    Notification.__table__,
]


def _make_user(user_id: str, role: str = "user") -> User:
    return User(id=user_id, username=f"user-{user_id}", hashed_password="x", role=role, is_active=True)


@pytest.fixture()
def svc_ctx(tmp_path, monkeypatch):
    """
    EN: Fixture for service-layer tests with isolated temporary DB and server directory.
    JA: 一時DBとサーバーディレクトリを用いたサービス層テスト用フィクスチャ。
    """
    db_path = tmp_path / "test_import_commit_gc.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}", poolclass=NullPool)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async def _create():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all, tables=_TABLES)

    asyncio.run(_create())

    monkeypatch.setattr("database.AsyncSessionLocal", session_factory)
    servers_dir = tmp_path / "servers"
    servers_dir.mkdir()
    monkeypatch.setattr(settings, "SERVERS_DIR", str(servers_dir))
    try:
        yield {"sf": session_factory, "tmp": tmp_path, "servers_dir": servers_dir}
    finally:
        asyncio.run(engine.dispose())


@pytest.fixture()
def app_ctx(tmp_path, monkeypatch):
    """
    EN: Fixture for API tests with isolated FastAPI app and staging directory.
    JA: 一時FastAPIアプリとステージング領域を用いたAPIテスト用フィクスチャ。
    """
    db_path = tmp_path / "test_import_commit_api.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}", poolclass=NullPool)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async def _create():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all, tables=_TABLES)

    asyncio.run(_create())

    owner = _make_user("owner-1")
    other = _make_user("other-1")

    async def _seed():
        async with session_factory() as db:
            db.add_all([owner, other])
            await db.commit()

    asyncio.run(_seed())

    monkeypatch.setattr(svc, "_free_disk_bytes", lambda: 100 * 1024**3)
    servers_dir = tmp_path / "servers"
    servers_dir.mkdir()
    monkeypatch.setattr(settings, "SERVERS_DIR", str(servers_dir))
    # maybe_dispatch_ / compute_session_progress の DB セッションを差し替える
    monkeypatch.setattr("database.AsyncSessionLocal", session_factory)
    # ワーカー本体をスタブ化 (起動の一回性と引数を検証する)
    calls: list[dict] = []

    async def _stub_worker(task_id, session_id):
        calls.append({"task_id": task_id, "session_id": session_id})

    monkeypatch.setattr(import_execution_worker, "run_import_execution", _stub_worker)

    async def _get_db():
        async with session_factory() as session:
            yield session

    app = FastAPI()
    app.include_router(import_sessions.router, prefix="/api/v1/import", tags=["import"])
    app.dependency_overrides[get_db] = _get_db
    app.dependency_overrides[_REQUIRE_CREATE] = lambda: owner

    try:
        yield {
            "app": app,
            "sf": session_factory,
            "engine": engine,
            "owner": owner,
            "other": other,
            "tmp": tmp_path,
            "servers_dir": servers_dir,
            "calls": calls,
        }
    finally:
        asyncio.run(engine.dispose())


def _client(app):
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


def _chunk_headers(index: int, data: bytes) -> dict:
    return {
        "X-Chunk-Index": str(index),
        "X-Chunk-SHA256": hashlib.sha256(data).hexdigest(),
        "X-Chunk-Size": str(len(data)),
    }


async def _create_archive(client, total_bytes: int = 10) -> str:
    resp = await client.post(
        "/api/v1/import/sessions",
        json={"import_type": "archive", "file_name": "srv.zip", "total_bytes": total_bytes},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


async def _put_chunk(client, sid: str, index: int, data: bytes):
    return await client.put(
        f"/api/v1/import/sessions/{sid}/chunks",
        content=data,
        headers=_chunk_headers(index, data),
    )


def _new_session(user_id: str, **kwargs) -> ImportSession:
    defaults = dict(
        id=new_uuid7(),
        user_id=user_id,
        import_type="archive",
        status="created",
        target_server_name=f"srv-{new_uuid7()[:8]}",
        display_name="",
        total_bytes=0,
        received_bytes=0,
        total_files=0,
        received_files=0,
        next_chunk_index=0,
        commit_requested=False,
        config_json="{}",
    )
    defaults.update(kwargs)
    return ImportSession(**defaults)


# ──────────────────────────────────────────────
# コミット: 完了が先の経路 ()
# ──────────────────────────────────────────────


def test_commit_after_complete_dispatches_once(app_ctx):
    """
    EN: Verify that committing completed session dispatches worker once idempotently.
    JA: 完了済みセッションへのコミットがワーカーを一度だけ冪等に起動することを検証する。
    """

    async def _run():
        async with _client(app_ctx["app"]) as client:
            sid = await _create_archive(client, total_bytes=10)
            r1 = await _put_chunk(client, sid, 0, b"hello")
            assert r1.status_code == 200, r1.text
            r2 = await _put_chunk(client, sid, 1, b"world")
            assert r2.status_code == 200 and r2.json()["upload_complete"] is True
            # 未コミットのため  は起動していない
            assert app_ctx["calls"] == []

            c1 = await client.post(f"/api/v1/import/sessions/{sid}/commit", json={"eula_accepted": True})
            assert c1.status_code == 200, c1.text
            body = c1.json()
            assert body["id"] == sid
            assert body["commit_requested"] is True
            assert body["task_id"]  # 即座に  起動
            assert len(app_ctx["calls"]) == 1
            assert app_ctx["calls"][0]["task_id"] == body["task_id"]
            assert app_ctx["calls"][0]["session_id"] == sid

            # 2 回目の commit も冪等成功し、二重起動しない (一回性保証)
            c2 = await client.post(f"/api/v1/import/sessions/{sid}/commit", json={"eula_accepted": True})
            assert c2.status_code == 200, c2.text
            assert c2.json()["task_id"] == body["task_id"]
            assert len(app_ctx["calls"]) == 1

            async with app_ctx["sf"]() as db:
                session = await db.get(ImportSession, sid)
                config = json.loads(session.config_json)
                assert config["phase4_dispatched"] is True
                assert config["eula_accepted"] is True
                assert session.commit_requested is True
                # 1 インポート 1 親タスク ()
                tasks = (await db.execute(select(ImportTask).where(ImportTask.session_id == sid))).scalars().all()
                assert len(tasks) == 1
                # 監査 import.commit は初回のみ記録 (冪等再送で増殖しない)
                audits = (await db.execute(select(AuditLog).where(AuditLog.action == "import.commit"))).scalars().all()
                assert sum(1 for a in audits if sid in a.detail) == 1

    asyncio.run(_run())


# ──────────────────────────────────────────────
# コミット: 押下が先の経路 ()
# ──────────────────────────────────────────────


def test_commit_during_upload_auto_dispatches_on_complete(app_ctx):
    """
    EN: Verify that commit requested during upload automatically transitions on completion.
    JA: アップロード中のコミット要求が完了時に自動移行することを検証する。
    """

    async def _run():
        async with _client(app_ctx["app"]) as client:
            sid = await _create_archive(client, total_bytes=10)
            r1 = await _put_chunk(client, sid, 0, b"hello")
            assert r1.status_code == 200 and r1.json()["upload_complete"] is False

            # アップロード中に「インポートする」押下
            c1 = await client.post(f"/api/v1/import/sessions/{sid}/commit", json={"eula_accepted": False})
            assert c1.status_code == 200, c1.text
            assert c1.json()["commit_requested"] is True
            assert c1.json()["task_id"] is None  # 未完のため待機
            assert app_ctx["calls"] == []
            async with app_ctx["sf"]() as db:
                session = await db.get(ImportSession, sid)
                assert session.commit_requested is True  # 永続化

            # 完了と同時に  へ一度だけ自動移行
            r2 = await _put_chunk(client, sid, 1, b"world")
            assert r2.status_code == 200 and r2.json()["upload_complete"] is True
            assert len(app_ctx["calls"]) == 1

            async with app_ctx["sf"]() as db:
                session = await db.get(ImportSession, sid)
                config = json.loads(session.config_json)
                assert config["phase4_dispatched"] is True

            # 完了後の再 commit も冪等 (二重起動しない)
            c2 = await client.post(f"/api/v1/import/sessions/{sid}/commit", json={"eula_accepted": False})
            assert c2.status_code == 200, c2.text
            assert len(app_ctx["calls"]) == 1

    asyncio.run(_run())


def test_commit_before_any_upload_waits_then_dispatches(app_ctx):
    """
    EN: Verify that early commit request waits and auto-dispatches once upload finishes.
    JA: 未アップロード時のコミット要求が待機し完了時に自動移行することを検証する。
    """

    async def _run():
        async with _client(app_ctx["app"]) as client:
            sid = await _create_archive(client, total_bytes=10)
            c1 = await client.post(f"/api/v1/import/sessions/{sid}/commit", json={"eula_accepted": True})
            assert c1.status_code == 200, c1.text
            assert c1.json()["task_id"] is None
            assert app_ctx["calls"] == []
            # アップロード完了で自動移行
            assert (await _put_chunk(client, sid, 0, b"hello")).status_code == 200
            r2 = await _put_chunk(client, sid, 1, b"world")
            assert r2.json()["upload_complete"] is True
            assert len(app_ctx["calls"]) == 1

    asyncio.run(_run())


def test_commit_waits_when_not_requested(app_ctx):
    """
    EN: Verify that completion without commit request transitions to commit_pending.
    JA: コミット未要求でのアップロード完了がcommit_pending状態へ遷移することを検証する。
    """

    async def _run():
        async with _client(app_ctx["app"]) as client:
            sid = await _create_archive(client, total_bytes=10)
            await _put_chunk(client, sid, 0, b"hello")
            r2 = await _put_chunk(client, sid, 1, b"world")
            assert r2.json()["upload_complete"] is True
            assert app_ctx["calls"] == []  #  は起動しない
            g = await client.get(f"/api/v1/import/sessions/{sid}")
            assert g.status_code == 200
            assert g.json()["status"] == "commit_pending"  # 待機
            assert g.json()["commit_requested"] is False

    asyncio.run(_run())


def test_commit_rejected_in_terminal_state(app_ctx):
    """
    EN: Verify that committing a cancelled or terminal session returns 409 conflict.
    JA: キャンセル済み等の終端状態セッションへのコミットが409競合を返すことを検証する。
    """

    async def _run():
        async with _client(app_ctx["app"]) as client:
            sid = await _create_archive(client, total_bytes=10)
            d = await client.delete(f"/api/v1/import/sessions/{sid}")
            assert d.status_code == 200
            resp = await client.post(f"/api/v1/import/sessions/{sid}/commit", json={"eula_accepted": True})
            return resp

    resp = asyncio.run(_run())
    assert resp.status_code == 409
    assert resp.json()["detail"]["code"] == "IMPORT_INVALID_STATE"


def test_commit_other_user_404(app_ctx):
    """
    EN: Verify that committing another user session returns 404 to avoid disclosure.
    JA: 他ユーザーのセッションへのコミットが存在秘匿のため404を返すことを検証する。
    """

    async def _run():
        async with _client(app_ctx["app"]) as client:
            sid = await _create_archive(client, total_bytes=10)
        app_ctx["app"].dependency_overrides[_REQUIRE_CREATE] = lambda: app_ctx["other"]
        async with _client(app_ctx["app"]) as client:
            return await client.post(f"/api/v1/import/sessions/{sid}/commit", json={"eula_accepted": True})

    resp = asyncio.run(_run())
    assert resp.status_code == 404
    assert resp.json()["detail"]["code"] == "IMPORT_NOT_FOUND"


# ──────────────────────────────────────────────
# 起動時復旧 ()
# ──────────────────────────────────────────────


def test_recover_resumes_only_persisted_phase4(svc_ctx, monkeypatch):
    """
    EN: Verify that recovery only auto-resumes persisted processing tasks, marking uploads interrupted.
    JA: 復旧処理が永続化タスクのみ再開しアップロード中セッションを中断扱いにすることを検証する。
    """
    calls: list[tuple] = []

    async def _stub(task_id, session_id):
        calls.append((task_id, session_id))

    monkeypatch.setattr(import_execution_worker, "run_import_execution", _stub)

    async def _run():
        async with svc_ctx["sf"]() as db:
            db.add(_make_user("u1"))
            s_resume = _new_session(
                "u1", status="extracting", commit_requested=True, config_json=json.dumps({"phase4_dispatched": True})
            )
            s_local = _new_session(
                "u1",
                import_type="directory",
                status="processing",
                commit_requested=True,
                config_json=json.dumps({"phase4_dispatched": True}),
            )
            s_upload = _new_session("u1", status="uploading")
            s_created = _new_session("u1", status="created")
            s_pending = _new_session("u1", status="commit_pending")
            s_unknown = _new_session("u1", status="processing")  # running タスク無し
            s_done = _new_session("u1", status="completed", completed_at=datetime.now(timezone.utc))
            db.add_all([s_resume, s_local, s_upload, s_created, s_pending, s_unknown, s_done])
            db.add(ImportTask(task_id="task-resume", session_id=s_resume.id, phase="extracting", status="running"))
            db.add(ImportTask(task_id="task-local", session_id=s_local.id, phase="processing", status="running"))
            db.add(ImportTask(task_id="task-old", session_id=s_unknown.id, phase="processing", status="done"))
            await db.commit()
            ids = {
                k: v.id
                for k, v in {
                    "resume": s_resume,
                    "local": s_local,
                    "upload": s_upload,
                    "created": s_created,
                    "pending": s_pending,
                    "unknown": s_unknown,
                    "done": s_done,
                }.items()
            }

        await svc.recover_sessions_on_startup()

        async with svc_ctx["sf"]() as db:
            assert (await db.get(ImportSession, ids["upload"])).status == "interrupted"
            assert (await db.get(ImportSession, ids["created"])).status == "interrupted"
            assert (await db.get(ImportSession, ids["pending"])).status == "interrupted"
            assert (await db.get(ImportSession, ids["unknown"])).status == "interrupted"
            assert (await db.get(ImportSession, ids["done"])).status == "completed"
            # 再開対象は状態を維持したまま (ワーカーが遷移を担う)
            assert (await db.get(ImportSession, ids["resume"])).status == "extracting"
            assert (await db.get(ImportSession, ids["local"])).status == "processing"
        return ids

    ids = asyncio.run(_run())
    # 永続化済み task_id で再開される (1 インポート 1 親タスクの維持)
    assert set(calls) == {("task-resume", ids["resume"]), ("task-local", ids["local"])}


def test_recover_completes_interrupted_cancelling(svc_ctx):
    """
    EN: Verify that recovery idempotently finishes sessions interrupted while cancelling.
    JA: キャンセル処理中に停止したセッションのキャンセルが冪等に完了することを検証する。
    """

    async def _run():
        async with svc_ctx["sf"]() as db:
            db.add(_make_user("u1"))
            s = _new_session("u1", status="cancelling", assigned_port=29998, port_secondary=29998)
            db.add(s)
            await db.commit()
            sid = s.id
        staging = svc.staging_dir_for(sid)
        (staging / "payload").mkdir(parents=True)
        (staging / "payload" / "x.bin").write_bytes(b"x")

        await svc.recover_sessions_on_startup()

        async with svc_ctx["sf"]() as db:
            row = await db.get(ImportSession, sid)
            assert row.status == "cancelled"
            assert row.assigned_port is None  # ポート解放
        assert not staging.exists()  # ステージング解放

    asyncio.run(_run())


def test_recover_is_idempotent(svc_ctx, monkeypatch):
    """
    EN: Verify that running recovery multiple times is strictly idempotent.
    JA: 復旧処理を連続実行しても状態が二重に変化せず冪等であることを検証する。
    """
    calls: list[tuple] = []

    async def _stub(task_id, session_id):
        calls.append((task_id, session_id))

    monkeypatch.setattr(import_execution_worker, "run_import_execution", _stub)

    async def _run():
        async with svc_ctx["sf"]() as db:
            db.add(_make_user("u1"))
            s = _new_session("u1", status="uploading")
            db.add(s)
            await db.commit()
        await svc.recover_sessions_on_startup()
        await svc.recover_sessions_on_startup()
        async with svc_ctx["sf"]() as db:
            assert (await db.get(ImportSession, s.id)).status == "interrupted"

    asyncio.run(_run())
    assert calls == []


# ──────────────────────────────────────────────
# GC ()
# ──────────────────────────────────────────────


def test_gc_marks_stale_upload_interrupted(svc_ctx):
    """
    EN: Verify that stale upload sessions without updates are transitioned to interrupted.
    JA: 一定時間更新のないアップロードセッションが中断状態へ移行することを検証する。
    """

    async def _run():
        async with svc_ctx["sf"]() as db:
            db.add(_make_user("u1"))
            stale = datetime.now(timezone.utc) - timedelta(minutes=31)
            s_stale = _new_session("u1", status="uploading", last_heartbeat=stale)
            s_pending = _new_session("u1", status="commit_pending", last_heartbeat=stale)
            s_fresh = _new_session("u1", status="uploading", last_heartbeat=datetime.now(timezone.utc))
            db.add_all([s_stale, s_pending, s_fresh])
            await db.commit()
            ids = (s_stale.id, s_pending.id, s_fresh.id)
        staging = svc.staging_dir_for(ids[0])
        staging.mkdir(parents=True)

        await svc.gc_import_sessions()

        async with svc_ctx["sf"]() as db:
            assert (await db.get(ImportSession, ids[0])).status == "interrupted"
            assert (await db.get(ImportSession, ids[1])).status == "interrupted"
            assert (await db.get(ImportSession, ids[2])).status == "uploading"
        # interrupted 化では物理削除しない (再開可能を維持)
        assert staging.exists()

    asyncio.run(_run())


def test_gc_skips_session_with_active_heartbeat(svc_ctx):
    """
    EN: Verify that sessions with active heartbeats are not expired by GC.
    JA: ハートビート更新中のセッションがGCで期限切れにならないことを検証する。
    """

    async def _run():
        async with svc_ctx["sf"]() as db:
            db.add(_make_user("u1"))
            # updated_at は古いが last_heartbeat が通信継続により更新されている
            s = _new_session("u1", status="uploading", last_heartbeat=datetime.now(timezone.utc))
            db.add(s)
            await db.commit()
            sid = s.id
            # updated_at を直接古い値へ更新 (last_heartbeat より古い状態を作る)
            row = await db.get(ImportSession, sid)
            row.updated_at = datetime.now(timezone.utc) - timedelta(hours=2)
            await db.commit()
        await svc.gc_import_sessions()
        async with svc_ctx["sf"]() as db:
            assert (await db.get(ImportSession, sid)).status == "uploading"

    asyncio.run(_run())


def test_gc_expires_old_interrupted_and_deletes_staging(svc_ctx):
    """
    EN: Verify that old interrupted sessions expire and their staging files are cleaned.
    JA: 古い中断セッションが期限切れとなりステージングファイルが削除されることを検証する。
    """

    async def _run():
        async with svc_ctx["sf"]() as db:
            db.add(_make_user("u1"))
            old = datetime.now(timezone.utc) - timedelta(days=8)
            s_old = _new_session("u1", status="interrupted", assigned_port=29997, port_secondary=29997)
            s_new = _new_session("u1", status="interrupted")
            db.add_all([s_old, s_new])
            await db.commit()
            ids = (s_old.id, s_new.id)
            # updated_at を判定用の古い値へ直接設定
            (await db.get(ImportSession, ids[0])).updated_at = old
            await db.commit()
        staging = svc.staging_dir_for(ids[0])
        staging.mkdir(parents=True)
        (staging / "archive.bin").write_bytes(b"x")

        await svc.gc_import_sessions()

        async with svc_ctx["sf"]() as db:
            old_row = await db.get(ImportSession, ids[0])
            assert old_row.status == "expired"
            assert old_row.assigned_port is None and old_row.port_secondary is None
            # 7 日未満の interrupted はそのまま
            assert (await db.get(ImportSession, ids[1])).status == "interrupted"
        assert not staging.exists()

    asyncio.run(_run())


def test_gc_completed_retention_logical_delete(svc_ctx):
    """
    EN: Verify that completed sessions are logically soft-deleted after retention window.
    JA: 保持期間を超過した完了セッションが論理削除されることを検証する。
    """

    async def _run():
        now = datetime.now(timezone.utc)
        async with svc_ctx["sf"]() as db:
            db.add(_make_user("u1"))
            s_old = _new_session("u1", status="completed", completed_at=now - timedelta(days=8))
            s_new = _new_session("u1", status="completed", completed_at=now - timedelta(days=1))
            db.add_all([s_old, s_new])
            await db.commit()
            ids = (s_old.id, s_new.id)

        await svc.gc_import_sessions()

        async with svc_ctx["sf"]() as db:
            old_row = await db.get(ImportSession, ids[0])
            assert old_row.deleted_at is not None  # 論理削除
            assert old_row.status == "completed"  # 状態は保持 (監査)
            new_row = await db.get(ImportSession, ids[1])
            assert new_row.deleted_at is None  # 保持期間内

    asyncio.run(_run())


def test_gc_cleans_failed_and_cancelled_staging(svc_ctx):
    """
    EN: Verify that staging files of failed and cancelled sessions are purged.
    JA: 失敗またはキャンセルされたセッションのステージング領域が整理されることを検証する。
    """

    async def _run():
        async with svc_ctx["sf"]() as db:
            db.add(_make_user("u1"))
            s_failed = _new_session("u1", status="failed", failed_at=datetime.now(timezone.utc))
            s_cancelled = _new_session("u1", status="cancelled", cancelled_at=datetime.now(timezone.utc))
            db.add_all([s_failed, s_cancelled])
            await db.commit()
            ids = (s_failed.id, s_cancelled.id)
        stagings = []
        for sid in ids:
            staging = svc.staging_dir_for(sid)
            staging.mkdir(parents=True)
            (staging / "leftover.bin").write_bytes(b"x")
            stagings.append(staging)

        await svc.gc_import_sessions()

        for staging in stagings:
            assert not staging.exists()
        async with svc_ctx["sf"]() as db:
            assert (await db.get(ImportSession, ids[0])).status == "failed"
            assert (await db.get(ImportSession, ids[1])).status == "cancelled"

    asyncio.run(_run())


def test_gc_is_idempotent(svc_ctx):
    """
    EN: Verify that GC execution is idempotent across repeated runs.
    JA: GC処理を繰り返し実行しても冪等であることを検証する。
    """

    async def _run():
        async with svc_ctx["sf"]() as db:
            db.add(_make_user("u1"))
            stale = datetime.now(timezone.utc) - timedelta(minutes=31)
            s = _new_session("u1", status="uploading", last_heartbeat=stale)
            db.add(s)
            await db.commit()
            sid = s.id
        await svc.gc_import_sessions()
        await svc.gc_import_sessions()
        async with svc_ctx["sf"]() as db:
            assert (await db.get(ImportSession, sid)).status == "interrupted"

    asyncio.run(_run())


# ──────────────────────────────────────────────
# 全体進捗 ( / §)
# ──────────────────────────────────────────────


def test_progress_upload_weight_and_phase_percent(svc_ctx):
    """
    EN: Verify calculation of upload weights and overall progress percentages.
    JA: アップロード進捗の重み付けと全体進捗パーセンテージ計算を検証する。
    """
    session = ImportSession(
        id="prog-up-1", user_id="u1", import_type="archive", status="uploading", total_bytes=100, received_bytes=50
    )
    prog = asyncio.run(svc.compute_session_progress(session))
    assert prog["phase"] == "uploading"
    assert prog["phase_percent"] == 50
    assert prog["overall_percent"] == 30


def test_progress_completed_is_100(svc_ctx):
    """
    EN: Verify that completed sessions report 100 overall progress.
    JA: 完了セッションの全体進捗率が常に100であることを検証する。
    """
    session = ImportSession(id="prog-done-1", user_id="u1", import_type="archive", status="completed")
    prog = asyncio.run(svc.compute_session_progress(session))
    assert prog == {
        "overall_percent": 100,
        "phase": "completed",
        "phase_percent": 100,
        "bytes_per_sec": None,
        "eta_seconds": None,
    }


def test_progress_terminal_states_are_zero(svc_ctx):
    """
    EN: Verify that terminal failed or cancelled sessions report consistent progress.
    JA: 終端状態のセッションが整合性のある進捗率を返すことを検証する。
    """
    for status in ("failed", "cancelled", "expired", "interrupted"):
        session = ImportSession(id=f"prog-term-{status}", user_id="u1", import_type="archive", status=status)
        prog = asyncio.run(svc.compute_session_progress(session))
        assert prog["overall_percent"] == 0
        assert prog["phase"] == status


def test_progress_phase4_uses_import_task(svc_ctx):
    """
    EN: Verify that processing phase uses progress percent from active import tasks.
    JA: 展開・登録処理においてインポートタスクの進捗率が反映されることを検証する。
    """

    async def _run():
        async with svc_ctx["sf"]() as db:
            db.add(_make_user("u1"))
            s = _new_session("u1", status="extracting")
            db.add(s)
            db.add(
                ImportTask(
                    task_id="prog-task-1", session_id=s.id, phase="extracting", status="running", progress_percent=50
                )
            )
            await db.commit()
            sid = s.id
        session = ImportSession(id=sid, user_id="u1", import_type="archive", status="extracting")
        return await svc.compute_session_progress(session)

    prog = asyncio.run(_run())
    assert prog["phase_percent"] == 50
    assert prog["overall_percent"] == 70  # 60 + (80-60)*50%


def test_progress_local_weights(svc_ctx):
    """
    EN: Verify calculation of local directory import progress weights.
    JA: ローカルディレクトリエクスポートの進捗重み付け計算を検証する。
    """

    async def _run():
        async with svc_ctx["sf"]() as db:
            db.add(_make_user("u1"))
            s = _new_session("u1", import_type="directory", status="processing")
            db.add(s)
            db.add(
                ImportTask(
                    task_id="prog-task-2", session_id=s.id, phase="processing", status="running", progress_percent=50
                )
            )
            await db.commit()
            sid = s.id
        session = ImportSession(id=sid, user_id="u1", import_type="directory", status="processing")
        return await svc.compute_session_progress(session)

    prog = asyncio.run(_run())
    assert prog["phase_percent"] == 50
    assert prog["overall_percent"] == 35  # 10 + (60-10)*50%


def test_progress_speed_eta_moving_average(svc_ctx, monkeypatch):
    """
    EN: Verify calculation of transfer speed and ETA based on moving averages.
    JA: 移動平均に基づく転送速度および残り予想時間の算出を検証する。
    """
    clock = [datetime(2026, 1, 1, tzinfo=timezone.utc)]
    monkeypatch.setattr(svc, "_utcnow", lambda: clock[0])
    session = ImportSession(
        id="prog-speed-1", user_id="u1", import_type="archive", status="uploading", total_bytes=1000, received_bytes=0
    )

    prog1 = asyncio.run(svc.compute_session_progress(session))
    assert prog1["bytes_per_sec"] is None and prog1["eta_seconds"] is None  # 1 点

    clock[0] += timedelta(seconds=10)
    session.received_bytes = 100
    prog2 = asyncio.run(svc.compute_session_progress(session))
    assert prog2["bytes_per_sec"] is None  # 2 点 (3 点未満)

    clock[0] += timedelta(seconds=10)
    session.received_bytes = 300
    prog3 = asyncio.run(svc.compute_session_progress(session))
    assert prog3["bytes_per_sec"] == 15.0  # (300-0) / 20s
    assert prog3["eta_seconds"] == int((1000 - 300) / 15.0)  # 46


def test_progress_speed_none_for_phase4(svc_ctx):
    """
    EN: Verify that speed and ETA return None once processing stage begins.
    JA: 展開処理開始後は転送速度とETAがNoneを返すことを検証する。
    """
    session = ImportSession(
        id="prog-speed-2", user_id="u1", import_type="archive", status="extracting", total_bytes=100, received_bytes=100
    )
    prog = asyncio.run(svc.compute_session_progress(session))
    assert prog["bytes_per_sec"] is None and prog["eta_seconds"] is None


# ──────────────────────────────────────────────
# 通知センター統合 ()
# ──────────────────────────────────────────────


def test_notify_completed_and_failed(svc_ctx):
    """完了/失敗通知が既存 NotificationService IF で作成され detail JSON を持つ。"""

    async def _run():
        async with svc_ctx["sf"]() as db:
            db.add(_make_user("u1"))
            server = models.MinecraftServer(name="srv-done", server_type="vanilla", port=25565)
            db.add(server)
            await db.flush()
            session = _new_session("u1", status="completed", target_server_name="srv-done", server_id=server.id)
            db.add(session)
            await db.commit()

            await import_execution_worker._notify_import_completed(
                db,
                session,
                server,
                {
                    "warnings": [{"code": "unsafe_entry", "path": "../e", "detail": "x"}],
                    "sanitized": [{"from": "a:b", "to": "a_b"}],
                    "eula_accepted": True,
                },
            )
            await import_execution_worker._notify_import_failed(
                db,
                session,
                "IMPORT_TOO_LARGE",
                "api.import.too_large",
                {"limit": 1},
            )

            rows = (await db.execute(select(Notification))).scalars().all()
            assert len(rows) == 2
            done = next(r for r in rows if r.title.startswith("i18n:notif.import_completed"))
            assert done.type == "import"
            assert done.server_id == server.id and done.user_id == "u1"
            detail = json.loads(done.detail)
            assert detail["server_name"] == "srv-done"  # 完了通知にサーバー名
            assert detail["port"] == 25565  # 完了通知に確定ポート
            assert detail["warnings_count"] == 1
            assert detail["sanitized"] == [{"from": "a:b", "to": "a_b"}]
            assert detail["eula_changed"] is True
            assert "name=srv-done" in done.title and "port=25565" in done.title

            failed = next(r for r in rows if r.title.startswith("i18n:notif.import_failed"))
            fdetail = json.loads(failed.detail)
            assert fdetail["error_code"] == "IMPORT_TOO_LARGE"
            assert fdetail["i18n_key"] == "api.import.too_large"
            assert fdetail["session_id"] == session.id  # 詳細導線

    asyncio.run(_run())
