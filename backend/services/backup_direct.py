# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Writes a backup straight to a destination, for machines without room for a temporary copy. World files go first, so
    that saving can resume before everything else is sent. Further destinations are then supplied from the first one.
JA: 一時的なコピーを置く余裕のない端末のために、バックアップを保存先へ直接書き込む。ワールドのファイルを先に送り、残りを
    送る前にワールドの保存を再開できるようにする。2 か所目以降へは、1 か所目から写す。
"""

from __future__ import annotations

import asyncio
import gzip
import hashlib
import io
import os
import tarfile
import time
import zipfile
from collections.abc import Callable
from contextlib import asynccontextmanager
from typing import Any

from core.logging import get_logger

from services.backup_archiver import total_size
from services.backup_crypto import EncryptingSink
from services.backup_delivery import (
    describe_failure,
    log_results,
    read_back,
    record_copy,
    send_to_targets,
    sorted_targets,
    wait_before_retry,
)
from services.backup_leftovers import LeftoverJournal
from services.backup_progress import _i18n, _SubReporter
from services.backup_records import (
    LOCAL_NONE,
    STATUS_DONE,
    STATUS_FAILED,
    STATUS_RUNNING,
    archive_file_name,
    update_log,
)
from services.backup_scope import ensure_local_target_usable
from services.backup_space import MARGIN_BYTES, InsufficientSpaceError
from services.backup_staging import StagingIntegrityError
from services.backup_state import BackupCancelled, raise_if_cancelled
from services.minecraft_save_control import WorldFreezeError, freeze_world_writes, has_pausable_world, is_bedrock
from services.notification_service import NotificationService
from services.path_safety import UnsafePathError
from services.storage import ADAPTERS, resolve_adapter
from services.storage.base import RemoteRef
from services.storage.streams import BLOCK_BYTES, RemoteWriter, RenameUnsupportedError
from services.storage_service import StorageService

logger = get_logger("tasks.backup.runtime")

DIRECT_FORMATS = ("zip", "tar.gz")

# EN: Files up to this size are read in one go, so a change while they are sent cannot corrupt the archive.
# JA: この大きさまでのファイルは一度に読み込み、送信中に変更されてもアーカイブが壊れないようにする。
_WHOLE_READ_BYTES = 8 * 1024 * 1024
_READ_ATTEMPTS = 3
_FORECAST_AFTER_SECONDS = 60.0


class FreezeLimitError(ValueError):
    """
    EN: Sending the world would keep saving paused for longer than allowed.
    JA: ワールドの送信に時間がかかり、保存を止めてよい上限を超える。
    """

    def __init__(self, minutes: int):
        super().__init__(f"i18n:backup.error_freeze_limit?minutes={minutes}")


def supports_direct(storage_type: str) -> bool:
    adapter = ADAPTERS.get(storage_type)
    return adapter is not None and adapter.direct_write


def split_world_items(items: list[tuple[str, str]]) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    """
    EN: Separate files below a folder that holds a level.dat from all others. Without such a folder everything counts
        as world data, because pausing too long is safer than not at all.
    JA: level.dat のあるフォルダより下のファイルと、それ以外を分ける。該当するフォルダがなければ、すべてをワールドの
        データとみなす。保存を止め足りないより、長く止めるほうが安全なためである。
    """
    roots = tuple(f"{rel.rpartition('/')[0]}/" for _, rel in items if rel.rpartition("/")[2] == "level.dat" and "/" in rel)
    if not roots:
        return items, []
    world = [item for item in items if item[1].startswith(roots)]
    rest = [item for item in items if not item[1].startswith(roots)]
    return world, rest


class _ArchiveSink(io.RawIOBase):
    """
    EN: Unseekable file object an archive is written to. Data passes through optional encryption and hashing to the
        destination in large blocks.
    JA: アーカイブの書き込み先となる、シークできないファイルオブジェクト。データは必要に応じて暗号化し、ハッシュを計算
        しながら、大きなまとまりで保存先へ渡す。
    """

    def __init__(self, writer: RemoteWriter, password: str):
        super().__init__()
        self._writer = writer
        self._pending = bytearray()
        self.md5 = hashlib.md5()
        self.sha256 = hashlib.sha256()
        self._cipher = EncryptingSink(self._forward, password) if password else None

    def writable(self) -> bool:
        return True

    def _forward(self, data: bytes) -> None:
        self.md5.update(data)
        self.sha256.update(data)
        self._writer.write(data)

    def write(self, data: Any) -> int:
        self._pending += data
        if len(self._pending) >= BLOCK_BYTES:
            self._drain()
        return len(data)

    def _drain(self) -> None:
        data = bytes(self._pending)
        self._pending.clear()
        (self._cipher.write if self._cipher is not None else self._forward)(data)

    def finish(self) -> None:
        self._drain()
        if self._cipher is not None:
            self._cipher.finish()


class _ZipStream:
    def __init__(self, sink: _ArchiveSink, level: int):
        options: dict[str, Any] = {} if level == 0 else {"compresslevel": level}
        method = zipfile.ZIP_STORED if level == 0 else zipfile.ZIP_DEFLATED
        self._zip = zipfile.ZipFile(sink, "w", compression=method, strict_timestamps=False, **options)
        self._level = level

    def add(self, path: str, rel: str, source: io.BufferedReader, size: int, on_read: Callable[[int], None]) -> int:
        info = zipfile.ZipInfo.from_file(path, rel, strict_timestamps=False)
        info.compress_type = self._zip.compression
        if self._level:
            info._compresslevel = self._level  # type: ignore[attr-defined]
        written = 0
        with self._zip.open(info, "w", force_zip64=size >= 2**31) as target:
            while chunk := source.read(BLOCK_BYTES):
                target.write(chunk)
                written += len(chunk)
                on_read(len(chunk))
        return written

    def close(self) -> None:
        self._zip.close()


class _TarStream:
    def __init__(self, sink: _ArchiveSink, level: int):
        self._gzip = gzip.GzipFile(fileobj=sink, mode="wb", compresslevel=level)
        self._tar = tarfile.open(fileobj=self._gzip, mode="w|")

    def add(self, path: str, rel: str, source: io.BufferedReader, size: int, on_read: Callable[[int], None]) -> int:
        info = self._tar.gettarinfo(path, rel)
        # EN: The size comes first in a TAR archive, so exactly that much has to follow.
        # JA: TAR ではサイズを先に書くため、続くデータはちょうどその長さでなければならない。
        info.size = size

        class _Counting:
            def read(self, count: int) -> bytes:
                chunk = source.read(count)
                on_read(len(chunk))
                return chunk

        self._tar.addfile(info, _Counting())
        return size

    def close(self) -> None:
        self._tar.close()
        self._gzip.close()


class _Producer:
    """
    EN: Reads the server's files in a worker thread and packs them into the stream.
    JA: ワーカースレッドでサーバーのファイルを読み、ストリームへまとめていく。
    """

    def __init__(
        self, job: Any, reporter: _SubReporter, resume_saving: Callable[[], None], minutes: int, deadline: float | None
    ):
        self.job = job
        self.world_done_at: float | None = None
        self._minutes = minutes
        self.world, self.rest = split_world_items(job.items)
        self.total = total_size(job.items)
        self.world_total = total_size(self.world)
        self.entries: list[tuple[str, int]] = []
        self.skipped: list[str] = []
        self.sink: _ArchiveSink | None = None
        self._reporter = reporter
        self._resume_saving = resume_saving
        self._deadline = deadline
        self._started = time.monotonic()
        self._read = 0

    def checksums(self) -> dict[str, str]:
        if self.sink is None:
            return {}
        return {"md5": self.sink.md5.hexdigest(), "sha256": self.sink.sha256.hexdigest()}

    def __call__(self, writer: RemoteWriter) -> None:
        self.sink = _ArchiveSink(writer, self.job.password)
        archive = (_ZipStream if self.job.fmt == "zip" else _TarStream)(self.sink, self.job.level)
        for path, rel in self.world:
            self._add(archive, path, rel, required=True)
        self._resume_saving()
        self.world_done_at = time.monotonic()
        self._deadline = None
        for path, rel in self.rest:
            self._add(archive, path, rel, required=False)
        if not self.entries:
            raise ValueError("i18n:backup.error_nothing_to_save")
        archive.close()
        self.sink.finish()

    def _add(self, archive: Any, path: str, rel: str, *, required: bool) -> None:
        for attempt in range(_READ_ATTEMPTS):
            try:
                source: Any = open(path, "rb")  # noqa: SIM115
                break
            except FileNotFoundError:
                if required:
                    raise StagingIntegrityError([rel]) from None
                # EN: Logs and caches come and go while the server runs; a file that is gone cannot be missing.
                # JA: ログやキャッシュは稼働中に増減する。すでに存在しないファイルは、欠落とはみなさない。
                self.skipped.append(rel)
                return
            except OSError:
                if attempt == _READ_ATTEMPTS - 1:
                    raise StagingIntegrityError([rel]) from None
                time.sleep(0.4)
        with source:
            size = os.fstat(source.fileno()).st_size
            if size <= _WHOLE_READ_BYTES:
                data = source.read()
                source, size = io.BytesIO(data), len(data)
            try:
                written = archive.add(path, rel, source, size, self._advance)
            except tarfile.TarError:
                raise StagingIntegrityError([rel]) from None
        self.entries.append((rel, written))

    def _advance(self, count: int) -> None:
        self._read += count
        self._reporter.emit(self._read, self.total)
        if self._deadline is None:
            return
        now = time.monotonic()
        elapsed = now - self._started
        limit = self._deadline - self._started
        forecast = elapsed * self.world_total / max(1, self._read)
        if now > self._deadline or (elapsed > _FORECAST_AFTER_SECONDS and forecast > limit * 1.25):
            raise FreezeLimitError(self._minutes)


async def run_direct(job: Any) -> None:
    """
    EN: Write the archive to the first destination that accepts it, then relay it to the others.
    JA: 直接書き込める最初の保存先へアーカイブを書き、その後ほかの保存先へ中継する。
    """
    if job.fmt not in DIRECT_FORMATS:
        raise ValueError("i18n:backup.error_direct_format")
    targets = sorted_targets(job.targets)
    candidates = [target for target in targets if supports_direct(str(target.get("storage_type") or ""))]
    if not candidates:
        raise ValueError("i18n:backup.error_direct_no_destination")
    job.record = job.new_record(status=STATUS_RUNNING, local_state=LOCAL_NONE, size_bytes=0)
    job.db.add(job.record)
    await job.db.commit()

    failures: list[dict[str, Any]] = []
    async with _server_ready(job) as resume_server:
        source, result = await _write_first(job, candidates, failures)
        if source is None:
            job.results = failures
            log_results(job.record, failures)
            job.record.status = STATUS_FAILED
            await job.db.commit()
            return
        await resume_server()
        checksums = {"md5": job.record.checksum_md5, "sha256": job.record.checksum_sha256}
        ref = RemoteRef(str(result["file_id"]), archive_file_name(job.record))

        async def _relay(target: dict[str, Any], on_progress: Any, journal: Any) -> dict[str, Any]:
            return await StorageService.relay(
                source, ref, job.record.size_bytes, target, checksums, db=job.db, on_progress=on_progress, journal=journal
            )

        # EN: Every other place gets its copy from the first, including those whose own direct attempt failed.
        # JA: 直接の書き込みに失敗した場所も含めて、残りはすべて 1 か所目から受け取る。
        others = [target for target in targets if target.get("id") != source.get("id")]
        relayed = await send_to_targets(job.delivery(others, checksums), _relay)
        job.results = [result, *relayed]
        log_results(job.record, job.results)
        await job.db.commit()


async def _write_first(
    job: Any, candidates: list[dict[str, Any]], failures: list[dict[str, Any]]
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    # EN: The limit covers all attempts together, since each one pauses saving again.
    # JA: やり直すたびに保存を止めるため、上限はすべての試行の合計に対して適用する。
    minutes = max(1, int(job.profile.freeze_limit_minutes or 15))
    attempts = job.retry_limit + 1
    for target in candidates:
        params = {"name": target.get("name") or target.get("storage_type"), "type": target.get("storage_type")}
        failure: dict[str, Any] = {}
        attempt, temporary = 0, True
        while attempt < attempts:
            if attempt:
                await wait_before_retry(job.db, job.notif_id, attempt, params, attempts)
            if job.frozen_seconds >= minutes * 60:
                raise FreezeLimitError(minutes)
            try:
                return target, await _write_once(job, target, params, minutes, temporary)
            except (BackupCancelled, StagingIntegrityError, FreezeLimitError, WorldFreezeError):
                raise
            except RenameUnsupportedError:
                # EN: Pack everything again, because the world may have changed since saving resumed.
                # JA: 保存の再開後にワールドが変わっている可能性があるため、最初から作り直す。
                temporary = False
                continue
            except (InsufficientSpaceError, PermissionError, UnsafePathError) as exc:
                failure = StorageService.failure_result(target, str(exc))
                break
            except Exception as exc:  # noqa: BLE001
                logger.warning("Writing the backup directly to %s failed: %s", params["name"], str(exc))
                failure = StorageService.failure_result(target, str(exc))
            attempt += 1
        failures.append(failure)
        detail = describe_failure(failure)
        await NotificationService.update(
            job.db, job.notif_id, message=_i18n("backup.notif.upload_failed_remote", detail=detail, **params), clear_sub=True
        )
    return None, {}


async def _write_once(
    job: Any, target: dict[str, Any], params: dict[str, Any], minutes: int, temporary: bool
) -> dict[str, Any]:
    raise_if_cancelled(job.notif_id)
    await ensure_local_target_usable(job.db, job.server.id, target)
    await StorageService.ensure_oauth_credentials(target, db=job.db, refresh_if_expired=True)
    adapter = resolve_adapter(str(target.get("storage_type") or ""), target)
    total = total_size(job.items)
    free = await adapter.free_bytes()
    needed = total if job.level == 0 else MARGIN_BYTES
    if free is not None and free < needed:
        raise InsufficientSpaceError(needed, free)

    await job.step("backup.notif.direct_freezing", 10, 3)
    live = has_pausable_world(job.proc)
    loop = asyncio.get_running_loop()
    journal = LeftoverJournal(job.db, job.record.id, str(target.get("id") or ""))
    try:
        async with freeze_world_writes(job.proc, strict=live) as state:
            await NotificationService.update(
                job.db, job.notif_id, progress=12, message=_i18n("backup.notif.direct_writing", **params), task_index=4,
                task_total=job.task_total,
            )
            reporter = job.reporter(12, 68, "backup.sub.direct_writing", 4)
            reporter.start()

            frozen_since = time.monotonic()

            def _resume_saving() -> None:
                asyncio.run_coroutine_threadsafe(state["release"](), loop).result(timeout=30)

            allowed = minutes * 60.0 - job.frozen_seconds
            producer = _Producer(job, reporter, _resume_saving, minutes, frozen_since + allowed if live else None)
            try:
                stored = await adapter.store(
                    archive_file_name(job.record), producer, journal=journal.record, size_hint=total,
                    checksums=producer.checksums, temporary=temporary, repeatable=False,
                )
            finally:
                if live:
                    job.frozen_seconds += (producer.world_done_at or time.monotonic()) - frozen_since
                await reporter.settle()
    finally:
        await asyncio.shield(journal.settle(adapter))

    sent = adapter.last_sent
    result = StorageService._result_dict(target, adapter.result_of(stored, sent))
    if not result["success"]:
        await adapter.delete_file(stored.file_id, archive_file_name(job.record))
        raise OSError(result["detail"])
    checksums = producer.checksums()
    record = job.record
    record.size_bytes = sent
    record.checksum_md5, record.checksum_sha256 = checksums["md5"], checksums["sha256"]
    delivery = job.delivery([target], checksums)
    if delivery.readback or not result["verified"]:
        result = await read_back(delivery, target, result, params)
        if not result["success"]:
            raise OSError(result["detail"])
    record.status, record.checksum_verified = STATUS_DONE, True
    update_log(record, manifest={"expected": len(job.items), "found": len(producer.entries)}, skipped=producer.skipped[:50] or None)
    await record_copy(delivery, result)
    return result


@asynccontextmanager
async def _server_ready(job: Any):
    """
    EN: Stop the server when the profile asks for it, and start it again as soon as its files are no longer read or the
        backup has failed. Yields the function that starts it.
    JA: 設定で指定されていればサーバーを停止し、ファイルを読み終えた時点か失敗した時点で、再び起動する。起動を行う関数を
        渡す。
    """
    proc = job.proc
    status = str(getattr(proc, "status", "stopped") or "stopped")
    stop = getattr(job.profile, "direct_server_mode", "live") == "stop"
    if status in {"starting", "stopping"}:
        raise ValueError("i18n:backup.error_direct_server_busy")
    if status == "running" and is_bedrock(proc) and not stop:
        raise ValueError("i18n:backup.error_direct_bedrock_running")
    stopped = False

    async def _resume() -> None:
        nonlocal stopped
        if stopped:
            stopped = False
            from services.backup_runtime import start_after_backup

            await start_after_backup(proc)

    if status == "running" and stop:
        await job.step("backup.notif.direct_stopping", 9, 3)
        stopped = True
        await proc.stop()
        if getattr(proc, "status", "") == "running":
            stopped = False
            raise ValueError("i18n:backup.notif.restore_stop_failed_unknown")
    try:
        yield _resume
    finally:
        await asyncio.shield(_resume())


__all__ = ["DIRECT_FORMATS", "FreezeLimitError", "run_direct", "split_world_items", "supports_direct"]
