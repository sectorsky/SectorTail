# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests that a failed import can be tried again without sending the files twice, and that an archive continues only
    with the same file.
JA: 失敗した取り込みを送り直さずにやり直せること、圧縮ファイルの続きは同じファイルでだけ受信することを検証する。
"""

# EN: Pytest fixtures shared with another module look like redefinitions to the linter.
# JA: 別のモジュールと共有する pytest のフィクスチャは、リンターには再定義に見える。
# ruff: noqa: F811
import asyncio
import errno
import io
import zipfile

import pytest
from core.config import settings
from models import ImportSession, ImportTask, MinecraftServer, Notification
from services import import_execution_worker as worker
from services import import_session_service as svc
from services import import_upload_service as upload_svc
from services.import_engine import archives
from sqlalchemy import select
from test_import_batch_upload import _API, _create, _register, _run, _send, _wait_for, ctx  # noqa: F401


def _zip(files: dict[str, str]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, text in files.items():
            zf.writestr(name, text)
    return buffer.getvalue()


SERVER = {"srv/paper-1.20.1.jar": "jar", "srv/server.properties": "server-port=25565\n", "srv/world/level.dat": "w" * 500}


async def _create_archive(client, data: bytes, name="srv.zip") -> str:
    body = {"import_type": "archive", "file_name": name, "total_bytes": len(data)}
    resp = await client.post(_API, json=body)
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


async def _list_archive(client, sid, data: bytes, *, scan="a", mtime=1.0):
    return await _register(client, sid, [["srv.zip", len(data), mtime]], scan=scan)


async def _upload_archive(client, data: bytes) -> str:
    sid = await _create_archive(client, data)
    file_id = (await _list_archive(client, sid, data)).json()["files"][0][0]
    sent = await _send(client, sid, [(file_id, 0, data)])
    assert sent.json()["upload_complete"] is True, sent.text
    return sid


async def _commit(client, sid, *statuses):
    await client.post(f"{_API}/{sid}/commit", json={"eula_accepted": True})
    for _ in range(100):
        body = (await client.get(f"{_API}/{sid}")).json()
        if body["config"].get("attention") or body["status"] in ("completed", "failed"):
            return body
        await asyncio.sleep(0.05)
    raise AssertionError(body)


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


async def _server(ctx, body) -> MinecraftServer:
    async with ctx["sf"]() as db:
        return await db.get(MinecraftServer, body["server_id"])


@pytest.mark.parametrize("step", ["detect", "fixups", "register"])
@pytest.mark.parametrize("kind", ["archive", "folder"])
def test_unexpected_errors_keep_the_files(ctx, monkeypatch, kind, step):
    """
    EN: Whatever step fails, the files stay, the owner is told, and the next attempt finishes without another upload.
    JA: どの段階で失敗しても、ファイルは残り、所有者に知らせ、次の試行は送り直さずに完了する。
    """
    target = {
        "detect": (worker.minecraft_detect, "detect_server"),
        "fixups": (worker.os_fixups, "apply_os_fixups"),
        "register": (worker, "next_server_sort_order"),
    }[step]
    original, broken = getattr(*target), {"on": True}

    def flaky(*args, **kwargs):
        if broken["on"]:
            raise PermissionError(errno.EACCES, "used by another program")
        return original(*args, **kwargs)

    monkeypatch.setattr(*target, flaky)

    async def scenario(client):
        if kind == "archive":
            sid = await _upload_archive(client, _zip(SERVER))
        else:
            sid = await _create(client)
            listed = await _register(client, sid, [[path, len(text), 1.0] for path, text in SERVER.items()])
            ids = [item[0] for item in listed.json()["files"]]
            await _send(client, sid, [(i, 0, text.encode()) for i, text in zip(ids, SERVER.values(), strict=True)])
        body = await _commit(client, sid)
        assert body["status"] == "commit_pending" and body["config"]["attention"]["code"] == "IMPORT_INTERNAL"
        assert svc.staging_dir_for(sid).exists() and not (ctx["servers"] / "srv").exists()
        assert [(item.status, item.user_id) for item in await _notices(ctx["sf"])] == [("warning", "owner")]

        broken["on"] = False
        return await _server(ctx, await _commit(client, sid))

    server = _run(ctx, scenario)
    assert (server.server_type, server.mc_version) == ("paper", "1.20.1")
    assert (ctx["servers"] / "srv" / "world" / "level.dat").read_text(encoding="utf-8") == "w" * 500
    assert not any((ctx["servers"] / ".import-staging").iterdir())


def test_full_disk_during_extraction_can_be_repeated(ctx, monkeypatch):
    """
    EN: Extraction stops before the disk is full, removes what it wrote, and works once there is room.
    JA: 展開はディスクを使い切る前に止まり、書き込んだ分を消し、空きができれば成功する。
    """

    async def scenario(client):
        sid = await _upload_archive(client, _zip(SERVER))
        ctx["free"]["bytes"] = svc._STORAGE_SAFETY_MARGIN_BYTES + 100
        body = await _commit(client, sid)
        assert body["config"]["attention"]["code"] == "IMPORT_STORAGE_EXHAUSTED"
        assert not (svc.staging_dir_for(sid) / "payload").exists()
        ctx["free"]["bytes"] = 10 * 1024**3
        assert (await _commit(client, sid))["status"] == "completed"

    _run(ctx, scenario)


def test_limits_name_the_setting_and_keep_the_archive(ctx, monkeypatch):
    monkeypatch.setattr(settings, "IMPORT_MAX_ENTRIES", 2)

    async def scenario(client):
        sid = await _upload_archive(client, _zip(SERVER))
        attention = (await _commit(client, sid))["config"]["attention"]
        assert attention["code"] == "IMPORT_TOO_LARGE"
        assert attention["params"] == {"setting": "IMPORT_MAX_ENTRIES", "limit": 2}
        monkeypatch.setattr(settings, "IMPORT_MAX_ENTRIES", 10)
        assert (await _commit(client, sid))["status"] == "completed"

    _run(ctx, scenario)


@pytest.mark.parametrize("damage", ["truncated", "content", "encrypted"])
def test_damaged_archives_are_not_kept(ctx, damage):
    """
    EN: Trying a damaged archive again cannot help, so its data is removed at once.
    JA: 壊れた圧縮ファイルは、もう一度試しても成功しないため、データをすぐに削除する。
    """
    data = bytearray(_zip({"srv/server.jar": " ".join(str(number * number) for number in range(3000))}))
    if damage == "truncated":
        data = data[: len(data) // 2]
    elif damage == "content":
        data[60:70] = b"\xff" * 10
    else:
        data[6] |= 1
        data[data.index(b"PK\x01\x02") + 8] |= 1

    async def scenario(client):
        sid = await _upload_archive(client, bytes(data))
        body = await _commit(client, sid)
        assert (body["status"], body["error"]["code"]) == ("failed", "IMPORT_ARCHIVE_INVALID")
        # EN: The files are removed right after the failure has been recorded.
        # JA: ファイルは、失敗を記録した直後に削除される。
        for _ in range(100):
            if not svc.staging_dir_for(sid).exists():
                return
            await asyncio.sleep(0.05)
        raise AssertionError("the data of a damaged archive was kept")

    _run(ctx, scenario)


def test_storage_errors_are_not_mistaken_for_damage(tmp_path, monkeypatch):
    source = tmp_path / "a.zip"
    source.write_bytes(_zip(SERVER))

    def failing(*_args):
        raise archives.ArchiveInvalid("cannot read") from OSError(errno.EIO, "input/output error")

    monkeypatch.setattr(archives, "_extract_zip_sync", failing)
    with pytest.raises(OSError) as caught:
        asyncio.run(archives.extract_archive(source, tmp_path / "out", fmt="zip", limits=archives.default_limits()))
    assert caught.value.errno == errno.EIO


@pytest.mark.parametrize("moved", [True, False])
def test_restart_between_placing_and_registering(ctx, moved):
    """
    EN: A restart after the files were placed resumes and registers the server, even though its status is further on.
    JA: ファイルの配置後に再起動しても、状態が先へ進んだまま処理を再開し、サーバーを登録する。
    """

    async def scenario(client):
        sid = await _create(client)
        ids = [i[0] for i in (await _register(client, sid, [["srv/paper-1.20.1.jar", 1, 1.0], ["srv/b", 1, 1.0]])).json()["files"]]
        await _send(client, sid, [(ids[0], 0, b"a"), (ids[1], 0, b"b")])
        async with ctx["sf"]() as db:
            session = await db.get(ImportSession, sid)
            session.status, session.commit_requested = "registering", True
            session.config_json = '{"server_type": "vanilla", "placing": "srv", "phase4_dispatched": true}'
            db.add(ImportTask(task_id="t1", session_id=sid, phase="phase4", status="running"))
            await db.commit()
        if moved:
            (svc.staging_dir_for(sid) / "payload" / "srv").rename(ctx["servers"] / "srv")
        await svc.recover_sessions_on_startup()
        return await _server(ctx, await _wait_for(client, sid, "completed", "failed"))

    assert _run(ctx, scenario).directory == str((ctx["servers"] / "srv").resolve())
    assert (ctx["servers"] / "srv" / "b").read_bytes() == b"b"


def test_archive_continues_only_with_the_same_file(ctx):
    """
    EN: Another size is refused, another date is accepted, and different contents are noticed. Nothing is lost by it.
    JA: サイズが違えば拒否し、日時の違いは許し、中身の違いに気付く。どの場合も受信済みのデータは失われない。
    """
    data = _zip(SERVER)
    half = len(data) // 2

    async def scenario(client):
        sid = await _create_archive(client, data)
        file_id = (await _list_archive(client, sid, data)).json()["files"][0][0]
        await _send(client, sid, [(file_id, 0, data[:half])])

        assert (await _list_archive(client, sid, data + b"x", scan="b")).status_code == 409
        assert (await _register(client, sid, [["a", 1, 1.0], ["b", 1, 1.0]], scan="c")).status_code == 400
        again = (await _list_archive(client, sid, data, scan="d", mtime=99.0)).json()
        assert again["files"] == [[file_id, half]]

        async def compare(sample: bytes, query=""):
            url = f"{_API}/{sid}/compare{query}"
            header = f"[[{file_id},4,{len(sample)}]]".encode()
            return (await client.put(url, content=len(header).to_bytes(4, "big") + header + sample)).json()

        assert (await compare(data[4:20]))["differing"] == []
        assert (await compare(b"other contents!!"))["differing"] == [file_id]
        assert (await client.get(f"{_API}/{sid}")).json()["received_bytes"] == half
        assert (await compare(b"other contents!!", "?discard=true"))["received_bytes"] == 0
        await _send(client, sid, [(file_id, 0, data)])
        assert (await _commit(client, sid))["status"] == "completed"

    _run(ctx, scenario)


def test_archive_started_with_numbered_chunks_continues_in_batches(ctx):
    """
    EN: Uploads started by an earlier version, or by a client of the chunk API, are taken over with what they received.
    JA: 以前の版や、チャンク API のクライアントが始めたアップロードを、受信済みの分ごと引き継ぐ。
    """
    data = _zip(SERVER)

    async def scenario(client):
        sid = await _create_archive(client, data)

        async def chunk(index, content):
            headers = {"X-Chunk-Index": str(index), "X-Chunk-Size": str(len(content))}
            return await client.put(f"{_API}/{sid}/chunks", content=content, headers=headers)

        assert (await chunk(0, data[:100])).status_code == 200
        with open(svc.staging_dir_for(sid) / "archive.bin", "ab") as handle:
            handle.write(b"left over from a chunk that failed halfway")
        listed = (await _list_archive(client, sid, data)).json()
        assert listed["files"][0][1] == 100 and listed["received_bytes"] == 100
        assert (await chunk(1, data[100:])).status_code == 409
        await _send(client, sid, [(listed["files"][0][0], 100, data[100:])])
        assert (await _commit(client, sid))["status"] == "completed"

    _run(ctx, scenario)


def test_repeated_chunk_after_a_failed_write_does_not_damage_the_archive(ctx, monkeypatch):
    data = _zip(SERVER)
    original, calls = upload_svc._write_chunk, []

    def failing_once(path, offset, content):
        calls.append(offset)
        if len(calls) == 2:
            original(path, offset, content[:7])
            raise OSError(errno.ENOSPC, "No space left on device")
        original(path, offset, content)

    monkeypatch.setattr(upload_svc, "_write_chunk", failing_once)

    async def scenario(client):
        sid = await _create_archive(client, data)
        for index, content, expected in ((0, data[:100], 200), (1, data[100:], 507), (1, data[100:], 200)):
            headers = {"X-Chunk-Index": str(index), "X-Chunk-Size": str(len(content))}
            resp = await client.put(f"{_API}/{sid}/chunks", content=content, headers=headers)
            assert resp.status_code == expected, resp.text
        assert (svc.staging_dir_for(sid) / "archive.bin").read_bytes() == data

    _run(ctx, scenario)
