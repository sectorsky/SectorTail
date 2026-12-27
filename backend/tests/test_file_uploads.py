# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests of the file manager's uploads: files of the same name, all-or-nothing placement, running servers, links,
    protected files, and recovery after a restart.
JA: ファイルマネージャーのアップロードのテスト。同じ名前のファイル、全部かゼロかの配置、稼働中のサーバー、リンク、
    保護されたファイル、再起動後の復旧を扱う。
"""

import asyncio
import errno
import json
import os
import stat
import struct
from types import SimpleNamespace

import pytest
from core.config import settings
from core.dependencies import get_current_user
from database import Base, get_db
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from models import AuditLog, ImportSession, MinecraftServer, Notification, User
from routers import file_uploads, files
from services import backup_archiver, file_placement, file_service
from services import file_upload_service as uploads
from services import import_session_service as svc
from services import permission_service as perms
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool
from test_import_batch_upload import finish_background_work

URL = "/api/files/srv/uploads"
_SERVER_DEFAULTS = {"server_type": "paper", "mc_version": "1.21", "port": 25565, "max_memory": "2G", "min_memory": "1G"}


@pytest.fixture()
def ctx(tmp_path, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'uploads.db'}", poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    users = {
        name: User(id=name, username=name, hashed_password="x", role=role, is_active=True)
        for name, role in (("admin", "admin"), ("member", "user"), ("reader", "user"))
    }
    servers = tmp_path / "servers"
    home = servers / "alpha"
    (home / "world" / "region").mkdir(parents=True)
    (home / "world" / "level.dat").write_text("old level", encoding="utf-8")
    (home / "server.properties").write_text("level-name=world\n", encoding="utf-8")

    async def _setup():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with factory() as db:
            db.add_all(users.values())
            db.add(MinecraftServer(id="srv", name="alpha", directory=str(home), jar_file="paper.jar", **_SERVER_DEFAULTS))
            await db.commit()

    asyncio.run(_setup())
    granted = {"member": {"server.file.write", "server.file.read"}, "reader": {"server.file.read"}}

    async def _allowed(_db, user, key, _server_id):
        return user.role == "admin" or key in granted[user.id]

    monkeypatch.setattr(perms, "user_has_server_permission", _allowed)
    monkeypatch.setattr(settings, "SERVERS_DIR", str(servers))
    monkeypatch.setattr("database.AsyncSessionLocal", factory)
    free = {"bytes": 100 * 1024**3}
    monkeypatch.setattr(svc, "_free_disk_bytes", lambda: free["bytes"])
    processes: dict[str, SimpleNamespace] = {}
    monkeypatch.setattr(uploads.MinecraftManager, "get", processes.get)

    async def _get_db():
        async with factory() as session:
            yield session

    app = FastAPI()
    app.include_router(file_uploads.router, prefix="/api/files")
    app.include_router(files.router, prefix="/api/files")
    current = {"user": users["admin"]}
    app.dependency_overrides[get_db] = _get_db
    app.dependency_overrides[get_current_user] = lambda: current["user"]
    try:
        yield SimpleNamespace(
            app=app, sf=factory, home=home, servers=servers, free=free, users=users, current=current,
            granted=granted, processes=processes,
        )
    finally:
        asyncio.run(engine.dispose())


def _run(ctx, scenario):
    async def _main():
        async with AsyncClient(transport=ASGITransport(app=ctx.app), base_url="http://test", timeout=30) as client:
            result = await scenario(client)
        await finish_background_work()
        return result

    return asyncio.run(_main())


async def _notices(factory) -> list[Notification]:
    """
    EN: The notification follows the new state, so it can appear a moment after the state is already visible.
    JA: 通知は状態の変更の後に作られるため、状態が見えてから少し遅れて現れることがある。
    """
    for _ in range(100):
        async with factory() as db:
            found = (await db.execute(select(Notification))).scalars().all()
        if found:
            break
        await asyncio.sleep(0.05)
    return list(found)


def _batch(parts):
    header = json.dumps([[file_id, offset, len(data)] for file_id, offset, data in parts]).encode()
    return struct.pack(">I", len(header)) + header + b"".join(data for _, _, data in parts)


async def _begin(client, contents: dict[str, bytes], path="", dirs=(), url=URL):
    size = sum(map(len, contents.values()))
    created = await client.post(url, json={"path": path, "total_files": len(contents), "total_bytes": size})
    assert created.status_code == 201, created.text
    upload = f"{url}/{created.json()['id']}"
    return upload, await _list(client, upload, contents, dirs)


async def _list(client, upload, contents, dirs=(), scan="a"):
    body = {"scan": scan, "files": [[p, len(d), 1.0] for p, d in contents.items()], "empty_dirs": list(dirs), "final": True}
    listed = await client.post(f"{upload}/files", json=body)
    assert listed.status_code == 200, listed.text
    return listed.json()


async def _send(client, upload, contents, listed, left_out=()):
    parts = [(i, 0, d) for (i, _), d in zip(listed["files"], contents.values(), strict=True) if i not in left_out]
    sent = await client.put(f"{upload}/batch", content=_batch(parts))
    assert sent.status_code == 200, sent.text
    return sent.json()


async def _upload(client, contents, path="", dirs=(), policy=None, url=URL):
    upload, listed = await _begin(client, contents, path, dirs, url)
    left_out = listed["left_out"]
    if listed["review"]:
        assert policy, listed["review"]
        answer = await client.post(f"{upload}/conflicts", json={"policy": policy})
        assert answer.status_code == 200, answer.text
        left_out = answer.json()["left_out"]
        if answer.json()["upload"]["status"] == "completed":
            return upload, answer.json()["upload"]
    return upload, (await _send(client, upload, contents, listed, left_out))["upload"]


def _files(folder):
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


def _staging_is_empty(ctx):
    root = ctx.servers / ".import-staging"
    return not root.exists() or not [item for item in root.iterdir() if not item.name.startswith(".trash-")]


def test_new_files_and_folders_arrive_together(ctx):
    """
    EN: Nothing appears at the destination before everything has arrived. One notification and one audit entry follow.
    JA: すべて届くまで送り先には何も現れない。通知と監査ログは 1 件ずつになる。
    """
    contents = {"plugins/a.jar": b"aaa", "plugins/conf/a.yml": b"x: 1", "empty.txt": b""}

    async def scenario(client):
        upload, listed = await _begin(client, contents, "extra", dirs=["plugins/none"])
        assert listed["review"] is None
        ids = [item[0] for item in listed["files"]]
        first = await client.put(f"{upload}/batch", content=_batch([(ids[0], 0, b"aaa")]))
        assert "upload" not in first.json() and not (ctx.home / "extra").exists()
        last = await client.put(f"{upload}/batch", content=_batch([(ids[1], 0, b"x: 1"), (ids[2], 0, b"")]))
        state = last.json()["upload"]
        assert (state["status"], state["path"]) == ("completed", "extra")
        assert state["result"] == {"files": 3, "bytes": 7, "replaced": 0, "left_out": 0}
        notices = await _notices(ctx.sf)
        async with ctx.sf() as db:
            audits = (await db.execute(select(AuditLog).where(AuditLog.action == "file.upload"))).scalars().all()
        assert [item.message for item in notices] == ["i18n:files.notif_uploaded_many?count=3&path=extra"]
        assert len(audits) == 1 and audits[0].target == "extra" and "plugins/a.jar" in audits[0].detail

    _run(ctx, scenario)
    assert _files(ctx.home / "extra") == contents
    assert (ctx.home / "extra" / "plugins" / "none").is_dir()
    assert _staging_is_empty(ctx)


@pytest.mark.parametrize(
    ("policy", "expected", "result"),
    [
        ("overwrite", {"a.txt": b"new a", "b.txt": b"new b"}, {"files": 2, "replaced": 1, "left_out": 0}),
        ("skip", {"a.txt": b"old a", "b.txt": b"new b"}, {"files": 1, "replaced": 0, "left_out": 1}),
        ("keep_both", {"a.txt": b"old a", "a (3).txt": b"new a", "b.txt": b"new b"}, {"files": 2, "replaced": 0, "left_out": 0}),
    ],
)
def test_same_names_follow_one_answer(ctx, policy, expected, result):
    folder = ctx.home / "docs"
    folder.mkdir()
    (folder / "a.txt").write_bytes(b"old a")
    if policy == "keep_both":
        (folder / "a (2).txt").write_bytes(b"older a")
        expected = {**expected, "a (2).txt": b"older a"}

    async def scenario(client):
        upload, listed = await _begin(client, {"a.txt": b"new a", "b.txt": b"new b"}, "docs")
        assert listed["review"] == {"conflicts": 1, "conflict_names": ["a.txt"], "blocked": 0, "blocked_names": []}
        return (await _upload(client, {"a.txt": b"new a", "b.txt": b"new b"}, "docs", policy=policy))[1]

    state = _run(ctx, scenario)
    assert state["status"] == "completed"
    assert {key: state["result"][key] for key in result} == result
    assert _files(folder) == expected


def test_replacing_keeps_the_permissions(ctx):
    if os.name == "nt":
        pytest.skip("POSIX permissions")
    script = ctx.home / "tool.sh"
    script.write_text("old", encoding="utf-8")
    script.chmod(0o755)
    _run(ctx, lambda client: _upload(client, {"tool.sh": b"new"}, policy="overwrite"))
    assert script.read_bytes() == b"new" and stat.S_IMODE(script.stat().st_mode) == 0o755


def test_only_folders_and_only_skipped_files_finish_at_once(ctx):
    async def scenario(client):
        _, listed = await _begin(client, {}, dirs=["new/folder"])
        assert listed["upload"]["status"] == "completed"
        return (await _upload(client, {"server.properties": b"x"}, policy="skip"))[1]

    assert _run(ctx, scenario)["result"] == {"files": 0, "bytes": 0, "replaced": 0, "left_out": 1}
    assert (ctx.home / "new" / "folder").is_dir()
    assert (ctx.home / "server.properties").read_text(encoding="utf-8") == "level-name=world\n"


@pytest.mark.parametrize("hard_links", [True, False])
def test_a_failure_puts_everything_back(ctx, monkeypatch, hard_links):
    """
    EN: If one file cannot be replaced, the folder looks exactly as before, and the upload can be tried again.
    JA: 1 件でも置き換えられなければ、フォルダは完全に元のままになり、もう一度試せる。
    """
    folder = ctx.home / "mods"
    folder.mkdir()
    for name in ("a.jar", "m.jar", "z.jar"):
        (folder / name).write_bytes(b"old " + name.encode())
    before, replace, locked = _files(folder), os.replace, {"on": True}

    def guarded(source, destination):
        if locked["on"] and str(destination) == str(folder / "m.jar") and "payload" in str(source):
            raise PermissionError(errno.EACCES, "used by another process")
        return replace(source, destination)

    monkeypatch.setattr(file_placement.os, "replace", guarded)
    if not hard_links:
        monkeypatch.setattr(file_placement.os, "link", lambda *_: (_ for _ in ()).throw(OSError(errno.EPERM, "no links")))
    contents = {"a.jar": b"A", "m.jar": b"M", "new/n.jar": b"N", "z.jar": b"Z"}

    async def scenario(client):
        upload, state = await _upload(client, contents, "mods", policy="overwrite")
        assert state["status"] == "commit_pending"
        assert state["attention"]["code"] == "UPLOAD_IN_USE" and state["attention"]["params"] == {"path": "m.jar"}
        assert _files(folder) == before and not (folder / "new").exists()
        locked["on"] = False
        return (await client.post(f"{upload}/place", json={})).json()["upload"]

    assert _run(ctx, scenario)["result"]["replaced"] == 3
    assert _files(folder) == contents


class _Killed(BaseException):
    """
    EN: Ends the moves the way a stopped process would, without any cleanup.
    JA: プロセスが止まったときと同じように、後始末なしで移動を終わらせる。
    """


@pytest.mark.parametrize("moves_before_the_end", [0, 1, 2])
def test_restart_while_placing_finishes_the_rest(ctx, monkeypatch, moves_before_the_end):
    """
    EN: Whenever the process ends during the moves, the next start completes them.
    JA: 移動のどの時点でプロセスが終わっても、次の起動で残りを完了する。
    """
    folder = ctx.home / "mods"
    folder.mkdir()
    (folder / "a.jar").write_bytes(b"old")
    (folder / "b.jar").write_bytes(b"old")
    contents = {"a.jar": b"A", "b.jar": b"B", "c/c.jar": b"C"}
    replace, moved = os.replace, []

    def dying(source, destination):
        if len(moved) == moves_before_the_end:
            raise _Killed
        moved.append(destination)
        return replace(source, destination)

    async def scenario(client):
        upload, listed = await _begin(client, contents, "mods")
        await client.post(f"{upload}/conflicts", json={"policy": "overwrite"})
        session_id = upload.rsplit("/", 1)[1]
        with monkeypatch.context() as patch:
            patch.setattr(uploads, "start_placement", lambda *_: asyncio.create_task(asyncio.sleep(0)))
            await _send(client, upload, contents, listed)
            async with ctx.sf() as db:
                session = await db.get(ImportSession, session_id)
                store, config = uploads.store_for(session), json.loads(session.config_json)
                store.prepare(uploads._view(config, ctx.users["admin"]), "overwrite")
                session.status = "processing"
                await db.commit()
            patch.setattr(file_placement.os, "replace", dying)
            with pytest.raises(_Killed):
                store.place(folder)
        await svc.recover_sessions_on_startup()
        await uploads.start_placement(session_id)
        return (await client.get(upload)).json()

    state = _run(ctx, scenario)
    assert state["status"] == "completed" and state["result"]["replaced"] == 2
    assert _files(folder) == contents


def test_everything_received_is_never_sent_again(ctx, monkeypatch):
    """
    EN: A restart right before placing starts it by itself, and a question left open for long can still be answered.
    JA: 配置の直前に再起動したものは自動で配置し、長く放置された質問にも、後から答えられる。
    """

    async def scenario(client):
        with monkeypatch.context() as patch:
            patch.setattr(uploads, "start_placement", lambda *_: asyncio.create_task(asyncio.sleep(0)))
            first = (await _upload(client, {"first.txt": b"1"}))[0]
        await svc.recover_sessions_on_startup()
        await uploads.start_placement(first.rsplit("/", 1)[1])
        assert (await client.get(first)).json()["status"] == "completed"

        ctx.processes["srv"] = SimpleNamespace(status="running")
        second = (await _upload(client, {"world/level.dat": b"new"}, policy="overwrite"))[0]
        await svc.recover_sessions_on_startup()
        assert (await client.get(second)).json()["attention"]["code"] == "UPLOAD_SERVER_RUNNING"
        async with ctx.sf() as db:
            session = await db.get(ImportSession, second.rsplit("/", 1)[1])
            session.last_heartbeat = svc._utcnow() - svc.timedelta(hours=2)
            await db.commit()
        await svc.gc_import_sessions()
        waiting = (await client.get(URL)).json()["items"][0]
        assert (waiting["status"], waiting["attention"]["code"]) == ("commit_pending", "UPLOAD_SERVER_RUNNING")
        return (await client.post(f"{second}/place", json={"mode": "now"})).json()["upload"]["status"]

    assert _run(ctx, scenario) == "completed"
    assert (ctx.home / "first.txt").exists() and (ctx.home / "world" / "level.dat").read_bytes() == b"new"


def test_cancelling_leaves_the_destination_untouched(ctx):
    before = _files(ctx.home)

    async def scenario(client):
        upload, listed = await _begin(client, {"world/level.dat": b"new level", "b": b"b"})
        await client.post(f"{upload}/conflicts", json={"policy": "overwrite"})
        await client.put(f"{upload}/batch", content=_batch([(listed["files"][0][0], 0, b"new level")]))
        assert (await client.delete(upload)).json() == {"status": "cancelled"}
        late = await client.put(f"{upload}/batch", content=_batch([(listed["files"][1][0], 0, b"b")]))
        assert late.status_code == 409

    _run(ctx, scenario)
    assert _files(ctx.home) == before and _staging_is_empty(ctx)


@pytest.mark.parametrize("mode", ["now", "stop"])
def test_worlds_of_a_running_server_are_replaced_only_after_an_answer(ctx, monkeypatch, mode):
    process = SimpleNamespace(status="running")
    ctx.processes["srv"] = process

    async def stop(_db, server_id):
        assert server_id == "srv" and (ctx.home / "world" / "level.dat").read_bytes() == b"old level"
        process.status = "stopped"
        return SimpleNamespace(ok=True)

    monkeypatch.setattr(uploads, "perform_server_stop", stop)

    async def scenario(client):
        assert (await _upload(client, {"plugins/a.jar": b"a", "world/new.dat": b"n"}))[1]["status"] == "completed"
        upload, state = await _upload(client, {"world/level.dat": b"new level"}, policy="overwrite")
        assert state["status"] == "commit_pending" and state["can_stop"] is True
        assert state["attention"] == {
            "code": "UPLOAD_SERVER_RUNNING", "i18n_key": "files.upload_server_running", "params": {"count": 1},
        }
        assert (ctx.home / "world" / "level.dat").read_bytes() == b"old level"
        return (await client.post(f"{upload}/place", json={"mode": mode})).json()["upload"]["status"]

    assert _run(ctx, scenario) == "completed"
    assert process.status == ("running" if mode == "now" else "stopped")
    assert (ctx.home / "world" / "level.dat").read_bytes() == b"new level"


def test_stopping_needs_its_own_permission(ctx):
    ctx.processes["srv"] = SimpleNamespace(status="running")
    ctx.current["user"] = ctx.users["member"]

    async def scenario(client):
        upload, state = await _upload(client, {"world/level.dat": b"new"}, policy="overwrite")
        assert state["can_stop"] is False
        assert (await client.post(f"{upload}/place", json={"mode": "stop"})).status_code == 403

    _run(ctx, scenario)
    assert (ctx.home / "world" / "level.dat").read_bytes() == b"old level"


def test_changes_made_during_the_upload_are_noticed(ctx):
    """
    EN: A file that appears while sending is not replaced without asking.
    JA: 送っている間に現れたファイルを、尋ねずに置き換えない。
    """

    async def scenario(client):
        contents = {"notes.txt": b"mine"}
        upload, listed = await _begin(client, contents)
        (ctx.home / "notes.txt").write_bytes(b"somebody else's")
        state = (await _send(client, upload, contents, listed))["upload"]
        assert state["attention"]["code"] == "UPLOAD_CONFLICT"
        assert (ctx.home / "notes.txt").read_bytes() == b"somebody else's"
        answer = await client.post(f"{upload}/conflicts", json={"policy": "keep_both"})
        return answer.json()["upload"]["status"]

    assert _run(ctx, scenario) == "completed"
    assert (ctx.home / "notes (2).txt").read_bytes() == b"mine"


def test_links_and_occupied_names_are_never_written_through(ctx, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("secret", encoding="utf-8")
    try:
        os.symlink(outside, ctx.home / "linked", target_is_directory=True)
        os.symlink(outside / "secret.txt", ctx.home / "secret.txt")
    except OSError:
        pytest.skip("symlinks are not available")
    (ctx.home / "folder").mkdir()
    contents = {
        "linked/x": b"1", "secret.txt": b"2", "folder": b"3", "server.properties/x": b"4", ".import-staging/x": b"5",
        ".sectortail-upload/x": b"6", "fine.txt": b"7",
    }
    reasons = ["link", "link", "folder", "parent", "reserved", "reserved"]

    async def scenario(client):
        _, listed = await _begin(client, contents)
        assert listed["review"]["blocked_names"] == [[p, r] for p, r in zip(contents, reasons, strict=False)]
        state = (await _upload(client, contents, policy="overwrite"))[1]
        assert state["result"] == {"files": 1, "bytes": 1, "replaced": 0, "left_out": 6}
        for path in ("linked", "../outside", "server.properties", ".sectortail-upload"):
            body = {"path": path, "total_files": 1, "total_bytes": 1}
            assert (await client.post(URL, json=body)).status_code == 400, path
        upload, listed = await _begin(client, {"later/x": b"8"})
        os.symlink(outside, ctx.home / "later", target_is_directory=True)
        assert (await _send(client, upload, {"later/x": b"8"}, listed))["upload"]["attention"]["code"] == "UPLOAD_CONFLICT"

    _run(ctx, scenario)
    assert _files(outside) == {"secret.txt": b"secret"}
    assert (ctx.home / "fine.txt").exists()


def test_a_folder_swapped_for_a_link_at_the_last_moment_is_refused(ctx, tmp_path, monkeypatch):
    outside = tmp_path / "outside"
    outside.mkdir()
    (ctx.home / "conf").mkdir()
    prepare = file_placement.PlacementStore.prepare

    def swapped(self, *args):
        result = prepare(self, *args)
        (ctx.home / "conf").rmdir()
        try:
            os.symlink(outside, ctx.home / "conf", target_is_directory=True)
        except OSError:
            pytest.skip("symlinks are not available")
        return result

    monkeypatch.setattr(file_placement.PlacementStore, "prepare", swapped)
    state = _run(ctx, lambda client: _upload(client, {"conf/x": b"1"}))[1]
    assert state["attention"]["code"] == "UPLOAD_IN_USE" and not list(outside.iterdir())


def test_launch_files_are_for_administrators(ctx):
    contents = {"run.sh": b"evil", "sub/user_jvm_args.txt": b"-javaagent", "ok.txt": b"ok"}

    async def scenario(client):
        ctx.current["user"] = ctx.users["member"]
        _, listed = await _begin(client, contents)
        assert listed["review"]["blocked_names"] == [["run.sh", "launch"], ["sub/user_jvm_args.txt", "launch"]]
        assert (await _upload(client, contents, policy="overwrite"))[1]["result"]["files"] == 1
        assert not (ctx.home / "run.sh").exists()
        ctx.current["user"] = ctx.users["admin"]
        assert (await _upload(client, contents, policy="overwrite"))[1]["result"]["files"] == 3

    _run(ctx, scenario)


def test_permissions_and_ownership(ctx):
    async def scenario(client):
        upload, listed = await _begin(client, {"a": b"a"})
        body = {"path": "", "total_files": 1, "total_bytes": 1}
        ctx.current["user"] = ctx.users["reader"]
        assert (await client.post(URL, json=body)).status_code == 403
        assert (await client.get(upload)).status_code == 403
        ctx.current["user"] = ctx.users["member"]
        assert (await client.get(upload)).status_code == 404
        assert (await client.post("/api/files/global/uploads", json=body)).status_code == 403
        assert (await client.post("/api/files/missing/uploads", json=body)).status_code == 404
        mine, listed = await _begin(client, {"b": b"b"})
        assert [item["id"] for item in (await client.get(URL)).json()["items"]] == [mine.rsplit("/", 1)[1]]
        ctx.granted["member"].discard("server.file.write")
        parts = _batch([(listed["files"][0][0], 0, b"b")])
        assert (await client.put(f"{mine}/batch", content=parts)).status_code == 403
        async with ctx.sf() as db:
            sessions, _ = await svc.list_sessions(db, ctx.users["admin"], offset=0, limit=10, status=None)
            assert sessions == []
            with pytest.raises(Exception, match="IMPORT_NOT_FOUND"):
                await svc.get_session_for_user(db, mine.rsplit("/", 1)[1], ctx.users["admin"])

    _run(ctx, scenario)


def test_permission_lost_before_placing(ctx, monkeypatch):
    async def scenario(client):
        ctx.current["user"] = ctx.users["member"]
        upload, listed = await _begin(client, {"b": b"b"})
        start = uploads.start_placement

        def revoked(*args):
            ctx.granted["member"].discard("server.file.write")
            return start(*args)

        monkeypatch.setattr(uploads, "start_placement", revoked)
        return (await _send(client, upload, {"b": b"b"}, listed))["upload"]

    assert _run(ctx, scenario)["attention"]["code"] == "UPLOAD_FORBIDDEN"
    assert not (ctx.home / "b").exists()


def test_global_scope_is_kept_for_administrators(ctx):
    state = _run(ctx, lambda client: _upload(client, {"beta/a": b"a"}, url="/api/files/global/uploads"))[1]
    assert state["status"] == "completed" and state["server_id"] == "global"
    assert (ctx.servers / "beta" / "a").read_bytes() == b"a"


def test_choosing_the_files_again_resumes(ctx):
    contents = {"big.bin": b"0123456789", "server.properties": b"new"}

    async def scenario(client):
        upload, listed = await _begin(client, contents)
        big, properties = (item[0] for item in listed["files"])
        await client.post(f"{upload}/conflicts", json={"policy": "overwrite"})
        await client.put(f"{upload}/batch", content=_batch([(big, 0, b"01234")]))
        async with ctx.sf() as db:
            (await db.get(ImportSession, upload.rsplit("/", 1)[1])).status = "interrupted"
            await db.commit()
        again = await _list(client, upload, contents, scan="b")
        assert again["review"] is None and again["files"] == [[big, 5], [properties, 0]]
        done = await client.put(f"{upload}/batch", content=_batch([(big, 5, b"56789"), (properties, 0, b"new")]))
        assert done.json()["upload"]["status"] == "completed"

    _run(ctx, scenario)
    assert (ctx.home / "big.bin").read_bytes() == b"0123456789"


def test_waiting_uploads_expire_but_never_take_originals_with_them(ctx, monkeypatch):
    """
    EN: If the originals could not be put back, the working folder that holds them survives the cleanup.
    JA: 元のファイルを戻せていない間は、それを保持している作業フォルダを、定期整理で削除しない。
    """
    monkeypatch.setattr(settings, "IMPORT_COMPLETED_RETENTION_DAYS", 1)

    async def scenario(client):
        upload, listed = await _begin(client, {"b": b"b"})
        session_id = upload.rsplit("/", 1)[1]
        kept = svc.staging_dir_for(session_id) / "replaced"
        kept.mkdir()
        (kept / "999").write_bytes(b"the only copy")
        async with ctx.sf() as db:
            session = await db.get(ImportSession, session_id)
            session.status = "interrupted"
            session.updated_at = session.last_heartbeat = svc._utcnow() - svc.timedelta(days=9)
            await db.commit()
        await svc.gc_import_sessions()
        assert (kept / "999").read_bytes() == b"the only copy"
        assert (await client.delete(upload)).status_code == 409
        (kept / "999").unlink()
        await svc.gc_import_sessions()
        assert not svc.staging_dir_for(session_id).exists()

    _run(ctx, scenario)


def test_free_space_is_checked(ctx):
    async def scenario(client):
        body = {"path": "", "total_files": 1, "total_bytes": 200 * 1024**3}
        assert (await client.post(URL, json=body)).status_code == 507
        upload, listed = await _begin(client, {"b": b"b"})
        ctx.free["bytes"] = svc._STORAGE_SAFETY_MARGIN_BYTES
        parts = _batch([(listed["files"][0][0], 0, b"b")])
        assert (await client.put(f"{upload}/batch", content=parts)).status_code == 507

    _run(ctx, scenario)


def test_servers_on_another_volume_use_a_hidden_folder(ctx, monkeypatch):
    """
    EN: Placing by renaming needs one volume. The working folder inside the server stays out of sight and out of backups.
    JA: 名前の変更で配置するには、同じボリュームである必要がある。サーバー内の作業フォルダは画面にもバックアップにも
        現れない。
    """
    monkeypatch.setattr(
        uploads, "_choose_staging", lambda session_id, _folder, base: base / ".sectortail-upload" / session_id
    )

    async def scenario(client):
        upload, listed = await _begin(client, {"b": b"b"})
        assert (ctx.home / ".sectortail-upload").is_dir()
        names = [item["name"] for item in (await client.get("/api/files/srv/list")).json()["items"]]
        assert ".sectortail-upload" not in names and "world" in names
        assert await file_service.search_files(str(ctx.home), "state.db") == []
        assert (await client.get("/api/files/srv/read", params={"path": ".sectortail-upload/x"})).status_code == 400
        backed_up = backup_archiver.collect_backup_items(str(ctx.home), ["."], [])
        assert "world/level.dat" in {rel for _, rel in backed_up} and ".sectortail-upload" not in str(backed_up)
        return (await _send(client, upload, {"b": b"b"}, listed))["upload"]["status"]

    assert _run(ctx, scenario) == "completed"
    assert (ctx.home / "b").read_bytes() == b"b"


def test_uploads_of_a_deleted_server_end(ctx):
    async def scenario(client):
        await _begin(client, {"b": b"b"})
        async with ctx.sf() as db:
            await uploads.cancel_for_server(db, "srv", ctx.users["admin"])
        assert (await client.get(URL)).json() == {"items": []}

    _run(ctx, scenario)
    assert _staging_is_empty(ctx)


def test_windows_names_do_not_differ_only_in_case(ctx, monkeypatch):
    monkeypatch.setattr("services.import_state_store.is_windows", lambda: True)

    async def scenario(client):
        _, listed = await _begin(client, {"SERVER.properties": b"x", "con.txt": b"y"})
        assert listed["review"]["conflict_names"] == ["SERVER.properties"]

    _run(ctx, scenario)


@pytest.mark.parametrize("failure", ["too_large", "disk_full"])
def test_single_file_endpoint_never_damages_the_present_file(ctx, monkeypatch, failure):
    if failure == "too_large":
        monkeypatch.setattr(files, "_MAX_UPLOAD_FILE_BYTES", 3)
    else:
        monkeypatch.setattr(files.os, "replace", lambda *_: (_ for _ in ()).throw(OSError(errno.ENOSPC, "full")))

    async def scenario(client):
        send = client.post("/api/files/srv/upload?path=world", files={"file": ("level.dat", b"new level")})
        if failure == "too_large":
            assert (await send).status_code == 413
        else:
            with pytest.raises(OSError):
                await send

    _run(ctx, scenario)
    assert _files(ctx.home / "world") == {"level.dat": b"old level"}
