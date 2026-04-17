import json
import logging
import os
from typing import Any

from sqlalchemy import select

from services.backup_restore import preview_backup, restore_backup
from services.backup_runtime import cleanup_old_backups, execute_profile_backup

logger = logging.getLogger(__name__)


async def list_backups(db, server_id: str) -> list[dict[str, Any]]:
    from models import Backup

    result = await db.execute(select(Backup).where(Backup.server_id == server_id).order_by(Backup.created_at.desc()))
    backups = result.scalars().all()
    return [
        {
            "id": item.id,
            "name": item.name,
            "path": item.path,
            "size_bytes": item.size_bytes,
            "created_at": item.created_at.isoformat(),
            "status": item.status,
            "profile_id": item.profile_id,
            "profile_name": item.profile_name,
            "format": item.format,
            "checksum_md5": item.checksum_md5,
            "checksum_sha256": item.checksum_sha256,
            "checksum_verified": item.checksum_verified,
        }
        for item in backups
    ]


async def delete_backup(db, backup_path: str) -> bool:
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
    except Exception as exc:
        logger.error("Delete backup error: %s", exc)
        return False


__all__ = [
    "cleanup_old_backups",
    "delete_backup",
    "execute_profile_backup",
    "list_backups",
    "preview_backup",
    "restore_backup",
]
