# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Access to stored archives wherever they are: opened in place when only parts are needed, or fetched once into a
    temporary local file that listing, restoring, and downloading then share.
JA: 保存場所を問わず、保存済みアーカイブを扱う。一部だけが必要な場合は保存先にあるまま開き、全体が必要な場合は一時的な
    ローカルのファイルへ 1 度だけ取得して、一覧・復元・ダウンロードで共用する。
"""

from __future__ import annotations

import asyncio
import hashlib
import io
import os
import shutil
import tarfile
import time
import zipfile
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from core.logging import get_logger

from services import sevenzip
from services.backup_crypto import DecryptingReader, decrypt_file_to, is_encrypted_backup_file, is_stenc
from services.backup_space import ensure_space, make_work_dir
from services.path_safety import resolve_within
from services.storage import resolve_adapter
from services.storage.base import RemoteRef
from services.storage.http_io import RangeUnsupportedError
from services.storage.streams import FileRangeReader, RangeReader
from services.storage_service import StorageService

logger = get_logger("tasks.backup")

KEEP_SECONDS = 30 * 60


@dataclass(frozen=True)
class ArchiveSource:
    """
    EN: One stored copy of an archive. target is None for a local file. sha256 and size come from the backup record and
        are empty when the archive has none.
    JA: 保存済みアーカイブのコピー 1 件。ローカルのファイルでは target が None になる。sha256 と size はバックアップの記録の
        値で、記録がない場合は空になる。
    """

    name: str
    path: str = ""
    target: dict[str, Any] | None = None
    file_id: str = ""
    sha256: str = ""
    size: int = 0
    backup_id: str = ""

    @property
    def is_remote(self) -> bool:
        return self.target is not None

    @property
    def format(self) -> str:
        name = self.name.lower().removesuffix(".enc")
        if name.endswith((".tar.gz", ".tgz")):
            return "tar.gz"
        return "7z" if name.endswith(".7z") else "zip" if name.endswith(".zip") else ""

    @property
    def reads_in_place(self) -> bool:
        """
        EN: Whether the remote archive can be opened without fetching it.
        JA: リモートのアーカイブを、取得せずに開けるか。
        """
        if self.target is None or self.format not in {"zip", "tar.gz"}:
            return False
        return bool(resolve_adapter(str(self.target.get("storage_type") or ""), self.target).range_read)

    def ref(self) -> RemoteRef:
        return RemoteRef(self.file_id, self.name)


# ---------------------------------------------------------------------------
# EN: Reading
# JA: 読み取り
# ---------------------------------------------------------------------------
def _unlock(reader: RangeReader, password: str) -> RangeReader:
    """
    EN: Return a reader of the plain archive. The older encryption can only be opened as a whole.
    JA: 復号したアーカイブを読むリーダーを返す。以前の暗号化方式は、全体をまとめてしか復号できない。
    """
    try:
        head = reader.read(8)
        size = reader.seek(0, os.SEEK_END)
        reader.seek(0)
        if is_stenc(head):
            if not password:
                raise ValueError("i18n:backup.notif.decryption_password_required")
            return DecryptingReader(reader, size, password)
        if head.startswith(b"gAAAAA"):
            raise RangeUnsupportedError("this encryption needs the whole file")
        return reader
    except BaseException:
        reader.close()
        raise


def open_remote(source: ArchiveSource, password: str, loop: asyncio.AbstractEventLoop) -> RangeReader:
    """
    EN: Open a remote archive for random access. Blocks, and raises RangeUnsupportedError when it has to be fetched.
    JA: リモートのアーカイブを、任意の位置から読めるように開く。処理をブロックする。取得が必要な場合は
        RangeUnsupportedError を送出する。
    """
    if not source.reads_in_place:
        raise RangeUnsupportedError("the archive has to be fetched first")
    assert source.target is not None
    adapter = resolve_adapter(str(source.target.get("storage_type") or ""), source.target)
    return _unlock(adapter.open_reader(source.ref(), loop), password)


def open_local(path: str, password: str) -> RangeReader:
    return _unlock(FileRangeReader(open(path, "rb"), os.path.getsize(path)), password)  # noqa: SIM115


def check_password(path: str, password: str) -> None:
    """
    EN: Raise ValueError when the password does not open the archive. The older encryption is only checked when the
        whole file is decrypted.
    JA: パスワードでアーカイブを開けない場合に ValueError を送出する。以前の暗号化方式は、全体を復号するときにだけ
        確認できる。
    """
    try:
        with open_local(path, password) as archive:
            archive.read(1)
    except RangeUnsupportedError:
        return


def list_entries(archive: io.IOBase | str, fmt: str) -> list[dict[str, Any]]:
    """
    EN: List the files of an archive, given as a file object or, for 7z, as a path.
    JA: アーカイブ内のファイルを一覧にする。ファイルオブジェクトで渡し、7z の場合はパスで渡す。
    """
    if fmt == "zip":
        with zipfile.ZipFile(archive) as found:
            return [
                {"name": info.filename.replace("\\", "/"), "size": int(info.file_size or 0), "is_dir": info.is_dir()}
                for info in found.infolist()
            ]
    if fmt == "tar.gz":
        with tarfile.open(fileobj=archive, mode="r:gz") as found:
            return [
                {"name": info.name.replace("\\", "/"), "size": int(info.size or 0), "is_dir": info.isdir()}
                for info in found
            ]
    if fmt == "7z":
        return [
            {"name": str(item["name"]), "size": int(item["size"]), "is_dir": bool(item["is_dir"])}
            for item in sevenzip.list_entries(str(archive))
        ]
    raise ValueError("i18n:backup.error_unknown_format")


def decrypt_whole(path: str, password: str, folder: str) -> str:
    """
    EN: Decrypt an archive that cannot be read in parts into folder and return the new path. Plain files stay as is.
    JA: 部分的に読めないアーカイブを folder へ復号し、新しいパスを返す。暗号化されていないファイルはそのまま使う。
    """
    if not is_encrypted_backup_file(path):
        return path
    if not password:
        raise ValueError("i18n:backup.notif.decryption_password_required")
    ensure_space(folder, os.path.getsize(path))
    target = os.path.join(folder, os.path.basename(path).removesuffix(".enc") or "archive")
    decrypt_file_to(path, target, password)
    return target


# ---------------------------------------------------------------------------
# EN: Fetching
# JA: 取得
# ---------------------------------------------------------------------------
@dataclass
class _Fetched:
    path: str = ""
    expires_at: float = 0.0
    received: int = 0
    total: int = 0
    running: bool = False
    error: str = ""
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


_FETCHED: dict[tuple[str, str, str], _Fetched] = {}


def _key(server_id: str, source: ArchiveSource) -> tuple[str, str, str]:
    return server_id, source.backup_id or source.name, str((source.target or {}).get("id") or "")


def _drop_file(entry: _Fetched) -> None:
    if entry.path:
        shutil.rmtree(os.path.dirname(entry.path), ignore_errors=True)
        entry.path = ""


def purge_expired() -> None:
    now = time.monotonic()
    for key, entry in list(_FETCHED.items()):
        if not entry.running and not entry.lock.locked() and entry.expires_at < now:
            _drop_file(entry)
            del _FETCHED[key]


def forget(server_id: str, backup_id: str) -> None:
    """
    EN: Delete the fetched copies of a backup, for example after it was restored or deleted.
    JA: バックアップの取得済みコピーを削除する。復元や削除を終えた後などに使う。
    """
    for key, entry in list(_FETCHED.items()):
        if key[:2] == (server_id, backup_id) and not entry.running:
            _drop_file(entry)
            del _FETCHED[key]


def fetched_path(server_id: str, source: ArchiveSource) -> str:
    """
    EN: Return the path of a fetched copy that is still available and extend its time, or an empty string.
    JA: まだ使える取得済みコピーのパスを返し、期限を延ばす。ない場合は空文字を返す。
    """
    purge_expired()
    entry = _FETCHED.get(_key(server_id, source))
    if entry is None or not entry.path or not os.path.isfile(entry.path):
        return ""
    entry.expires_at = time.monotonic() + KEEP_SECONDS
    return entry.path


def fetch_state(server_id: str, source: ArchiveSource) -> dict[str, Any]:
    entry = _FETCHED.get(_key(server_id, source))
    if fetched_path(server_id, source):
        return {"state": "ready", "received_bytes": source.size, "total_bytes": source.size, "error": ""}
    if entry is None:
        return {"state": "none", "received_bytes": 0, "total_bytes": source.size, "error": ""}
    state = "running" if entry.running else "failed"
    return {"state": state, "received_bytes": entry.received, "total_bytes": entry.total, "error": entry.error}


async def fetch(server_id: str, source: ArchiveSource, on_chunk: Callable[[int, int], None]) -> str:
    """
    EN: Fetch the whole archive into a temporary folder, compare its hash with the record, and return its path. A copy
        that is still there is used again. on_chunk receives (received, total); an exception it raises stops the fetch.
    JA: アーカイブ全体を一時フォルダへ取得し、記録したハッシュと照合してパスを返す。まだ残っているコピーがあれば再利用する。
        on_chunk は (受信済み, 合計) を受け取り、例外を送出すると取得を止める。
    """
    assert source.target is not None
    entry = _FETCHED.setdefault(_key(server_id, source), _Fetched())
    async with entry.lock:
        if path := fetched_path(server_id, source):
            return path
        entry.running, entry.error, entry.received, entry.total = True, "", 0, source.size
        folder = ""
        try:
            folder = make_work_dir(server_id, "fetch")
            await asyncio.to_thread(ensure_space, folder, source.size)
            path = str(resolve_within(folder, source.name))

            def _count(received: int) -> None:
                entry.received = received
                on_chunk(received, source.size)

            with open(path, "wb") as target:
                await _read_all(source, target.write, _count)
            entry.path = path
            entry.expires_at = time.monotonic() + KEEP_SECONDS
            _forget_later()
            return path
        except BaseException as exc:
            entry.error = str(exc) or type(exc).__name__
            entry.expires_at = time.monotonic() + 60
            if folder:
                shutil.rmtree(folder, ignore_errors=True)
            raise
        finally:
            entry.running = False


def _forget_later() -> None:
    loop = asyncio.get_running_loop()
    loop.call_later(KEEP_SECONDS + 5, purge_expired)


async def _read_all(source: ArchiveSource, write: Callable[[bytes], Any], on_received: Callable[[int], None]) -> None:
    assert source.target is not None
    await StorageService.ensure_oauth_credentials(source.target, refresh_if_expired=True)
    adapter = resolve_adapter(str(source.target.get("storage_type") or ""), source.target)
    digest = hashlib.sha256()
    received = 0

    def _take(chunk: bytes) -> None:
        nonlocal received
        write(chunk)
        digest.update(chunk)
        received += len(chunk)
        on_received(received)

    await adapter.download(source.ref(), _take)
    if source.sha256 and digest.hexdigest() != source.sha256:
        raise ValueError("i18n:backup.error_checksum_mismatch")


async def verify_remote(source: ArchiveSource, on_chunk: Callable[[int, int], None]) -> None:
    """
    EN: Read the whole remote archive without storing it and compare its hash with the record.
    JA: リモートのアーカイブ全体を保存せずに読み、記録したハッシュと照合する。
    """
    if not source.sha256:
        raise ValueError("i18n:backup.error_no_checksum")
    await _read_all(source, len, lambda received: on_chunk(received, source.size))


__all__ = [
    "ArchiveSource",
    "check_password",
    "decrypt_whole",
    "fetch",
    "fetch_state",
    "fetched_path",
    "forget",
    "list_entries",
    "open_local",
    "open_remote",
    "purge_expired",
    "verify_remote",
]
