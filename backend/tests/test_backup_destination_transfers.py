# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Transfers to and from every backup destination: complete files only, partial reads, and no leftovers on failure.
JA: すべてのバックアップ保存先との転送の検証。完成したファイルだけを置くこと、部分的に読めること、失敗しても書きかけを
    残さないことを確かめる。
"""

from __future__ import annotations

import asyncio
import hashlib
import io
import random
import zipfile
from pathlib import Path

import pytest
from services.storage import resolve_adapter
from services.storage.base import RemoteRef
from tests.storage_fakes import ALL_KINDS, DIRECT_KINDS, destination

MIB = 1024 * 1024


def _random_bytes(size: int, seed: int = 1) -> bytes:
    return random.Random(seed).randbytes(size)


def _hashes(data: bytes) -> tuple[str, str]:
    return hashlib.md5(data).hexdigest(), hashlib.sha256(data).hexdigest()


def _write(path: Path, data: bytes) -> str:
    path.write_bytes(data)
    return str(path)


async def _fetch(adapter, ref: RemoteRef) -> bytes:
    received = bytearray()
    await adapter.download(ref, received.extend)
    return bytes(received)


@pytest.mark.asyncio
@pytest.mark.parametrize("size", [9, 21 * MIB + 7], ids=["small", "large"])
@pytest.mark.parametrize("kind", ALL_KINDS)
async def test_stored_file_can_be_fetched_and_deleted(kind: str, size: int, tmp_path: Path, monkeypatch):
    """
    EN: A file arrives unchanged, is found again by its recorded ID or only by name, and disappears with its checksums.
    JA: ファイルが変わらずに届き、記録した ID でも名前だけでも取り出せ、削除するとチェックサムのファイルも消える。
    """
    data = _random_bytes(size)
    async with destination(kind, tmp_path, monkeypatch) as remote:
        adapter = resolve_adapter(kind, remote.target)
        progress: list[int] = []
        adapter.on_progress = progress.append
        result = await adapter.upload_file(_write(tmp_path / "world_1.zip", data), *_hashes(data))

        assert (result.success, result.verified, adapter.leftover) == (True, True, None), result
        assert remote.archives() == {"world_1.zip": data}
        assert remote.pending() == []
        if size > MIB:
            assert progress[-1] == size

        assert await _fetch(adapter, RemoteRef(result.file_id, "world_1.zip")) == data
        assert await _fetch(adapter, RemoteRef("", "world_1.zip")) == data
        assert await adapter.delete_file(result.file_id, "world_1.zip") is True
        assert remote.files() == {}
        with pytest.raises((FileNotFoundError, OSError)):
            await _fetch(adapter, RemoteRef(result.file_id, "world_1.zip"))


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", [kind for kind in ALL_KINDS if kind not in {"ftp", "ftps"}])
async def test_archive_listing_reads_only_a_small_part(kind: str, tmp_path: Path, monkeypatch):
    """
    EN: Listing a ZIP and reading one file from it must not transfer the whole archive.
    JA: ZIP の一覧と、その中の 1 ファイルの読み取りで、アーカイブ全体を転送しない。
    """
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("server.properties", "motd=hi")
        archive.writestr("world/region/r.0.0.mca", _random_bytes(12 * MIB))
        archive.writestr("world/level.dat", b"level")
    data = buffer.getvalue()

    async with destination(kind, tmp_path, monkeypatch) as remote:
        adapter = resolve_adapter(kind, remote.target)
        result = await adapter.upload_file(_write(tmp_path / "w.zip", data), *_hashes(data))
        remote.downloaded.clear()
        loop = asyncio.get_running_loop()

        def _read() -> tuple[list[str], bytes]:
            with adapter.open_reader(RemoteRef(result.file_id, "w.zip"), loop) as reader, zipfile.ZipFile(reader) as found:
                return found.namelist(), found.read("world/level.dat")

        names, level = await asyncio.to_thread(_read)
        assert names == ["server.properties", "world/region/r.0.0.mca", "world/level.dat"]
        assert level == b"level"
        if kind != "local":
            assert 0 < sum(remote.downloaded) < 2 * MIB


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", DIRECT_KINDS)
async def test_file_of_unknown_size_is_published_when_complete(kind: str, tmp_path: Path, monkeypatch):
    """
    EN: Direct writing starts without knowing the size and shows the final name only at the end.
    JA: 直接書き込みはサイズが分からないまま始まり、最後まで終わってから最終的な名前で現れる。
    """
    data = _random_bytes(17 * MIB + 3)
    md5, sha256 = _hashes(data)
    async with destination(kind, tmp_path, monkeypatch) as remote:
        adapter = resolve_adapter(kind, remote.target)
        assert adapter.direct_write
        seen: list[set[str]] = []

        def _produce(writer) -> None:
            for start in range(0, len(data), 300_000):
                writer.write(data[start : start + 300_000])
            seen.append(set(remote.files()))

        stored = await adapter.store("w.zip", _produce, size_hint=len(data), checksums=lambda: {"md5": md5, "sha256": sha256})
        assert "w.zip" not in seen[0]
        assert remote.archives() == {"w.zip": data}
        assert stored.remote_size == len(data)
        assert await _fetch(adapter, RemoteRef(stored.file_id, "w.zip")) == data


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["cut", "producer"])
@pytest.mark.parametrize("kind", ALL_KINDS)
async def test_interrupted_upload_leaves_nothing_behind(kind: str, fault: str, tmp_path: Path, monkeypatch):
    """
    EN: A lost connection or a cancelled job removes the unfinished file and keeps earlier archives.
    JA: 接続の切断やジョブの中止では、書きかけのファイルを取り除き、以前のアーカイブは残す。
    """
    old = _random_bytes(1000, seed=2)
    data = _random_bytes(24 * MIB)
    async with destination(kind, tmp_path, monkeypatch) as remote:
        adapter = resolve_adapter(kind, remote.target)
        assert (await adapter.upload_file(_write(tmp_path / "old.zip", old), *_hashes(old))).success
        journal: list[dict] = []

        if fault == "cut":
            if kind == "local":
                pytest.skip("a local folder has no connection")
            remote.faults.cut_after = 10 * MIB
            result = await adapter.upload_file(_write(tmp_path / "new.zip", data), *_hashes(data), journal=journal.append)
            assert result.success is False
        else:
            class _Stop(Exception):
                pass

            def _stop(sent: int) -> None:
                if sent > 20 * MIB:
                    raise _Stop

            adapter.on_progress = _stop
            with pytest.raises(_Stop):
                await adapter.upload_file(_write(tmp_path / "new.zip", data), *_hashes(data), journal=journal.append)

        assert remote.archives() == {"old.zip": old}
        assert adapter.leftover is None
        # EN: An unfinished Dropbox upload is never shown, expires by itself, and cannot be cancelled.
        # JA: Dropbox の未完了の送信は表示されず、自動で失効し、取り消す手段もない。
        if fault == "producer" and kind != "dropbox":
            assert remote.pending() == []
        # EN: Folders and S3 can keep a visible or billed remainder, so they must announce it before the first byte.
        # JA: フォルダ型と S3 は、見える形や課金される形で残り得るため、最初の 1 バイトより前に記録しておく必要がある。
        assert bool(journal) == (kind not in {"google_drive", "onedrive", "dropbox"})


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["local", "ftp", "sftp", "smb", "webdav", "s3"])
async def test_leftover_is_reported_until_it_can_be_removed(kind: str, tmp_path: Path, monkeypatch):
    """
    EN: When the cleanup itself fails, the recorded entry removes exactly that remainder later, also when repeated.
    JA: 後始末にも失敗した場合は、記録した情報を使って後からその残りだけを消せる。繰り返しても問題ない。
    """
    async with destination(kind, tmp_path, monkeypatch) as remote:
        adapter = resolve_adapter(kind, remote.target)
        original = type(adapter).discard_partial

        async def _fail(self, _entry) -> bool:
            return False

        monkeypatch.setattr(type(adapter), "discard_partial", _fail)

        def _produce(writer) -> None:
            writer.write(_random_bytes(20 * MIB))
            raise RuntimeError("process died")

        with pytest.raises(RuntimeError):
            await adapter.store("w.zip", _produce)
        entry = adapter.leftover
        assert entry is not None
        assert remote.files() or remote.pending()

        monkeypatch.setattr(type(adapter), "discard_partial", original)
        fresh = resolve_adapter(kind, remote.target)
        assert await fresh.discard_partial(entry) is True
        assert (remote.files(), remote.pending()) == ({}, [])
        assert await fresh.discard_partial(entry) is True


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["ftp", "ftps", "sftp", "smb", "webdav"])
async def test_server_without_rename_still_receives_backups(kind: str, tmp_path: Path, monkeypatch):
    """
    EN: Destinations that worked before must keep working when they refuse to rename files.
    JA: 名前の変更を認めない保存先でも、これまでどおり保存できる。
    """
    data = _random_bytes(3 * MIB)
    async with destination(kind, tmp_path, monkeypatch) as remote:
        remote.faults.refuse_rename = True
        adapter = resolve_adapter(kind, remote.target)
        result = await adapter.upload_file(_write(tmp_path / "w.zip", data), *_hashes(data))
        assert result.success and result.verified, result
        assert remote.archives() == {"w.zip": data}


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["ftp", "webdav"])
async def test_unknown_remote_size_is_not_called_verified(kind: str, tmp_path: Path, monkeypatch):
    """
    EN: FTP falls back to the listing. WebDAV without any size counts as stored but not confirmed.
    JA: FTP は一覧からサイズを得る。サイズをまったく返さない WebDAV は、保存済みだが未確認として扱う。
    """
    data = _random_bytes(2 * MIB)
    async with destination(kind, tmp_path, monkeypatch) as remote:
        remote.faults.hide_size = True
        result = await resolve_adapter(kind, remote.target).upload_file(_write(tmp_path / "w.zip", data), *_hashes(data))
        assert result.success is True
        assert result.verified is (kind == "ftp")


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["ftp", "sftp"])
async def test_records_of_older_versions_are_still_found(kind: str, tmp_path: Path, monkeypatch):
    """
    EN: FTP records used to start with a slash even for a folder below the login directory.
    JA: 以前の FTP の記録は、ログイン先より下のフォルダでもスラッシュで始まっていた。
    """
    data = b"old backup"
    async with destination(kind, tmp_path, monkeypatch) as remote:
        adapter = resolve_adapter(kind, remote.target)
        await adapter.upload_file(_write(tmp_path / "w.zip", data), *_hashes(data))
        recorded = "/backups/mc/w.zip" if kind == "ftp" else "backups/mc/w.zip"
        assert await _fetch(adapter, RemoteRef(recorded, "w.zip")) == data
        assert await adapter.delete_file(recorded, "w.zip") is True
        assert remote.files() == {}


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["google_drive", "s3", "onedrive", "dropbox", "ftp", "sftp", "smb", "webdav"])
async def test_rejected_login_is_told_apart_from_a_missing_file(kind: str, tmp_path: Path, monkeypatch):
    async with destination(kind, tmp_path, monkeypatch) as remote:
        remote.faults.unauthorized = True
        with pytest.raises(PermissionError):
            await _fetch(resolve_adapter(kind, remote.target), RemoteRef("backups-id", "w.zip"))


def test_s3_parts_stay_below_the_limit():
    from services.storage.cloud_transfer import S3Writer

    for size in (0, 50 * 1024 * MIB, 700 * 1024 * MIB):
        part = S3Writer.part_size(size)
        assert part >= 8 * MIB
        assert size / part < S3Writer.MAX_PARTS


def test_listed_ftp_sizes_are_read_from_the_right_column():
    from services.storage.remote import _LISTED_SIZE

    unix = "-rw-r--r-- 1 user group 123456 Jan 01 12:00 w.zip"
    windows = "01-02-26  12:00PM               98765 w.zip"
    assert _LISTED_SIZE[0].match(unix).group(1) == "123456"
    assert _LISTED_SIZE[1].match(windows).group(1) == "98765"
