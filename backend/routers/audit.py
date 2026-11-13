"""
EN: Administrative audit log querying router.
JA: 管理者向け監査ログ照会ルーター。

Provides REST endpoints for querying system audit trail records with filtering
by action, actor, or target keywords, and retrieving distinct audit action categories.
"""

from typing import Annotated, Optional

from core.dependencies import DbSession
from core.security import require_permission
from fastapi import APIRouter, Depends, Query
from models import AuditLog, User
from sqlalchemy import or_, select

router = APIRouter()


@router.get("/actions")
async def list_audit_actions(
    *,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("menu.audit.read"))],
):
    """
    EN: Return distinct recorded audit action names, with an empty entry for 'all'.
    JA: 記録済みのユニークな監査アクション名一覧を返す（'すべて' 用の空文字を含む）。
    """
    result = await db.execute(select(AuditLog.action).distinct().limit(500))
    actions = sorted({row[0] for row in result.all() if row[0]})
    return ["", *actions]


# EN: Support routes with or without trailing slash to avoid HTTP 307 redirects.
# JA: HTTP 307リダイレクトを防止するため末尾スラッシュの有無に関わらずルーティングする。
@router.get("")
@router.get("/")
async def list_audit_logs(
    *,
    limit: Annotated[int, Query(le=1000)] = 100,
    action: Optional[str] = None,
    keyword: Optional[str] = None,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("menu.audit.read"))],
):
    """
    EN: List audit log entries with optional action and keyword filtering.
    JA: アクション種別およびキーワード絞り込みをサポートする監査ログ一覧を取得する。
    """
    stmt = (
        select(AuditLog, User.username).outerjoin(User, User.id == AuditLog.user_id).order_by(AuditLog.timestamp.desc())
    )
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if keyword:
        like = f"%{keyword}%"
        stmt = stmt.where(
            or_(
                AuditLog.target.like(like),
                AuditLog.action.like(like),
                User.username.like(like),
            )
        )
    rows = (await db.execute(stmt.limit(limit))).all()
    return [
        {
            "id": log.id,
            "user_id": log.user_id,
            "actor_name": username or "",
            "action": log.action,
            "target": log.target,
            "detail": log.detail,
            "ip_address": log.ip_address,
            "timestamp": log.timestamp,
        }
        for log, username in rows
    ]
