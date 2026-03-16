"""
APScheduler-based Task Scheduler Service (FIXED)
- Bug Fix: last_run update used server_id instead of task_id
- Added: reload_from_db() to restore tasks on startup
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

    async def reload_from_db(self):
        """DB内の有効なタスクをスケジューラに復元"""
        try:
            from database import AsyncSessionLocal
            from models import ScheduledTask
            from sqlalchemy import select
            async with AsyncSessionLocal() as db:
                result = await db.execute(
                    select(ScheduledTask).where(ScheduledTask.is_enabled == True)
                )
                tasks = result.scalars().all()
                for task in tasks:
                    try:
                        payload = json.loads(task.payload) if task.payload else {}
                        self.add_task(
                            task_id=task.id,
                            cron_expr=task.cron_expression,
                            task_type=task.task_type,
                            server_id=task.server_id,
                            payload=payload,
                        )
                    except Exception as e:
                        logger.warning(f"Failed to restore task {task.id}: {e}")
            logger.info(f"Scheduler: restored {len(tasks)} tasks from DB")
        except Exception as e:
            logger.error(f"Scheduler reload_from_db error: {e}")

    def add_task(self, task_id: str, cron_expr: str, task_type: str,
                 server_id: str = None, payload: dict = None):
        """タスクをスケジューラに登録"""
        self.scheduler.add_job(
            self._execute_task,
            trigger=CronTrigger.from_crontab(cron_expr),
            id=task_id,
            replace_existing=True,
            args=[task_id, task_type, server_id, payload or {}],
        )

    def remove_task(self, task_id: str):
        try:
            self.scheduler.remove_job(task_id)
        except Exception:
            pass

    async def _execute_task(self, task_id: str, task_type: str, server_id: str, payload: dict):
        logger.info(f"Executing scheduled task: type={task_type}, server={server_id}, id={task_id}")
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

        # Bug Fix: server_id → task_id で最終実行時刻を更新
        try:
            async with AsyncSessionLocal() as db:
                await db.execute(
                    update(ScheduledTask)
                    .where(ScheduledTask.id == task_id)
                    .values(last_run=datetime.now(timezone.utc))
                )
                await db.commit()
        except Exception as e:
            logger.warning(f"Failed to update last_run for task {task_id}: {e}")
