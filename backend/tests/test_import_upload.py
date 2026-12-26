# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests for chunked archive upload, folder manifest verification, and upload resume state.
JA: チャンク分割アーカイブアップロード、フォルダマニフェスト検証、および再開状態のテスト。
"""

import asyncio
import hashlib
import os
import sys

import pytest
from httpx import ASGITransport, AsyncClient

_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

import models  # noqa: E402, F401  (メタデータ登録)
from core.config import settings  # noqa: E402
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
    EN: Fixture assembling temporary DB, staging directory, and FastAPI app.
    JA: 一時DB、ステージング領域、およびFastAPIアプリを構成するフィクスチャ。
    """
    db_path = tmp_path / "test_import_upload.db"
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

    async def _seed():
        async with session_factory() as db:
            db.add(owner)
            await db.commit()

    asyncio.run(_seed())

    # ディスク容量を決定的にし (100GiB 空き扱い)、ステージングを一時
    # ディレクトリ配下へ隔離する (実行環境の実ディスク・FS に依存させない)。
    monkeypatch.setattr(svc, "_free_disk_bytes", lambda: 100 * 1024**3)
    servers_dir = tmp_path / "servers"
    servers_dir.mkdir()
    monkeypatch.setattr(settings, "SERVERS_DIR", str(servers_dir))
    monkeypatch.setattr("database.AsyncSessionLocal", session_factory)

    async def _get_db():
        async with session_factory() as session:
            yield session

    app = FastAPI()
    app.include_router(import_sessions.router, prefix="/api/v1/import", tags=["import"])
    app.dependency_overrides[get_db] = _get_db
    app.dependency_overrides[_REQUIRE_CREATE] = lambda: owner

    try:
        yield {"app": app, "sf": session_factory, "engine": engine, "owner": owner, "tmp": tmp_path}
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


def _file_headers(path: str, size: int, mtime) -> dict:
    return {
        "X-File-Path": path,
        "X-File-Size": str(size),
        "X-File-Last-Modified": str(mtime),
    }


async def _create_archive(client, total_bytes: int = 10) -> str:
    resp = await client.post(
        "/api/v1/import/sessions",
        json={"import_type": "archive", "file_name": "srv.zip", "total_bytes": total_bytes},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


_FOLDER_PAYLOAD = {
    "import_type": "folder",
    "manifest": {
        "files": [{"path": "srv/a.txt", "size": 5, "last_modified": 111}],
        "empty_dirs": ["srv/empty"],
        "total_files": 1,
        "total_bytes": 5,
    },
}


async def _create_folder(client) -> str:
    resp = await client.post("/api/v1/import/sessions", json=_FOLDER_PAYLOAD)
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def _archive_bin(session_id: str):
    return svc.staging_dir_for(session_id) / "archive.bin"


# ──────────────────────────────────────────────
# アーカイブ: チャンク順序拒否 ()
# ──────────────────────────────────────────────


def test_archive_chunk_order_rejected(app_ctx):
    """
    EN: Verify that out-of-order chunk uploads are rejected with 409 conflict.
    JA: 順序が前後したチャンクアップロードが409競合で拒否されることを検証する。
    """

    async def _run():
        async with _client(app_ctx["app"]) as client:
            sid = await _create_archive(client, total_bytes=10)
            resp = await client.put(
                f"/api/v1/import/sessions/{sid}/chunks",
                content=b"world",
                headers=_chunk_headers(1, b"world"),
            )
            return resp

    resp = asyncio.run(_run())
    assert resp.status_code == 409, resp.text
    assert resp.json()["detail"]["code"] == "IMPORT_CHUNK_ORDER"


# ──────────────────────────────────────────────
# アーカイブ: 再送冪等・完了遷移 ( / )
# ──────────────────────────────────────────────


def test_archive_chunk_idempotent_resend_and_complete(app_ctx):
    """
    EN: Verify that resending already received chunk is idempotent without duplication.
    JA: 受信済みチャンクの再送が重複追記されず冪等に成功することを検証する。
    """

    async def _run():
        async with _client(app_ctx["app"]) as client:
            sid = await _create_archive(client, total_bytes=10)
            r1 = await client.put(
                f"/api/v1/import/sessions/{sid}/chunks",
                content=b"hello",
                headers=_chunk_headers(0, b"hello"),
            )
            assert r1.status_code == 200, r1.text
            assert r1.json() == {"next_chunk_index": 1, "received_bytes": 5, "upload_complete": False}
            assert _archive_bin(sid).stat().st_size == 5

            # 同一チャンクの再送 → 冪等成功・ファイルサイズ不変
            r2 = await client.put(
                f"/api/v1/import/sessions/{sid}/chunks",
                content=b"hello",
                headers=_chunk_headers(0, b"hello"),
            )
            assert r2.status_code == 200, r2.text
            assert r2.json()["next_chunk_index"] == 1
            assert r2.json()["received_bytes"] == 5
            assert _archive_bin(sid).stat().st_size == 5

            # 次チャンクで受信完了
            r3 = await client.put(
                f"/api/v1/import/sessions/{sid}/chunks",
                content=b"world",
                headers=_chunk_headers(1, b"world"),
            )
            assert r3.status_code == 200, r3.text
            assert r3.json()["received_bytes"] == 10
            assert r3.json()["upload_complete"] is True
            assert _archive_bin(sid).read_bytes() == b"helloworld"

            # 完了時は必ず commit_pending (Part 05 前の安全な中間状態)
            g = await client.get(f"/api/v1/import/sessions/{sid}")
            assert g.status_code == 200, g.text
            assert g.json()["status"] == "commit_pending"

            # 完了後の追加 PUT は 409 IMPORT_INVALID_STATE
            r4 = await client.put(
                f"/api/v1/import/sessions/{sid}/chunks",
                content=b"x",
                headers=_chunk_headers(2, b"x"),
            )
            assert r4.status_code == 409, r4.text
            assert r4.json()["detail"]["code"] == "IMPORT_INVALID_STATE"

    asyncio.run(_run())


# ──────────────────────────────────────────────
# アーカイブ: ハッシュ不一致 ()
# ──────────────────────────────────────────────


def test_archive_chunk_hash_mismatch(app_ctx):
    """
    EN: Verify that chunk checksum mismatches are rejected with 400 error.
    JA: チャンクチェックサム不一致が400エラーで拒否されることを検証する。
    """

    async def _run():
        async with _client(app_ctx["app"]) as client:
            sid = await _create_archive(client, total_bytes=10)
            # 新規チャンクのハッシュ不一致 → 400 (追記されない)
            bad_headers = {
                "X-Chunk-Index": "0",
                "X-Chunk-SHA256": hashlib.sha256(b"other").hexdigest(),
                "X-Chunk-Size": "5",
            }
            r1 = await client.put(
                f"/api/v1/import/sessions/{sid}/chunks",
                content=b"hello",
                headers=bad_headers,
            )
            assert r1.status_code == 400, r1.text
            assert r1.json()["detail"]["code"] == "IMPORT_CHUNK_HASH_MISMATCH"
            assert not _archive_bin(sid).exists()

            # 正しいハッシュで受信
            r2 = await client.put(
                f"/api/v1/import/sessions/{sid}/chunks",
                content=b"hello",
                headers=_chunk_headers(0, b"hello"),
            )
            assert r2.status_code == 200, r2.text

            # 受信済みチャンクを異なる内容で再送 → 400 (冪等成功しない)
            r3 = await client.put(
                f"/api/v1/import/sessions/{sid}/chunks",
                content=b"HELLO",
                headers=_chunk_headers(0, b"HELLO"),
            )
            assert r3.status_code == 400, r3.text
            assert r3.json()["detail"]["code"] == "IMPORT_CHUNK_HASH_MISMATCH"
            assert _archive_bin(sid).read_bytes() == b"hello"

    asyncio.run(_run())


# ──────────────────────────────────────────────
# アーカイブ: 申告容量 110% 超過 ()
# ──────────────────────────────────────────────


def test_archive_declare_exceeded(app_ctx):
    """
    EN: Verify that total bytes exceeding declared limit are rejected with 413.
    JA: 申告サイズを超過するアップロードが413で拒否されることを検証する。
    """

    async def _run():
        async with _client(app_ctx["app"]) as client:
            sid = await _create_archive(client, total_bytes=10)
            data = b"x" * 12  # 上限 11 バイトを超過
            resp = await client.put(
                f"/api/v1/import/sessions/{sid}/chunks",
                content=data,
                headers=_chunk_headers(0, data),
            )
            return sid, resp

    sid, resp = asyncio.run(_run())
    assert resp.status_code == 413, resp.text
    assert resp.json()["detail"]["code"] == "IMPORT_DECLARE_EXCEEDED"
    # 書き込み前に拒否されるため中途ファイルは生成されない
    assert not _archive_bin(sid).exists()


# ──────────────────────────────────────────────
# アーカイブ: レジューム状態 ()
# ──────────────────────────────────────────────


def test_archive_resume_state(app_ctx):
    """
    EN: Verify that GET request returns next expected chunk index for upload resume.
    JA: GETリクエストで中断再開用の次回期待チャンクインデックスが返ることを検証する。
    """

    async def _run():
        async with _client(app_ctx["app"]) as client:
            sid = await _create_archive(client, total_bytes=10)
            await client.put(
                f"/api/v1/import/sessions/{sid}/chunks",
                content=b"hello",
                headers=_chunk_headers(0, b"hello"),
            )
            g = await client.get(f"/api/v1/import/sessions/{sid}")
            return g

    g = asyncio.run(_run())
    assert g.status_code == 200, g.text
    body = g.json()
    assert body["next_chunk_index"] == 1
    assert body["resume"] == {"next_chunk_index": 1}
    assert body["received_bytes"] == 5


# ──────────────────────────────────────────────
# フォルダ: マニフェスト突合 ()
# ──────────────────────────────────────────────


def test_folder_manifest_mismatch_path(app_ctx):
    """
    EN: Verify that unmanifested folder paths are rejected with 400.
    JA: マニフェストに定義のないフォルダパスが400で拒否されることを検証する。
    """

    async def _run():
        async with _client(app_ctx["app"]) as client:
            sid = await _create_folder(client)
            resp = await client.put(
                f"/api/v1/import/sessions/{sid}/chunks",
                content=b"",
                headers=_file_headers("srv/b.txt", 0, 1),
            )
            return resp

    resp = asyncio.run(_run())
    assert resp.status_code == 400, resp.text
    assert resp.json()["detail"]["code"] == "IMPORT_MANIFEST_MISMATCH"


def test_folder_path_traversal_rejected(app_ctx):
    """
    EN: Verify that path traversal in folder uploads is rejected for security.
    JA: フォルダアップロード内のパストラバーサルが安全のため拒否されることを検証する。
    """

    async def _run():
        async with _client(app_ctx["app"]) as client:
            sid = await _create_folder(client)
            resp = await client.put(
                f"/api/v1/import/sessions/{sid}/chunks",
                content=b"x",
                headers=_file_headers("..%2Fevil.txt", 1, 1),
            )
            return resp

    resp = asyncio.run(_run())
    assert resp.status_code == 400, resp.text
    assert resp.json()["detail"]["code"] == "IMPORT_VALIDATION"


def test_folder_source_changed_size(app_ctx):
    """
    EN: Verify that size mismatches against manifest trigger 409 error.
    JA: マニフェストとファイルサイズが不一致の場合に409エラーとなることを検証する。
    """

    async def _run():
        async with _client(app_ctx["app"]) as client:
            sid = await _create_folder(client)
            resp = await client.put(
                f"/api/v1/import/sessions/{sid}/chunks",
                content=b"1234",
                headers=_file_headers("srv/a.txt", 4, 111),
            )
            return resp

    resp = asyncio.run(_run())
    assert resp.status_code == 409, resp.text
    assert resp.json()["detail"]["code"] == "IMPORT_SOURCE_CHANGED"


def test_folder_source_changed_mtime(app_ctx):
    """
    EN: Verify that modification time mismatches trigger 409 error.
    JA: マニフェストと更新日時が不一致の場合に409エラーとなることを検証する。
    """

    async def _run():
        async with _client(app_ctx["app"]) as client:
            sid = await _create_folder(client)
            resp = await client.put(
                f"/api/v1/import/sessions/{sid}/chunks",
                content=b"hello",
                headers=_file_headers("srv/a.txt", 5, 999),
            )
            return resp

    resp = asyncio.run(_run())
    assert resp.status_code == 409, resp.text
    assert resp.json()["detail"]["code"] == "IMPORT_SOURCE_CHANGED"


# ──────────────────────────────────────────────
# フォルダ: 完了・冪等再送・レジューム・空フォルダ ( / )
# ──────────────────────────────────────────────


def test_folder_upload_complete_resume_and_empty_dirs(app_ctx):
    """
    EN: Verify that complete folder upload transitions state and preserves empty directories.
    JA: 全ファイル突合完了で状態が遷移し空ディレクトリも保持されることを検証する。
    """

    async def _run():
        async with _client(app_ctx["app"]) as client:
            sid = await _create_folder(client)
            r1 = await client.put(
                f"/api/v1/import/sessions/{sid}/chunks",
                content=b"hello",
                headers=_file_headers("srv/a.txt", 5, 111),
            )
            assert r1.status_code == 200, r1.text
            assert r1.json() == {"received_files": 1, "total_files": 1, "upload_complete": True}

            # 冪等再送 → 件数は増えない
            r2 = await client.put(
                f"/api/v1/import/sessions/{sid}/chunks",
                content=b"hello",
                headers=_file_headers("srv/a.txt", 5, 111),
            )
            # 完了後 (commit_pending) は状態遷移済みのため 409 となる
            assert r2.status_code == 409, r2.text

            g = await client.get(f"/api/v1/import/sessions/{sid}")
            assert g.status_code == 200, g.text
            body = g.json()
            assert body["status"] == "commit_pending"
            assert body["received_files"] == 1
            assert body["resume"] == {"received_files": ["srv/a.txt"]}
            return sid

    sid = asyncio.run(_run())
    # ステージングにファイルと空フォルダが作成されていること
    staging = svc.staging_dir_for(sid) / "payload"
    assert (staging / "srv" / "a.txt").read_bytes() == b"hello"
    assert (staging / "srv" / "empty").is_dir()


def test_folder_idempotent_resend_before_complete(app_ctx):
    """
    EN: Verify that resending files during active upload is idempotent.
    JA: アップロード中の同一ファイル再送が冪等であることを検証する。
    """
    payload = {
        "import_type": "folder",
        "manifest": {
            "files": [
                {"path": "srv/a.txt", "size": 5, "last_modified": 111},
                {"path": "srv/b.txt", "size": 3, "last_modified": 222},
            ],
            "empty_dirs": [],
            "total_files": 2,
            "total_bytes": 8,
        },
    }

    async def _run():
        async with _client(app_ctx["app"]) as client:
            resp = await client.post("/api/v1/import/sessions", json=payload)
            assert resp.status_code == 201, resp.text
            sid = resp.json()["id"]
            r1 = await client.put(
                f"/api/v1/import/sessions/{sid}/chunks",
                content=b"hello",
                headers=_file_headers("srv/a.txt", 5, 111),
            )
            assert r1.status_code == 200, r1.text
            assert r1.json() == {"received_files": 1, "total_files": 2, "upload_complete": False}
            # 同一ファイルの再送 → 冪等 (件数不変)
            r2 = await client.put(
                f"/api/v1/import/sessions/{sid}/chunks",
                content=b"hello",
                headers=_file_headers("srv/a.txt", 5, 111),
            )
            assert r2.status_code == 200, r2.text
            assert r2.json()["received_files"] == 1
            # レジューム状態
            g = await client.get(f"/api/v1/import/sessions/{sid}")
            assert g.json()["resume"] == {"received_files": ["srv/a.txt"]}
            # 残りを送信して完了
            r3 = await client.put(
                f"/api/v1/import/sessions/{sid}/chunks",
                content=b"bye",
                headers=_file_headers("srv/b.txt", 3, 222),
            )
            assert r3.status_code == 200, r3.text
            assert r3.json() == {"received_files": 2, "total_files": 2, "upload_complete": True}
            g2 = await client.get(f"/api/v1/import/sessions/{sid}")
            assert g2.json()["status"] == "commit_pending"

    asyncio.run(_run())


def test_folder_upload_concurrent_files_success(app_ctx):
    """同一 folder session に対して複数ファイルを並行 PUT しても競合せず安全に完了すること (REQ-001)。"""
    payload = {
        "import_type": "folder",
        "manifest": {
            "files": [
                {"path": "srv/f1.txt", "size": 4, "last_modified": 100},
                {"path": "srv/f2.txt", "size": 4, "last_modified": 100},
                {"path": "srv/f3.txt", "size": 4, "last_modified": 100},
                {"path": "srv/f4.txt", "size": 4, "last_modified": 100},
            ],
            "empty_dirs": [],
            "total_files": 4,
            "total_bytes": 16,
        },
    }

    async def _run():
        async with _client(app_ctx["app"]) as client:
            resp = await client.post("/api/v1/import/sessions", json=payload)
            assert resp.status_code == 201, resp.text
            sid = resp.json()["id"]

            async def _send(name: str):
                return await client.put(
                    f"/api/v1/import/sessions/{sid}/chunks",
                    content=b"test",
                    headers=_file_headers(name, 4, 100),
                )

            responses = await asyncio.gather(
                _send("srv/f1.txt"),
                _send("srv/f2.txt"),
                _send("srv/f3.txt"),
                _send("srv/f4.txt"),
            )
            for r in responses:
                assert r.status_code == 200, r.text

            # 最終セッション状態の確認
            g = await client.get(f"/api/v1/import/sessions/{sid}")
            assert g.status_code == 200
            data = g.json()
            assert data["received_files"] == 4
            assert data["received_bytes"] == 16
            assert data["status"] == "commit_pending"

    asyncio.run(_run())


def test_corrupt_archive_commit_fails_with_archive_invalid(app_ctx):
    """
    EN: Verify that committing corrupted archive fails with archive invalid error.
    JA: 破損アーカイブのコミットがアーカイブ破損エラーで失敗することを検証する。
    """
    # 先頭は PK\x03\x04 だが不正な ZIP データ
    corrupt_zip = b"PK\x03\x04" + b"\x00" * 30 + b"corrupt payload that is not a valid zip"
    payload = {
        "import_type": "archive",
        "file_name": "corrupt.zip",
        "total_bytes": len(corrupt_zip),
    }

    async def _run():
        async with _client(app_ctx["app"]) as client:
            resp = await client.post("/api/v1/import/sessions", json=payload)
            assert resp.status_code == 201, resp.text
            sid = resp.json()["id"]

            # チャンク送信
            r1 = await client.put(
                f"/api/v1/import/sessions/{sid}/chunks",
                content=corrupt_zip,
                headers=_chunk_headers(0, corrupt_zip),
            )
            assert r1.status_code == 200, r1.text

            # コミット実行
            commit_resp = await client.post(f"/api/v1/import/sessions/{sid}/commit", json={"eula_accepted": True})
            assert commit_resp.status_code == 200, commit_resp.text

            #  完了または失敗まで待機
            for _ in range(50):
                await asyncio.sleep(0.05)
                g = await client.get(f"/api/v1/import/sessions/{sid}")
                if g.json()["status"] in ("completed", "failed"):
                    break

            data = g.json()
            assert data["status"] == "failed"
            assert data["error"]["code"] == "IMPORT_ARCHIVE_INVALID"
            assert data["error"]["i18n_key"] == "api.import.archive_invalid"

    asyncio.run(_run())
