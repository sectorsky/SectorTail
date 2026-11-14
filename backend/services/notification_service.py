"""
通知サービス。

不具合②対応:
  通知 1 件の進捗を「全体タスク進捗 (progress)」と
  「現在タスクの内部進捗 (sub_progress / sub_label / sub_eta)」の
  両方で表現できるようにする。
  既存スキーマ (Notification.detail: Text) を活用し、JSON で sub_progress 等を
  詰める。これによりマイグレーション無しで導入できる。

  detail JSON 構造例 (実行中のみ):
      {
        "sub_progress": 47,                  # 0..100 (現在タスク内部進捗 %)
        "sub_label_key": "backup.sub.archiving",   # 任意の i18n key
        "sub_label_params": {"size": 1234567, "total": 9876543},
        "sub_eta_seconds": 12,               # 残り時間秒 (任意)
        "task_index": 2,                     # 1-based 現在タスク
        "task_total": 5                      # 全体タスク数
      }

  EN: Retain overall `progress` alongside structured sub-stage fields inside `detail` JSON.
  JA: 全体の `progress` フィールドを維持しつつ、`detail` JSON 内に詳細なサブステージ進捗を格納する。
"""

import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from database import AsyncSessionLocal
from models import Notification
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


class NotificationService:
    @staticmethod
    async def create(
        db: AsyncSession,
        type: str,
        title: str,
        message: str = "",
        detail: str = "{}",
        group_id: str = "",
        server_id: str = None,
        user_id: str = None,
        status: str = "running",
        progress: int = 0,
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
            status=status,
            progress=progress,
            created_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc) if status in ["success", "failed", "cancelled"] else None,
        )
        db.add(notif)
        await db.commit()
        await db.refresh(notif)
        return notif

    @staticmethod
    async def update(
        db: AsyncSession,
        id: str,
        progress: int = None,
        status: str = None,
        message: str = None,
        detail: str = None,
        # EN: Optional structured sub-stage progress fields merged into existing detail JSON.
        # JA: 既存 detail JSON に部分マージされる任意のサブステージ進捗フィールド群。
        sub_progress: Optional[int] = None,
        sub_label_key: Optional[str] = None,
        sub_label_params: Optional[dict[str, Any]] = None,
        sub_eta_seconds: Optional[int] = None,
        task_index: Optional[int] = None,
        task_total: Optional[int] = None,
        clear_sub: bool = False,
    ):
        values: dict[str, Any] = {}
        if progress is not None:
            values["progress"] = progress
        if status is not None:
            values["status"] = status
            if status in ["success", "failed", "cancelled"]:
                values["completed_at"] = datetime.now(timezone.utc)
        if message is not None:
            values["message"] = message

        # EN: Merge sub_progress fields into existing detail JSON unless explicit detail replacement is given.
        # JA: 明示的な detail 全置換が指定されていない場合、既存 JSON へ sub_progress 系フィールドをマージする。
        sub_fields_specified = (
            sub_progress is not None
            or sub_label_key is not None
            or sub_label_params is not None
            or sub_eta_seconds is not None
            or task_index is not None
            or task_total is not None
            or clear_sub
        )
        if detail is not None:
            values["detail"] = detail
        elif sub_fields_specified:
            try:
                if db is not None:
                    res = await db.execute(select(Notification.detail).where(Notification.id == id))
                    current_raw = res.scalar_one_or_none() or "{}"
                else:
                    current_raw = "{}"
                try:
                    current = json.loads(current_raw) if current_raw else {}
                    if not isinstance(current, dict):
                        current = {}
                except (TypeError, json.JSONDecodeError):
                    current = {}
                if clear_sub:
                    for k in (
                        "sub_progress",
                        "sub_label_key",
                        "sub_label_params",
                        "sub_eta_seconds",
                    ):
                        current.pop(k, None)
                if sub_progress is not None:
                    current["sub_progress"] = max(0, min(100, int(sub_progress)))
                if sub_label_key is not None:
                    current["sub_label_key"] = sub_label_key
                if sub_label_params is not None:
                    current["sub_label_params"] = sub_label_params
                if sub_eta_seconds is not None:
                    # 0 は「ほぼ完了」、None は「未推定」として区別したいので
                    # 明示的に None でない時だけ設定する。
                    current["sub_eta_seconds"] = max(0, int(sub_eta_seconds))
                if task_index is not None:
                    current["task_index"] = max(0, int(task_index))
                if task_total is not None:
                    current["task_total"] = max(0, int(task_total))
                values["detail"] = json.dumps(current, ensure_ascii=False)
            except (TypeError, ValueError, json.JSONDecodeError) as exc:
                logger.warning("notification sub-progress merge failed for %s: %s", id, exc)

        if values:
            try:
                if db is None:
                    async with AsyncSessionLocal() as session:
                        await session.execute(update(Notification).where(Notification.id == id).values(**values))
                        await session.commit()
                    return
                await db.execute(update(Notification).where(Notification.id == id).values(**values))
                await db.commit()
            except (OSError, ValueError) as exc:
                logger.exception("Failed to update notification %s: %s", id, exc)
