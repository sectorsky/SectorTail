# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Remembers uploads that have started, so that half-written files at a destination are removed even after a crash.
    Only recorded files are ever deleted; nothing is searched for by name.
JA: 始まった送信を記録し、異常終了した後でも保存先の書きかけを消せるようにする。削除するのは記録したファイルだけで、
    名前から探して消すことはない。
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

from core.logging import get_logger
from models import Backup
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from services.backup_connections import find_connection
from services.backup_records import STATUS_RUNNING
from services.storage import BaseStorageAdapter, resolve_adapter
from services.storage_service import StorageService

logger = get_logger("tasks.backup")

_CLEAN_TIMEOUT_SECONDS = 60.0


def read_leftovers(raw: str | None) -> dict[str, dict[str, Any]]:
    try:
        parsed = json.loads(raw or "{}")
    except ValueError:
        return {}
    return {str(key): value for key, value in parsed.items() if isinstance(value, dict)} if isinstance(parsed, dict) else {}


async def _store(db: AsyncSession, backup_id: str, target_id: str, entry: dict[str, Any] | None) -> None:
    # EN: Use a session of its own, because the job's session is in use while the upload runs.
    # JA: 送信中はジョブのセッションが使われているため、専用のセッションを使う。
    async with AsyncSession(bind=db.bind, expire_on_commit=False) as session:
        raw = await session.scalar(select(Backup.leftovers_json).where(Backup.id == backup_id))
        entries = read_leftovers(raw)
        if entry is None:
            entries.pop(target_id, None)
        else:
            entries[target_id] = entry
        text = json.dumps(entries, ensure_ascii=False) if entries else ""
        await session.execute(
            update(Backup)
            .where(Backup.id == backup_id)
            .values(leftovers_json=text)
            .execution_options(synchronize_session=False)
        )
        await session.commit()


class LeftoverJournal:
    """
    EN: Journal of one upload. record() is called by the writer in its worker thread and returns once the entry is
        stored; settle() is awaited after the upload.
    JA: 1 件の送信の記録。record() は書き込み側のワーカースレッドから呼ばれ、保存が終わってから戻る。settle() は送信の
        後に await する。
    """

    def __init__(self, db: AsyncSession, backup_id: str, target_id: str):
        self._db = db
        self._backup_id = backup_id
        self._target_id = target_id
        self._loop = asyncio.get_running_loop()
        self._recorded = False

    def record(self, entry: dict[str, Any]) -> None:
        self._recorded = True
        call = _store(self._db, self._backup_id, self._target_id, entry)
        asyncio.run_coroutine_threadsafe(call, self._loop).result(timeout=30)

    async def settle(self, adapter: BaseStorageAdapter) -> None:
        if self._recorded and adapter.leftover is None:
            await _store(self._db, self._backup_id, self._target_id, None)
        elif adapter.leftover is not None:
            logger.warning("An unfinished upload could not be removed from destination %s", self._target_id)


async def clean_leftovers(db: AsyncSession, server_id: str | None = None) -> int:
    """
    EN: Try again to remove recorded remains of finished jobs. Entries that still cannot be removed stay recorded.
    JA: 終わったジョブの、記録済みの書きかけの削除をやり直す。まだ削除できないものは記録に残す。
    """
    query = select(Backup).where(Backup.leftovers_json != "", Backup.status != STATUS_RUNNING)
    if server_id:
        query = query.where(Backup.server_id == server_id)
    removed = 0
    for backup in (await db.execute(query)).scalars().all():
        for target_id, entry in read_leftovers(backup.leftovers_json).items():
            target = await find_connection(db, backup.server_id, target_id, backup.profile_id)
            if target is not None and not await _discard(db, target, entry):
                continue
            await _store(db, backup.id, target_id, None)
            removed += 1
    return removed


async def _discard(db: AsyncSession, target: dict[str, Any], entry: dict[str, Any]) -> bool:
    try:
        async with asyncio.timeout(_CLEAN_TIMEOUT_SECONDS):
            await StorageService.ensure_oauth_credentials(target, db=db, refresh_if_expired=True)
            return await resolve_adapter(str(target.get("storage_type") or ""), target).discard_partial(entry)
    except Exception as exc:  # noqa: BLE001
        logger.info("Cleanup at %s is postponed: %s", target.get("name"), str(exc))
        return False


__all__ = ["LeftoverJournal", "clean_leftovers", "read_leftovers"]
