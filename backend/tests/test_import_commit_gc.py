"""[今回追加: インポート刷新 Part 05] コミット・状態遷移・復旧・GC・進捗のテスト。

パート指示書 P4-6 / P7 の観点どおり、以下を検証する。
  - コミット冪等 (2 回目の commit も成功し二重起動しない)
  - 両経路 (押下が先 / 完了が先) の Phase 4 一回性 (config_json.phase4_dispatched)
  - 再起動復旧 (Phase 4 永続化タスクのみ自動再開、uploading 系は interrupted、
    状態不明確も interrupted)
  - GC (30 分無更新 → interrupted / interrupted 7 日 → expired + 物理削除 /
    完了 7 日保持 → 論理削除 / failed・cancelled の残骸整理 /
    last_heartbeat 更新中は対象外)
  - 全体進捗 (§F-7 の重み / 直近 30 秒移動平均の速度・ETA / 3 点未満は None)
  - 通知センター統合 (完了・失敗通知の detail JSON)

テスト基盤は test_import_upload.py (Part 03) / test_import_phase4.py (Part 04)
のパターンを踏襲する。Phase 4 ワーカー本体はスタブ化し、起動の一回性と
引き渡される task_id / session_id を検証する (ワーカー内部処理は Part 04 の
テストで担保済み)。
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

from fastapi import FastAPI  # noqa: E402
from sqlalchemy import select  # noqa: E402
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine  # noqa: E402

import models  # noqa: E402, F401  (メタデータ登録)
from core.config import settings  # noqa: E402
from core.ids import new_uuid7  # noqa: E402
from database import Base, get_db  # noqa: E402
from models import AuditLog, ImportSession, ImportTask, Notification, User  # noqa: E402
from routers import import_sessions  # noqa: E402
from routers.import_sessions import _REQUIRE_CREATE  # noqa: E402
from services import import_phase4_worker  # noqa: E402
from services import import_session_service as svc  # noqa: E402

_TABLES = [
    User.__table__, AuditLog.__table__, models.MinecraftServer.__table__,
    ImportSession.__table__, ImportTask.__table__, Notification.__table__,
]


def _make_user(user_id: str, role: str = "user") -> User:
    return User(id=user_id, username=f"user-{user_id}", hashed_password="x", role=role, is_active=True)


@pytest.fixture()
def svc_ctx(tmp_path, monkeypatch):
    """サービス層テスト用: 一時 DB + セッションファクトリ差し替え + 一時 SERVERS_DIR。"""
    db_path = tmp_path / "test_import_commit_gc.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}")
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async def _create():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all, tables=_TABLES)
    asyncio.run(_create())

    monkeypatch.setattr("database.AsyncSessionLocal", session_factory)
    servers_dir = tmp_path / "servers"
    servers_dir.mkdir()
    monkeypatch.setattr(settings, "SERVERS_DIR", str(servers_dir))
    return {"sf": session_factory, "tmp": tmp_path, "servers_dir": servers_dir}


@pytest.fixture()
def app_ctx(tmp_path, monkeypatch):
    """API 経由テスト用: 一時 DB・一時ステージング・FastAPI アプリ + Phase 4 スタブ。"""
    db_path = tmp_path / "test_import_commit_api.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}")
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

    monkeypatch.setattr(svc, "_free_disk_bytes", lambda: 100 * 1024 ** 3)
    servers_dir = tmp_path / "servers"
    servers_dir.mkdir()
    monkeypatch.setattr(settings, "SERVERS_DIR", str(servers_dir))
    # maybe_dispatch_phase4 / compute_session_progress の DB セッションを差し替える
    monkeypatch.setattr("database.AsyncSessionLocal", session_factory)
    # Phase 4 ワーカー本体をスタブ化 (起動の一回性と引数を検証する)
    calls: list[dict] = []

    async def _stub_phase4(task_id, session_id):
        calls.append({"task_id": task_id, "session_id": session_id})

    monkeypatch.setattr(import_phase4_worker, "run_import_phase4", _stub_phase4)

    async def _get_db():
        async with session_factory() as session:
            yield session

    app = FastAPI()
    app.include_router(import_sessions.router, prefix="/api/v1/import", tags=["import"])
    app.dependency_overrides[get_db] = _get_db
    app.dependency_overrides[_REQUIRE_CREATE] = lambda: owner

    return {"app": app, "sf": session_factory, "engine": engine, "owner": owner,
            "other": other, "tmp": tmp_path, "servers_dir": servers_dir, "calls": calls}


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
        content=data, headers=_chunk_headers(index, data),
    )


def _new_session(user_id: str, **kwargs) -> ImportSession:
    defaults = dict(
        id=new_uuid7(), user_id=user_id, import_type="archive", status="created",
        target_server_name=f"srv-{new_uuid7()[:8]}", display_name="",
        total_bytes=0, received_bytes=0, total_files=0, received_files=0,
        next_chunk_index=0, commit_requested=False, config_json="{}",
    )
    defaults.update(kwargs)
    return ImportSession(**defaults)


# ──────────────────────────────────────────────
# コミット: 完了が先の経路 (REQ-006)
# ──────────────────────────────────────────────

def test_commit_after_complete_dispatches_once(app_ctx):
    """完了済みで commit → 即座に Phase 4 起動・task_id 応答。2 回目も冪等成功。"""
    async def _run():
        async with _client(app_ctx["app"]) as client:
            sid = await _create_archive(client, total_bytes=10)
            r1 = await _put_chunk(client, sid, 0, b"hello")
            assert r1.status_code == 200, r1.text
            r2 = await _put_chunk(client, sid, 1, b"world")
            assert r2.status_code == 200 and r2.json()["upload_complete"] is True
            # 未コミットのため Phase 4 は起動していない
            assert app_ctx["calls"] == []

            c1 = await client.post(f"/api/v1/import/sessions/{sid}/commit",
                                   json={"eula_accepted": True})
            assert c1.status_code == 200, c1.text
            body = c1.json()
            assert body["id"] == sid
            assert body["commit_requested"] is True
            assert body["task_id"]  # 即座に Phase 4 起動
            assert len(app_ctx["calls"]) == 1
            assert app_ctx["calls"][0]["task_id"] == body["task_id"]
            assert app_ctx["calls"][0]["session_id"] == sid

            # 2 回目の commit も冪等成功し、二重起動しない (一回性保証)
            c2 = await client.post(f"/api/v1/import/sessions/{sid}/commit",
                                   json={"eula_accepted": True})
            assert c2.status_code == 200, c2.text
            assert c2.json()["task_id"] == body["task_id"]
            assert len(app_ctx["calls"]) == 1

            async with app_ctx["sf"]() as db:
                session = await db.get(ImportSession, sid)
                config = json.loads(session.config_json)
                assert config["phase4_dispatched"] is True
                assert config["eula_accepted"] is True
                assert session.commit_requested is True
                # 1 インポート 1 親タスク (REQ-020)
                tasks = (await db.execute(
                    select(ImportTask).where(ImportTask.session_id == sid)
                )).scalars().all()
                assert len(tasks) == 1
                # 監査 import.commit は初回のみ記録 (冪等再送で増殖しない)
                audits = (await db.execute(
                    select(AuditLog).where(AuditLog.action == "import.commit")
                )).scalars().all()
                assert sum(1 for a in audits if sid in a.detail) == 1
    asyncio.run(_run())


# ──────────────────────────────────────────────
# コミット: 押下が先の経路 (REQ-006)
# ──────────────────────────────────────────────

def test_commit_during_upload_auto_dispatches_on_complete(app_ctx):
    """アップロード中に commit → 永続化され、完了と同時に Phase 4 へ一度だけ自動移行。"""
    async def _run():
        async with _client(app_ctx["app"]) as client:
            sid = await _create_archive(client, total_bytes=10)
            r1 = await _put_chunk(client, sid, 0, b"hello")
            assert r1.status_code == 200 and r1.json()["upload_complete"] is False

            # アップロード中に「インポートする」押下
            c1 = await client.post(f"/api/v1/import/sessions/{sid}/commit",
                                   json={"eula_accepted": False})
            assert c1.status_code == 200, c1.text
            assert c1.json()["commit_requested"] is True
            assert c1.json()["task_id"] is None  # 未完のため待機
            assert app_ctx["calls"] == []
            async with app_ctx["sf"]() as db:
                session = await db.get(ImportSession, sid)
                assert session.commit_requested is True  # 永続化

            # 完了と同時に Phase 4 へ一度だけ自動移行
            r2 = await _put_chunk(client, sid, 1, b"world")
            assert r2.status_code == 200 and r2.json()["upload_complete"] is True
            assert len(app_ctx["calls"]) == 1

            async with app_ctx["sf"]() as db:
                session = await db.get(ImportSession, sid)
                config = json.loads(session.config_json)
                assert config["phase4_dispatched"] is True

            # 完了後の再 commit も冪等 (二重起動しない)
            c2 = await client.post(f"/api/v1/import/sessions/{sid}/commit",
                                   json={"eula_accepted": False})
            assert c2.status_code == 200, c2.text
            assert len(app_ctx["calls"]) == 1
    asyncio.run(_run())


def test_commit_before_any_upload_waits_then_dispatches(app_ctx):
    """未アップロードで commit → 待機し、後のアップロード完了で自動移行する。"""
    async def _run():
        async with _client(app_ctx["app"]) as client:
            sid = await _create_archive(client, total_bytes=10)
            c1 = await client.post(f"/api/v1/import/sessions/{sid}/commit",
                                   json={"eula_accepted": True})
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
    """commit_requested=false でアップロード完了 → commit_pending で待機し起動しない。"""
    async def _run():
        async with _client(app_ctx["app"]) as client:
            sid = await _create_archive(client, total_bytes=10)
            await _put_chunk(client, sid, 0, b"hello")
            r2 = await _put_chunk(client, sid, 1, b"world")
            assert r2.json()["upload_complete"] is True
            assert app_ctx["calls"] == []  # Phase 4 は起動しない
            g = await client.get(f"/api/v1/import/sessions/{sid}")
            assert g.status_code == 200
            assert g.json()["status"] == "commit_pending"  # 待機
            assert g.json()["commit_requested"] is False
    asyncio.run(_run())


def test_commit_rejected_in_terminal_state(app_ctx):
    """キャンセル済みセッションへの commit は 409 IMPORT_INVALID_STATE。"""
    async def _run():
        async with _client(app_ctx["app"]) as client:
            sid = await _create_archive(client, total_bytes=10)
            d = await client.delete(f"/api/v1/import/sessions/{sid}")
            assert d.status_code == 200
            resp = await client.post(f"/api/v1/import/sessions/{sid}/commit",
                                     json={"eula_accepted": True})
            return resp
    resp = asyncio.run(_run())
    assert resp.status_code == 409
    assert resp.json()["detail"]["code"] == "IMPORT_INVALID_STATE"


def test_commit_other_user_404(app_ctx):
    """他人のセッションへの commit は 404 (存在秘匿)〔REQ-029〕。"""
    async def _run():
        async with _client(app_ctx["app"]) as client:
            sid = await _create_archive(client, total_bytes=10)
        app_ctx["app"].dependency_overrides[_REQUIRE_CREATE] = lambda: app_ctx["other"]
        async with _client(app_ctx["app"]) as client:
            return await client.post(f"/api/v1/import/sessions/{sid}/commit",
                                     json={"eula_accepted": True})
    resp = asyncio.run(_run())
    assert resp.status_code == 404
    assert resp.json()["detail"]["code"] == "IMPORT_NOT_FOUND"


# ──────────────────────────────────────────────
# 起動時復旧 (REQ-007)
# ──────────────────────────────────────────────

def test_recover_resumes_only_persisted_phase4(svc_ctx, monkeypatch):
    """Phase 4 永続化タスクのみ自動再開し、uploading 系は interrupted になる。

    - extracting + running タスク (archive) → 永続化 task_id で再開
    - processing + running タスク (directory) → 永続化 task_id で再開
    - uploading / created / commit_pending → interrupted
    - Phase 4 状態だが running タスクを持たない (状態不明確) → interrupted
    - completed はそのまま
    """
    calls: list[tuple] = []

    async def _stub(task_id, session_id):
        calls.append((task_id, session_id))

    monkeypatch.setattr(import_phase4_worker, "run_import_phase4", _stub)

    async def _run():
        async with svc_ctx["sf"]() as db:
            db.add(_make_user("u1"))
            s_resume = _new_session("u1", status="extracting", commit_requested=True,
                                    config_json=json.dumps({"phase4_dispatched": True}))
            s_local = _new_session("u1", import_type="directory", status="processing",
                                   commit_requested=True,
                                   config_json=json.dumps({"phase4_dispatched": True}))
            s_upload = _new_session("u1", status="uploading")
            s_created = _new_session("u1", status="created")
            s_pending = _new_session("u1", status="commit_pending")
            s_unknown = _new_session("u1", status="processing")  # running タスク無し
            s_done = _new_session("u1", status="completed",
                                  completed_at=datetime.now(timezone.utc))
            db.add_all([s_resume, s_local, s_upload, s_created, s_pending, s_unknown, s_done])
            db.add(ImportTask(task_id="task-resume", session_id=s_resume.id,
                              phase="extracting", status="running"))
            db.add(ImportTask(task_id="task-local", session_id=s_local.id,
                              phase="processing", status="running"))
            db.add(ImportTask(task_id="task-old", session_id=s_unknown.id,
                              phase="processing", status="done"))
            await db.commit()
            ids = {k: v.id for k, v in {
                "resume": s_resume, "local": s_local, "upload": s_upload,
                "created": s_created, "pending": s_pending, "unknown": s_unknown,
                "done": s_done}.items()}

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
    """cancelling で停止したセッションはキャンセル処理が完了する (冪等)。"""
    async def _run():
        async with svc_ctx["sf"]() as db:
            db.add(_make_user("u1"))
            s = _new_session("u1", status="cancelling", assigned_port=29998,
                             port_secondary=29998)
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
    """復旧を 2 回実行しても冪等 (interrupted は再処理されず、再開も二重にならない)。"""
    calls: list[tuple] = []

    async def _stub(task_id, session_id):
        calls.append((task_id, session_id))

    monkeypatch.setattr(import_phase4_worker, "run_import_phase4", _stub)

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
# GC (REQ-023)
# ──────────────────────────────────────────────

def test_gc_marks_stale_upload_interrupted(svc_ctx):
    """30 分無更新のアップロード系セッション → interrupted (ステージングは保持)。"""
    async def _run():
        async with svc_ctx["sf"]() as db:
            db.add(_make_user("u1"))
            stale = datetime.now(timezone.utc) - timedelta(minutes=31)
            s_stale = _new_session("u1", status="uploading", last_heartbeat=stale)
            s_pending = _new_session("u1", status="commit_pending", last_heartbeat=stale)
            s_fresh = _new_session("u1", status="uploading",
                                   last_heartbeat=datetime.now(timezone.utc))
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
    """last_heartbeat 更新中は 30 分超経過しても期限切れにしない (受入基準)。"""
    async def _run():
        async with svc_ctx["sf"]() as db:
            db.add(_make_user("u1"))
            # updated_at は古いが last_heartbeat が通信継続により更新されている
            s = _new_session("u1", status="uploading",
                             last_heartbeat=datetime.now(timezone.utc))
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
    """interrupted 7 日無操作 → expired + ステージング物理削除 + ポート解放。"""
    async def _run():
        async with svc_ctx["sf"]() as db:
            db.add(_make_user("u1"))
            old = datetime.now(timezone.utc) - timedelta(days=8)
            s_old = _new_session("u1", status="interrupted", assigned_port=29997,
                                 port_secondary=29997)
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
    """完了は 7 日保持 → 論理削除 (deleted_at。監査保持・物理行は残る)。"""
    async def _run():
        now = datetime.now(timezone.utc)
        async with svc_ctx["sf"]() as db:
            db.add(_make_user("u1"))
            s_old = _new_session("u1", status="completed",
                                 completed_at=now - timedelta(days=8))
            s_new = _new_session("u1", status="completed",
                                 completed_at=now - timedelta(days=1))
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
    """failed / cancelled のステージング残骸を整理する (状態は変更しない)。"""
    async def _run():
        async with svc_ctx["sf"]() as db:
            db.add(_make_user("u1"))
            s_failed = _new_session("u1", status="failed",
                                    failed_at=datetime.now(timezone.utc))
            s_cancelled = _new_session("u1", status="cancelled",
                                       cancelled_at=datetime.now(timezone.utc))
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
    """GC を連続実行しても冪等 (2 回目は状態を変えない)。"""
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
# 全体進捗 (REQ-020 / §F-7)
# ──────────────────────────────────────────────

def test_progress_upload_weight_and_phase_percent(svc_ctx):
    """upload 系の重み: uploading 50% → overall 30 (0-60 帯の半分)。"""
    session = ImportSession(id="prog-up-1", user_id="u1", import_type="archive",
                            status="uploading", total_bytes=100, received_bytes=50)
    prog = asyncio.run(svc.compute_session_progress(session))
    assert prog["phase"] == "uploading"
    assert prog["phase_percent"] == 50
    assert prog["overall_percent"] == 30


def test_progress_completed_is_100(svc_ctx):
    """完了は常に overall 100。"""
    session = ImportSession(id="prog-done-1", user_id="u1", import_type="archive",
                            status="completed")
    prog = asyncio.run(svc.compute_session_progress(session))
    assert prog == {"overall_percent": 100, "phase": "completed", "phase_percent": 100,
                    "bytes_per_sec": None, "eta_seconds": None}


def test_progress_terminal_states_are_zero(svc_ctx):
    """failed / cancelled / expired / interrupted は既知の重みが無く 0 を返す。"""
    for status in ("failed", "cancelled", "expired", "interrupted"):
        session = ImportSession(id=f"prog-term-{status}", user_id="u1",
                                import_type="archive", status=status)
        prog = asyncio.run(svc.compute_session_progress(session))
        assert prog["overall_percent"] == 0
        assert prog["phase"] == status


def test_progress_phase4_uses_import_task(svc_ctx):
    """Phase 4 系は import_tasks.progress_percent を使う (extract 60-80 帯)。"""
    async def _run():
        async with svc_ctx["sf"]() as db:
            db.add(_make_user("u1"))
            s = _new_session("u1", status="extracting")
            db.add(s)
            db.add(ImportTask(task_id="prog-task-1", session_id=s.id,
                              phase="extracting", status="running", progress_percent=50))
            await db.commit()
            sid = s.id
        session = ImportSession(id=sid, user_id="u1", import_type="archive",
                                status="extracting")
        return await svc.compute_session_progress(session)
    prog = asyncio.run(_run())
    assert prog["phase_percent"] == 50
    assert prog["overall_percent"] == 70  # 60 + (80-60)*50%


def test_progress_local_weights(svc_ctx):
    """local (directory) の重み: process 10-60。50% → overall 35。"""
    async def _run():
        async with svc_ctx["sf"]() as db:
            db.add(_make_user("u1"))
            s = _new_session("u1", import_type="directory", status="processing")
            db.add(s)
            db.add(ImportTask(task_id="prog-task-2", session_id=s.id,
                              phase="processing", status="running", progress_percent=50))
            await db.commit()
            sid = s.id
        session = ImportSession(id=sid, user_id="u1", import_type="directory",
                                status="processing")
        return await svc.compute_session_progress(session)
    prog = asyncio.run(_run())
    assert prog["phase_percent"] == 50
    assert prog["overall_percent"] == 35  # 10 + (60-10)*50%


def test_progress_speed_eta_moving_average(svc_ctx, monkeypatch):
    """速度・ETA は直近 30 秒の受信バイト移動平均。3 点未満は None〔補完 C-08〕。"""
    clock = [datetime(2026, 1, 1, tzinfo=timezone.utc)]
    monkeypatch.setattr(svc, "_utcnow", lambda: clock[0])
    session = ImportSession(id="prog-speed-1", user_id="u1", import_type="archive",
                            status="uploading", total_bytes=1000, received_bytes=0)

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
    """Phase 4 以降は受信が進まないため速度・ETA は None。"""
    session = ImportSession(id="prog-speed-2", user_id="u1", import_type="archive",
                            status="extracting", total_bytes=100, received_bytes=100)
    prog = asyncio.run(svc.compute_session_progress(session))
    assert prog["bytes_per_sec"] is None and prog["eta_seconds"] is None


# ──────────────────────────────────────────────
# 通知センター統合 (REQ-022)
# ──────────────────────────────────────────────

def test_notify_completed_and_failed(svc_ctx):
    """完了/失敗通知が既存 NotificationService IF で作成され detail JSON を持つ。"""
    async def _run():
        async with svc_ctx["sf"]() as db:
            db.add(_make_user("u1"))
            server = models.MinecraftServer(name="srv-done", server_type="vanilla", port=25565)
            db.add(server)
            await db.flush()
            session = _new_session("u1", status="completed",
                                   target_server_name="srv-done", server_id=server.id)
            db.add(session)
            await db.commit()

            await import_phase4_worker._notify_import_completed(
                db, session, server,
                {"warnings": [{"code": "unsafe_entry", "path": "../e", "detail": "x"}],
                 "sanitized": [{"from": "a:b", "to": "a_b"}], "eula_accepted": True},
            )
            await import_phase4_worker._notify_import_failed(
                db, session, "IMPORT_TOO_LARGE", "api.import.too_large", {"limit": 1},
            )

            rows = (await db.execute(select(Notification))).scalars().all()
            assert len(rows) == 2
            done = next(r for r in rows if r.title == "i18n:notif.import_completed")
            assert done.type == "import"
            assert done.server_id == server.id and done.user_id == "u1"
            detail = json.loads(done.detail)
            assert detail["server_name"] == "srv-done"  # 完了通知にサーバー名
            assert detail["port"] == 25565              # 完了通知に確定ポート
            assert detail["warnings_count"] == 1
            assert detail["sanitized"] == [{"from": "a:b", "to": "a_b"}]
            assert detail["eula_changed"] is True
            assert "name=srv-done" in done.message and "port=25565" in done.message

            failed = next(r for r in rows if r.title == "i18n:notif.import_failed")
            fdetail = json.loads(failed.detail)
            assert fdetail["error_code"] == "IMPORT_TOO_LARGE"
            assert fdetail["i18n_key"] == "api.import.too_large"
            assert fdetail["session_id"] == session.id  # 詳細導線
    asyncio.run(_run())
