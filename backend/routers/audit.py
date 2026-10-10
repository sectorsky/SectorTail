"""Audit log router

[今回改修] 監査ログ閲覧 API を拡張:
  - action / keyword フィルタを追加 (権限変更・高危険操作の追跡用)。
  - 実行者ユーザー名 (actor_name) を JOIN で同梱する
    (監査画面で「誰が」操作したかを直接表示できるようにする)。
  - 既存クエリパラメータ (limit) と権限 (menu.audit.read) は維持。
"""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.security import require_permission
from database import get_db
from models import AuditLog, User

router = APIRouter()


@router.get("/actions")
async def list_audit_actions(
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_permission("menu.audit.read")),
):
    """Return distinct action names, with an empty value reserved for all actions."""
    result = await db.execute(select(AuditLog.action).distinct().limit(500))
    actions = sorted({row[0] for row in result.all() if row[0]})
    return ["", *actions]


# [F-101] スラッシュ有り/無しの両方で直接マッチさせ、FastAPI の 307 リダイレクト (redirect_slashes) を根絶する。
@router.get("")
@router.get("/")
async def list_audit_logs(
    limit: int = Query(100, le=1000),
    action: Optional[str] = None,
    keyword: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    # 監査ログの閲覧は menu.audit.read permission で制御する。
    # (User.role == "admin" は require_permission 内で短絡通過するため後方互換維持)
    current_user=Depends(require_permission("menu.audit.read")),
):
    stmt = (
        select(AuditLog, User.username).outerjoin(User, User.id == AuditLog.user_id).order_by(AuditLog.timestamp.desc())
    )
    # [今回追加] アクション種別 / キーワード (対象・実行者) フィルタ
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
            "actor_name": username or "",  # [今回追加] 実行者ユーザー名
            "action": log.action,
            "target": log.target,
            "detail": log.detail,
            "ip_address": log.ip_address,
            "timestamp": log.timestamp,
        }
        for log, username in rows
    ]
