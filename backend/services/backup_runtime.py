import asyncio
import base64
import hashlib
import json
import logging
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import select

from core.config import settings
from services.backup_archiver import calculate_hashes, collect_backup_items, create_archive, resolve_level, verify_archive_integrity
from services.backup_state import get_lock
from services.minecraft import MinecraftManager
from services.notification_service import NotificationService
from services.storage_service import StorageService

logger = logging.getLogger(__name__)


def parse_json_list(raw: str | None) -> list[str]:
    try:
        values = json.loads(raw or "[]")
        return [str(item).strip("/") for item in values if str(item).strip()]
    except json.JSONDecodeError:
        return []


def parse_tasks(raw: str | None) -> list[dict[str, str]]:
    try:
        values = json.loads(raw or "[]")
    except json.JSONDecodeError:
        return []
    tasks: list[dict[str, str]] = []
    for item in values:
        if isinstance(item, str):
            tasks.append({"type": item})
        elif isinstance(item, dict):
            tasks.append({"type": str(item.get("type", "")), "command": str(item.get("command", ""))})
    return [task for task in tasks if task.get("type")]


def encrypt_file(file_path: str, password: str) -> None:
    from cryptography.fernet import Fernet

    key = base64.urlsafe_b64encode(hashlib.sha256(password.encode()).digest())
    cipher = Fernet(key)
    Path(file_path).write_bytes(cipher.encrypt(Path(file_path).read_bytes()))


def resolve_backup_dir(profile: Any, server_id: str) -> Path:
    base = Path(getattr(profile, "storage_path", "") or Path(settings.BACKUP_DIR) / server_id)
    base.mkdir(parents=True, exist_ok=True)
    return base


async def execute_profile_backup(db, profile, server, notif_id: str) -> bool:
    from models import Backup

    async with get_lock(server.id):
        proc = MinecraftManager.get(server.id)
        record = None
        try:
            await NotificationService.update(db, notif_id, progress=5, message="Running pre-tasks...")
            await execute_tasks(proc, parse_tasks(profile.pre_tasks))
            await NotificationService.update(db, notif_id, progress=15, message="Collecting files...")
            items = await asyncio.to_thread(
                collect_backup_items,
                server.directory,
                parse_json_list(profile.target_include),
                parse_json_list(profile.target_exclude),
            )
            if not items:
                raise ValueError("No files matched the backup target settings.")
            stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            fmt = profile.format if profile.format in {"zip", "tar.gz", "7z"} else "zip"
            archive_name = f"{profile.name}_{stamp}"
            archive_path = str(resolve_backup_dir(profile, server.id) / f"{archive_name}.{archive_ext(fmt)}")
            level = resolve_level(profile.compression_mode, profile.compression_preset, profile.compression_level)
            checksums = await create_with_verification(db, notif_id, server.directory, archive_path, fmt, level, items, int(profile.retry_limit or 2))
            if profile.encryption_password:
                await NotificationService.update(db, notif_id, progress=72, message="Encrypting backup...")
                await asyncio.to_thread(encrypt_file, archive_path, profile.encryption_password)
                checksums = await asyncio.to_thread(calculate_hashes, archive_path)
            record = Backup(
                server_id=server.id,
                profile_id=profile.id,
                profile_name=profile.name,
                name=archive_name,
                path=archive_path,
                format=fmt,
                size_bytes=os.path.getsize(archive_path),
                status="done",
                checksum_md5=checksums["md5"],
                checksum_sha256=checksums["sha256"],
                checksum_verified=True,
                verification_log=json.dumps({"local": "md5+sha256 verified"}),
            )
            db.add(record)
            await db.commit()
            await db.refresh(record)
            await NotificationService.update(db, notif_id, progress=82, message="Uploading to storage targets...")
            results = await StorageService.upload_serial(archive_path, StorageService.normalize_targets(profile.storage_targets), checksums)
            record.verification_log = json.dumps({"local": "md5+sha256 verified", "storage": results})
            await db.commit()
            await NotificationService.update(db, notif_id, progress=90, message="Running post-tasks...")
            await execute_tasks(proc, parse_tasks(profile.post_tasks))
            await NotificationService.update(db, notif_id, progress=95, message="Cleaning up old backups...")
            await cleanup_old_backups(db, server.id, profile)
            await NotificationService.update(db, notif_id, progress=100, status="success", message=f"Backup completed. MD5={checksums['md5']} SHA256={checksums['sha256']}")
            return True
        except Exception as exc:
            logger.error("Profile backup failed: %s", exc, exc_info=True)
            if record:
                record.status = "failed"
                record.checksum_verified = False
                record.verification_log = json.dumps({"error": str(exc)})
                await db.commit()
            await NotificationService.update(db, notif_id, status="failed", message=str(exc))
            return False


async def execute_tasks(proc, tasks: list[dict[str, str]]) -> None:
    for task in tasks:
        task_type = task.get("type")
        if task_type == "stop_server" and proc and proc.status == "running":
            await proc.stop()
        elif task_type == "start_server" and proc and proc.status == "stopped":
            await proc.start()
        elif task_type == "restart_server" and proc:
            if proc.status == "running":
                await proc.stop()
            await proc.start()
        elif task_type == "command" and task.get("command"):
            await run_shell_command(task["command"])
        await asyncio.sleep(0.2)


async def run_shell_command(command: str) -> None:
    process = await asyncio.create_subprocess_shell(command, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    _, stderr = await process.communicate()
    if process.returncode != 0:
        raise RuntimeError(stderr.decode("utf-8", errors="ignore") or f"Command failed: {command}")


async def create_with_verification(db, notif_id: str, server_dir: str, archive_path: str, fmt: str, level: int, items, retry_limit: int) -> dict[str, str]:
    attempts = max(1, retry_limit + 1)
    error = "verification-failed"
    for index in range(attempts):
        await NotificationService.update(db, notif_id, progress=25 + index * 10, message=f"Creating archive... ({index + 1}/{attempts})")
        if os.path.exists(archive_path):
            os.remove(archive_path)
        await asyncio.to_thread(create_archive, server_dir, archive_path, fmt, level, items)
        await NotificationService.update(db, notif_id, progress=55 + index * 10, message="Verifying MD5 / SHA256...")
        try:
            first = await asyncio.to_thread(calculate_hashes, archive_path)
            second = await asyncio.to_thread(calculate_hashes, archive_path)
            if await asyncio.to_thread(verify_archive_integrity, archive_path, fmt) and first == second:
                return first
            error = "checksum mismatch or archive integrity failure"
        except Exception as exc:
            error = str(exc)
    raise ValueError(f"Backup verification failed after retries: {error}")


async def cleanup_old_backups(db, server_id: str, profile) -> None:
    from models import Backup

    result = await db.execute(select(Backup).where(Backup.server_id == server_id, Backup.profile_id == profile.id).order_by(Backup.created_at.desc()))
    backups = result.scalars().all()
    deleting = prune_by_retention(backups, profile.max_keep_count, profile.max_keep_days, profile.max_keep_bytes)
    for backup in deleting:
        try:
            if os.path.exists(backup.path):
                os.remove(backup.path)
            await db.delete(backup)
        except Exception as exc:
            logger.warning("Failed to delete old backup %s: %s", backup.path, exc)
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


def archive_ext(fmt: str) -> str:
    return fmt if fmt in {"zip", "7z"} else "tar.gz"
