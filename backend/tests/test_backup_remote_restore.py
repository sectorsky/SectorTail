# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Restoring backups that exist only at a destination, for every type of destination, with and without room for a
    temporary copy. The server must stay untouched whenever the archive cannot be read completely.
JA: 保存先にだけあるバックアップからの復元を、すべての種別について、一時的なコピーを置く余裕がある場合とない場合の両方で
    検証する。アーカイブを完全に読めないときは、サーバーに一切触れないことを確かめる。
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from core.config import settings
from models import Backup, BackupProfile, MinecraftServer, Notification
from services import backup_fetch, backup_history, backup_restore, backup_space, backup_state
from services.backup_crypto import encrypt_profile_password
from services.notification_service import NotificationService
from services.storage import ADAPTERS
from tests.backup_helpers import (
    api_client,
    backup_world,
    local_files,
    make_profile,
    read_files,
    run_backup,
    server_files,
    write_files,
)
from tests.storage_fakes import ALL_KINDS, destination

RANGED = tuple(kind for kind in ALL_KINDS if ADAPTERS[kind].range_read)


@pytest.fixture(autouse=True)
def _forget_fetched_copies():
    backup_fetch._FETCHED.clear()
    yield
    backup_fetch._FETCHED.clear()


def _spoil(folder: Path) -> None:
    """
    EN: Change, delete, and add files, as playing on after the backup would.
    JA: バックアップの後に遊び続けたときのように、ファイルを変更・削除・追加する。
    """
    (folder / "world" / "level.dat").write_bytes(b"newer level")
    (folder / "plugins" / "config.yml").unlink()
    (folder / "world" / "new.mca").write_bytes(b"new")


async def _restore(db, record, target_id: str, **options):
    source = await backup_history.resolve_archive(db, "srv", record, target_id)
    server = await db.get(MinecraftServer, "srv")
    profile = await db.get(BackupProfile, record.profile_id) if record.profile_id else None
    notif = await NotificationService.create(db, type="restore", title="t", message="m", server_id="srv")
    result = await backup_restore.restore_backup(
        "srv", server.directory, record.path, notif.id, {"source": source, "_profile": profile, **options}
    )
    return result, await db.get(Notification, notif.id, populate_existing=True)


def _fill_disk(monkeypatch, allowed: int = 100_000) -> None:
    """
    EN: Report too little room for the archive, but enough for the files that are replaced in place.
    JA: アーカイブは収まらないが、置き換えるファイルの分には足りる空き容量を返す。
    """
    monkeypatch.setattr(backup_space, "free_bytes", lambda _path: allowed + backup_space.MARGIN_BYTES)
    monkeypatch.setattr(backup_restore, "free_bytes", lambda _path: allowed)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("fmt", "password"), [("zip", ""), ("zip", "pass"), ("tar.gz", "pass"), ("7z", "")], ids=["zip", "zip-enc", "tar-enc", "7z"]
)
@pytest.mark.parametrize("kind", ALL_KINDS)
async def test_every_destination_restores_without_a_local_original(
    kind: str, fmt: str, password: str, tmp_path: Path, monkeypatch
):
    """
    EN: The whole server comes back from the destination alone, and no temporary file remains.
    JA: 保存先のコピーだけからサーバー全体が元に戻り、一時ファイルも残らない。
    """
    async with destination(kind, tmp_path, monkeypatch) as remote, backup_world(tmp_path, monkeypatch) as (db, folder, _p):
        profile = await make_profile(
            db, [remote.target], keep_local=False, format=fmt, encryption_password=encrypt_profile_password(password)
        )
        ok, record, notif = await run_backup(db, profile)
        assert ok is True, notif.message
        assert local_files() == []

        [entry] = await backup_history.list_backups(db, "srv", check_existence=True)
        assert [(s["kind"], s["storage_type"], s["available"]) for s in entry["sources"]] == [("destination", kind, True)]
        assert "credentials" not in json.dumps(entry)

        _spoil(folder)
        result, notif = await _restore(db, record, remote.target["id"])
        assert result == {"success": True}, notif.message
        assert read_files(folder) == {**server_files(), "world/new.mca": b"new"}
        assert local_files() == []

        result, notif = await _restore(db, record, remote.target["id"], overwrite=False)
        assert result["success"], notif.message
        assert read_files(folder) == server_files()
        assert [path.name for path in tmp_path.iterdir() if "_restore_temp" in path.name] == []


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ALL_KINDS)
async def test_single_files_can_be_restored(kind: str, tmp_path: Path, monkeypatch):
    async with destination(kind, tmp_path, monkeypatch) as remote, backup_world(tmp_path, monkeypatch) as (db, folder, _p):
        _, record, _ = await run_backup(db, await make_profile(db, [remote.target], keep_local=False))
        _spoil(folder)
        result, notif = await _restore(db, record, remote.target["id"], target_paths=["world/level.dat"])
        assert result["success"], notif.message
        files = read_files(folder)
        assert files["world/level.dat"] == b"level"
        assert "plugins/config.yml" not in files


@pytest.mark.asyncio
@pytest.mark.parametrize(("fmt", "password"), [("zip", ""), ("zip", "pass"), ("tar.gz", "pass")], ids=["zip", "zip-enc", "tar-enc"])
@pytest.mark.parametrize("kind", RANGED)
async def test_restore_works_without_room_for_the_archive(kind: str, fmt: str, password: str, tmp_path: Path, monkeypatch):
    """
    EN: With a full disk the files come straight from the destination, and the safety copy goes there too.
    JA: ディスクに空きがない場合は、保存先から直接戻し、安全コピーも同じ保存先に作る。
    """
    async with destination(kind, tmp_path, monkeypatch) as remote, backup_world(tmp_path, monkeypatch) as (db, folder, _p):
        profile = await make_profile(
            db, [remote.target], keep_local=False, format=fmt, encryption_password=encrypt_profile_password(password)
        )
        _, record, _ = await run_backup(db, profile)
        _spoil(folder)
        spoiled = read_files(folder)
        _fill_disk(monkeypatch)
        source = await backup_history.resolve_archive(db, "srv", record, remote.target["id"])
        plan = await backup_restore.plan_restore("srv", source)
        assert plan["mode"] == "direct"
        assert plan["needed_bytes"] == record.size_bytes

        result, notif = await _restore(db, record, remote.target["id"])
        assert (result["success"], result["needs_direct"]) == (False, True)
        assert read_files(folder) == spoiled

        # EN: OneDrive cannot take a file of unknown size, so the safety copy has to be switched off there.
        # JA: OneDrive はサイズが未確定のファイルを受け取れないため、安全コピーを作らずに復元する。
        safety = kind != "onedrive"
        result, notif = await _restore(db, record, remote.target["id"], direct=True, create_safety_backup=safety, overwrite=False)
        assert result["success"], notif.message
        assert read_files(folder) == server_files()
        assert local_files() == []
        server = await db.get(MinecraftServer, "srv", populate_existing=True)
        assert server.incomplete_restore_json == ""
        assert len(remote.archives()) == (2 if safety else 1)

        if safety:
            copy = await db.get(Backup, result["safety_backup_id"], populate_existing=True)
            assert (copy.purpose, copy.status, copy.local_state) == ("pre_restore", "done", "none")


@pytest.mark.asyncio
async def test_damaged_archive_is_never_extracted_directly(tmp_path: Path, monkeypatch):
    """
    EN: Direct restoring reads everything once before it touches the server.
    JA: 直接復元では、サーバーに触れる前に全体を 1 度読んで照合する。
    """
    async with destination("sftp", tmp_path, monkeypatch) as remote, backup_world(tmp_path, monkeypatch) as (db, folder, _p):
        _, record, _ = await run_backup(db, await make_profile(db, [remote.target], keep_local=False))
        [(name, data)] = remote.archives().items()
        remote.corrupt(name, data[:5000] + b"damage" + data[5006:])
        before = read_files(folder)
        _fill_disk(monkeypatch)
        result, notif = await _restore(db, record, remote.target["id"], direct=True, overwrite=False)
        assert result["success"] is False
        assert "error_checksum_mismatch" in notif.message
        assert read_files(folder) == before


@pytest.mark.asyncio
async def test_safety_copy_restores_the_state_before(tmp_path: Path, monkeypatch):
    """
    EN: The copy made at the destination is an ordinary backup, does not count as a generation, and can be deleted.
    JA: 保存先に作った安全コピーは通常のバックアップとして戻せる。世代には数えず、削除もできる。
    """
    async with destination("sftp", tmp_path, monkeypatch) as remote, backup_world(tmp_path, monkeypatch) as (db, folder, _p):
        profile = await make_profile(db, [remote.target], keep_local=False, max_keep_count=1)
        _, record, _ = await run_backup(db, profile)
        _spoil(folder)
        spoiled = read_files(folder)
        _fill_disk(monkeypatch)
        result, notif = await _restore(db, record, remote.target["id"], direct=True, create_safety_backup=True)
        assert result["success"], notif.message
        copy = await db.get(Backup, result["safety_backup_id"], populate_existing=True)
        monkeypatch.setattr(backup_space, "free_bytes", lambda _path: 10**12)
        monkeypatch.setattr(backup_restore, "free_bytes", lambda _path: 10**12)

        ok, newer, _ = await run_backup(db, profile)
        assert ok is True
        assert len(remote.archives()) == 2, "the older generation is gone, the safety copy is not"
        result, notif = await _restore(db, copy, remote.target["id"], overwrite=False)
        assert result["success"], notif.message
        assert read_files(folder) == spoiled

        async with api_client(db) as client:
            res = await client.request(
                "DELETE", "/api/backup/srv/delete", json={"backup_id": copy.id, "delete_remote": True}
            )
            assert res.json() == {"success": True, "remaining": []}
        assert set(remote.archives()) == {Path(newer.path).name}


@pytest.mark.asyncio
@pytest.mark.parametrize("problem", ["missing", "unauthorized", "damaged", "password"])
async def test_server_keeps_running_when_the_archive_is_unusable(problem: str, tmp_path: Path, monkeypatch):
    """
    EN: Fetching and checking come before the server is stopped, so none of these problems interrupts the game.
    JA: 取得と確認はサーバーを止める前に行うため、これらの問題が起きてもサーバーは止まらない。
    """
    async with (
        destination("smb", tmp_path, monkeypatch) as remote,
        backup_world(tmp_path, monkeypatch, process="running") as (db, folder, proc),
    ):
        profile = await make_profile(
            db, [remote.target], keep_local=False,
            encryption_password=encrypt_profile_password("pass" if problem == "password" else ""),
        )
        _, record, _ = await run_backup(db, profile)
        [(name, data)] = remote.archives().items()
        if problem == "missing":
            remote.remove(name)
        elif problem == "unauthorized":
            remote.faults.unauthorized = True
        elif problem == "damaged":
            remote.corrupt(name, data[:-10] + b"0123456789")
        proc.events.clear()
        before = read_files(folder)
        options = {"decryption_password": "wrong"} if problem == "password" else {}
        result, notif = await _restore(
            db, record, remote.target["id"], auto_stop=True, confirm_stop=True, create_safety_backup=True, **options
        )
        assert (result["success"], notif.status) == (False, "failed")
        assert proc.events == []
        assert read_files(folder) == before
        assert [name for name in local_files() if "fetch" not in name] == []
        expected = {"damaged": "error_checksum_mismatch", "password": "decryption_failed"}.get(problem, "restore_fetch_failed")
        assert expected in notif.message


@pytest.mark.asyncio
@pytest.mark.parametrize("fmt", ["zip", "tar.gz"])
@pytest.mark.parametrize(
    ("limit", "value", "message"),
    [
        ("IMPORT_MAX_COMPRESSION_RATIO", 2, "error_limit_ratio?limit=2"),
        ("IMPORT_MAX_EXTRACT_BYTES", 1_000_000, "error_limit_size"),
        ("IMPORT_MAX_ENTRIES", 2, "error_limit_entries?limit=2"),
    ],
)
async def test_limits_are_checked_before_files_change(
    fmt: str, limit: str, value: int, message: str, tmp_path: Path, monkeypatch
):
    """
    EN: An archive that extraction would stop at halfway is refused while the server's files are still complete.
    JA: 展開の途中で上限に達するアーカイブは、サーバーのファイルが完全なうちに断る。
    """
    async with destination("local", tmp_path, monkeypatch) as remote, backup_world(tmp_path, monkeypatch) as (db, folder, _p):
        (folder / "world" / "empty.mca").write_bytes(bytes(3 * 1024 * 1024))
        _, record, _ = await run_backup(db, await make_profile(db, [remote.target], keep_local=False, format=fmt))
        _spoil(folder)
        spoiled = read_files(folder)
        monkeypatch.setattr(settings, "IMPORT_MAX_COMPRESSION_RATIO", 10_000)
        monkeypatch.setattr(settings, limit, value)
        result, notif = await _restore(db, record, remote.target["id"])
        assert not result["success"]
        assert message in notif.message
        assert read_files(folder) == spoiled
        assert (await db.get(MinecraftServer, "srv", populate_existing=True)).incomplete_restore_json == ""


@pytest.mark.asyncio
async def test_cancelling_a_restore_is_possible_until_files_change(tmp_path: Path, monkeypatch):
    async with (
        destination("webdav", tmp_path, monkeypatch) as remote,
        backup_world(tmp_path, monkeypatch, process="running") as (db, folder, proc),
    ):
        _, record, _ = await run_backup(db, await make_profile(db, [remote.target], keep_local=False))
        proc.events.clear()
        before = read_files(folder)
        original = backup_fetch._read_all

        async def _cancelled(source, write, on_received):
            [notif_id] = backup_state._cancel_events
            backup_state.request_cancel(notif_id)
            await original(source, write, on_received)

        monkeypatch.setattr(backup_fetch, "_read_all", _cancelled)
        result, notif = await _restore(db, record, remote.target["id"], auto_stop=True, confirm_stop=True)
        assert (result["cancelled"], notif.status) == (True, "cancelled")
        assert (proc.events, read_files(folder), local_files()) == ([], before, [])


@pytest.mark.asyncio
async def test_failed_safety_copy_starts_the_server_again(tmp_path: Path, monkeypatch):
    async def _free(_server_id: str):
        return None

    async def _fail(*_args):
        raise OSError("no")

    monkeypatch.setattr("services.server_lifecycle_service.wait_for_server_ports_by_id", _free)
    async with (
        destination("local", tmp_path, monkeypatch) as remote,
        backup_world(tmp_path, monkeypatch, process="running") as (db, folder, proc),
    ):
        _, record, _ = await run_backup(db, await make_profile(db, [remote.target], keep_local=False))
        proc.events.clear()
        before = read_files(folder)
        monkeypatch.setattr(backup_restore, "_create_safety_backup", _fail)
        result, notif = await _restore(
            db, record, remote.target["id"], auto_stop=True, confirm_stop=True, create_safety_backup=True
        )
        assert result["success"] is False
        assert "restore_safety_backup_failed" in notif.message
        assert proc.events == ["stop", "start"]
        assert read_files(folder) == before


@pytest.mark.asyncio
async def test_interrupted_restore_blocks_the_start(tmp_path: Path, monkeypatch):
    """
    EN: Mixed files must not be started by accident. Repeating the restore or an explicit decision lifts the block.
    JA: 新旧のファイルが混ざったまま誤って起動しないようにする。復元のやり直しか、明示的な解除で起動できるようになる。
    """
    from services.world_reset import service as world_reset

    async with (
        destination("sftp", tmp_path, monkeypatch) as remote,
        backup_world(tmp_path, monkeypatch) as (db, folder, _p),
    ):
        _, record, _ = await run_backup(db, await make_profile(db, [remote.target], keep_local=False))
        original = backup_restore.safe_extract_zip

        def _broken(*args, **kwargs):
            original(*args, **{**kwargs, "include_prefixes": ["world"]})
            raise OSError("connection lost")

        monkeypatch.setattr(backup_restore, "safe_extract_zip", _broken)
        result, notif = await _restore(db, record, remote.target["id"])
        assert result["files_changed"] is True
        assert "restore_interrupted" in notif.message
        process = type("P", (), {"server_id": "srv", "server_dir": str(folder)})()
        assert await world_reset.prepare_start(process, crash_recovery=False) == "restore_incomplete"

        async with api_client(db) as client:
            state = (await client.get("/api/backup/srv/server-status")).json()
            assert state["incomplete_restore"]["backup_id"] == record.id
            assert (await client.delete("/api/backup/srv/restore-state")).status_code == 200
            assert (await client.get("/api/backup/srv/server-status")).json()["incomplete_restore"] is None
        assert await world_reset.prepare_start(process, crash_recovery=False) == ""

        await _restore(db, record, remote.target["id"])
        monkeypatch.setattr(backup_restore, "safe_extract_zip", original)
        result, _ = await _restore(db, record, remote.target["id"])
        assert result["success"] is True
        assert await world_reset.prepare_start(process, crash_recovery=False) == ""


@pytest.mark.asyncio
async def test_replaced_files_come_back_after_a_crash(tmp_path: Path, monkeypatch):
    """
    EN: A full replacement moves the old files aside. If the process dies meanwhile, the next start puts them back.
    JA: 完全置換では以前のファイルを退避する。その間にプロセスが落ちた場合は、次の起動時に元へ戻す。
    """
    from services.backup_recovery import recover_on_boot

    async with backup_world(tmp_path, monkeypatch) as (db, folder, _p):
        aside = Path(f"{folder}_restore_temp")
        shutil.move(folder, aside)
        write_files(folder, {"world/level.dat": b"half"})
        server = await db.get(MinecraftServer, "srv")
        server.incomplete_restore_json = json.dumps({"backup_id": "b", "name": "b.zip", "aside": str(aside)})
        await db.commit()
        await recover_on_boot()
        assert read_files(folder) == server_files()
        assert not aside.exists()
        assert (await db.get(MinecraftServer, "srv", populate_existing=True)).incomplete_restore_json == ""


@pytest.mark.asyncio
async def test_changed_folder_does_not_hide_older_backups(tmp_path: Path, monkeypatch):
    """
    EN: Every backup remembers its own location, so choosing another folder later does not matter.
    JA: バックアップごとに場所を記録しているため、後から保存先のフォルダを変えても以前の分を戻せる。
    """
    async with destination("s3", tmp_path, monkeypatch) as remote, backup_world(tmp_path, monkeypatch) as (db, folder, _p):
        profile = await make_profile(db, [remote.target], keep_local=False)
        _, record, _ = await run_backup(db, profile)
        async with api_client(db) as client:
            await client.post(
                f"/api/backup/srv/profiles/{profile.id}/destinations/dst-s3/select-root", json={"remote_path": "elsewhere"}
            )
        await db.refresh(profile)
        [entry] = await backup_history.list_backups(db, "srv", check_existence=True)
        assert entry["sources"][0]["available"] is True
        result, notif = await _restore(db, record, "dst-s3")
        assert result["success"], notif.message
