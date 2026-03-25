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
    def _to_utc_iso(dt: datetime) -> str:
        """
        naive datetime (SQLite artifact) を UTC ISO-8601 に変換する。
        末尾に +00:00 を付与することで JavaScript の new Date() が
        ローカル時刻として誤解釈しないようにする。
        """
        if dt.tzinfo is None:
            # naive → UTC と見なして tzinfo を付与
            dt = dt.replace(tzinfo=timezone.utc)
        else:
            dt = dt.astimezone(timezone.utc)
        return dt.isoformat()  # → "2024-01-01T12:00:00+00:00"

    return {
        "server_id": server_id,
        "metrics": [
            {
                "timestamp":   _to_utc_iso(m.timestamp),
                "cpu_percent": m.cpu_percent,
                "memory_mb":   m.memory_mb,
                "player_count": m.player_count,
                "tps":         m.tps,
            }
            for m in metrics
        ],
    }
