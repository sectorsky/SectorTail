"""
Backup Service - async backup/restore with exclusive lock
"""
import asyncio
import logging
import os
import shutil
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from core.config import settings

logger = logging.getLogger(__name__)

# server_id -> asyncio.Lock
_backup_locks: dict[str, asyncio.Lock] = {}


def get_lock(server_id: str) -> asyncio.Lock:
    if server_id not in _backup_locks:
        _backup_locks[server_id] = asyncio.Lock()
    return _backup_locks[server_id]


async def create_backup(server_id: str, server_dir: str, backup_name: str = "") -> dict:
    """非同期バックアップ作成"""
    lock = get_lock(server_id)
    async with lock:
        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        name = backup_name or f"backup_{ts}"
        backup_dir = Path(settings.BACKUP_DIR) / server_id
        backup_dir.mkdir(parents=True, exist_ok=True)
        zip_path = str(backup_dir / f"{name}.zip")

        try:
            await asyncio.to_thread(_zip_directory, server_dir, zip_path)
            size = os.path.getsize(zip_path)
            logger.info(f"Backup created: {zip_path} ({size} bytes)")
            return {"success": True, "path": zip_path, "size_bytes": size, "name": name}
        except Exception as e:
            logger.error(f"Backup failed: {e}")
            return {"success": False, "error": str(e)}


def _zip_directory(src: str, dest: str):
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as zf:
        for root, dirs, files in os.walk(src):
            # バックアップ自体は除外
            dirs[:] = [d for d in dirs if d != "backups"]
            for file in files:
                file_path = os.path.join(root, file)
                arcname = os.path.relpath(file_path, src)
                zf.write(file_path, arcname)


async def restore_backup(server_id: str, server_dir: str, backup_path: str) -> dict:
    """バックアップリストア"""
    lock = get_lock(server_id)
    async with lock:
        if not os.path.exists(backup_path):
            return {"success": False, "error": "バックアップファイルが見つかりません"}
        try:
            # 既存ディレクトリをリネームして保護
            temp = server_dir + "_restore_temp"
            if os.path.exists(temp):
                shutil.rmtree(temp)
            shutil.move(server_dir, temp)

            os.makedirs(server_dir, exist_ok=True)
            await asyncio.to_thread(_unzip, backup_path, server_dir)

            shutil.rmtree(temp, ignore_errors=True)
            logger.info(f"Restore complete: {backup_path} → {server_dir}")
            return {"success": True}
        except Exception as e:
            logger.error(f"Restore failed: {e}")
            # ロールバック
            if os.path.exists(temp):
                shutil.rmtree(server_dir, ignore_errors=True)
                shutil.move(temp, server_dir)
            return {"success": False, "error": str(e)}


def _unzip(src: str, dest: str):
    with zipfile.ZipFile(src, "r") as zf:
        zf.extractall(dest)


async def list_backups(server_id: str) -> list:
    backup_dir = Path(settings.BACKUP_DIR) / server_id
    if not backup_dir.exists():
        return []
    results = []
    for f in sorted(backup_dir.glob("*.zip"), key=lambda x: x.stat().st_mtime, reverse=True):
        results.append({
            "name": f.stem,
            "path": str(f),
            "size_bytes": f.stat().st_size,
            "created_at": datetime.fromtimestamp(f.stat().st_mtime, tz=timezone.utc).isoformat(),
        })
    return results


async def delete_backup(backup_path: str) -> bool:
    try:
        os.remove(backup_path)
        return True
    except Exception as e:
        logger.error(f"Delete backup error: {e}")
        return False


async def cleanup_old_backups(server_id: str, max_count: int = None):
    """古いバックアップを削除"""
    max_count = max_count or settings.BACKUP_MAX_COUNT
    backups = await list_backups(server_id)
    if len(backups) > max_count:
        for old in backups[max_count:]:
            await delete_backup(old["path"])
            logger.info(f"Old backup removed: {old['path']}")
