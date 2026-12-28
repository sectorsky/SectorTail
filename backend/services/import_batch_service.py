# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Transfer shared by every upload. It lists files page by page and receives many small files, or one part of a
    large file, in a single request. An archive is a list of one file.
JA: すべてのアップロードで共通の転送処理。ファイルをページ単位で登録し、多数の小さなファイルや、大きなファイルの
    一部を 1 回のリクエストで受信する。圧縮ファイルは、1 件だけの一覧として扱う。
"""

from __future__ import annotations

import asyncio
import json
import sqlite3
import struct
from collections.abc import AsyncIterator, Sequence
from typing import Any

from core.config import settings
from models import ImportSession, User
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.requests import ClientDisconnect

from services import import_session_service as svc
from services import import_upload_service as upload_svc
from services.import_state_store import (
    ARCHIVE_FILE_NAME,
    BatchPart,
    ImportStateStore,
    ListedFile,
    SourceChanged,
    StorageFull,
    Summary,
    UnexpectedOffset,
    UnknownFile,
    UnsafeListedPath,
)
from services.runtime_settings import highest_value

MAX_BATCH_PARTS = 500
_MAX_HEADER_BYTES = 64 * 1024
_HEADER_LENGTH = struct.Struct(">I")
_AUDITED_SKIPPED_NAMES = 20
_TRANSFER_TYPES = ("archive", "folder", svc.FILE_UPLOAD)


def _invalid(reason: str, **params: Any):
    return svc._err(400, "IMPORT_VALIDATION", "api.import.invalid_request", {"reason": reason, **params})


def _storage_exhausted(free_bytes: int, required_bytes: int):
    return svc._err(
        507,
        "IMPORT_STORAGE_EXHAUSTED",
        "api.import.storage_exhausted",
        {"free_bytes": free_bytes, "required_bytes": required_bytes},
    )


async def _accept_upload(db: AsyncSession, session: ImportSession) -> ImportStateStore:
    """
    EN: Reload the session inside its lock and make it receivable, because it may have been cancelled while waiting.
    JA: 待っている間にキャンセルされた可能性があるため、ロック内でセッションを読み直し、受信できる状態にする。
    """
    await db.refresh(session)
    if session.import_type not in _TRANSFER_TYPES or session.status not in ("created", "uploading", "interrupted"):
        raise svc._err(409, "IMPORT_INVALID_STATE", "api.import.invalid_state", {"status": session.status})
    if session.status != "uploading":
        await svc.transition(db, session, "uploading")
    return store_for(session)


def store_for(session: ImportSession) -> ImportStateStore:
    staging = svc.staging_for(session)
    return ImportStateStore(staging, staging if session.import_type == "archive" else None)


def _open_archive_store(store: ImportStateStore, listed: list[ListedFile], received_bytes: int) -> None:
    """
    EN: Create the store of an archive on its first list, taking over what the numbered chunks delivered before.
    JA: 圧縮ファイルのストアを最初の一覧の登録時に作り、それ以前に番号付きチャンクで届いた分を引き継ぐ。
    """
    if store.exists():
        return
    store.create()
    if received_bytes:
        store.register("chunks", listed, (), final=True)
        store.adopt_partial(ARCHIVE_FILE_NAME, received_bytes)


async def _save_progress(db: AsyncSession, session: ImportSession, summary: Summary) -> None:
    if summary.listed:
        session.total_files = summary.total_files
        session.total_bytes = summary.total_bytes
        session.received_files = summary.received_files
        session.received_bytes = summary.received_bytes
    session.last_heartbeat = svc._utcnow()
    await db.commit()
    if summary.complete:
        await upload_svc.mark_upload_complete(db, session)


def _progress_out(summary: Summary) -> dict[str, Any]:
    return {
        "received_files": summary.received_files,
        "received_bytes": summary.received_bytes,
        "total_files": summary.total_files,
        "total_bytes": summary.total_bytes,
        "skipped_files": summary.skipped_files,
        "upload_complete": summary.complete,
    }


async def register_files(
    db: AsyncSession,
    session: ImportSession,
    *,
    scan: str,
    files: Sequence[tuple[str, int, float]],
    dirs: Sequence[str],
    final: bool,
) -> dict[str, Any]:
    """
    EN: Add one page of the file list, and check the free space against what is still missing on the last page.
    JA: ファイル一覧の 1 ページを登録し、最後のページでは、まだ受信していない容量と空き容量を比べる。
    """
    listed = [ListedFile(path, size, mtime) for path, size, mtime in files]
    async with upload_svc.session_lock(session.id):
        store = await _accept_upload(db, session)
        if session.import_type == "archive":
            if len(listed) != 1 or dirs or not final:
                raise _invalid("archive_is_one_file")
            # EN: Refuse another size before anything received is given up. The date is not compared, because copies of
            #     the same archive differ in it; samples of the contents are.
            # JA: 受信済みのデータを手放す前に、サイズの違うファイルを拒否する。同じ圧縮ファイルでもコピーすると
            #     日時は変わるため、日時ではなく中身の一部を比べる。
            if listed[0].size != session.total_bytes:
                raise svc._err(409, "IMPORT_SOURCE_CHANGED", "api.import.source_changed", {"path": listed[0].path})
            listed = [ListedFile(ARCHIVE_FILE_NAME, listed[0].size, 0.0)]
            await asyncio.to_thread(_open_archive_store, store, listed, int(session.received_bytes))
        try:
            known, summary = await asyncio.to_thread(store.register, scan, listed, dirs, final=final)
        except UnsafeListedPath as exc:
            raise _invalid("folder_path_escape", path=str(exc)) from None
        except FileNotFoundError:
            raise svc._err(
                409, "IMPORT_INVALID_STATE", "api.import.invalid_state", {"status": session.status}
            ) from None
        except sqlite3.OperationalError as exc:
            await _raise_if_full(session, exc)
            raise
        await _save_progress(db, session, summary)
    if final and not summary.complete:
        required = summary.total_bytes - summary.received_bytes + svc._STORAGE_SAFETY_MARGIN_BYTES
        free_bytes = await asyncio.to_thread(svc.free_bytes_for, session)
        if free_bytes < required:
            raise _storage_exhausted(free_bytes, required)
    limits = {
        "chunk_size_bytes": settings.IMPORT_CHUNK_SIZE_BYTES,
        "folder_parallel": settings.IMPORT_FOLDER_PARALLEL,
    }
    return {"files": known, "limits": limits, **_progress_out(summary)}


async def _raise_if_full(session: ImportSession, exc: Exception) -> None:
    free_bytes = await asyncio.to_thread(svc.free_bytes_for, session)
    if isinstance(exc, StorageFull) or free_bytes < svc._STORAGE_SAFETY_MARGIN_BYTES:
        raise _storage_exhausted(free_bytes, svc._STORAGE_SAFETY_MARGIN_BYTES) from exc


def _batch_limit() -> int:
    # EN: A sender keeps the size it was told at the beginning, even when the setting is lowered meanwhile.
    # JA: 途中で設定を下げても、送信側は開始時に伝えられたサイズで送り続ける。
    return highest_value("IMPORT_CHUNK_SIZE_BYTES") + _MAX_HEADER_BYTES + _HEADER_LENGTH.size


async def _read_limited(body: AsyncIterator[bytes], limit: int) -> bytes:
    received = bytearray()
    try:
        async for chunk in body:
            if len(received) + len(chunk) > limit:
                raise svc._err(413, "IMPORT_TOO_LARGE", "api.import.too_large", {"limit": limit})
            received += chunk
    except ClientDisconnect:
        # EN: Pausing or losing the connection is normal here, and the sender repeats the whole batch later.
        # JA: 一時停止や通信断はここでは普通に起こり、送信側が後でまとまり全体を送り直す。
        raise _invalid("client_disconnected") from None
    return bytes(received)


def _parse_batch(raw: bytes) -> tuple[list[BatchPart], memoryview]:
    """
    EN: Split a request into its parts and data. The layout is a 4-byte big-endian header length, a JSON header
        [[file id, offset, length], ...], and the data of all parts in the same order.
    JA: リクエストを部分の一覧とデータに分ける。形式は、4 バイトのヘッダー長（ビッグエンディアン）、JSON ヘッダー
        [[ファイル ID, 位置, 長さ], ...]、同じ順に並んだ全部分のデータ。
    """
    if len(raw) < _HEADER_LENGTH.size:
        raise _invalid("batch_header_invalid")
    (header_length,) = _HEADER_LENGTH.unpack_from(raw)
    start = _HEADER_LENGTH.size + header_length
    if header_length > _MAX_HEADER_BYTES or start > len(raw):
        raise _invalid("batch_header_invalid")
    try:
        header = json.loads(raw[_HEADER_LENGTH.size : start])
        parts = [BatchPart(file_id, offset, length) for file_id, offset, length in header]
    except (ValueError, TypeError):
        raise _invalid("batch_header_invalid") from None
    numbers = [number for part in parts for number in (part.file_id, part.offset, part.length)]
    if not parts or len(parts) > MAX_BATCH_PARTS or any(type(n) is not int or n < 0 for n in numbers):
        raise _invalid("batch_header_invalid")
    data = memoryview(raw)[start:]
    if sum(part.length for part in parts) != len(data):
        raise _invalid("batch_length_mismatch")
    return parts, data


async def receive_batch(db: AsyncSession, session: ImportSession, body: AsyncIterator[bytes]) -> dict[str, Any]:
    """
    EN: Receive one batch. The body is read before the lock is taken, so a slow connection cannot hold up a cancel.
    JA: 1 回分を受信する。遅い回線がキャンセルを待たせないよう、本文を読み終えてからロックを取得する。
    """
    # EN: Return the database connection to the pool while the body arrives.
    # JA: 本文が届くまでの間、データベース接続をプールへ返しておく。
    await db.commit()
    raw = await _read_limited(body, _batch_limit())
    parts, data = _parse_batch(raw)

    async with upload_svc.session_lock(session.id):
        store = await _accept_upload(db, session)
        free_bytes = await asyncio.to_thread(svc.free_bytes_for, session)
        if free_bytes < svc._STORAGE_SAFETY_MARGIN_BYTES + len(data):
            raise _storage_exhausted(free_bytes, svc._STORAGE_SAFETY_MARGIN_BYTES + len(data))
        try:
            summary, failed = await asyncio.to_thread(store.write_batch, parts, data)
        except UnexpectedOffset as exc:
            raise svc._err(
                409, "IMPORT_CHUNK_ORDER", "api.import.chunk_order", {"file_id": exc.file_id, "expected": exc.expected}
            ) from None
        except UnknownFile as exc:
            raise svc._err(
                409, "IMPORT_MANIFEST_MISMATCH", "api.import.manifest_mismatch", {"path": str(exc)}
            ) from None
        except SourceChanged as exc:
            raise svc._err(409, "IMPORT_SOURCE_CHANGED", "api.import.source_changed", {"path": str(exc)}) from None
        except FileNotFoundError:
            raise svc._err(
                409, "IMPORT_INVALID_STATE", "api.import.invalid_state", {"status": session.status}
            ) from None
        except (StorageFull, sqlite3.OperationalError) as exc:
            await _raise_if_full(session, exc)
            raise
        await _save_progress(db, session, summary)
    return {"failed": [[file_id, reason] for file_id, reason in failed.items()], **_progress_out(summary)}


async def find_differing(
    db: AsyncSession, session: ImportSession, body: AsyncIterator[bytes], *, discard: bool
) -> dict[str, Any]:
    """
    EN: Tell which partly received files differ from the files the sender has now.
    JA: 途中まで受信したファイルのうち、送信側が今持っているファイルと異なるものを返す。
    """
    await db.commit()
    raw = await _read_limited(body, _batch_limit())
    parts, data = _parse_batch(raw)
    async with upload_svc.session_lock(session.id):
        store = await _accept_upload(db, session)
        try:
            differing = await asyncio.to_thread(store.differing, parts, data, discard=discard)
            summary = await asyncio.to_thread(store.summary)
        except (UnknownFile, SourceChanged, UnexpectedOffset) as exc:
            raise svc._err(409, "IMPORT_SOURCE_CHANGED", "api.import.source_changed", {"path": str(exc)}) from None
        except FileNotFoundError:
            raise svc._err(
                409, "IMPORT_INVALID_STATE", "api.import.invalid_state", {"status": session.status}
            ) from None
        await _save_progress(db, session, summary)
    return {"differing": differing, **_progress_out(summary)}


async def skip_files(db: AsyncSession, session: ImportSession, actor: User, file_ids: Sequence[int]) -> dict[str, Any]:
    """
    EN: Leave out files that could not be sent, only on the user's explicit request, and keep a record of them.
    JA: 送れなかったファイルを、利用者が明示的に選んだ場合だけ除外し、その記録を残す。
    """
    async with upload_svc.session_lock(session.id):
        store = await _accept_upload(db, session)
        try:
            skipped, summary = await asyncio.to_thread(store.skip, file_ids)
        except FileNotFoundError:
            raise svc._err(
                409, "IMPORT_INVALID_STATE", "api.import.invalid_state", {"status": session.status}
            ) from None
        if skipped:
            await svc.append_warnings(
                db, session, [{"code": "skipped_by_user", "path": path, "detail": ""} for path in skipped]
            )
            names = ", ".join(skipped[:_AUDITED_SKIPPED_NAMES])
            await svc.audit_import(db, actor, "import.skip_files", session, f"count={len(skipped)} files={names}")
        await _save_progress(db, session, summary)
    return _progress_out(summary)
