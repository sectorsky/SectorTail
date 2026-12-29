# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Startup cleanup after backups that were cut short, and discarding a backup that is held locally.
JA: 途中で止まったバックアップの起動時の後始末と、ローカルに一時保管したバックアップの破棄。
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from core.logging import get_logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from services.backup_connections import forget_unused
from services.backup_leftovers import clean_leftovers
from services.backup_records import (
    LOCAL_HELD,
    LOCAL_KEPT,
    LOCAL_NONE,
    STATUS_DONE,
    STATUS_FAILED,
    STATUS_RUNNING,
    has_local_file,
    stored_copies,
    update_log,
)
from services.backup_restore import recover_interrupted_restores
from services.backup_retention import remove_local_file
from services.backup_space import remove_abandoned_files
from services.path_safety import UnsafePathError, validate_local_backup_path

logger = get_logger("tasks.backup")


async def recover_on_boot() -> None:
    """
    EN: Tidy up local files and records of the previous process. Must finish before a server or a backup can start.
    JA: 前回のプロセスが残したローカルのファイルと記録を片付ける。サーバーやバックアップを開始する前に終える必要がある。
    """
    await recover_interrupted_restores()
    import database
    from models import Backup, BackupProfile

    async with database.AsyncSessionLocal() as db:
        folders: list[Path] = []
        for raw in (await db.execute(select(BackupProfile.storage_path).where(BackupProfile.storage_path != ""))).scalars():
            try:
                folders.append(validate_local_backup_path(raw))
            except UnsafePathError:
                continue
        await asyncio.to_thread(remove_abandoned_files, folders)
        for backup in (await db.execute(select(Backup).where(Backup.status == STATUS_RUNNING))).scalars().all():
            stored, has_file = bool(stored_copies(backup)), has_local_file(backup)
            if backup.local_state == LOCAL_KEPT and has_file:
                backup.status = STATUS_DONE
                continue
            if stored:
                remove_local_file(backup)
            backup.status = STATUS_DONE if stored else STATUS_FAILED
            backup.local_state = LOCAL_HELD if has_file and not stored else LOCAL_NONE
            update_log(backup, error=None if stored else "i18n:backup.error_interrupted")
        await db.commit()


async def clean_destinations() -> None:
    """
    EN: Remove recorded unfinished uploads. Destinations may be slow or unreachable, so run this in the background.
    JA: 記録済みの書きかけの送信を消す。保存先は遅いか届かない場合があるため、バックグラウンドで実行する。
    """
    import database

    try:
        async with database.AsyncSessionLocal() as db:
            removed = await clean_leftovers(db)
        if removed:
            logger.info("Removed %d unfinished upload(s) of the previous run", removed)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Unfinished uploads could not be checked: %s", str(exc))


async def discard_held(db: AsyncSession, backup: Any) -> None:
    """
    EN: Delete the temporary local copy together with its record, since the failed run stored nothing elsewhere.
    JA: 一時的なローカル保管を、記録ごと削除する。失敗した回なので、ほかの場所には何も保存されていない。
    """
    remove_local_file(backup)
    if backup.leftovers_json:
        # EN: The record is still needed to remove an unfinished upload.
        # JA: 書きかけの送信を消すために、記録はまだ必要である。
        backup.local_state = LOCAL_NONE
    else:
        await db.delete(backup)
    await forget_unused(db, backup.server_id)
    await db.commit()


__all__ = ["clean_destinations", "discard_held", "recover_on_boot"]
