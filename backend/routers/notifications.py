from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, or_
from typing import List, Optional
from database import get_db
from models import Notification
from schemas import NotificationOut
from core.security import get_current_user
import io
import csv

router = APIRouter()

@router.get("/", response_model=List[NotificationOut])
async def list_notifications(
    limit: int = Query(50),
    offset: int = Query(0),
    type: Optional[str] = None,
    status: Optional[str] = None,
    server_id: Optional[str] = None,
    keyword: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    stmt = select(Notification)
    if type: stmt = stmt.where(Notification.type == type)
    if status: stmt = stmt.where(Notification.status == status)
    if server_id: stmt = stmt.where(Notification.server_id == server_id)
    if keyword:
        stmt = stmt.where(or_(
            Notification.title.ilike(f"%{keyword}%"),
            Notification.message.ilike(f"%{keyword}%")
        ))
    
    stmt = stmt.order_by(desc(Notification.created_at)).limit(limit).offset(offset)
    result = await db.execute(stmt)
    return result.scalars().all()

@router.get("/export")
async def export_notifications(
    type: Optional[str] = None,
    status: Optional[str] = None,
    server_id: Optional[str] = None,
    keyword: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    stmt = select(Notification).order_by(desc(Notification.created_at))
    if type: stmt = stmt.where(Notification.type == type)
    if status: stmt = stmt.where(Notification.status == status)
    if server_id: stmt = stmt.where(Notification.server_id == server_id)
    if keyword:
        stmt = stmt.where(or_(
            Notification.title.ilike(f"%{keyword}%"),
            Notification.message.ilike(f"%{keyword}%")
        ))
    
    result = await db.execute(stmt)
    notifications = result.scalars().all()
    
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "Type", "Status", "Title", "Message", "Progress", "Created At", "Completed At"])
    for n in notifications:
        writer.writerow([n.id, n.type, n.status, n.title, n.message, n.progress, n.created_at, n.completed_at])
    
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=notifications.csv"}
    )
