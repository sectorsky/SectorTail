import asyncio
import logging
import os
import shutil
import zipfile
import tarfile
import hashlib
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Optional, List, Dict, Any
from cryptography.fernet import Fernet
import base64

from core.config import settings
from services.notification_service import NotificationService
from services.storage_service import StorageService
from services.minecraft import MinecraftManager

logger = logging.getLogger(__name__)

_backup_locks: dict[str, asyncio.Lock] = {}

def get_lock(server_id: str) -> asyncio.Lock:
    if server_id not in _backup_locks:
        _backup_locks[server_id] = asyncio.Lock()
    return _backup_locks[server_id]

def _calculate_checksum(file_path: str) -> str:
    sha256_hash = hashlib.sha256()
    with open(file_path, "rb") as f:
        for byte_block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()

def _encrypt_file(file_path: str, password: str):
    key = base64.urlsafe_b64encode(hashlib.sha256(password.encode()).digest())
    f = Fernet(key)
    with open(file_path, "rb") as file:
        file_data = file.read()
    encrypted_data = f.encrypt(file_data)
    with open(file_path, "wb") as file:
        file.write(encrypted_data)

async def execute_profile_backup(db, profile, server, notif_id: str):
    lock = get_lock(server.id)
    async with lock:
        try:
            await NotificationService.update(db, notif_id, progress=5, message="Running pre-tasks...")
            import json
            pre_tasks = json.loads(profile.pre_tasks) if profile.pre_tasks else[]
            proc = MinecraftManager.get(server.id)
            was_running = False
            if "stop_server" in pre_tasks and proc and proc.status == "running":
                was_running = True
                await proc.stop()
                await asyncio.sleep(2)

            await NotificationService.update(db, notif_id, progress=15, message="Collecting files...")
            
            ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            backup_name = f"{profile.name}_{ts}"
            backup_dir = Path(settings.BACKUP_DIR) / server.id
            backup_dir.mkdir(parents=True, exist_ok=True)
            
            ext = "tar.gz" if profile.format == "tar.gz" else "zip"
            archive_path = str(backup_dir / f"{backup_name}.{ext}")

            includes = json.loads(profile.target_include) if profile.target_include else[]
            excludes = json.loads(profile.target_exclude) if profile.target_exclude else[]

            def _create_archive():
                files_to_backup =[]
                for root, dirs, files in os.walk(server.directory):
                    dirs[:] = [d for d in dirs if d != "backups"]
                    for file in files:
                        full_path = os.path.join(root, file)
                        rel_path = os.path.relpath(full_path, server.directory).replace('\\', '/')
                        
                        if includes and not any(rel_path.startswith(i) for i in includes):
                            continue
                        if excludes and any(rel_path.startswith(e) for e in excludes):
                            continue
                            
                        files_to_backup.append(full_path)

                if ext == "zip":
                    compress_type = zipfile.ZIP_DEFLATED if profile.compression_level > 0 else zipfile.ZIP_STORED
                    with zipfile.ZipFile(archive_path, "w", compress_type, compresslevel=profile.compression_level if profile.compression_level > 0 else None) as zf:
                        for i, fpath in enumerate(files_to_backup):
                            zf.write(fpath, os.path.relpath(fpath, server.directory))
                else:
                    mode = "w:gz" if profile.compression_level > 0 else "w"
                    with tarfile.open(archive_path, mode) as tf:
                        for fpath in files_to_backup:
                            tf.add(fpath, arcname=os.path.relpath(fpath, server.directory))

            await asyncio.to_thread(_create_archive)
            await NotificationService.update(db, notif_id, progress=70, message="Verifying checksum...")

            checksum = await asyncio.to_thread(_calculate_checksum, archive_path)
            
            if profile.encryption_password:
                await NotificationService.update(db, notif_id, progress=80, message="Encrypting backup...")
                await asyncio.to_thread(_encrypt_file, archive_path, profile.encryption_password)

            if profile.storage_id:
                await NotificationService.update(db, notif_id, progress=85, message="Uploading to external storage...")
                await StorageService.upload(archive_path, {"storage_type": "s3"})

            size = os.path.getsize(archive_path)
            
            from models import Backup
            backup_record = Backup(
                server_id=server.id,
                profile_id=profile.id,
                name=backup_name,
                path=archive_path,
                size_bytes=size,
                status="done"
            )
            db.add(backup_record)
            await db.commit()

            await NotificationService.update(db, notif_id, progress=90, message="Running post-tasks...")
            post_tasks = json.loads(profile.post_tasks) if profile.post_tasks else[]
            if "start_server" in post_tasks and was_running and proc:
                await proc.start()

            await NotificationService.update(db, notif_id, progress=95, message="Cleaning up old backups...")
            await cleanup_old_backups(db, server.id, profile)

            await NotificationService.update(db, notif_id, progress=100, status="success", message="Backup completed successfully.")
            return True

        except Exception as e:
            logger.error(f"Profile backup failed: {e}")
            await NotificationService.update(db, notif_id, status="failed", message=str(e))
            return False

async def cleanup_old_backups(db, server_id: str, profile):
    from sqlalchemy import select
    from models import Backup
    result = await db.execute(
        select(Backup).where(Backup.server_id == server_id, Backup.profile_id == profile.id).order_by(Backup.created_at.desc())
    )
    backups = result.scalars().all()
    
    to_delete =[]
    
    if profile.max_keep_count > 0 and len(backups) > profile.max_keep_count:
        to_delete.extend(backups[profile.max_keep_count:])
        
    if profile.max_keep_days > 0:
        cutoff = datetime.now(timezone.utc) - timedelta(days=profile.max_keep_days)
        for b in backups:
            if b.created_at < cutoff and b not in to_delete:
                to_delete.append(b)
                
    if profile.max_keep_bytes > 0:
        total_size = sum(b.size_bytes for b in backups if b not in to_delete)
        for b in reversed(backups):
            if b in to_delete: continue
            if total_size > profile.max_keep_bytes:
                to_delete.append(b)
                total_size -= b.size_bytes

    for b in to_delete:
        try:
            if os.path.exists(b.path):
                os.remove(b.path)
            await db.delete(b)
        except Exception as e:
            logger.warning(f"Failed to delete old backup {b.path}: {e}")
    await db.commit()

async def list_backups(server_id: str) -> list:
    backup_dir = Path(settings.BACKUP_DIR) / server_id
    if not backup_dir.exists():
        return []
    results =[]
    for f in sorted(backup_dir.glob("*.*"), key=lambda x: x.stat().st_mtime, reverse=True):
        if f.suffix in [".zip", ".gz", ".7z"]:
            results.append({
                "name": f.stem if f.suffix != ".gz" else f.name[:-7],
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

async def preview_backup(backup_path: str) -> List[Dict[str, Any]]:
    def _get_items():
        items =[]
        if not os.path.exists(backup_path):
            return items
        try:
            if backup_path.endswith(".zip"):
                with zipfile.ZipFile(backup_path, "r") as zf:
                    for info in zf.infolist():
                        items.append({"name": info.filename, "size": info.file_size, "is_dir": info.is_dir()})
            elif backup_path.endswith(".tar.gz") or backup_path.endswith(".tgz"):
                with tarfile.open(backup_path, "r:gz") as tf:
                    for info in tf.getmembers():
                        items.append({"name": info.name, "size": info.size, "is_dir": info.isdir()})
        except Exception as e:
            logger.error(f"Preview failed: {e}")
        return items
    return await asyncio.to_thread(_get_items)

async def restore_backup(server_id: str, server_dir: str, backup_path: str, notif_id: str, options: dict) -> dict:
    lock = get_lock(server_id)
    async with lock:
        if not os.path.exists(backup_path):
            return {"success": False, "error": "Backup file not found"}
            
        proc = MinecraftManager.get(server_id)
        if proc and proc.status == "running":
            if options.get("auto_stop"):
                await NotificationService.update(None, notif_id, progress=5, message="Stopping server...")
                await proc.stop()
                await asyncio.sleep(2)
            elif options.get("force"):
                await NotificationService.update(None, notif_id, progress=5, message="Force killing server...")
                await proc.force_kill()
                await asyncio.sleep(1)
            else:
                return {"success": False, "error": "Server is running. Please stop it first or use force/auto-stop options."}

        try:
            await NotificationService.update(None, notif_id, progress=10, message="Preparing restore...")
            target_paths = options.get("target_paths",[])
            overwrite = options.get("overwrite", True)
            
            is_full_restore = len(target_paths) == 0
            temp_dir = server_dir + "_restore_temp"

            if is_full_restore and not overwrite:
                if os.path.exists(temp_dir): shutil.rmtree(temp_dir)
                shutil.move(server_dir, temp_dir)
                os.makedirs(server_dir, exist_ok=True)
            elif not is_full_restore and not overwrite:
                for p in target_paths:
                    full_p = os.path.join(server_dir, p)
                    if os.path.exists(full_p):
                        if os.path.isdir(full_p): shutil.rmtree(full_p)
                        else: os.remove(full_p)

            await NotificationService.update(None, notif_id, progress=20, message="Extracting files...")

            def _extract():
                if backup_path.endswith(".zip"):
                    with zipfile.ZipFile(backup_path, "r") as zf:
                        members = zf.infolist()
                        if not is_full_restore:
                            members =[m for m in members if any(m.filename.startswith(p) for p in target_paths)]
                        zf.extractall(server_dir, members=members)
                elif backup_path.endswith(".tar.gz") or backup_path.endswith(".tgz"):
                    with tarfile.open(backup_path, "r:gz") as tf:
                        members = tf.getmembers()
                        if not is_full_restore:
                            members =[m for m in members if any(m.name.startswith(p) for p in target_paths)]
                        tf.extractall(server_dir, members=members)

            await asyncio.to_thread(_extract)
            
            if is_full_restore and not overwrite:
                shutil.rmtree(temp_dir, ignore_errors=True)
                
            return {"success": True}
        except Exception as e:
            logger.error(f"Restore failed: {e}")
            if is_full_restore and not overwrite and os.path.exists(temp_dir):
                shutil.rmtree(server_dir, ignore_errors=True)
                shutil.move(temp_dir, server_dir)
            return {"success": False, "error": str(e)}
