from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, or_
from typing import List, Optional
from database import get_db
from models import Notification
from schemas import NotificationOut
from core.security import require_permission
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
    # [今回改修] 通知センターの閲覧は menu.notifications.read を要求。
    current_user=Depends(require_permission("menu.notifications.read")),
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
    # [今回改修] セキュリティ関連通知 (権限 / 認証 / 再認証 / セッション等) は
    # 通知センターへ表示せず、監査ログへの記録のみとする (9.1 / 9.2)。
    # サーバー関連通知 (起動 / 停止 / 再起動 / 強制停止 / 削除 / 新規構築 /
    # バックアップ / リストア / ファイルアップロード等) は従来通り表示する (10)。
    stmt = stmt.where(Notification.type != "security")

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
    # [今回改修] CSV エクスポートも同じく menu.notifications.read を要求。
    current_user=Depends(require_permission("menu.notifications.read")),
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
    # [今回改修] エクスポートでも一覧と同様に security 系通知を除外する (9.1)。
    stmt = stmt.where(Notification.type != "security")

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
