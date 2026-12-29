# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Removes old backups. Only successful ones count as generations, and a backup whose copy could not be deleted at its
    destination stays in the history so that the deletion can be repeated.
JA: 古いバックアップを整理する。世代として数えるのは成功したものだけとし、保存先のコピーを消せなかったバックアップは、
    後で削除をやり直せるよう履歴に残す。
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from core.logging import get_logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from services import backup_existence
from services.backup_connections import find_connection, forget_unused, save_refreshed_tokens
from services.backup_records import (
    LOCAL_HELD,
    LOCAL_KEPT,
    LOCAL_NONE,
    STATUS_DONE,
    STATUS_RUNNING,
    archive_file_name,
    lacks_destination_record,
    stored_copies,
    update_log,
)
from services.backup_scope import ensure_local_target_usable, remote_delete_reference
from services.path_safety import UnsafePathError, validate_local_backup_path
from services.storage_service import StorageService

logger = get_logger("tasks.backup.runtime")


def archive_ext(fmt: str) -> str:
    return fmt if fmt in {"zip", "7z"} else "tar.gz"


async def _delete_copy(db: AsyncSession, backup: Any, target: dict[str, Any], file_id: str, name: str) -> bool:
    """
    EN: Delete one remote copy. A copy that is already gone counts as deleted.
    JA: 保存先のコピーを 1 つ削除する。すでに存在しない場合も、削除できたものとして扱う。
    """
    try:
        await ensure_local_target_usable(db, str(backup.server_id), target)
        if await StorageService.delete_remote_file(target, file_id_or_path=file_id, remote_filename=name, db=db):
            return True
        found = await backup_existence.check_source_existence(
            {
                "kind": "destination",
                "storage_type": target.get("storage_type"),
                "remote_path": file_id,
                "remote_file_id": file_id,
                "remote_filename": name,
                "remote_root": target.get("remote_path") or "",
                "_destination": target,
            }
        )
        return found.available is False
    except Exception as exc:  # noqa: BLE001
        logger.warning("Backup %s could not be deleted at %s: %s", backup.name, target.get("name"), str(exc))
        return False


async def delete_remote_copies(db: AsyncSession, backup: Any, *, skip_disabled: bool = False) -> list[str]:
    """
    EN: Delete every recorded remote copy and forget the ones that are gone. Returns the names of the destinations
        where that failed. The caller commits.
    JA: 記録済みのリモートコピーをすべて削除し、なくなったものを記録から外す。削除に失敗した保存先の名前を返す。
        コミットは呼び出し側が行う。
    """
    copies = stored_copies(backup)
    name = archive_file_name(backup)
    failed: list[str] = []
    used: list[dict[str, Any]] = []
    for target_id, copy in list(copies.items()):
        target = await find_connection(db, backup.server_id, target_id, backup.profile_id)
        if target is None or (skip_disabled and not target.get("is_enabled", True)):
            continue
        used.append(target)
        file_id = str(copy.get("file_id") or copy.get("location") or "")
        if await _delete_copy(db, backup, target, file_id, str(copy.get("remote_filename") or "") or name):
            del copies[target_id]
        else:
            failed.append(str(target.get("name") or target.get("storage_type") or ""))
    if lacks_destination_record(backup):
        used += await _delete_unrecorded_copies(db, backup)
    else:
        backup.remote_artifacts_json = json.dumps(copies, ensure_ascii=False)
    await save_refreshed_tokens(db, backup.server_id, used)
    return failed


async def _delete_unrecorded_copies(db: AsyncSession, backup: Any) -> list[dict[str, Any]]:
    """
    EN: Backups of early versions do not record where they were sent, so try the same name at the profile's places.
    JA: 初期の版のバックアップには送信先の記録がないため、設定中の保存先にある同じ名前のファイルを対象にする。
    """
    from models import BackupProfile

    profile = await db.get(BackupProfile, backup.profile_id) if backup.profile_id else None
    targets = StorageService.normalize_targets(profile.storage_targets) if profile is not None else []
    for target in targets:
        file_id, name = remote_delete_reference(backup, str(target.get("id") or ""), archive_ext(backup.format))
        if target.get("is_enabled", True) and (file_id or name):
            await _delete_copy(db, backup, target, file_id, name)
    return targets


def remove_local_file(backup: Any) -> None:
    """
    EN: Delete the local archive of a record, refusing links and paths outside the allowed folders.
    JA: 記録が指すローカルのアーカイブを削除する。リンクと、許可されたフォルダの外は対象にしない。
    """
    raw = str(backup.path or "")
    if not raw or backup.local_state == LOCAL_NONE or Path(raw).is_symlink():
        return
    try:
        path = validate_local_backup_path(raw)
    except UnsafePathError:
        return
    if path.is_file():
        os.remove(path)


async def cleanup_old_backups(db, server_id: str, profile) -> None:
    from models import Backup

    # EN: 0 follows the app-wide count; a negative value means no limit by count, so it must not fall back to it.
    # JA: 0 は全体設定の保持数に従う。負の値は「回数では制限しない」を表すため、全体設定を適用しない。
    keep_count = int(getattr(profile, "max_keep_count", 0) or 0)
    if keep_count == 0:
        from services.app_settings_helper import get_app_setting_int

        keep_count = await get_app_setting_int("backup_max_count", 10)

    result = await db.execute(
        select(Backup)
        .where(
            Backup.server_id == server_id,
            Backup.profile_id == profile.id,
            Backup.status != STATUS_RUNNING,
            Backup.purpose == "",
        )
        .order_by(Backup.created_at.desc())
    )
    rows = [row for row in result.scalars().all() if row.local_state != LOCAL_HELD]
    limits = (keep_count, profile.max_keep_days, profile.max_keep_bytes)
    # EN: Failed runs hold no data. Counting them separately keeps a series of failures from pushing out good backups.
    # JA: 失敗した回はデータを持たない。別に数えることで、失敗が続いても正常なバックアップが押し出されないようにする。
    deleting = prune_by_retention([row for row in rows if row.status == STATUS_DONE], *limits)
    deleting += prune_by_retention([row for row in rows if row.status != STATUS_DONE], *limits)
    for backup in deleting:
        try:
            await _retire(db, backup, bool(getattr(profile, "remote_retention_enabled", False)))
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to delete old backup %s: %s", backup.path, str(exc))
    await forget_unused(db, server_id)
    await db.commit()


async def _retire(db: AsyncSession, backup: Any, remote_too: bool) -> None:
    # EN: A backup without a local copy would leave files nobody can find again, so its copies always go with it.
    # JA: ローカルにコピーがないバックアップは、記録だけ消すと誰にも見つけられないファイルが残るため、必ずコピーも消す。
    only_remote = backup.local_state != LOCAL_KEPT
    failed = await delete_remote_copies(db, backup, skip_disabled=not only_remote) if remote_too or only_remote else []
    remove_local_file(backup)
    if failed:
        backup.local_state = LOCAL_NONE
        update_log(backup, delete_pending=failed)
    else:
        await db.delete(backup)


async def release_held(db: AsyncSession, profile_id: str, *, except_id: str = "") -> None:
    """
    EN: Delete the temporary local copies of earlier failed runs of this profile.
    JA: この設定の、以前に失敗した回の一時的なローカル保管を削除する。
    """
    from models import Backup

    query = select(Backup).where(
        Backup.profile_id == profile_id, Backup.local_state == LOCAL_HELD, Backup.id != except_id,
        Backup.status != STATUS_RUNNING,
    )
    for backup in (await db.execute(query)).scalars().all():
        remove_local_file(backup)
        backup.local_state = LOCAL_NONE
        if not backup.leftovers_json:
            await db.delete(backup)
    await db.commit()


def prune_by_retention(backups: list[Any], keep_count: int, keep_days: int, keep_bytes: int) -> list[Any]:
    deleting: list[Any] = []
    if keep_count > 0 and len(backups) > keep_count:
        deleting.extend(backups[keep_count:])
    if keep_days > 0:
        cutoff = datetime.now(timezone.utc) - timedelta(days=keep_days)
        deleting.extend(item for item in backups if item.created_at < cutoff and item not in deleting)
    if keep_bytes > 0:
        total = sum(item.size_bytes for item in backups if item not in deleting)
        for item in reversed(backups):
            if item in deleting:
                continue
            if total <= keep_bytes:
                break
            deleting.append(item)
            total -= item.size_bytes
    return deleting


__all__ = [
    "archive_ext",
    "cleanup_old_backups",
    "delete_remote_copies",
    "prune_by_retention",
    "release_held",
    "remove_local_file",
]
