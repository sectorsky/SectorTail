# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Profiles that keep no local backup: the archive is built locally, sent, confirmed, and only then removed.
JA: ローカルに残さない設定の検証。アーカイブはローカルで作って送り、保存を確認できてから削除する。
"""

from __future__ import annotations

import asyncio
import io
import json
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from models import Backup
from services import backup_state
from services.backup_records import failed_destinations, stored_copies
from sqlalchemy import select
from tests.backup_helpers import backup_world, local_files, make_profile, run_backup, server_files
from tests.storage_fakes import ALL_KINDS, destination


def _zip_contents(data: bytes) -> dict[str, bytes]:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        assert archive.testzip() is None
        return {name: archive.read(name) for name in archive.namelist()}


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ALL_KINDS)
async def test_nothing_stays_on_this_machine(kind: str, tmp_path: Path, monkeypatch):
    """
    EN: After a successful run the destination has the whole backup and the local folder has no file at all.
    JA: 成功した後は、保存先にバックアップの全体があり、ローカルのフォルダにはファイルが 1 つも残らない。
    """
    async with destination(kind, tmp_path, monkeypatch) as remote, backup_world(tmp_path, monkeypatch) as (db, _, _proc):
        profile = await make_profile(db, [remote.target], keep_local=False)
        ok, record, notif = await run_backup(db, profile)

        assert ok is True, notif.message
        assert notif.status == "success", notif.message
        assert (record.status, record.local_state, record.leftovers_json) == ("done", "none", "")
        assert local_files() == []
        [(name, data)] = remote.archives().items()
        assert name == Path(record.path).name
        assert _zip_contents(data) == server_files()
        assert stored_copies(record)[remote.target["id"]]["remote_filename"] == name
        assert record.size_bytes == len(data)


@pytest.mark.asyncio
async def test_existing_profiles_still_keep_a_local_backup(tmp_path: Path, monkeypatch):
    """
    EN: Without the new option everything stays as it was, even when the copy elsewhere fails.
    JA: 新しい設定を使わなければ、別の場所へのコピーに失敗した場合も含めて、従来どおりに動く。
    """
    async with destination("sftp", tmp_path, monkeypatch) as remote, backup_world(tmp_path, monkeypatch) as (db, _, _proc):
        profile = await make_profile(db, [remote.target])
        ok, record, notif = await run_backup(db, profile)
        assert (ok, notif.status, record.local_state) == (True, "success", "kept")
        assert Path(record.path).is_file()
        assert list(remote.archives()) == [Path(record.path).name]

        remote.faults.unauthorized = True
        ok, record, notif = await run_backup(db, profile)
        assert (ok, record.status, record.local_state) == (True, "done", "kept")
        assert notif.message.startswith("i18n:backup.notif.completed_external_all_failed")
        assert Path(record.path).is_file()


@pytest.mark.asyncio
async def test_backup_is_held_locally_when_no_destination_accepts_it(tmp_path: Path, monkeypatch):
    """
    EN: Only the newest failed run is held. The run counts as failed, and the next success removes the held copy.
    JA: 失敗した回は最新の 1 回分だけを保管する。結果は失敗として扱い、次に成功したら保管分を消す。
    """
    async with destination("smb", tmp_path, monkeypatch) as remote, backup_world(tmp_path, monkeypatch) as (db, _, _proc):
        profile = await make_profile(db, [remote.target], keep_local=False, retry_limit=1)
        remote.faults.unreachable = True
        for _ in range(2):
            ok, record, notif = await run_backup(db, profile)
            assert (ok, record.status, record.local_state) == (False, "failed", "held")
            assert notif.status == "failed"
            assert notif.message.startswith("i18n:backup.notif.held_locally")
            assert local_files() == [f"srv/{Path(record.path).name}"]
            assert _zip_contents(Path(record.path).read_bytes()) == server_files()
            assert failed_destinations(record)[0]["name"] == "My smb"
        assert len((await db.execute(select(Backup))).scalars().all()) == 1

        remote.faults.unreachable = False
        ok, record, _ = await run_backup(db, profile)
        assert ok is True
        assert local_files() == []
        assert [row.status for row in (await db.execute(select(Backup))).scalars()] == ["done"]


@pytest.mark.asyncio
async def test_one_good_copy_is_enough_and_the_failure_is_reported(tmp_path: Path, monkeypatch):
    async with (
        destination("smb", tmp_path, monkeypatch) as broken,
        destination("webdav", tmp_path, monkeypatch) as good,
        backup_world(tmp_path, monkeypatch) as (db, _, _proc),
    ):
        broken.faults.unreachable = True
        profile = await make_profile(db, [broken.target, good.target], keep_local=False)
        ok, record, notif = await run_backup(db, profile)
        assert (ok, record.status, record.local_state) == (True, "done", "none")
        assert notif.status == "failed"
        assert notif.message.startswith("i18n:backup.notif.completed_external_partial?names=My+smb")
        assert list(stored_copies(record)) == ["dst-webdav"]
        assert [entry["name"] for entry in failed_destinations(record)] == ["My smb"]
        assert local_files() == []


@pytest.mark.asyncio
async def test_failed_upload_is_repeated(tmp_path: Path, monkeypatch):
    """
    EN: The number of retries applies to sending. A rejected login is not repeated, because it cannot succeed.
    JA: やり直す回数は送信に適用する。ログインの拒否は、繰り返しても成功しないためやり直さない。
    """
    from services.storage_service import StorageService

    async with destination("local", tmp_path, monkeypatch) as remote, backup_world(tmp_path, monkeypatch) as (db, _, _proc):
        original = StorageService.single_upload
        calls: list[int] = []
        retryable = True

        async def _flaky(path, target, checksums, **kwargs):
            calls.append(1)
            if len(calls) < 3:
                return {**StorageService.failure_result(target, "timeout"), "retryable": retryable}
            return await original(path, target, checksums, **kwargs)

        monkeypatch.setattr(StorageService, "single_upload", staticmethod(_flaky))
        profile = await make_profile(db, [remote.target], keep_local=False, retry_limit=2)
        ok, _record, _ = await run_backup(db, profile)
        assert (ok, len(calls)) == (True, 3)

        calls.clear()
        retryable = False
        ok, _record, _ = await run_backup(db, profile)
        assert (ok, len(calls)) == (False, 1)


@pytest.mark.asyncio
@pytest.mark.parametrize("damaged", [False, True])
async def test_reading_back_finds_damaged_copies(damaged: bool, tmp_path: Path, monkeypatch):
    """
    EN: With the option on, a copy of the right size but wrong content does not count, and the local file survives.
    JA: 読み戻しを有効にすると、サイズが同じでも内容が違うコピーは成功とみなさず、ローカルのファイルを残す。
    """
    from services.storage.remote import SftpStorageAdapter

    async with destination("sftp", tmp_path, monkeypatch) as remote, backup_world(tmp_path, monkeypatch) as (db, _, _proc):
        original = SftpStorageAdapter.upload_file

        async def _upload(self, *args, **kwargs):
            result = await original(self, *args, **kwargs)
            if damaged:
                [(name, data)] = remote.archives().items()
                remote.corrupt(name, b"\0" * len(data))
            return result

        monkeypatch.setattr(SftpStorageAdapter, "upload_file", _upload)
        profile = await make_profile(db, [remote.target], keep_local=False, verify_readback=True)
        ok, record, _ = await run_backup(db, profile)
        assert ok is not damaged
        assert record.local_state == ("held" if damaged else "none")
        assert len(remote.archives()) == (0 if damaged else 1)


@pytest.mark.asyncio
async def test_unknown_size_is_checked_by_reading_back(tmp_path: Path, monkeypatch):
    """
    EN: A server that reports no size must not become the only copy without any check.
    JA: サイズを返さないサーバーのコピーを、何も確かめずに唯一のバックアップにはしない。
    """
    async with destination("webdav", tmp_path, monkeypatch) as remote, backup_world(tmp_path, monkeypatch) as (db, _, _proc):
        remote.faults.hide_size = True
        ok, record, _ = await run_backup(db, await make_profile(db, [remote.target], keep_local=False))
        assert ok is True
        assert json.loads(record.verification_log)["storage"][0]["detail"] == "readback"


@pytest.mark.asyncio
@pytest.mark.parametrize("keep_local", [True, False])
async def test_cancelling_removes_every_trace(keep_local: bool, tmp_path: Path, monkeypatch):
    """
    EN: Cancelling while the second place is served also removes the copy that already reached the first.
    JA: 2 か所目へ送っている間に中止すると、1 か所目へ届いたコピーも取り除く。
    """
    from services.storage_service import StorageService

    async with (
        destination("local", tmp_path, monkeypatch) as first,
        destination("sftp", tmp_path, monkeypatch) as second,
        backup_world(tmp_path, monkeypatch) as (db, _, _proc),
    ):
        original = StorageService.single_upload

        async def _cancel_second(path, target, checksums, **kwargs):
            if target["storage_type"] == "sftp":
                assert len(first.archives()) == 1
                [job] = backup_state._running_jobs
                backup_state.request_cancel(job)
            return await original(path, target, checksums, **kwargs)

        monkeypatch.setattr(StorageService, "single_upload", staticmethod(_cancel_second))
        profile = await make_profile(db, [first.target, second.target], keep_local=keep_local)
        ok, record, notif = await run_backup(db, profile)
        assert (ok, record.status, notif.status) == (False, "cancelled", "cancelled")
        assert (first.files(), second.files(), local_files()) == ({}, {}, [])


@pytest.mark.asyncio
@pytest.mark.parametrize("keep_local", [True, False])
async def test_failing_task_afterwards_keeps_the_backup(keep_local: bool, tmp_path: Path, monkeypatch):
    """
    EN: A command that fails after the backup must not delete it.
    JA: 保存の後に実行するコマンドが失敗しても、バックアップは消さない。
    """
    async with destination("local", tmp_path, monkeypatch) as remote, backup_world(tmp_path, monkeypatch) as (db, _, _proc):
        profile = await make_profile(
            db, [remote.target], keep_local=keep_local, post_tasks=json.dumps([{"type": "command", "command": "exit 3"}])
        )
        ok, record, notif = await run_backup(db, profile)
        assert (ok, record.status) == (True, "done")
        assert notif.message.startswith("i18n:backup.notif.completed_post_task_failed")
        assert len(remote.archives()) == 1
        assert Path(record.path).is_file() is keep_local


@pytest.mark.asyncio
@pytest.mark.parametrize("keep_local", [True, False])
@pytest.mark.parametrize("moment", ["sending", "finishing"])
async def test_database_error_never_deletes_a_stored_backup(moment: str, keep_local: bool, tmp_path: Path, monkeypatch):
    """
    EN: Once the archive has arrived, a failure in the bookkeeping is reported but costs no data.
    JA: アーカイブが届いた後に記録の処理が失敗しても、知らせるだけで、データは失わない。
    """
    from services.notification_service import NotificationService

    real = NotificationService.update

    async def _update(db, *args, **kwargs):
        if db is not None and "cleanup_old" in str(kwargs.get("message")):
            raise RuntimeError("database is locked")
        return await real(db, *args, **kwargs)

    def _log_results(*_args):
        raise RuntimeError("database is locked")

    if moment == "finishing":
        monkeypatch.setattr(NotificationService, "update", staticmethod(_update))
    else:
        monkeypatch.setattr("services.backup_delivery.log_results", _log_results)
    async with destination("local", tmp_path, monkeypatch) as remote, backup_world(tmp_path, monkeypatch) as (db, _, _proc):
        ok, record, notif = await run_backup(db, await make_profile(db, [remote.target], keep_local=keep_local))
        assert (ok, record.status, record.local_state) == (True, "done", "kept" if keep_local else "none")
        assert (notif.status, "locked" in notif.message) == ("failed", True)
        assert len(remote.archives()) == 1
        assert Path(record.path).is_file() is keep_local


@pytest.mark.asyncio
async def test_stopping_the_automation_afterwards_keeps_the_backup(tmp_path: Path, monkeypatch):
    """
    EN: Ending the automation while the closing tasks run must not delete the finished backup.
    JA: 後処理のタスクの途中でオートメーションを止めても、できあがったバックアップは消さない。
    """
    reached = asyncio.Event()

    async def _wait(*_args):
        reached.set()
        await asyncio.sleep(60)

    async with destination("local", tmp_path, monkeypatch) as remote, backup_world(tmp_path, monkeypatch) as (db, _, _proc):
        profile = await make_profile(db, [remote.target], keep_local=False)
        monkeypatch.setattr("services.backup_runtime._run_post_tasks", _wait)
        job = asyncio.create_task(run_backup(db, profile))
        await asyncio.wait_for(reached.wait(), 20)
        job.cancel()
        with pytest.raises(asyncio.CancelledError):
            await job
        record = (await db.execute(select(Backup), execution_options={"populate_existing": True})).scalar_one()
        assert (record.status, len(remote.archives())) == ("done", 1)


async def _add_backups(db, profile, remote, count: int, status: str = "done") -> None:
    from services.storage import resolve_adapter

    folder = Path(profile.server_id)
    adapter = resolve_adapter(remote.kind, remote.target)
    for index in range(count):
        name = f"{status}_{index}.zip"
        copies = {}
        if status == "done":
            path = Path(remote.root_dir) / name
            path.write_bytes(b"data")
            result = await adapter.upload_file(str(path), "", "")
            path.unlink()
            copies = {remote.target["id"]: {"file_id": result.file_id, "remote_filename": name}}
        db.add(
            Backup(
                server_id="srv", profile_id=profile.id, name=name[:-4], path=str(folder / name), size_bytes=4, status=status,
                local_state="none", remote_artifacts_json=json.dumps(copies),
                created_at=datetime.now(timezone.utc) - timedelta(hours=index + 1),
            )
        )
    await db.commit()


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ALL_KINDS)
async def test_old_generations_are_deleted_at_the_destination(kind: str, tmp_path: Path, monkeypatch):
    """
    EN: The number of generations applies to the destination, and failed runs do not push out good backups.
    JA: 残す回数は保存先に適用する。失敗した回が、正常なバックアップを押し出すことはない。
    """
    async with destination(kind, tmp_path, monkeypatch) as remote, backup_world(tmp_path, monkeypatch) as (db, _, _proc):
        remote.root_dir = tmp_path  # type: ignore[attr-defined]
        # EN: Switched off, the option would leave files behind that no record points to any more.
        # JA: この設定をオフのまま適用すると、どの記録からもたどれないファイルが残ってしまう。
        profile = await make_profile(db, [remote.target], keep_local=False, max_keep_count=3, remote_retention_enabled=False)
        await _add_backups(db, profile, remote, 4)
        await _add_backups(db, profile, remote, 5, "failed")
        ok, record, _ = await run_backup(db, profile)
        assert ok is True
        assert set(remote.archives()) == {Path(record.path).name, "done_0.zip", "done_1.zip"}
        rows = (await db.execute(select(Backup).where(Backup.status == "done"))).scalars().all()
        assert {Path(row.path).name for row in rows} == set(remote.archives())


@pytest.mark.asyncio
async def test_undeletable_copy_stays_in_the_history(tmp_path: Path, monkeypatch):
    """
    EN: A copy that could not be deleted is tried again next time. One that is already gone needs no deletion.
    JA: 消せなかったコピーは次の回にもう一度試す。すでにないコピーは、削除できたものとして扱う。
    """
    async with destination("smb", tmp_path, monkeypatch) as remote, backup_world(tmp_path, monkeypatch) as (db, _, _proc):
        remote.root_dir = tmp_path  # type: ignore[attr-defined]
        profile = await make_profile(db, [remote.target], keep_local=False, max_keep_count=1)
        await _add_backups(db, profile, remote, 2)
        remote.remove("done_1.zip")
        remote.faults.refuse_delete = True
        await run_backup(db, profile)
        rows = (await db.execute(select(Backup).order_by(Backup.name))).scalars().all()
        assert [row.name for row in rows if row.name.startswith("done")] == ["done_0"]
        assert json.loads(rows[-1].verification_log)["delete_pending"] == ["My smb"]

        remote.faults.refuse_delete = False
        await run_backup(db, profile)
        assert len(remote.archives()) == 1
        assert len((await db.execute(select(Backup))).scalars().all()) == 1


@pytest.mark.asyncio
async def test_full_disk_is_found_before_anything_is_copied(tmp_path: Path, monkeypatch):
    async with destination("local", tmp_path, monkeypatch) as remote, backup_world(tmp_path, monkeypatch) as (db, _, _proc):
        monkeypatch.setattr("services.backup_space.free_bytes", lambda _path: 1000)
        ok, record, notif = await run_backup(db, await make_profile(db, [remote.target], keep_local=False))
        assert (ok, record) == (False, None)
        assert "error_insufficient_space" in notif.message
        assert local_files() == []


@pytest.mark.asyncio
async def test_unfinished_work_of_a_crashed_process_is_cleaned_up(tmp_path: Path, monkeypatch):
    """
    EN: After a crash, work files disappear, a complete local archive is held, and recorded remains elsewhere are removed.
    JA: 異常終了の後は、作業用ファイルを消し、完成していたローカルのアーカイブは保管し、保存先の記録済みの書きかけを消す。
    """
    from services.backup_recovery import clean_destinations, recover_on_boot

    async with destination("sftp", tmp_path, monkeypatch) as remote, backup_world(tmp_path, monkeypatch) as (db, _, _proc):
        profile = await make_profile(db, [remote.target], keep_local=False)
        folder = tmp_path / "backups" / "srv"
        (folder / ".staging" / "snap_1").mkdir(parents=True)
        (folder / ".staging" / "snap_1" / "level.dat").write_bytes(b"x")
        (folder / ".sectortail-1a2b3c4d.partial.zip").write_bytes(b"half")
        (folder / "whole.zip").write_bytes(b"whole")
        (folder / "manual.zip").write_bytes(b"not ours to touch")
        own = tmp_path / "backups" / "srv" / "chosen"
        (own / ".staging").mkdir(parents=True)
        (own / ".staging" / "notes.txt").write_bytes(b"not ours to touch")
        (own / ".sectortail-5e6f7a8b.partial.zip").write_bytes(b"half")
        await make_profile(db, [], storage_path=str(own))
        remote_root = next(path for path in tmp_path.iterdir() if path.name.startswith("remote-sftp"))
        (remote_root / "backups" / "mc").mkdir(parents=True)
        (remote_root / "backups" / "mc" / ".b.zip.1.partial").write_bytes(b"half")
        (remote_root / "backups" / "mc" / ".other.partial").write_bytes(b"not recorded")
        entry = {remote.target["id"]: {"kind": "file", "path": "backups/mc/.b.zip.1.partial"}}
        common = {"server_id": "srv", "profile_id": profile.id, "status": "running"}
        db.add_all(
            [
                Backup(id="held", name="whole", path=str(folder / "whole.zip"), local_state="held", **common),
                Backup(id="direct", name="b", path=str(folder / "b.zip"), local_state="none", leftovers_json=json.dumps(entry), **common),
            ]
        )
        await db.commit()

        for _ in range(2):
            await recover_on_boot()
            await clean_destinations()
        db.expire_all()
        assert local_files() == ["srv/chosen/.staging/notes.txt", "srv/manual.zip", "srv/whole.zip"]
        assert set(remote.files()) == {".other.partial"}
        rows = {row.id: row for row in (await db.execute(select(Backup))).scalars()}
        assert (rows["held"].status, rows["held"].local_state) == ("failed", "held")
        assert (rows["direct"].status, rows["direct"].leftovers_json) == ("failed", "")
