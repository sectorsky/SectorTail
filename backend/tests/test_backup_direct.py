# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Direct writing: no local file at any moment, a short pause of world saving, and relaying to further destinations.
JA: 直接書き込みの検証。どの時点でもローカルにファイルを作らないこと、ワールドの保存を止める時間を短く抑えること、
    ほかの保存先への中継を確かめる。
"""

from __future__ import annotations

import io
import json
import tarfile
import zipfile
from pathlib import Path

import pytest
from services import backup_direct
from services.backup_crypto import DecryptingReader, decrypt_file_to, encrypt_file, encrypt_profile_password
from services.backup_records import failed_destinations, stored_copies
from services.storage_service import StorageService
from tests.backup_helpers import backup_world, local_files, make_profile, run_backup, server_files
from tests.storage_fakes import DIRECT_KINDS, destination

DIRECT = {"keep_local": False, "write_mode": "direct"}


def _contents(name: str, data: bytes, tmp_path: Path) -> dict[str, bytes]:
    if name.endswith(".enc"):
        (tmp_path / "x.enc").write_bytes(data)
        decrypt_file_to(str(tmp_path / "x.enc"), str(tmp_path / "x"), "pass")
        data, name = (tmp_path / "x").read_bytes(), name[:-4]
    if name.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            return {entry: archive.read(entry) for entry in archive.namelist()}
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        return {member.name: archive.extractfile(member).read() for member in archive if member.isfile()}


@pytest.fixture
def no_local_files(monkeypatch):
    """
    EN: Fail when anything is written below BACKUP_DIR while the archive is on its way.
    JA: アーカイブの送信中に BACKUP_DIR 以下へ何かが書かれたら失敗させる。
    """
    original = backup_direct._ArchiveSink._forward

    def _watch(self, data: bytes) -> None:
        assert local_files() == []
        original(self, data)

    monkeypatch.setattr(backup_direct._ArchiveSink, "_forward", _watch)


@pytest.mark.asyncio
@pytest.mark.parametrize(("fmt", "password"), [("zip", ""), ("tar.gz", ""), ("zip", "pass"), ("tar.gz", "pass")])
@pytest.mark.parametrize("kind", DIRECT_KINDS)
async def test_archive_is_written_without_local_files(
    kind: str, fmt: str, password: str, tmp_path: Path, monkeypatch, no_local_files
):
    async with destination(kind, tmp_path, monkeypatch) as remote, backup_world(tmp_path, monkeypatch) as (db, _, _proc):
        profile = await make_profile(
            db, [remote.target], **DIRECT, format=fmt, encryption_password=encrypt_profile_password(password)
        )
        ok, record, notif = await run_backup(db, profile)
        assert ok is True, notif.message
        assert notif.status == "success", notif.message
        [(name, data)] = remote.archives().items()
        assert name == Path(record.path).name
        assert name.endswith(f"{fmt}.enc" if password else fmt)
        assert _contents(name, data, tmp_path) == server_files()
        assert (record.size_bytes, record.local_state, record.leftovers_json) == (len(data), "none", "")
        import hashlib

        assert record.checksum_sha256 == hashlib.sha256(data).hexdigest()
        assert local_files() == []


@pytest.mark.asyncio
async def test_saving_resumes_before_other_files_and_relays(tmp_path: Path, monkeypatch):
    """
    EN: World files come first. save-on follows them, and only then other files and further destinations.
    JA: ワールドのファイルを最初に送り、その直後に save-on を送る。ほかのファイルと次の保存先はその後になる。
    """
    async with (
        destination("smb", tmp_path, monkeypatch) as first,
        destination("onedrive", tmp_path, monkeypatch) as second,
        backup_world(tmp_path, monkeypatch, process="running") as (db, _, proc),
    ):
        original_open, original_relay = backup_direct._Producer._add, StorageService.relay

        def _add(self, archive, path, rel, *, required):
            proc.events.append(rel)
            return original_open(self, archive, path, rel, required=required)

        async def _relay(*args, **kwargs):
            proc.events.append("relay")
            return await original_relay(*args, **kwargs)

        monkeypatch.setattr(backup_direct._Producer, "_add", _add)
        monkeypatch.setattr(StorageService, "relay", staticmethod(_relay))
        # EN: OneDrive is listed first, but only the NAS can take a file of unknown size.
        # JA: OneDrive を先に並べても、サイズが未確定のファイルを受け取れるのは NAS だけである。
        ok, record, notif = await run_backup(db, await make_profile(db, [second.target, first.target], **DIRECT))
        assert ok is True, notif.message
        world = [name for name in proc.events if name.startswith("world/")]
        assert proc.events == [
            "save-off", "save-all flush", *world, "save-on", "mods/big.jar", "plugins/config.yml", "server.properties", "relay",
        ]
        assert len(world) == 3
        assert first.archives() == second.archives()
        assert set(stored_copies(record)) == {"dst-smb", "dst-onedrive"}
        assert record.checksum_verified is True


@pytest.mark.asyncio
async def test_failed_relay_keeps_the_first_copy(tmp_path: Path, monkeypatch):
    async with (
        destination("smb", tmp_path, monkeypatch) as first,
        destination("sftp", tmp_path, monkeypatch) as second,
        backup_world(tmp_path, monkeypatch) as (db, _, _proc),
    ):
        second.faults.cut_after = 900_000
        ok, record, notif = await run_backup(db, await make_profile(db, [first.target, second.target], **DIRECT))
        assert (ok, record.status, notif.status) == (True, "done", "failed")
        assert notif.message.startswith("i18n:backup.notif.completed_external_partial?names=My+sftp")
        assert len(first.archives()) == 1
        assert second.files() == {}
        assert list(stored_copies(record)) == ["dst-smb"]
        assert [entry["name"] for entry in failed_destinations(record)] == ["My sftp"]


@pytest.mark.asyncio
async def test_next_destination_takes_over(tmp_path: Path, monkeypatch):
    """
    EN: When the first place fails, the archive is made again for the next one, which then supplies the first.
    JA: 1 か所目に失敗したら次の保存先のために作り直し、そこから 1 か所目への中継も試みる。
    """
    async with (
        destination("smb", tmp_path, monkeypatch) as broken,
        destination("webdav", tmp_path, monkeypatch) as good,
        backup_world(tmp_path, monkeypatch, process="running") as (db, _, proc),
    ):
        broken.faults.cut_after = 500_000
        ok, record, _ = await run_backup(db, await make_profile(db, [broken.target, good.target], **DIRECT))
        assert (ok, record.status) == (True, "done")
        assert len(good.archives()) == 1
        assert broken.files() == {}
        assert proc.events == ["save-off", "save-all flush", "save-on"] * 2


@pytest.mark.asyncio
async def test_total_failure_leaves_nothing_and_keeps_older_backups(tmp_path: Path, monkeypatch):
    async with destination("smb", tmp_path, monkeypatch) as remote, backup_world(tmp_path, monkeypatch) as (db, _, _proc):
        profile = await make_profile(db, [remote.target], **DIRECT, max_keep_count=1)
        ok, good, _ = await run_backup(db, profile)
        assert ok is True
        before = remote.files()
        remote.faults.cut_after = 700_000
        ok, _record, notif = await run_backup(db, profile)
        assert (ok, notif.status) == (False, "failed")
        assert notif.message.startswith("i18n:backup.notif.failed_everywhere?names=My+smb")
        assert remote.files() == before
        assert local_files() == []


@pytest.mark.asyncio
async def test_world_that_takes_too_long_is_given_up(tmp_path: Path, monkeypatch):
    """
    EN: Saving is never paused for longer than allowed, and the unfinished file is removed.
    JA: 保存を止める時間が上限を超えることはなく、書きかけのファイルも取り除く。
    """
    async with (
        destination("sftp", tmp_path, monkeypatch) as remote,
        backup_world(tmp_path, monkeypatch, process="running") as (db, _, proc),
    ):
        clock = [1000.0]
        original = backup_direct._Producer._advance

        def _slow(self, count: int) -> None:
            clock[0] += 40.0
            original(self, count)

        monkeypatch.setattr(backup_direct, "time", type("Clock", (), {"monotonic": lambda: clock[0], "sleep": lambda _s: None}))
        monkeypatch.setattr(backup_direct._Producer, "_advance", _slow)
        ok, record, notif = await run_backup(db, await make_profile(db, [remote.target], **DIRECT, freeze_limit_minutes=2))
        assert (ok, record.status) == (False, "failed")
        assert "error_freeze_limit" in notif.message
        assert proc.events == ["save-off", "save-all flush", "save-on"]
        assert remote.files() == {}


@pytest.mark.asyncio
async def test_unconfirmed_pause_stops_the_backup(tmp_path: Path, monkeypatch):
    async with (
        destination("local", tmp_path, monkeypatch) as remote,
        backup_world(tmp_path, monkeypatch, process="running") as (db, _, proc),
    ):
        original = backup_direct.freeze_world_writes
        monkeypatch.setattr(
            backup_direct, "freeze_world_writes", lambda p, **kw: original(p, flush_timeout=0.5, save_off_settle=0.5, **kw)
        )
        proc.confirms_flush = False
        ok, _record, notif = await run_backup(db, await make_profile(db, [remote.target], **DIRECT))
        assert ok is False
        assert "error_world_freeze_failed" in notif.message
        assert proc.events[-1] == "save-on"
        assert remote.files() == {}


@pytest.mark.asyncio
@pytest.mark.parametrize("fails", [False, True])
async def test_server_is_stopped_and_started_again(fails: bool, tmp_path: Path, monkeypatch):
    """
    EN: With "stop", the server is down only until its files are read, and comes back after a failure as well.
    JA: 「停止」を選ぶと、サーバーが止まるのはファイルを読み終えるまでで、失敗した場合も必ず起動し直す。
    """
    async def _free(_server_id: str):
        return None

    monkeypatch.setattr("services.server_lifecycle_service.wait_for_server_ports_by_id", _free)
    async with (
        destination("smb", tmp_path, monkeypatch) as first,
        destination("sftp", tmp_path, monkeypatch) as second,
        backup_world(tmp_path, monkeypatch, process="running") as (db, _, proc),
    ):
        original = StorageService.relay

        async def _relay(*args, **kwargs):
            proc.events.append("relay")
            return await original(*args, **kwargs)

        monkeypatch.setattr(StorageService, "relay", staticmethod(_relay))
        if fails:
            first.faults.unreachable = True
            second.faults.unauthorized = True
        ok, _record, _ = await run_backup(
            db, await make_profile(db, [first.target, second.target], **DIRECT, direct_server_mode="stop")
        )
        assert ok is not fails
        assert proc.events == (["stop", "start"] if fails else ["stop", "start", "relay"])


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("case", "error"),
    [("7z", "error_direct_format"), ("onedrive", "error_direct_no_destination"), ("bedrock", "error_direct_bedrock_running")],
)
async def test_impossible_combinations_are_explained(case: str, error: str, tmp_path: Path, monkeypatch):
    async with (
        destination("onedrive" if case == "onedrive" else "local", tmp_path, monkeypatch) as remote,
        backup_world(tmp_path, monkeypatch, process="running") as (db, _, proc),
    ):
        if case == "bedrock":
            proc.__class__ = type("BedrockProcess", (type(proc),), {})
        profile = await make_profile(db, [remote.target], **DIRECT, format="7z" if case == "7z" else "zip")
        ok, _record, notif = await run_backup(db, profile)
        assert ok is False
        assert error in notif.message
        assert remote.files() == {}


@pytest.mark.asyncio
async def test_files_that_change_or_vanish_do_not_break_the_archive(tmp_path: Path, monkeypatch):
    """
    EN: A log file that disappears is left out and noted, while a missing world file stops the backup.
    JA: 消えたログファイルは除外して記録し、ワールドのファイルがない場合はバックアップを止める。
    """
    async with destination("local", tmp_path, monkeypatch) as remote, backup_world(tmp_path, monkeypatch) as (db, folder, _p):
        original = backup_direct.split_world_items
        gone = folder / "logs" / "latest.log"
        gone.parent.mkdir()
        gone.write_text("x", encoding="utf-8")

        def _split(items):
            gone.unlink(missing_ok=True)
            return original(items)

        monkeypatch.setattr(backup_direct, "split_world_items", _split)
        profile = await make_profile(db, [remote.target], **DIRECT)
        ok, record, _ = await run_backup(db, profile)
        assert ok is True
        assert json.loads(record.verification_log)["skipped"] == ["logs/latest.log"]
        count = len(remote.archives())

        gone = folder / "world" / "playerdata" / "p.dat"
        ok, _record, notif = await run_backup(db, profile)
        assert ok is False
        assert "staging_failed" in notif.message
        assert len(remote.archives()) == count


def test_world_files_are_recognized():
    items = [("", rel) for rel in ("a.jar", "w/level.dat", "w/region/r.mca", "w_nether/level.dat", "w_nether/x", "w2/y")]
    world, rest = backup_direct.split_world_items(items)
    assert [rel for _, rel in world] == ["w/level.dat", "w/region/r.mca", "w_nether/level.dat", "w_nether/x"]
    assert [rel for _, rel in rest] == ["a.jar", "w2/y"]
    assert backup_direct.split_world_items(items[:1]) == (items[:1], [])


@pytest.mark.parametrize("size", [0, 1, 1024 * 1024, 1024 * 1024 + 1, 3 * 1024 * 1024 + 77])
def test_encrypted_archives_can_be_read_in_parts(size: int, tmp_path: Path):
    """
    EN: Random access must agree with full decryption, and a wrong password or shortened file must be refused.
    JA: 部分的な読み取りの結果は全体の復号と一致し、パスワード違いや途中で切れたファイルは拒否する。
    """
    import random

    plain = random.Random(size).randbytes(size)
    path = tmp_path / "a.enc"
    path.write_bytes(plain)
    encrypt_file(str(path), "pass")
    with DecryptingReader(open(path, "rb"), path.stat().st_size, "pass") as reader:  # noqa: SIM115
        assert reader.seek(0, io.SEEK_END) == size
        for start in (0, size // 2, max(0, size - 5)):
            reader.seek(start)
            assert reader.read(70_000) == plain[start : start + 70_000]
        reader.seek(0)
        assert reader.readall() == plain
    if size:
        with pytest.raises(ValueError), DecryptingReader(open(path, "rb"), path.stat().st_size, "nope") as reader:  # noqa: SIM115
            reader.read(1)
        cut = path.read_bytes()[:-3]
        with pytest.raises(ValueError), DecryptingReader(io.BytesIO(cut), len(cut), "pass") as reader:
            reader.readall()


@pytest.mark.asyncio
async def test_held_backup_can_be_sent_again_or_discarded(tmp_path: Path, monkeypatch):
    from models import Backup, MinecraftServer
    from services.backup_recovery import discard_held
    from services.backup_runtime import resend_held_backup
    from services.notification_service import NotificationService

    async with destination("smb", tmp_path, monkeypatch) as remote, backup_world(tmp_path, monkeypatch) as (db, _, _proc):
        profile = await make_profile(db, [remote.target], keep_local=False)
        server = await db.get(MinecraftServer, "srv")
        remote.faults.unreachable = True
        _, record, _ = await run_backup(db, profile)

        async def _resend() -> bool:
            notif = await NotificationService.create(db, type="backup", title="t", message="m", server_id="srv")
            return await resend_held_backup(db, record, profile, server, notif.id)

        assert await _resend() is False
        assert record.local_state == "held"
        remote.faults.unreachable = False
        good = Path(record.path).read_bytes()
        Path(record.path).write_bytes(b"damaged")
        assert await _resend() is False
        assert remote.files() == {}
        Path(record.path).write_bytes(good)
        assert await _resend() is True
        assert (record.status, record.local_state, local_files()) == ("done", "none", [])
        assert list(remote.archives().values()) == [good]

        remote.faults.unreachable = True
        _, record, _ = await run_backup(db, profile)
        assert record.local_state == "held"
        await discard_held(db, record)
        assert local_files() == []
        assert await db.get(Backup, record.id) is None
