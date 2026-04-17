import json
import logging
import asyncio
from datetime import datetime, timezone
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from services.notification_service import NotificationService

logger = logging.getLogger(__name__)

class SchedulerService:
    def __init__(self):
        self.scheduler = AsyncIOScheduler()
        self._resource_monitor_task = None
        self._running = False

    def start(self):
        self.scheduler.start()
        self._running = True
        self._resource_monitor_task = asyncio.create_task(self._monitor_resources())
        logger.info("Scheduler started")

    def stop(self):
        self._running = False
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)
        if self._resource_monitor_task:
            self._resource_monitor_task.cancel()

    async def reload_from_db(self):
        self.scheduler.remove_all_jobs()
        try:
            from database import AsyncSessionLocal
            from models import SchedulerProfile
            from sqlalchemy import select
            async with AsyncSessionLocal() as db:
                result = await db.execute(select(SchedulerProfile).where(SchedulerProfile.is_enabled == True))
                profiles = result.scalars().all()
                for p in profiles:
                    if p.trigger_type == "cron":
                        try:
                            config = json.loads(p.trigger_config)
                            cron_expr = config.get("cron", "0 3 * * *")
                            self.scheduler.add_job(
                                self._execute_profile,
                                trigger=CronTrigger.from_crontab(cron_expr),
                                id=p.id,
                                replace_existing=True,
                                args=[p.id]
                            )
                        except Exception as e:
                            logger.warning(f"Failed to schedule profile {p.id}: {e}")
            logger.info(f"Scheduler: reloaded jobs from DB")
        except Exception as e:
            logger.error(f"Scheduler reload_from_db error: {e}")

    async def _monitor_resources(self):
        while self._running:
            try:
                from database import AsyncSessionLocal
                from models import SchedulerProfile
                from sqlalchemy import select
                from services.minecraft import MinecraftManager
                
                async with AsyncSessionLocal() as db:
                    result = await db.execute(select(SchedulerProfile).where(SchedulerProfile.is_enabled == True, SchedulerProfile.trigger_type == "resource"))
                    profiles = result.scalars().all()
                    
                    for p in profiles:
                        config = json.loads(p.trigger_config)
                        target_server = p.server_id or config.get("target_server")
                        if not target_server: continue
                        
                        proc = MinecraftManager.get(target_server)
                        if not proc or proc.status != "running": continue
                        
                        usage = proc.get_resource_usage()
                        cpu = usage.get("cpu", 0)
                        ram = usage.get("memory_mb", 0)
                        
                        condition_met = False
                        if config.get("metric") == "cpu" and cpu >= config.get("threshold", 100):
                            condition_met = True
                        elif config.get("metric") == "ram" and ram >= config.get("threshold", 10000):
                            condition_met = True
                            
                        if condition_met:
                            if not p.last_run or (datetime.now(timezone.utc) - p.last_run.replace(tzinfo=timezone.utc)).total_seconds() > 300:
                                asyncio.create_task(self._execute_profile(p.id))
            except Exception as e:
                logger.error(f"Resource monitor error: {e}")
            await asyncio.sleep(10)

    async def _execute_profile(self, profile_id: str):
        from database import AsyncSessionLocal
        from models import SchedulerProfile, MinecraftServer, BackupProfile
        from sqlalchemy import select, update
        from services.minecraft import MinecraftManager
        from services import backup_service
        
        async with AsyncSessionLocal() as db:
            result = await db.execute(select(SchedulerProfile).where(SchedulerProfile.id == profile_id))
            profile = result.scalar_one_or_none()
            if not profile: return
            
            notif = await NotificationService.create(
                db, type="schedule", title=f"Schedule: {profile.name}",
                message="Starting tasks...", server_id=profile.server_id
            )
            
            tasks = json.loads(profile.tasks) if profile.tasks else[]
            total = len(tasks)
            
            try:
                for i, task in enumerate(tasks):
                    await NotificationService.update(db, notif.id, progress=int((i/total)*100), message=f"Running task: {task.get('type')}")
                    
                    t_type = task.get("type")
                    t_server = task.get("server_id") or profile.server_id
                    
                    if t_type == "wait":
                        await asyncio.sleep(task.get("seconds", 5))
                    elif t_type == "start":
                        if t_server:
                            s_res = await db.execute(select(MinecraftServer).where(MinecraftServer.id == t_server))
                            srv = s_res.scalar_one_or_none()
                            if srv:
                                proc = MinecraftManager.get(t_server)
                                if not proc or proc.status != "running":
                                    pass
                    elif t_type == "stop":
                        if t_server:
                            proc = MinecraftManager.get(t_server)
                            if proc and proc.status == "running":
                                await proc.stop()
                    elif t_type == "restart":
                        if t_server:
                            proc = MinecraftManager.get(t_server)
                            if proc:
                                await proc.stop()
                                await proc.start()
                    elif t_type == "command":
                        if t_server:
                            proc = MinecraftManager.get(t_server)
                            if proc and proc.status == "running":
                                await proc.send_command(task.get("command", ""))
                    elif t_type == "backup":
                        if t_server and task.get("profile_id"):
                            p_res = await db.execute(select(BackupProfile).where(BackupProfile.id == task.get("profile_id")))
                            b_prof = p_res.scalar_one_or_none()
                            s_res = await db.execute(select(MinecraftServer).where(MinecraftServer.id == t_server))
                            srv = s_res.scalar_one_or_none()
                            if b_prof and srv:
                                await backup_service.execute_profile_backup(db, b_prof, srv, notif.id)
                    elif t_type == "broadcast":
                        msg = task.get("message", "")
                        for sid, proc in MinecraftManager.all().items():
                            if proc.status == "running":
                                await proc.send_command(f"say {msg}")
                                
                await db.execute(update(SchedulerProfile).where(SchedulerProfile.id == profile_id).values(last_run=datetime.now(timezone.utc)))
                await db.commit()
                await NotificationService.update(db, notif.id, progress=100, status="success", message="All tasks completed")
            except Exception as e:
                logger.error(f"Schedule execution failed: {e}")
                await NotificationService.update(db, notif.id, status="failed", message=str(e))
