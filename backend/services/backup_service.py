# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Facade service for backup operations coordinating archiving, storage, history, and restoration.
JA: アーカイブ作成、ストレージ配送、履歴管理、および復元を統合調整するバックアップファサードサービス。
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from core.config import settings
from core.logging import get_logger
from sqlalchemy.ext.asyncio import AsyncSession

from services import backup_fetch
from services.backup_connections import forget_unused
from services.backup_history import check_copy, list_backups, resolve_archive
from services.backup_records import LOCAL_NONE
from services.backup_restore import check_server_running, plan_restore, preview_backup, restore_backup
from services.backup_retention import delete_remote_copies, remove_local_file
from services.backup_runtime import cleanup_old_backups, execute_profile_backup
from services.path_safety import UnsafePathError, validate_local_backup_path

logger = get_logger("tasks.backup")


@dataclass
class DeleteOutcome:
    """
    EN: Result of deleting a backup. remaining names the destinations that still have it, and nothing was deleted then.
    JA: バックアップの削除結果。remaining はまだ残っている保存先の名前で、この場合はローカル側も何も削除していない。
    """

    success: bool
    remaining: list[str] = field(default_factory=list)


async def delete_backup(
    db: AsyncSession, backup: Any, backup_path: str, *, server_id: str, delete_remote: bool = False
) -> DeleteOutcome:
    """
    EN: Delete a backup with its record. Remote copies are deleted first when requested, and if one of them cannot be,
        the backup stays listed so that nothing gets lost unnoticed. Without delete_remote they are left where they are.
    JA: バックアップを記録とともに削除する。指定された場合はリモートのコピーを先に削除し、削除できないものがあれば、
        気付かないうちに残らないよう一覧に残す。delete_remote を指定しない場合、リモートのコピーはそのまま残る。
    """
    local = _own_local_file(backup, backup_path, server_id)
    try:
        if backup is not None and delete_remote:
            remaining = await delete_remote_copies(db, backup)
            if remaining:
                await db.commit()
                return DeleteOutcome(False, remaining)
        if backup is not None:
            remove_local_file(backup)
            backup_fetch.forget(server_id, backup.id)
            await db.delete(backup)
            await forget_unused(db, server_id)
            await db.commit()
        elif local is not None and local.exists():
            os.remove(local)
        return DeleteOutcome(True)
    except Exception as exc:  # noqa: BLE001
        logger.error("Delete backup error: %s", str(exc))
        return DeleteOutcome(False)


def _own_local_file(backup: Any, backup_path: str, server_id: str) -> Path | None:
    if not backup_path or (backup is not None and backup.local_state == LOCAL_NONE):
        return None
    if Path(backup_path).is_symlink():
        raise UnsafePathError("i18n:backup.error_local_path_not_allowed")
    path = validate_local_backup_path(backup_path)
    if backup is None and not path.is_relative_to((Path(settings.BACKUP_DIR) / server_id).resolve()):
        raise UnsafePathError("i18n:backup.error_local_path_not_allowed")
    return path


__all__ = [
    "DeleteOutcome",
    "check_copy",
    "check_server_running",
    "cleanup_old_backups",
    "delete_backup",
    "execute_profile_backup",
    "list_backups",
    "plan_restore",
    "preview_backup",
    "resolve_archive",
    "restore_backup",
]
