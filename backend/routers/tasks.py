"""
タスク進捗 API
GET /api/tasks/  — バックグラウンドタスクの進捗一覧を返す
フロントエンドの TaskOverlay コンポーネントが 2秒ごとにポーリングする。
"""
from fastapi import APIRouter, Depends
from core.security import get_current_user
from services.task_manager import TaskManager

router = APIRouter()


# [F-101] スラッシュ有り/無しの両方で直接マッチさせ、FastAPI の 307 リダイレクト (redirect_slashes) を根絶する。
@router.get("")
@router.get("/")
async def list_tasks(current_user=Depends(get_current_user)):
    """全バックグラウンドタスクの現在の進捗を返す。

    改修③: detail が "i18n:<key>" 形式の場合、タスク種別に応じた
    最終的な翻訳キーへ解決してから返す。フロントエンド (TaskOverlay) は
    "i18n:" プレフィックスを検出してクライアント側の言語辞書で表示する。
    """
    tasks = TaskManager.list_all()
    return {
        "tasks": [
            {
                "id":         t.id,
                "label":      t.label,
                "type":       t.type,
                "progress":   t.progress,
                "status":     t.status,
                "detail":     (
                    f"i18n:{TaskManager.resolve_detail_key(t.type, t.detail)}"
                    if t.detail.startswith("i18n:")
                    else t.detail
                ),
                "server_id":  t.server_id,
                "created_at": t.created_at,
            }
            for t in tasks
        ]
    }
