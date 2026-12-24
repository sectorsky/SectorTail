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
from collections.abc import Collection
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional

import database as _db_mod
from database import AsyncSessionLocal as _InitialAsyncSessionLocal
from models import MinecraftServer, Notification
from sqlalchemy import case, exists, func, literal, select, update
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

_TERMINAL_STATUSES = ("success", "failed", "cancelled")


@dataclass
class _DeferredNotification:
    """
    EN: Notification kept out of the database until its outcome shows whether it should be displayed.
    JA: 表示すべきかが結果で決まるまで、データベースに保存せず保持する通知。
    """

    fields: dict[str, Any]
    save_on_failure: bool


# EN: Jobs address notifications by ID, so hidden ones still need an entry that absorbs progress updates.
# JA: ジョブは通知を ID で参照するため、非表示の通知にも進捗更新を受け止める項目が必要となる。
_deferred: dict[str, _DeferredNotification] = {}


# EN: Key in the detail of a notification about a server group, listing all of its servers.
# JA: サーバーグループに関する通知の detail に入れる、グループの全サーバーを示すキー。
MEMBERS_KEY = "server_ids"


def _members_in(raw: Optional[str]) -> Optional[list[str]]:
    try:
        members = json.loads(raw or "{}").get(MEMBERS_KEY)
    except (AttributeError, ValueError):
        return None
    return members if isinstance(members, list) else None


def _keep_members(current_raw: Optional[str], replacement: str) -> str:
    """
    EN: Carry the servers of the group over to a replaced detail, since they decide who may see the notification.
    JA: detail を置き換えるときも、グループの全サーバーの情報を引き継ぐ。閲覧できる人を決める情報であるため。
    """
    members = _members_in(current_raw)
    return replacement if members is None else _merge_detail(replacement, {MEMBERS_KEY: members}, clear_sub=False)


def hides_partial_groups(allowed: Collection[str]) -> Any:
    """
    EN: Query condition that keeps out notifications about a server group with a server outside `allowed`.
    JA: `allowed` に含まれないサーバーがあるグループの通知を除外する、検索条件を返す。
    """
    detail = case((func.json_valid(Notification.detail) == 1, Notification.detail), else_="{}")
    mentioned = func.json_each(detail, f"$.{MEMBERS_KEY}").table_valued("value")
    outside = select(literal(1)).select_from(mentioned).where(mentioned.c.value.not_in(sorted(allowed)))
    return ~exists(outside.correlate(Notification))


def covers_group(notification: Notification, allowed: Optional[Collection[str]]) -> bool:
    """
    EN: Whether the notification is about a server group whose servers are all in `allowed`; None allows all.
    JA: 全サーバーが `allowed` に含まれるグループの通知かを返す。None はすべてを許可する。
    """
    members = _members_in(notification.detail)
    return members is not None and (allowed is None or set(members) <= set(allowed))


async def notified_members(db: AsyncSession, automation: Any) -> Optional[list[str]]:
    """
    EN: Servers that decide who hears about an automation of a server group; None for any other automation.
    JA: グループのオートメーションについて、知らせる相手を決めるサーバーを返す。それ以外では None を返す。
    """
    group_id = getattr(automation, "group_id", None)
    if not group_id:
        return None
    rows = await db.execute(select(MinecraftServer.id).where(MinecraftServer.group_id == group_id))
    return list(rows.scalars().all())


def _merge_detail(current_raw: Optional[str], changes: dict[str, Any], *, clear_sub: bool) -> str:
    """
    EN: Merge structured progress fields into a detail JSON string; None removes a key.
    JA: 構造化された進捗項目を detail JSON 文字列へマージする。None はキーの削除を表す。
    """
    try:
        current = json.loads(current_raw or "{}")
    except (TypeError, json.JSONDecodeError):
        current = {}
    if not isinstance(current, dict):
        current = {}
    if clear_sub:
        for key in ("sub_progress", "sub_label_key", "sub_label_params", "sub_eta_seconds"):
            current.pop(key, None)
    for key, value in changes.items():
        if value is None:
            current.pop(key, None)
        else:
            current[key] = value
    return json.dumps(current, ensure_ascii=False)


def _publish_upserted(notif: Notification) -> None:
    """
    EN: Announce a saved notification to realtime subscribers without failing the caller.
    JA: 保存済み通知をリアルタイム購読者へ配信する。失敗しても呼び出し元の処理は継続する。
    """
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
        visibility: str = "always",
        member_ids: Optional[Collection[str]] = None,
    ) -> Notification:
        """
        EN: Create a notification. With visibility "on_error" it is saved only once it fails; with "none", never.
            `member_ids` are the servers of the server group it is about; only people who see all of them get it.
        JA: 通知を作成する。visibility が "on_error" なら失敗確定時のみ保存し、"none" なら保存しない。
            `member_ids` には対象のサーバーグループの全サーバーを指定する。すべてを見られる人だけに届く。
        """
        if member_ids is not None:
            detail = _merge_detail(detail, {MEMBERS_KEY: sorted(member_ids)}, clear_sub=False)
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
            completed_at=datetime.now(timezone.utc) if status in _TERMINAL_STATUSES else None,
        )
        if visibility == "none" or (visibility == "on_error" and status != "failed"):
            if status not in _TERMINAL_STATUSES:
                fields = {col.key: getattr(notif, col.key) for col in Notification.__table__.columns}
                _deferred[notif.id] = _DeferredNotification(fields, save_on_failure=visibility == "on_error")
            return notif
        db.add(notif)
        await db.commit()
        await db.refresh(notif)
        _publish_upserted(notif)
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
            if status in _TERMINAL_STATUSES:
                values["completed_at"] = datetime.now(timezone.utc)
        if message is not None:
            values["message"] = message

        # EN: Merge structured progress into the existing detail JSON unless a full replacement is given.
        # JA: detail の全置換が指定されていない場合、構造化された進捗を既存 JSON へマージする。
        # EN: Zero ETA ("almost done") is meaningful, so only None counts as "not specified".
        # JA: 残り 0 秒（ほぼ完了）にも意味があるため、None のみを未指定とみなす。
        changes: dict[str, Any] = {}
        if sub_progress is not None:
            changes["sub_progress"] = max(0, min(100, int(sub_progress)))
        if sub_label_key is not None:
            changes["sub_label_key"] = sub_label_key
        if sub_label_params is not None:
            changes["sub_label_params"] = sub_label_params
        if sub_eta_seconds is not None:
            changes["sub_eta_seconds"] = max(0, int(sub_eta_seconds))
        if task_index is not None:
            changes["task_index"] = max(0, int(task_index))
        if task_total is not None:
            changes["task_total"] = max(0, int(task_total))
        changes.update(extra_detail or {})

        deferred = _deferred.get(id)
        if deferred is not None:
            if detail is not None:
                values["detail"] = _keep_members(deferred.fields["detail"], detail)
            elif changes or clear_sub:
                values["detail"] = _merge_detail(deferred.fields["detail"], changes, clear_sub=clear_sub)
            deferred.fields.update(values)
            if status in _TERMINAL_STATUSES:
                del _deferred[id]
                if status == "failed" and deferred.save_on_failure:
                    await NotificationService._save_deferred(db, deferred.fields)
            return

        if detail is not None or changes or clear_sub:
            current_raw = (await db.execute(select(Notification.detail).where(Notification.id == id))).scalar_one_or_none()
            values["detail"] = (
                _keep_members(current_raw, detail)
                if detail is not None
                else _merge_detail(current_raw, changes, clear_sub=clear_sub)
            )

        if values:
            try:
                result = await db.execute(update(Notification).where(Notification.id == id).values(**values))
                await db.commit()
                if not result.rowcount:
                    # EN: Late progress for a discarded or deleted notification must not make clients refetch.
                    # JA: 破棄・削除済みの通知への遅れた進捗更新で、クライアントに再取得させない。
                    return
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
                        throttle_key=f"notif:{id}" if values.get("status") not in _TERMINAL_STATUSES else None,
                        throttle_seconds=0.25 if values.get("status") not in _TERMINAL_STATUSES else 0.0,
                    )
                except Exception:  # noqa: BLE001
                    pass
            except (OSError, ValueError) as exc:
                logger.exception("Failed to update notification %s: %s", id, exc)

    @staticmethod
    async def _save_deferred(db: AsyncSession, fields: dict[str, Any]) -> None:
        """
        EN: Persist a deferred notification that turned out to be a failure and announce it to clients.
        JA: 失敗が確定した保留中の通知を保存し、クライアントへ配信する。
        """
        notif = Notification(**fields)
        db.add(notif)
        await db.commit()
        _publish_upserted(notif)
