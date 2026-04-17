import asyncio
import logging
import os
import shutil
from typing import Any

import py7zr

from services.backup_state import get_lock
from services.minecraft import MinecraftManager
from services.notification_service import NotificationService

logger = logging.getLogger(__name__)


async def preview_backup(backup_path: str) -> list[dict[str, Any]]:
    if not os.path.exists(backup_path):
        return []

    def _get_items() -> list[dict[str, Any]]:
        if backup_path.endswith(".zip"):
            import zipfile

            with zipfile.ZipFile(backup_path, "r") as archive:
                return [{"name": info.filename, "size": info.file_size, "is_dir": info.is_dir()} for info in archive.infolist()]
        if backup_path.endswith((".tar.gz", ".tgz")):
            import tarfile

            with tarfile.open(backup_path, "r:gz") as archive:
                return [{"name": info.name, "size": info.size, "is_dir": info.isdir()} for info in archive.getmembers()]
        if backup_path.endswith(".7z"):
            with py7zr.SevenZipFile(backup_path, mode="r") as archive:
                return [{"name": name, "size": 0, "is_dir": name.endswith("/")} for name in archive.getnames()]
        return []

    return await asyncio.to_thread(_get_items)


async def restore_backup(server_id: str, server_dir: str, backup_path: str, notif_id: str, options: dict) -> dict[str, Any]:
    lock = get_lock(server_id)
    async with lock:
        if not os.path.exists(backup_path):
            return {"success": False, "error": "Backup file not found"}
        proc = MinecraftManager.get(server_id)
        if proc and proc.status == "running":
            if options.get("auto_stop"):
                await NotificationService.update(None, notif_id, progress=5, message="Stopping server...")
                await proc.stop()
            elif not options.get("force"):
                return {"success": False, "error": "Server is running. Stop it first or enable auto-stop."}
        target_paths = options.get("target_paths", [])
        overwrite = options.get("overwrite", True)
        full_restore = len(target_paths) == 0
        temp_dir = server_dir + "_restore_temp"
        try:
            if full_restore and not overwrite:
                if os.path.exists(temp_dir):
                    shutil.rmtree(temp_dir)
                shutil.move(server_dir, temp_dir)
                os.makedirs(server_dir, exist_ok=True)
            elif not full_restore and not overwrite:
                for rel_path in target_paths:
                    full_path = os.path.join(server_dir, rel_path)
                    if os.path.isdir(full_path):
                        shutil.rmtree(full_path, ignore_errors=True)
                    elif os.path.exists(full_path):
                        os.remove(full_path)
            await NotificationService.update(None, notif_id, progress=20, message="Extracting files...")
            await asyncio.to_thread(_extract_archive, backup_path, server_dir, target_paths if not full_restore else None)
            if full_restore and not overwrite:
                shutil.rmtree(temp_dir, ignore_errors=True)
            return {"success": True}
        except Exception as exc:
            logger.error("Restore failed: %s", exc)
            if full_restore and not overwrite and os.path.exists(temp_dir):
                shutil.rmtree(server_dir, ignore_errors=True)
                shutil.move(temp_dir, server_dir)
            return {"success": False, "error": str(exc)}


def _extract_archive(backup_path: str, server_dir: str, target_paths: list[str] | None) -> None:
    if backup_path.endswith(".zip"):
        import zipfile

        with zipfile.ZipFile(backup_path, "r") as archive:
            members = archive.infolist()
            if target_paths:
                members = [item for item in members if any(item.filename.startswith(path) for path in target_paths)]
            archive.extractall(server_dir, members=members)
        return
    if backup_path.endswith((".tar.gz", ".tgz")):
        import tarfile

        with tarfile.open(backup_path, "r:gz") as archive:
            members = archive.getmembers()
            if target_paths:
                members = [item for item in members if any(item.name.startswith(path) for path in target_paths)]
            archive.extractall(server_dir, members=members)
        return
    if backup_path.endswith(".7z"):
        with py7zr.SevenZipFile(backup_path, mode="r") as archive:
            kwargs = {"targets": target_paths} if target_paths else {}
            archive.extractall(path=server_dir, **kwargs)
        return
    raise ValueError("Unsupported archive format")
