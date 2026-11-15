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


async def delete_backup(db, backup_path: str, *, delete_remote: bool = False) -> bool:
    """
    EN: Delete backup archive from filesystem, database records, and optionally remote storage targets.
    JA: ローカルファイル・データベースからバックアップを削除し、オプションでリモート保存先の実体も削除する。
    """
    from models import Backup, BackupProfile

    from services.backup_runtime import archive_ext, parse_remote_artifacts
    from services.storage_service import StorageService

    result = await db.execute(select(Backup).where(Backup.path == backup_path))
    backup = result.scalar_one_or_none()
    try:
        if delete_remote and backup and backup.profile_id:
            prof_res = await db.execute(select(BackupProfile).where(BackupProfile.id == backup.profile_id))
            profile = prof_res.scalar_one_or_none()
            if profile:
                artifacts = parse_remote_artifacts(getattr(backup, "remote_artifacts_json", None))
                targets = StorageService.normalize_targets(getattr(profile, "storage_targets", "[]"))
                fallback_name = os.path.basename(backup.path or "") or (
                    f"{backup.name}.{archive_ext(backup.format)}" if backup.name else ""
                )
                for target in targets:
                    if not target.get("is_enabled", True):
                        continue
                    tid = str(target.get("id") or "")
                    art = artifacts.get(tid) or {}
                    file_id_or_path = str(art.get("file_id") or art.get("location") or "")
                    remote_fname = str(art.get("remote_filename") or fallback_name)
                    if file_id_or_path or remote_fname:
                        try:
                            await StorageService.delete_remote_file(
                                target,
                                file_id_or_path=file_id_or_path,
                                remote_filename=remote_fname,
                                db=db,
                            )
                        except Exception as rem_exc:  # noqa: BLE001
                            logger.warning(
                                "Remote backup delete failed for %s on %s: %s",
                                backup.name,
                                target.get("name"),
                                rem_exc,
                            )
        if backup_path and os.path.exists(backup_path):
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
