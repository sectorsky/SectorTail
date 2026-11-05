"""
EN: Background task progress reporting router.
JA: バックグラウンドタスク進捗通知ルーター。

Provides REST endpoints for querying active background task execution progress,
polled by the UI TaskOverlay component with localized detail messages.
"""

from core.dependencies import CurrentUser
from fastapi import APIRouter
from services.task_manager import TaskManager

router = APIRouter()


# EN: Support routes with or without trailing slash to prevent HTTP 307 redirects.
# JA: HTTP 307リダイレクトを防止するため末尾スラッシュの有無に関わらずルーティングする。
@router.get("")
@router.get("/")
async def list_tasks(*, current_user: CurrentUser):
    """
    EN: Return current status and progress for all active and recently completed background tasks.
    JA: 実行中および直近完了したすべてのバックグラウンドタスクの進捗状況を返す。
    """
    tasks = TaskManager.list_all()
    return {
        "tasks": [
            {
                "id": t.id,
                "label": t.label,
                "type": t.type,
                "progress": t.progress,
                "status": t.status,
                "detail": (
                    f"i18n:{TaskManager.resolve_detail_key(t.type, t.detail)}"
                    if t.detail.startswith("i18n:")
                    else t.detail
                ),
                "server_id": t.server_id,
                "created_at": t.created_at,
            }
            for t in tasks
        ]
    }
