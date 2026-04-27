import json
import logging
import os
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select

from services.backup_restore import preview_backup, restore_backup
from services.backup_runtime import cleanup_old_backups, execute_profile_backup

logger = logging.getLogger(__name__)


def _ensure_utc_iso(dt: datetime | None) -> str | None:
    """
    修正 (不具合 ③):
      DB から読み出した `created_at` が naive (tz=None) で来ても、
      フロント側の `formatDateTZ` が
      「全体設定で選んだタイムゾーン」 で正しく描画できるよう、
      必ず UTC tz 付きの ISO8601 を返す。
      これにより `2024-01-01T12:00:00+00:00` のような形になり、
      `new Date(iso).toLocaleString(locale, { timeZone })` が
      期待通りタイムゾーン変換できるようになる。
    """
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt.isoformat()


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
            # 修正 (不具合 ③): UTC 明示の ISO で返し、フロントで TZ 変換する。
            "created_at": _ensure_utc_iso(item.created_at),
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
