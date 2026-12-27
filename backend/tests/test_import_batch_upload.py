# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests for folder imports that register files in pages and send them in batches, including resuming and cleanup.
JA: ファイルをページ単位で登録してまとめて送るフォルダ取り込みの、再開と後片付けを含むテスト。
"""

import asyncio
import json
import os
import struct
import sys
import zipfile

import pytest
from httpx import ASGITransport, AsyncClient

_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from core.config import settings  # noqa: E402
from core.ids import new_uuid7  # noqa: E402
from database import Base, get_db  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from models import AuditLog, ImportSession, ImportTask, MinecraftServer, User  # noqa: E402
from routers import import_local, import_sessions  # noqa: E402
from routers.import_sessions import _REQUIRE_CREATE  # noqa: E402
from services import import_session_service as svc  # noqa: E402
from services import import_state_store as state_store  # noqa: E402
from services.import_engine.safety import sanitize_windows_name  # noqa: E402
from services.import_state_store import BatchPart, ImportStateStore, ListedFile, StorageFull  # noqa: E402
from sqlalchemy import select  # noqa: E402
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine  # noqa: E402
from sqlalchemy.pool import NullPool  # noqa: E402

_API = "/api/v1/import/sessions"


@pytest.fixture()
def ctx(tmp_path, monkeypatch):
    """
    EN: Isolated application, database, and servers folder.
    JA: 隔離したアプリ・データベース・サーバーフォルダ。
    """
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'batch.db'}", poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    users = {
        name: User(id=name, username=name, hashed_password="x", role=role, is_active=True)
        for name, role in (("owner", "user"), ("other", "user"))
    }

    async def _setup():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with factory() as db:
            db.add_all(users.values())
            await db.commit()

    asyncio.run(_setup())
    servers = tmp_path / "servers"
    servers.mkdir()
    free = {"bytes": 100 * 1024**3}
    monkeypatch.setattr(svc, "_free_disk_bytes", lambda: free["bytes"])
    monkeypatch.setattr(settings, "SERVERS_DIR", str(servers))
    monkeypatch.setattr("database.AsyncSessionLocal", factory)

    async def _get_db():
        async with factory() as session:
            yield session

    app = FastAPI()
    app.include_router(import_sessions.router, prefix="/api/v1/import")
    app.include_router(import_local.router, prefix="/api/v1/import")
    app.dependency_overrides[get_db] = _get_db
    current = {"user": users["owner"]}
    app.dependency_overrides[_REQUIRE_CREATE] = lambda: current["user"]
    app.dependency_overrides[import_local._REQUIRE_CREATE] = lambda: current["user"]
    try:
        yield {"app": app, "sf": factory, "servers": servers, "free": free, "users": users, "current": current}
    finally:
        asyncio.run(engine.dispose())


async def finish_background_work() -> None:
    """
    EN: A finished job still sends its notification and removes its working folder in the background. Ending the event loop
        before that would cancel both, so wait for them, including those that start another one.
    JA: ジョブが完了した後も、通知の送信と作業フォルダの削除は裏で続く。先にイベントループを終えるとどちらも
        取り消されるため、そこからさらに始まる処理も含めて、終わるのを待つ。
    """
    while others := asyncio.all_tasks() - {asyncio.current_task()}:
        _, unfinished = await asyncio.wait(others, timeout=20)
        assert not unfinished, unfinished


def _run(ctx, scenario):
    async def _main():
        async with AsyncClient(transport=ASGITransport(app=ctx["app"]), base_url="http://test") as client:
            result = await scenario(client)
        await finish_background_work()
        return result

    return asyncio.run(_main())


def _batch(parts: list[tuple[int, int, bytes]]) -> bytes:
    header = json.dumps([[file_id, offset, len(data)] for file_id, offset, data in parts]).encode()
    return struct.pack(">I", len(header)) + header + b"".join(data for _, _, data in parts)


async def _create(client, name="srv", files=2, size=10) -> str:
    resp = await client.post(
        _API, json={"import_type": "folder", "folder_name": name, "total_files": files, "total_bytes": size}
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


async def _register(client, sid, files, *, scan="s1", final=True, dirs=()):
    return await client.post(
        f"{_API}/{sid}/files",
        json={"scan": scan, "files": files, "empty_dirs": list(dirs), "final": final},
    )


async def _send(client, sid, parts):
    return await client.put(f"{_API}/{sid}/batch", content=_batch(parts))


async def _wait_for(client, sid, *statuses):
    for _ in range(100):
        body = (await client.get(f"{_API}/{sid}")).json()
        if body["status"] in statuses:
            return body
        await asyncio.sleep(0.05)
    raise AssertionError(f"still {body['status']}: {body}")


def _payload(sid):
    return svc.staging_dir_for(sid) / "payload"


def test_batches_split_files_and_complete(ctx):
    """
    EN: Small files, an empty file, an empty folder, and a file sent in parts all arrive unchanged.
    JA: 小さなファイル・空のファイル・空のフォルダ・分割したファイルが、すべて元のまま届くことを検証する。
    """

    async def scenario(client):
        sid = await _create(client, files=3)
        files = [["srv/a.txt", 5, 1.0], ["srv/world/big.bin", 6, 2.0], ["srv/empty.txt", 0, 3.0]]
        listed = (await _register(client, sid, files, dirs=["srv/none"])).json()
        a, big, empty = (file_id for file_id, _ in listed["files"])
        assert listed["upload_complete"] is False
        first = await _send(client, sid, [(a, 0, b"hello"), (empty, 0, b""), (big, 0, b"abc")])
        assert first.status_code == 200, first.text
        assert first.json()["received_files"] == 2 and first.json()["received_bytes"] == 8
        repeated = await _send(client, sid, [(a, 0, b"hello"), (big, 0, b"abc")])
        assert repeated.json()["received_bytes"] == 8
        last = await _send(client, sid, [(big, 3, b"def")])
        assert last.json()["upload_complete"] is True
        body = (await client.get(f"{_API}/{sid}")).json()
        assert body["status"] == "commit_pending" and body["upload_complete"] is True
        assert body["resume"] == {} and "lists_received_files" not in body["config"]
        return sid

    payload = _payload(_run(ctx, scenario)) / "srv"
    assert (payload / "a.txt").read_bytes() == b"hello"
    assert (payload / "world" / "big.bin").read_bytes() == b"abcdef"
    assert (payload / "empty.txt").read_bytes() == b""
    assert (payload / "none").is_dir()


def test_rejects_bad_batches_without_side_effects(ctx):
    """
    EN: Gaps, unknown files, excess data, and malformed bodies are rejected and change nothing.
    JA: 欠落・未知のファイル・超過データ・壊れた本文は拒否され、何も変化しないことを検証する。
    """

    async def scenario(client):
        sid = await _create(client)
        early = await _send(client, sid, [(1, 0, b"x")])
        assert early.status_code == 409
        file_id = (await _register(client, sid, [["srv/a", 5, 1.0]])).json()["files"][0][0]
        gap = await _send(client, sid, [(file_id, 3, b"lo")])
        assert gap.status_code == 409
        assert gap.json()["detail"] == {
            "code": "IMPORT_CHUNK_ORDER",
            "i18n_key": "api.import.chunk_order",
            "params": {"file_id": file_id, "expected": 0},
        }
        assert (await _send(client, sid, [(999, 0, b"x")])).status_code == 409
        assert (await _send(client, sid, [(file_id, 0, b"too long")])).status_code == 409
        for body in (b"", b"\x00\x00", struct.pack(">I", 99) + b"[]", struct.pack(">I", 2) + b"[]", b"\xff" * 8):
            assert (await client.put(f"{_API}/{sid}/batch", content=body)).status_code == 400
        wrong_length = struct.pack(">I", 9) + b"[[1,0,4]]" + b"abc"
        assert (await client.put(f"{_API}/{sid}/batch", content=wrong_length)).status_code == 400
        assert (await client.get(f"{_API}/{sid}")).json()["received_bytes"] == 0
        return sid

    assert not (_payload(_run(ctx, scenario)) / "srv").exists()


def test_batch_size_limit(ctx, monkeypatch):
    """
    EN: A request larger than the configured size is rejected before it is stored.
    JA: 設定サイズを超えるリクエストが、保存前に拒否されることを検証する。
    """
    monkeypatch.setattr(settings, "IMPORT_CHUNK_SIZE_BYTES", 16)

    async def scenario(client):
        sid = await _create(client)
        resp = await client.put(f"{_API}/{sid}/batch", content=b"x" * (16 + 64 * 1024 + 5))
        assert resp.status_code == 413

    _run(ctx, scenario)


@pytest.mark.parametrize("path", ["../evil", "srv/../../evil", "/", "srv/..", "a\\..\\..\\b"])
def test_rejects_paths_outside_the_folder(ctx, path):
    """
    EN: A listed path cannot leave the folder being received.
    JA: 一覧のパスで、受信先フォルダの外を指定できないことを検証する。
    """

    async def scenario(client):
        sid = await _create(client)
        assert (await _register(client, sid, [[path, 1, 1.0]])).status_code == 400
        assert (await _register(client, sid, [["ok", 1, 1.0]], dirs=[path])).status_code == 400

    _run(ctx, scenario)


@pytest.mark.parametrize("name", ["../evil", "a/b", "..", ".", ".import-staging", ".Import-Staging.", "a\\b"])
def test_rejects_server_names_outside_the_servers_folder(ctx, name):
    """
    EN: Neither the suggested nor an edited name can place the server elsewhere.
    JA: 候補の名前でも変更後の名前でも、サーバーを別の場所に配置できないことを検証する。
    """

    async def scenario(client):
        body = {"import_type": "folder", "folder_name": name, "total_files": 1, "total_bytes": 1}
        assert (await client.post(_API, json=body)).status_code == 400
        sid = await _create(client)
        assert (await client.patch(f"{_API}/{sid}", json={"target_server_name": name})).status_code == 400

    _run(ctx, scenario)


def test_choosing_the_folder_again_resumes(ctx):
    """
    EN: A new scan keeps matching files, restarts changed ones, and drops files that no longer exist.
    JA: 選び直すと、一致するファイルは引き継ぎ、変わったファイルは最初から、なくなったファイルは削除される。
    """

    async def scenario(client):
        sid = await _create(client, files=4)
        files = [["same", 2, 1.0], ["changed", 6, 1.0], ["gone", 2, 1.0], ["partial", 4, 1.0]]
        ids = [item[0] for item in (await _register(client, sid, files)).json()["files"]]
        await _send(client, sid, [(ids[0], 0, b"ok"), (ids[1], 0, b"abcdef"), (ids[2], 0, b"no"), (ids[3], 0, b"12")])
        async with ctx["sf"]() as db:
            (await db.get(ImportSession, sid)).status = "interrupted"
            await db.commit()

        files = [["same", 2, 1.0], ["changed", 3, 2.0], ["partial", 4, 1.0]]
        page = await _register(client, sid, files[:1], scan="s2", final=False)
        assert page.json()["files"] == [[ids[0], 2]]
        assert (await _send(client, sid, [(ids[3], 2, b"34")])).status_code == 200
        page = (await _register(client, sid, files[1:], scan="s2")).json()
        assert page["files"] == [[ids[1], 0], [ids[3], 4]]
        assert page["total_files"] == 3 and page["received_files"] == 2
        done = await _send(client, sid, [(ids[1], 0, b"new")])
        assert done.json()["upload_complete"] is True
        return sid

    payload = _payload(_run(ctx, scenario))
    assert (payload / "changed").read_bytes() == b"new"
    assert (payload / "partial").read_bytes() == b"1234"
    assert not (payload / "gone").exists()


def test_files_damaged_on_disk_are_requested_again(ctx):
    """
    EN: Files shorter than recorded, as after a power failure, are not treated as received.
    JA: 停電後のように記録より短くなったファイルが、受信済みとして扱われないことを検証する。
    """

    async def scenario(client):
        sid = await _create(client)
        files = [["a", 4, 1.0], ["b", 1, 1.0]]
        first = (await _register(client, sid, files)).json()["files"][0][0]
        await _send(client, sid, [(first, 0, b"full")])
        (_payload(sid) / "a").write_bytes(b"")
        assert (await _register(client, sid, files, scan="s2")).json()["files"][0] == [first, 0]

    _run(ctx, scenario)


def test_unreadable_files_wait_for_the_user(ctx):
    """
    EN: Nothing is left out silently: the import waits until the user skips the files, and the choice is recorded.
    JA: 黙って省かれないこと、利用者が除外するまで取り込みが待つこと、選択が記録されることを検証する。
    """

    async def scenario(client):
        sid = await _create(client)
        listed = (await _register(client, sid, [["srv/server.jar", 2, 1.0], ["srv/lock", 5, 1.0]])).json()["files"]
        await _send(client, sid, [(listed[0][0], 0, b"ok"), (listed[1][0], 0, b"12")])
        commit = await client.post(f"{_API}/{sid}/commit", json={"eula_accepted": True})
        assert commit.json()["task_id"] is None and commit.json()["status"] == "uploading"
        skipped = await client.post(f"{_API}/{sid}/skip", json={"file_ids": [item[0] for item in listed]})
        assert skipped.json()["upload_complete"] is True
        assert skipped.json()["total_files"] == 1 and skipped.json()["skipped_files"] == 1
        body = await _wait_for(client, sid, "completed", "failed")
        assert body["status"] == "completed", body
        assert body["config"]["warnings"] == [{"code": "skipped_by_user", "path": "srv/lock", "detail": ""}]
        async with ctx["sf"]() as db:
            details = (await db.scalars(select(AuditLog.detail).where(AuditLog.action == "import.skip_files"))).all()
        assert len(details) == 1 and "srv/lock" in details[0]

    _run(ctx, scenario)
    assert (ctx["servers"] / "srv" / "server.jar").read_bytes() == b"ok"
    assert not (ctx["servers"] / "srv" / "lock").exists()
    assert list((ctx["servers"] / ".import-staging").iterdir()) == []


def test_choices_after_the_upload_keep_the_files(ctx):
    """
    EN: Several JAR files or a name taken meanwhile ask the user again instead of discarding a finished upload.
    JA: 複数の JAR や、その間に使われた名前があっても、送り終えたデータを捨てずに尋ね直すことを検証する。
    """

    async def scenario(client):
        sid = await _create(client)
        files = [["srv/paper-1.20.1.jar", 1, 1.0], ["srv/paper-1.21.1.jar", 1, 1.0]]
        ids = [item[0] for item in (await _register(client, sid, files)).json()["files"]]
        await _send(client, sid, [(ids[0], 0, b"a"), (ids[1], 0, b"b")])
        await client.post(f"{_API}/{sid}/commit", json={"eula_accepted": True})
        for _ in range(100):
            body = (await client.get(f"{_API}/{sid}")).json()
            if body["config"].get("attention"):
                break
            await asyncio.sleep(0.05)
        assert body["status"] == "commit_pending" and body["commit_requested"] is False
        assert body["config"]["attention"]["code"] == "IMPORT_JAR_AMBIGUOUS"
        assert (await client.patch(f"{_API}/{sid}", json={"jar_file": "../x.jar"})).status_code == 400
        assert (await client.patch(f"{_API}/{sid}", json={"jar_file": "paper-1.21.1.jar"})).status_code == 200

        (ctx["servers"] / "srv").mkdir()
        await client.post(f"{_API}/{sid}/commit", json={"eula_accepted": True})
        for _ in range(100):
            body = (await client.get(f"{_API}/{sid}")).json()
            if body["config"].get("attention"):
                break
            await asyncio.sleep(0.05)
        assert body["config"]["attention"]["code"] == "IMPORT_NAME_IN_USE"
        assert (await client.patch(f"{_API}/{sid}", json={"target_server_name": "srv"})).status_code in (200, 409)
        assert (await client.patch(f"{_API}/{sid}", json={"target_server_name": "srv2"})).status_code == 200
        await client.post(f"{_API}/{sid}/commit", json={"eula_accepted": True})
        body = await _wait_for(client, sid, "completed", "failed")
        assert body["status"] == "completed", body
        async with ctx["sf"]() as db:
            return (await db.get(MinecraftServer, body["server_id"])).jar_file

    assert _run(ctx, scenario) == "paper-1.21.1.jar"
    assert (ctx["servers"] / "srv2" / "paper-1.20.1.jar").exists()


def test_archive_is_not_extracted_again_after_a_choice(ctx, tmp_path):
    """
    EN: An archive import also keeps its files while the user chooses the JAR file.
    JA: 圧縮ファイルの取り込みでも、JAR を選ぶ間は展開済みのファイルが残ることを検証する。
    """
    source = tmp_path / "srv.zip"
    with zipfile.ZipFile(source, "w") as zf:
        zf.writestr("a.jar", "a")
        zf.writestr("b.jar", "b")
    data = source.read_bytes()

    async def scenario(client):
        body = {"import_type": "archive", "file_name": "srv.zip", "total_bytes": len(data)}
        sid = (await client.post(_API, json=body)).json()["id"]
        headers = {"X-Chunk-Index": "0", "X-Chunk-Size": str(len(data))}
        assert (await client.put(f"{_API}/{sid}/chunks", content=data, headers=headers)).status_code == 200
        await client.post(f"{_API}/{sid}/commit", json={"eula_accepted": True})
        for _ in range(100):
            state = (await client.get(f"{_API}/{sid}")).json()
            if state["config"].get("attention"):
                break
            await asyncio.sleep(0.05)
        assert not (svc.staging_dir_for(sid) / "archive.bin").exists()
        await client.patch(f"{_API}/{sid}", json={"jar_file": "b.jar"})
        await client.post(f"{_API}/{sid}/commit", json={"eula_accepted": True})
        assert (await _wait_for(client, sid, "completed", "failed"))["status"] == "completed"

    _run(ctx, scenario)


def test_taken_names_are_numbered_before_the_upload(ctx):
    """
    EN: A name used by a folder on disk is replaced by a free one when the session is created.
    JA: ディスク上のフォルダと重なる名前が、作成時に空いている名前へ置き換わることを検証する。
    """
    (ctx["servers"] / "srv").mkdir()

    async def scenario(client):
        body = {"import_type": "folder", "folder_name": "srv", "total_files": 1, "total_bytes": 1}
        return (await client.post(_API, json=body)).json()["suggested_name"]

    assert _run(ctx, scenario) == "srv-2"


def test_free_space_is_checked_at_every_stage(ctx):
    """
    EN: Creating, resuming, and receiving all stop before the volume is full.
    JA: 作成・再開・受信のどの段階でも、保存先がいっぱいになる前に止まることを検証する。
    """

    async def scenario(client):
        body = {"import_type": "folder", "folder_name": "x", "total_files": 1, "total_bytes": 200 * 1024**3}
        assert (await client.post(_API, json=body)).status_code == 507
        sid = await _create(client)
        ctx["free"]["bytes"] = svc._STORAGE_SAFETY_MARGIN_BYTES + 4
        assert (await _register(client, sid, [["a", 5, 1.0]])).status_code == 507
        ctx["free"]["bytes"] = 100 * 1024**3
        file_id = (await _register(client, sid, [["a", 5, 1.0]])).json()["files"][0][0]
        ctx["free"]["bytes"] = svc._STORAGE_SAFETY_MARGIN_BYTES
        full = await _send(client, sid, [(file_id, 0, b"hello")])
        assert full.status_code == 507 and full.json()["detail"]["code"] == "IMPORT_STORAGE_EXHAUSTED"
        ctx["free"]["bytes"] = 100 * 1024**3
        assert (await _send(client, sid, [(file_id, 0, b"hello")])).json()["upload_complete"] is True

    _run(ctx, scenario)


def test_files_the_system_cannot_store_are_reported(ctx, monkeypatch):
    """
    EN: One unusable name does not stop the others, while a full disk stops the whole batch.
    JA: 保存できない名前が 1 つあっても残りは続き、空き容量がなくなった場合は全体が止まることを検証する。
    """

    async def scenario(client):
        sid = await _create(client)
        listed = (await _register(client, sid, [["n" * 300, 1, 1.0], ["ok", 1, 1.0]])).json()["files"]
        resp = (await _send(client, sid, [(listed[0][0], 0, b"x"), (listed[1][0], 0, b"y")])).json()
        assert resp["failed"][0][0] == listed[0][0] and resp["received_files"] == 1

    _run(ctx, scenario)

    store = ImportStateStore(ctx["servers"] / "full")
    store.create()
    known, _ = store.register("s", [ListedFile("a", 1, 1.0)], [], final=True)

    def _no_space(*_args, **_kwargs):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(ImportStateStore, "_write_part", _no_space)
    with pytest.raises(StorageFull):
        store.write_batch([BatchPart(known[0][0], 0, 1)], memoryview(b"x"))
    assert store.summary().received_files == 0


def test_cancel_removes_everything_and_blocks_late_data(ctx):
    """
    EN: Cancelling answers at once, deletes the files afterwards, and refuses data that arrives late.
    JA: キャンセルはすぐに応答してからファイルを削除し、遅れて届いたデータを拒否することを検証する。
    """

    async def scenario(client):
        sid = await _create(client)
        file_id = (await _register(client, sid, [["a", 2, 1.0], ["b", 1, 1.0]])).json()["files"][0][0]
        results = await asyncio.gather(
            _send(client, sid, [(file_id, 0, b"hi")]), client.delete(f"{_API}/{sid}"), _send(client, sid, [])
        )
        assert results[1].json()["status"] == "cancelled"
        assert (await _send(client, sid, [(file_id, 0, b"hi")])).status_code == 409
        assert (await _register(client, sid, [["a", 2, 1.0]])).status_code == 409
        root = ctx["servers"] / ".import-staging"
        for _ in range(100):
            if not list(root.iterdir()):
                return
            await asyncio.sleep(0.02)
        raise AssertionError(list(root.iterdir()))

    _run(ctx, scenario)


def test_leftovers_of_a_cancelled_import_are_removed_later(ctx):
    """
    EN: Files whose deletion was cut off by a restart are removed by the periodic cleanup.
    JA: 再起動で削除が途切れたファイルを、定期整理が取り除くことを検証する。
    """
    leftover = ctx["servers"] / ".import-staging" / ".trash-abc" / "payload"
    leftover.mkdir(parents=True)
    (leftover / "x").write_bytes(b"x")
    asyncio.run(svc.gc_import_sessions())
    assert not leftover.parent.exists()


def test_other_users_cannot_touch_a_session(ctx):
    """
    EN: The new endpoints hide sessions of other users.
    JA: 新しいエンドポイントでも、他人のセッションは見えないことを検証する。
    """

    async def scenario(client):
        sid = await _create(client)
        ctx["current"]["user"] = ctx["users"]["other"]
        assert (await _register(client, sid, [["a", 1, 1.0]])).status_code == 404
        assert (await _send(client, sid, [(1, 0, b"x")])).status_code == 404
        assert (await client.post(f"{_API}/{sid}/skip", json={"file_ids": [1]})).status_code == 404

    _run(ctx, scenario)


def test_finished_upload_can_be_completed_after_a_restart(ctx):
    """
    EN: A restart marks a finished upload as interrupted, but it can be completed without choosing the folder again.
    JA: 再起動で「中断」になった受信済みのアップロードを、フォルダを選び直さずに完了できることを検証する。
    """

    async def scenario(client):
        sid = await _create(client)
        file_id = (await _register(client, sid, [["srv/server.jar", 1, 1.0]])).json()["files"][0][0]
        await _send(client, sid, [(file_id, 0, b"x")])
        await svc.recover_sessions_on_startup()
        body = (await client.get(f"{_API}/{sid}")).json()
        assert body["status"] == "interrupted" and body["upload_complete"] is True
        await client.post(f"{_API}/{sid}/commit", json={"eula_accepted": True})
        assert (await _wait_for(client, sid, "completed", "failed"))["status"] == "completed"

    _run(ctx, scenario)


def test_sessions_of_earlier_versions_are_converted(ctx):
    """
    EN: An unfinished v0.0.12 upload continues, and finished sessions lose the list stored in the database.
    JA: v0.0.12 の未完了アップロードを続行でき、終了済みセッションからは DB 内の一覧が消えることを検証する。
    """
    manifest = {
        "files": [
            {"path": "srv/a", "size": 2, "last_modified": 5},
            {"path": "srv/payload/b", "size": 1, "last_modified": 5},
        ],
        "empty_dirs": ["srv"],
        "total_files": 2,
        "total_bytes": 3,
    }

    def _session(status):
        return ImportSession(
            id=new_uuid7(),
            user_id="owner",
            import_type="folder",
            status=status,
            target_server_name=f"old-{status}",
            total_files=2,
            total_bytes=3,
            received_files=1,
            received_bytes=2,
            config_json=json.dumps({"server_type": "paper", "manifest": manifest, "received_files": ["srv/a"]}),
        )

    async def scenario(client):
        active, done = _session("uploading"), _session("completed")
        async with ctx["sf"]() as db:
            db.add_all([active, done])
            await db.commit()
        earlier = ctx["servers"].parent / ".import-staging" / active.id / "srv"
        earlier.mkdir(parents=True)
        (earlier / "a").write_bytes(b"hi")
        for _ in range(2):
            await svc.recover_sessions_on_startup()

        body = (await client.get(f"{_API}/{active.id}")).json()
        assert body["status"] == "interrupted" and body["config"]["server_type"] == "paper"
        assert body["resume"] == {"received_files": ["srv/a"]} and "manifest" not in body["config"]
        async with ctx["sf"]() as db:
            assert "manifest" not in (await db.get(ImportSession, done.id)).config_json
        listed = (await _register(client, active.id, [["srv/a", 2, 5.0], ["srv/payload/b", 1, 5.0]])).json()
        assert listed["received_files"] == 1
        assert (await _send(client, active.id, [(listed["files"][1][0], 0, b"b")])).json()["upload_complete"] is True

    _run(ctx, scenario)


def test_windows_names_are_replaced_before_writing(ctx, monkeypatch):
    """
    EN: On Windows, device names, forbidden characters, and names differing only in case stay separate files.
    JA: Windows で、デバイス名・禁止文字・大文字小文字だけが違う名前が、それぞれ別のファイルになることを検証する。
    """
    monkeypatch.setattr(state_store, "is_windows", lambda: True)
    store = ImportStateStore(ctx["servers"] / "win")
    store.create()
    names = ["d/CON.txt", "d/a:b", "d/a?b", "d/Same.txt", "d/same.txt"]
    known, _ = store.register("s", [ListedFile(name, 1, 1.0) for name in names], [], final=True)
    data = memoryview(b"12345")
    store.write_batch([BatchPart(file_id, 0, 1) for file_id, _ in known], data)
    stored = {path.name: path.read_bytes() for path in (store.payload / "d").iterdir()}
    assert stored == {
        "CON_.txt": b"1",
        "a_b": b"2",
        "a_b (2)": b"3",
        "Same.txt": b"4",
        "same (2).txt": b"5",
    }
    assert {item["from"] for item in store.renamed()} == {"d/CON.txt", "d/a:b", "d/a?b", "d/same.txt"}


def test_working_folder_is_not_offered_as_a_server(ctx):
    """
    EN: The folder that holds incoming files is neither listed nor accepted as an unmanaged server.
    JA: 受信中のファイルを置くフォルダが、未登録サーバーとして表示も登録もされないことを検証する。
    """

    async def scenario(client):
        await _create(client)
        (ctx["servers"] / "real").mkdir()
        listing = (await client.get("/api/v1/import/local/directories")).json()
        assert [item["name"] for item in listing["items"]] == ["real"]
        body = {"import_type": "orphan", "path": ".import-staging"}
        assert (await client.post("/api/v1/import/local", json=body)).status_code == 403

    _run(ctx, scenario)


def test_working_folder_is_hidden_from_totals_and_sftp(tmp_path):
    """
    EN: Incoming files are not counted as server data and do not appear in the SFTP root of administrators.
    JA: 受信中のファイルがサーバーの容量に数えられず、管理者の SFTP のルートにも表示されないことを検証する。
    """
    from services.dashboard_storage_service import _compute_storage_breakdown_sync
    from services.sftp_service import SectorTailSFTPServer

    servers = tmp_path / "servers"
    for folder in (servers / "real", servers / ".import-staging" / "sid"):
        folder.mkdir(parents=True)
        (folder / "data").write_bytes(b"12345")
    missing = str(tmp_path / "none")
    totals = _compute_storage_breakdown_sync(
        (), is_admin=True, servers_dir=str(servers), backups_dir=missing, logs_dir=missing
    )
    assert totals["servers_bytes"] == 5

    class _Connection:
        def get_extra_info(self, _name, default=None):
            return default

    # EN: Drive letters take another route through asyncssh, so the listing is checked on POSIX systems.
    # JA: ドライブ文字を含むパスは asyncssh の中で別の扱いになるため、一覧は POSIX 環境で確認する。
    if os.name != "nt":
        sftp = SectorTailSFTPServer(_Connection(), str(servers), "admin", is_admin=True, server_scopes=[])
        assert sorted(sftp.listdir(b"/")) == [b".", b"..", b"real"]


@pytest.mark.parametrize(
    ("name", "expected"),
    [("CON", "CON_"), ("nul.tar.gz", "nul_.tar.gz"), ("COM1 .txt", "COM1_.txt"), ("console.txt", "console.txt")],
)
def test_reserved_windows_names_are_changed_before_the_first_dot(name, expected):
    """
    EN: A device name stays reserved whatever follows the first dot, so the name in front of it has to change.
    JA: デバイス名は最初のドットの後に何が続いても予約されたままなので、その前の名前が変わることを検証する。
    """
    assert sanitize_windows_name(name) == (expected, name != expected)


def test_state_stays_small_for_many_files(ctx):
    """
    EN: The main database row and the polled response do not grow with the number of files.
    JA: 主データベースの行とポーリングの応答が、ファイル数に応じて大きくならないことを検証する。
    """

    async def scenario(client):
        sid = await _create(client, files=6000)
        for page in range(3):
            files = [[f"srv/world/region/r.{page}.{n}.mca", 0, 1.0] for n in range(2000)]
            assert (await _register(client, sid, files, final=page == 2)).status_code == 200
        response = await client.get(f"{_API}/{sid}")
        assert len(response.content) < 10_000
        assert response.json()["total_files"] == 6000
        async with ctx["sf"]() as db:
            assert len((await db.get(ImportSession, sid)).config_json) < 2_000
            assert (await db.scalars(select(ImportTask.task_id))).all() == []

    _run(ctx, scenario)
