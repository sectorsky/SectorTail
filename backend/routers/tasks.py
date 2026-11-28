# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Background task progress reporting router.
JA: バックグラウンドタスク進捗通知ルーター。

Provides REST endpoints for querying active background task execution progress,
polled by the UI TaskOverlay component with localized detail messages.
"""

from core.dependencies import CurrentUser, DbSession
from fastapi import APIRouter
from services import permission_service as perms
from services.task_manager import TaskManager

router = APIRouter()


# EN: Support routes with or without trailing slash to prevent HTTP 307 redirects.
# JA: HTTP 307リダイレクトを防止するため末尾スラッシュの有無に関わらずルーティングする。
@router.get("")
@router.get("/")
async def list_tasks(*, current_user: CurrentUser, db: DbSession):
    """
    EN: Return current status and progress for active and recently completed tasks visible to the user.
    JA: ログイン中ユーザーが参照権限を持つ実行中および直近完了したバックグラウンドタスクの進捗を返す。
    """
    tasks = TaskManager.list_all()
    is_admin = getattr(current_user, "role", "user") == "admin"
    if not is_admin:
        allowed_servers = await perms.allowed_server_ids(db, current_user)
        can_create_server = await perms.user_has_permission(db, current_user, "server.create")
        filtered = []
        for t in tasks:
            if t.server_id is not None:
                if perms.server_scope_allows(allowed_servers, t.server_id):
                    filtered.append(t)
            elif t.type != "update" and can_create_server:
                filtered.append(t)
        tasks = filtered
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
