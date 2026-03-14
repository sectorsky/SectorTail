"""
Metrics Collector - periodically collects server metrics
"""
import asyncio
import logging
from datetime import datetime, timezone

from core.config import settings
from services.minecraft import MinecraftManager

logger = logging.getLogger(__name__)


class MetricsCollector:
    def __init__(self):
        self._running = False
        self._task = None

    async def start(self):
        self._running = True
        while self._running:
            try:
                await self._collect()
            except Exception as e:
                logger.warning(f"Metrics collection error: {e}")
            await asyncio.sleep(settings.METRICS_INTERVAL_SECONDS)

    def stop(self):
        self._running = False

    async def _collect(self):
        from database import AsyncSessionLocal
        from models import ServerMetric, MinecraftServer
        from sqlalchemy import select

        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(MinecraftServer).where(MinecraftServer.status == "running")
            )
            servers = result.scalars().all()

            for server in servers:
                proc = MinecraftManager.get(server.id)
                if proc and proc.status == "running":
                    usage = proc.get_resource_usage()
                    metric = ServerMetric(
                        server_id=server.id,
                        timestamp=datetime.now(timezone.utc),
                        cpu_percent=usage.get("cpu", 0.0),
                        memory_mb=usage.get("memory_mb", 0.0),
                        player_count=0,  # TODO: parse from log
                        tps=20.0,
                    )
                    db.add(metric)
            await db.commit()
