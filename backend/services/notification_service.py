# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Notification persistence service managing overall task progress and structured sub-stage JSON state.
JA: 全体のタスク進捗および `Notification.detail` JSON 内のサブステージ進捗を管理する通知永続化サービス。

Detail JSON example while running / 実行中 detail JSON 構造例:
    {
      "sub_progress": 47,
      "sub_label_key": "backup.sub.archiving",
      "sub_label_params": {"size": 1234567, "total": 9876543},
      "sub_eta_seconds": 12,
      "task_index": 2,
      "task_total": 5
    }
"""

import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

import database as _db_mod
from database import AsyncSessionLocal as _InitialAsyncSessionLocal
from models import Notification
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

AsyncSessionLocal = _InitialAsyncSessionLocal


def _get_session_factory():
    """
    EN: Resolve the active async session factory honoring module overrides and database.AsyncSessionLocal updates.
    JA: モジュール上書きおよび database.AsyncSessionLocal の動的差し替えの双方を反映した非同期セッションファクトリを返す。
    """
    if AsyncSessionLocal is not _InitialAsyncSessionLocal:
        return AsyncSessionLocal
    return _db_mod.AsyncSessionLocal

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
        try:
            from services.event_bus import event_bus

            event_bus.publish_sync(
                "notifications",
                "notification.upserted",
                server_id=notif.server_id,
                target_user_id=notif.user_id,
                payload={"id": notif.id, "type": notif.type, "status": notif.status, "progress": notif.progress},
            )
        except Exception:  # noqa: BLE001
            pass
        return notif

    @staticmethod
    async def update(
        db: Optional[AsyncSession],
        id: str,
        progress: Optional[int] = None,
        status: Optional[str] = None,
        message: Optional[str] = None,
        detail: Optional[str] = None,
        # EN: Optional structured sub-stage progress fields merged into existing detail JSON.
        # JA: 既存 detail JSON に部分マージされる任意のサブステージ進捗フィールド群。
        sub_progress: Optional[int] = None,
        sub_label_key: Optional[str] = None,
        sub_label_params: Optional[dict[str, Any]] = None,
        sub_eta_seconds: Optional[int] = None,
        task_index: Optional[int] = None,
        task_total: Optional[int] = None,
        clear_sub: bool = False,
        extra_detail: Optional[dict[str, Any]] = None,
    ):
        """
        EN: Update a notification record and optionally merge structured sub-stage progress into its detail JSON.
        JA: 通知レコードを更新し、任意で構造化されたサブステージ進捗を detail JSON にマージ保存する。
        """
        if db is None:
            session_factory = _get_session_factory()
            async with session_factory() as session:
                await NotificationService.update(
                    session,
                    id,
                    progress=progress,
                    status=status,
                    message=message,
                    detail=detail,
                    sub_progress=sub_progress,
                    sub_label_key=sub_label_key,
                    sub_label_params=sub_label_params,
                    sub_eta_seconds=sub_eta_seconds,
                    task_index=task_index,
                    task_total=task_total,
                    clear_sub=clear_sub,
                    extra_detail=extra_detail,
                )
            return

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
            or bool(extra_detail)
        )
        if detail is not None:
            values["detail"] = detail
        elif sub_fields_specified:
            try:
                res = await db.execute(select(Notification.detail).where(Notification.id == id))
                current_raw = res.scalar_one_or_none() or "{}"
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
                    # EN: Distinguish explicit 0 ("almost done") from None ("unknown").
                    # JA: 0（ほぼ完了）と None（未推定）を区別するため明示値のみ設定する。
                    current["sub_eta_seconds"] = max(0, int(sub_eta_seconds))
                if task_index is not None:
                    current["task_index"] = max(0, int(task_index))
                if task_total is not None:
                    current["task_total"] = max(0, int(task_total))
                if isinstance(extra_detail, dict):
                    for ek, ev in extra_detail.items():
                        if ev is None:
                            current.pop(ek, None)
                        else:
                            current[ek] = ev
                values["detail"] = json.dumps(current, ensure_ascii=False)
            except (TypeError, ValueError, json.JSONDecodeError) as exc:
                logger.warning("notification sub-progress merge failed for %s: %s", id, exc)

        if values:
            try:
                await db.execute(update(Notification).where(Notification.id == id).values(**values))
                await db.commit()
                try:
                    from services.event_bus import event_bus

                    event_bus.publish_sync(
                        "notifications",
                        "notification.upserted",
                        payload={
                            "id": id,
                            "status": values.get("status"),
                            "progress": values.get("progress"),
                        },
                        throttle_key=f"notif:{id}" if values.get("status") not in ("success", "failed", "cancelled") else None,
                        throttle_seconds=0.25 if values.get("status") not in ("success", "failed", "cancelled") else 0.0,
                    )
                except Exception:  # noqa: BLE001
                    pass
            except (OSError, ValueError) as exc:
                logger.exception("Failed to update notification %s: %s", id, exc)
