"""
APScheduler-based Task Scheduler Service
"""
import json
import logging
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

logger = logging.getLogger(__name__)


class SchedulerService:
    def __init__(self):
        self.scheduler = AsyncIOScheduler()

    def start(self):
        self.scheduler.start()
        logger.info("Scheduler started")

    def stop(self):
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)

    def add_task(self, task_id: str, cron_expr: str, task_type: str,
                 server_id: str = None, payload: dict = None):
        """タスクをスケジューラに登録"""
        self.scheduler.add_job(
            self._execute_task,
            trigger=CronTrigger.from_crontab(cron_expr),
            id=task_id,
            replace_existing=True,
            args=[task_type, server_id, payload or {}],
        )

    def remove_task(self, task_id: str):
        try:
            self.scheduler.remove_job(task_id)
        except Exception:
            pass

    async def _execute_task(self, task_type: str, server_id: str, payload: dict):
        logger.info(f"Executing scheduled task: {task_type} for server {server_id}")
        from database import AsyncSessionLocal
        from models import ScheduledTask
        from sqlalchemy import select, update
        from datetime import datetime, timezone

        if task_type == "backup":
            from services import backup_service
            from models import MinecraftServer
            async with AsyncSessionLocal() as db:
                result = await db.execute(
                    select(MinecraftServer).where(MinecraftServer.id == server_id)
                )
                server = result.scalar_one_or_none()
                if server:
                    await backup_service.create_backup(
                        server_id=server.id,
                        server_dir=server.directory,
                        backup_name=payload.get("name", ""),
                    )

        elif task_type == "restart":
            from services.minecraft import MinecraftManager
            proc = MinecraftManager.get(server_id)
            if proc:
                await proc.stop()
                await proc.start()

        elif task_type == "command":
            from services.minecraft import MinecraftManager
            proc = MinecraftManager.get(server_id)
            if proc:
                await proc.send_command(payload.get("command", ""))

        elif task_type == "broadcast":
            from services.minecraft import MinecraftManager
            msg = payload.get("message", "")
            for sid, proc in MinecraftManager.all().items():
                if proc.status == "running":
                    await proc.send_command(f"say {msg}")

        # 最終実行時刻を更新
        async with AsyncSessionLocal() as db:
            await db.execute(
                update(ScheduledTask)
                .where(ScheduledTask.id == server_id)
                .values(last_run=datetime.now(timezone.utc))
            )
            await db.commit()
