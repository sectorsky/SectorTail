"""
EN: Facade service for backup operations coordinating archiving, storage, history, and restoration.
JA: アーカイブ作成、ストレージ配送、履歴管理、および復元を統合調整するバックアップファサードサービス。
"""

from __future__ import annotations

import os

from core.logging import get_logger
from sqlalchemy import select

from services.backup_history import (
    list_backups,
    refresh_source_existence,
)
from services.backup_restore import (
    check_server_running,
    preview_backup,
    restore_backup,
)
from services.backup_runtime import cleanup_old_backups, execute_profile_backup

logger = get_logger("tasks.backup")


async def delete_backup(db, backup_path: str) -> bool:
    """
    EN: Delete backup archive from filesystem and database records across configured sources.
    JA: 設定された保存先を横断してファイルシステムおよびデータベースからバックアップを削除する。
    """
    from models import Backup

    result = await db.execute(select(Backup).where(Backup.path == backup_path))
    backup = result.scalar_one_or_none()
    try:
        if os.path.exists(backup_path):
            os.remove(backup_path)
        if backup:
            await db.delete(backup)
            await db.commit()
        return True
    except Exception as exc:  # noqa: BLE001
        logger.error("Delete backup error: %s", exc)
        return False


__all__ = [
    "check_server_running",
    "cleanup_old_backups",
    "delete_backup",
    "execute_profile_backup",
    "list_backups",
    "preview_backup",
    "refresh_source_existence",
    "restore_backup",
]
