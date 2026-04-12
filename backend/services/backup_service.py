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

_backup_locks: dict[str, asyncio.Lock] = {}


def get_lock(server_id: str) -> asyncio.Lock:
    if server_id not in _backup_locks:
        _backup_locks[server_id] = asyncio.Lock()
    return _backup_locks[server_id]


async def create_backup(server_id: str, server_dir: str, backup_name: str = "", task_id: str = "") -> dict:
    lock = get_lock(server_id)
    async with lock:
        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        name = backup_name or f"backup_{ts}"
        backup_dir = Path(settings.BACKUP_DIR) / server_id
        backup_dir.mkdir(parents=True, exist_ok=True)
        zip_path = str(backup_dir / f"{name}.zip")

        from services.task_manager import TaskManager
        if task_id:
            TaskManager.update(task_id, 10, "Zipping files...")

        try:
            def progress_cb(current: int, total: int):
                if task_id and total > 0:
                    pct = 10 + int((current / total) * 80)
                    TaskManager.update(task_id, pct, f"Zipping... {current}/{total}")

            await asyncio.to_thread(_zip_directory, server_dir, zip_path, progress_cb)
            size = os.path.getsize(zip_path)
            logger.info(f"Backup created: {zip_path} ({size} bytes)")
            if task_id:
                TaskManager.update(task_id, 100, "Done")
                TaskManager.done(task_id)
            return {"success": True, "path": zip_path, "size_bytes": size, "name": name}
        except Exception as e:
            logger.error(f"Backup failed: {e}")
            if task_id:
                TaskManager.error(task_id, str(e))
            return {"success": False, "error": str(e)}


def _zip_directory(src: str, dest: str, progress_cb=None):
    all_files = []
    for root, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d != "backups"]
        for file in files:
            all_files.append(os.path.join(root, file))
            
    total = len(all_files)
    current = 0
    
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as zf:
        for file_path in all_files:
            arcname = os.path.relpath(file_path, src)
            zf.write(file_path, arcname)
            current += 1
            if progress_cb and current % max(1, total // 100) == 0:
                progress_cb(current, total)
        if progress_cb:
            progress_cb(total, total)


async def restore_backup(server_id: str, server_dir: str, backup_path: str, task_id: str = "") -> dict:
    lock = get_lock(server_id)
    from services.task_manager import TaskManager
    async with lock:
        if not os.path.exists(backup_path):
            if task_id: TaskManager.error(task_id, "File not found")
            return {"success": False, "error": "バックアップファイルが見つかりません"}
        try:
            if task_id: TaskManager.update(task_id, 10, "Preparing...")
            temp = server_dir + "_restore_temp"
            if os.path.exists(temp):
                shutil.rmtree(temp)
            shutil.move(server_dir, temp)

            os.makedirs(server_dir, exist_ok=True)
            if task_id: TaskManager.update(task_id, 20, "Extracting files...")
            
            def progress_cb(current: int, total: int):
                if task_id and total > 0:
                    pct = 20 + int((current / total) * 70)
                    TaskManager.update(task_id, pct, f"Extracting... {current}/{total}")

            await asyncio.to_thread(_unzip, backup_path, server_dir, progress_cb)

            shutil.rmtree(temp, ignore_errors=True)
            logger.info(f"Restore complete: {backup_path} → {server_dir}")
            if task_id: 
                TaskManager.update(task_id, 100, "Done")
                TaskManager.done(task_id)
            return {"success": True}
        except Exception as e:
            logger.error(f"Restore failed: {e}")
            if os.path.exists(temp):
                shutil.rmtree(server_dir, ignore_errors=True)
                shutil.move(temp, server_dir)
            if task_id: TaskManager.error(task_id, str(e))
            return {"success": False, "error": str(e)}


def _unzip(src: str, dest: str, progress_cb=None):
    with zipfile.ZipFile(src, "r") as zf:
        members = zf.infolist()
        total = len(members)
        current = 0
        for member in members:
            zf.extract(member, dest)
            current += 1
            if progress_cb and current % max(1, total // 100) == 0:
                progress_cb(current, total)
        if progress_cb:
            progress_cb(total, total)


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
    max_count = max_count or settings.BACKUP_MAX_COUNT
    backups = await list_backups(server_id)
    if len(backups) > max_count:
        for old in backups[max_count:]:
            await delete_backup(old["path"])
            logger.info(f"Old backup removed: {old['path']}")
