"""
スケジューラのタスク実行ロジック (start/stop/restart/command/backup/wait/broadcast)。

scheduler_service.py から分離。実行制御・条件評価判定後の純粋なタスク逐次実行を担当する。
"""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Optional

from services.notification_service import NotificationService

logger = logging.getLogger(__name__)


async def run_profile_tasks(db: Any, profile: Any, server_id: Optional[str]) -> None:
    """profile.tasks を順番に実行する。"""
    notif = await NotificationService.create(
        db, type="schedule", title=f"Schedule: {profile.name}",
        message="Starting tasks...", server_id=server_id or profile.server_id,
    )
    try:
        tasks = json.loads(profile.tasks) if profile.tasks else []
    except Exception:
        tasks = []
    total = max(1, len(tasks))
    try:
        for i, task in enumerate(tasks):
            await NotificationService.update(
                db, notif.id, progress=int((i / total) * 100),
                message=f"Running task: {task.get('type')}",
            )
            await _exec_single_task(db, task, server_id)
        await NotificationService.update(db, notif.id, progress=100, status="success", message="All tasks completed")
    except Exception as exc:  # noqa: BLE001
        logger.error("Schedule execution failed: %s", exc)
        await NotificationService.update(db, notif.id, status="failed", message=str(exc))


async def _exec_single_task(db: Any, task: dict[str, Any], default_server: Optional[str]) -> None:
    from models import MinecraftServer, BackupProfile
    from sqlalchemy import select
    from services.minecraft import MinecraftManager
    from services import backup_service

    t_type = task.get("type")
    t_server = task.get("server_id") or default_server

    if t_type == "wait":
        await asyncio.sleep(int(task.get("seconds", 5) or 0))
        return
    if t_type == "broadcast":
        msg = task.get("message", "")
        for _, proc in MinecraftManager.all().items():
            if proc.status == "running":
                await proc.send_command(f"say {msg}")
        return
    if not t_server:
        return
    proc = MinecraftManager.get(t_server)
    if t_type == "stop" and proc and proc.status == "running":
        await proc.stop()
        return
    if t_type == "restart" and proc:
        await proc.stop()
        await proc.start()
        return
    if t_type == "start" and proc and proc.status != "running":
        await proc.start()
        return
    if t_type == "command" and proc and proc.status == "running":
        await proc.send_command(task.get("command", ""))
        return
    if t_type == "backup" and task.get("profile_id"):
        p_res = await db.execute(select(BackupProfile).where(BackupProfile.id == task.get("profile_id")))
        b_prof = p_res.scalar_one_or_none()
        s_res = await db.execute(select(MinecraftServer).where(MinecraftServer.id == t_server))
        srv = s_res.scalar_one_or_none()
        if b_prof and srv:
            notif = await NotificationService.create(
                db, type="backup", title=f"Backup: {b_prof.name}", server_id=t_server
            )
            await backup_service.execute_profile_backup(db, b_prof, srv, notif.id)
