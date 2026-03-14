"""Metrics router"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from datetime import datetime, timezone, timedelta
from typing import List
from database import get_db
from models import ServerMetric
from schemas import MetricOut
from core.security import get_current_user

router = APIRouter()


@router.get("/{server_id}")
async def get_metrics(
    server_id: str,
    hours: int = 24,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    result = await db.execute(
        select(ServerMetric)
        .where(ServerMetric.server_id == server_id)
        .where(ServerMetric.timestamp >= since)
        .order_by(ServerMetric.timestamp)
    )
    metrics = result.scalars().all()
    return {
        "server_id": server_id,
        "metrics": [
            {
                "timestamp": m.timestamp.isoformat(),
                "cpu_percent": m.cpu_percent,
                "memory_mb": m.memory_mb,
                "player_count": m.player_count,
                "tps": m.tps,
            }
            for m in metrics
        ],
    }
