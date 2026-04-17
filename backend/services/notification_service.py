import uuid
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from models import Notification
import logging

logger = logging.getLogger(__name__)

class NotificationService:
    @staticmethod
    async def create(
        db: AsyncSession, type: str, title: str, message: str = "", 
        detail: str = "{}", group_id: str = "", server_id: str = None, user_id: str = None
    ) -> Notification:
        notif = Notification(
            id=str(uuid.uuid4()),
            type=type,
            title=title,
            message=message,
            detail=detail,
            group_id=group_id,
            server_id=server_id,
            user_id=user_id,
            status="running",
            progress=0,
            created_at=datetime.now(timezone.utc)
        )
        db.add(notif)
        await db.commit()
        await db.refresh(notif)
        return notif

    @staticmethod
    async def update(
        db: AsyncSession, id: str, progress: int = None, 
        status: str = None, message: str = None, detail: str = None
    ):
        values = {}
        if progress is not None: values["progress"] = progress
        if status is not None: 
            values["status"] = status
            if status in["success", "failed"]:
                values["completed_at"] = datetime.now(timezone.utc)
        if message is not None: values["message"] = message
        if detail is not None: values["detail"] = detail
        
        if values:
            try:
                await db.execute(update(Notification).where(Notification.id == id).values(**values))
                await db.commit()
            except Exception as e:
                logger.error(f"Failed to update notification {id}: {e}")
