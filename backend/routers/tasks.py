"""
タスク進捗 API
GET /api/tasks/  — バックグラウンドタスクの進捗一覧を返す
フロントエンドの TaskOverlay コンポーネントが 2秒ごとにポーリングする。
"""
from fastapi import APIRouter, Depends
from core.security import get_current_user
from services.task_manager import TaskManager

router = APIRouter()


@router.get("/")
async def list_tasks(current_user=Depends(get_current_user)):
    """全バックグラウンドタスクの現在の進捗を返す"""
    tasks = TaskManager.list_all()
    return {
        "tasks": [
            {
                "id":         t.id,
                "label":      t.label,
                "type":       t.type,
                "progress":   t.progress,
                "status":     t.status,
                "detail":     t.detail,
                "server_id":  t.server_id,
                "created_at": t.created_at,
            }
            for t in tasks
        ]
    }
