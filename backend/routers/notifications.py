# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Notification management router providing filtered notification queries and localized CSV export.
JA: フィルタリング対応の通知一覧取得および多言語CSVエクスポートを提供する通知管理ルーター。
"""

import csv
import io
from typing import Annotated, List, Optional

from core.dependencies import DbSession
from core.security import require_permission
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from models import Notification, NotificationRead, User
from schemas import NotificationOut
from services import audit_service
from services import permission_service as perms
from services.audit_service import AuditAction

# EN: Resolve localized strings for CSV headers from data/lang/*.json dictionaries.
# JA: data/lang/*.json 辞書からCSVヘッダーのローカライズ文言を解決する。
from services.i18n_helper import resolve_i18n_text, translate
from services.notification_service import hides_partial_groups
from sqlalchemy import and_, desc, or_, select
from sqlalchemy import delete as sql_delete
from sqlalchemy.orm import defer

router = APIRouter()


async def _visible_notifications_stmt(db: DbSession, current_user: User):
    """
    EN: Build a Notification query scoped to servers accessible to the current user.
    JA: 現在ユーザーがアクセス可能なサーバーおよび非管理者向けグローバル通知に限定した Notification クエリを組み立てる。
    """
    stmt = select(Notification).where(Notification.type != "security")
    if getattr(current_user, "role", "user") == "admin":
        return stmt
    allowed = await perms.allowed_server_ids(db, current_user)
    global_cond = and_(
        Notification.server_id.is_(None),
        Notification.type != "system_update",
        *([] if allowed is None else [hides_partial_groups(allowed)]),
        or_(Notification.user_id.is_(None), Notification.user_id == current_user.id),
    )
    if allowed is None:
        return stmt.where(or_(Notification.server_id.is_not(None), global_cond))
    allowed_list = sorted(allowed)
    if allowed_list:
        return stmt.where(or_(Notification.server_id.in_(allowed_list), global_cond))
    return stmt.where(global_cond)


# EN: Route both trailing and non-trailing slash patterns to avoid FastAPI 307 redirects.
# JA: FastAPI の 307 リダイレクトを避けるため、末尾スラッシュの有無双方のパスを直接定義する。
@router.get("", response_model=List[NotificationOut])
@router.get("/", response_model=List[NotificationOut])
async def list_notifications(
    *,
    limit: Annotated[int, Query()] = 50,
    offset: Annotated[int, Query()] = 0,
    type: Optional[str] = None,
    status: Optional[str] = None,
    server_id: Optional[str] = None,
    keyword: Optional[str] = None,
    db: DbSession,
    # EN: Require menu.notifications.read permission for viewing the notification center.
    # JA: 通知センターの閲覧には menu.notifications.read 権限を要求する。
    current_user: Annotated[User, Depends(require_permission("menu.notifications.read"))],  # noqa: F821
):
    """
    EN: Return paginated notifications excluding security events, scoped to allowed servers with read receipts.
    JA: セキュリティイベント除外・サーバー権限スコープ適用済みのページ分割通知一覧を既読状態付きで返す。
    """
    stmt = await _visible_notifications_stmt(db, current_user)
    if type:
        stmt = stmt.where(Notification.type == type)
    if status:
        stmt = stmt.where(Notification.status == status)
    if server_id:
        stmt = stmt.where(Notification.server_id == server_id)
    if keyword:
        stmt = stmt.where(or_(Notification.title.ilike(f"%{keyword}%"), Notification.message.ilike(f"%{keyword}%")))

    stmt = stmt.order_by(desc(Notification.created_at)).limit(limit).offset(offset)
    result = await db.execute(stmt)
    notifs = list(result.scalars().all())

    read_ids: set[str] = set()
    notif_ids = [n.id for n in notifs]
    if notif_ids:
        read_res = await db.execute(
            select(NotificationRead.notification_id).where(
                NotificationRead.user_id == current_user.id,
                NotificationRead.notification_id.in_(notif_ids),
            )
        )
        read_ids = {str(rid) for rid in read_res.scalars().all()}

    items: List[NotificationOut] = [
        NotificationOut.model_validate(n).model_copy(update={"is_read": n.id in read_ids}) for n in notifs
    ]

    # EN: Append synthetic notification entries for active import upload sessions.
    # JA: アップロード中および確定待ちのインポートセッションを進捗通知として合成追加する。
    if (not type or type == "import") and (not status or status == "running"):
        from models import ImportSession
        from services.import_session_service import compute_session_progress

        import_stmt = (
            select(ImportSession)
            .options(defer(ImportSession.config_json))
            .where(ImportSession.status.in_(["uploading", "commit_pending"]))
        )
        if current_user.role != "admin":
            import_stmt = import_stmt.where(ImportSession.user_id == current_user.id)
        if server_id:
            import_stmt = import_stmt.where(ImportSession.server_id == server_id)
        import_res = await db.execute(import_stmt.order_by(desc(ImportSession.created_at)))

        for s in import_res.scalars().all():
            prog = await compute_session_progress(s)
            percent = prog.get("overall_percent", 0) if prog else 0
            items.insert(
                0,
                NotificationOut(
                    id=s.id,
                    user_id=s.user_id,
                    server_id=s.server_id,
                    type="import",
                    status="running",
                    title="i18n:tasks.import_label",
                    message="i18n:tasks.import_phase_uploading"
                    if s.status == "uploading"
                    else "i18n:import.commit_pending",
                    detail="{}",
                    group_id=s.id,
                    progress=percent,
                    created_at=s.created_at,
                    completed_at=None,
                    is_read=False,
                ),
            )

    return items


@router.post("/read-all")
async def mark_all_notifications_read(
    *,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("menu.notifications.read"))],  # noqa: F821
):
    """
    EN: Mark all visible notifications as read for the authenticated user idempotently.
    JA: ログイン中ユーザーが閲覧可能な未読通知をすべて既読化する（冪等）。
    """
    already_read_subq = select(NotificationRead.notification_id).where(NotificationRead.user_id == current_user.id)
    stmt = (await _visible_notifications_stmt(db, current_user)).where(~Notification.id.in_(already_read_subq))
    unread_ids = list((await db.execute(stmt.with_only_columns(Notification.id))).scalars().all())
    for nid in unread_ids:
        db.add(NotificationRead(notification_id=nid, user_id=current_user.id))
    if unread_ids:
        await db.commit()
        try:
            from services.event_bus import event_bus

            event_bus.publish_sync(
                "dashboard_alerts",
                "triage.updated",
                target_user_id=current_user.id,
                payload={"reason": "notifications_read_all", "marked": len(unread_ids)},
            )
        except Exception:  # noqa: BLE001
            pass
    return {"marked": len(unread_ids)}


@router.post("/{notification_id}/read")
async def mark_notification_read(
    *,
    notification_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("menu.notifications.read"))],  # noqa: F821
):
    """
    EN: Mark a single visible notification as read for the authenticated user idempotently.
    JA: 指定された閲覧可能通知をログイン中ユーザー向けに既読化する（冪等）。
    """
    stmt = (await _visible_notifications_stmt(db, current_user)).where(Notification.id == notification_id)
    notif = (await db.execute(stmt)).scalar_one_or_none()
    if notif is None:
        raise HTTPException(404, detail="i18n:notifications.not_found")
    existing = (
        await db.execute(
            select(NotificationRead).where(
                NotificationRead.notification_id == notification_id,
                NotificationRead.user_id == current_user.id,
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        db.add(NotificationRead(notification_id=notification_id, user_id=current_user.id))
        await db.commit()
        try:
            from services.event_bus import event_bus

            event_bus.publish_sync(
                "dashboard_alerts",
                "triage.updated",
                server_id=notif.server_id,
                target_user_id=current_user.id,
                payload={"reason": "notification_read", "id": notification_id},
            )
        except Exception:  # noqa: BLE001
            pass
    return {"id": notification_id, "is_read": True}


@router.delete("")
@router.delete("/")
async def clear_notifications(
    *,
    request: Request,
    type: Optional[str] = None,
    status: Optional[str] = None,
    server_id: Optional[str] = None,
    keyword: Optional[str] = None,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("menu.notifications.read"))],  # noqa: F821
):
    """
    EN: Bulk-delete finished non-security notifications permitted to the current user while protecting active tasks.
    JA: 実行中タスクおよびセキュリティ通知を保護しつつ、権限範囲内の終了済み通知を一括削除する。
    """
    if status in ("running", "cancelling"):
        raise HTTPException(409, detail="i18n:notifications.cannot_delete_active")

    stmt = (await _visible_notifications_stmt(db, current_user)).where(
        Notification.status.in_(["success", "failed", "cancelled"])
    )
    if getattr(current_user, "role", "user") != "admin":
        stmt = stmt.where(Notification.user_id == current_user.id)
    if type:
        stmt = stmt.where(Notification.type == type)
    if status:
        stmt = stmt.where(Notification.status == status)
    if server_id:
        stmt = stmt.where(Notification.server_id == server_id)
    if keyword:
        stmt = stmt.where(or_(Notification.title.ilike(f"%{keyword}%"), Notification.message.ilike(f"%{keyword}%")))

    ids = [str(nid) for nid in (await db.execute(stmt.with_only_columns(Notification.id))).scalars().all()]
    if ids:
        await db.execute(sql_delete(NotificationRead).where(NotificationRead.notification_id.in_(ids)))
        await db.execute(sql_delete(Notification).where(Notification.id.in_(ids)))
        audit_service.record(
            db,
            AuditAction.NOTIFICATION_CLEAR,
            actor=current_user,
            target="notifications",
            detail=f"deleted={len(ids)} type={type or ''} status={status or ''} server_id={server_id or ''}",
            request=request,
        )
        await db.commit()
        try:
            from services.event_bus import event_bus

            event_bus.publish_sync(
                "notifications",
                "notification.deleted",
                server_id=server_id or None,
                payload={"deleted_ids": ids},
            )
            event_bus.publish_sync(
                "dashboard_alerts",
                "triage.updated",
                server_id=server_id or None,
                payload={"reason": "notifications_cleared", "deleted": len(ids)},
            )
        except Exception:  # noqa: BLE001
            pass
    return {"deleted": len(ids)}


@router.delete("/{notification_id}")
async def delete_notification(
    *,
    notification_id: str,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("menu.notifications.read"))],  # noqa: F821
):
    """
    EN: Delete a single finished notification when owned by the user or invoked by an administrator.
    JA: 管理者または本人宛ての終了済み通知を個別削除し、実行中ジョブおよび権限外通知は保護する。
    """
    stmt = (await _visible_notifications_stmt(db, current_user)).where(Notification.id == notification_id)
    notif = (await db.execute(stmt)).scalar_one_or_none()
    if notif is None:
        raise HTTPException(404, detail="i18n:notifications.not_found")
    if getattr(current_user, "role", "user") != "admin" and notif.user_id != current_user.id:
        raise HTTPException(403, detail="i18n:notifications.delete_forbidden")
    if notif.status in ("running", "cancelling"):
        raise HTTPException(409, detail="i18n:notifications.cannot_delete_active")

    notif_server_id = notif.server_id
    notif_type = notif.type
    notif_status = notif.status
    await db.execute(sql_delete(NotificationRead).where(NotificationRead.notification_id == notification_id))
    await db.execute(sql_delete(Notification).where(Notification.id == notification_id))
    audit_service.record(
        db,
        AuditAction.NOTIFICATION_DELETE,
        actor=current_user,
        target=notification_id,
        detail=f"type={notif_type} status={notif_status}",
        request=request,
        server_id=notif_server_id,
    )
    await db.commit()
    try:
        from services.event_bus import event_bus

        event_bus.publish_sync(
            "notifications",
            "notification.deleted",
            server_id=notif_server_id,
            target_user_id=notif.user_id,
            payload={"id": notification_id},
        )
        event_bus.publish_sync(
            "dashboard_alerts",
            "triage.updated",
            server_id=notif_server_id,
            target_user_id=notif.user_id,
            payload={"reason": "notification_deleted", "id": notification_id},
        )
    except Exception:  # noqa: BLE001
        pass
    return {"id": notification_id, "deleted": True}


@router.get("/export")
async def export_notifications(
    *,
    # EN: Language code for localized CSV headers; falls back to user preference or system default.
    # JA: CSVヘッダーの言語コード（未指定時はユーザー言語設定またはシステム既定値にフォールバック）。
    lang: Annotated[Optional[str], Query()] = None,
    type: Optional[str] = None,
    status: Optional[str] = None,
    server_id: Optional[str] = None,
    keyword: Optional[str] = None,
    db: DbSession,
    # EN: Require menu.notifications.read permission for exporting notifications.
    # JA: 通知エクスポートには menu.notifications.read 権限を要求する。
    current_user: Annotated[User, Depends(require_permission("menu.notifications.read"))],  # noqa: F821
):
    """
    EN: Stream filtered visible notifications as a localized CSV file attachment.
    JA: 権限スコープでフィルタリングされた通知レコードをローカライズ済み CSV 添付ファイルとして配信する。
    """
    stmt = (await _visible_notifications_stmt(db, current_user)).order_by(desc(Notification.created_at))
    if type:
        stmt = stmt.where(Notification.type == type)
    if status:
        stmt = stmt.where(Notification.status == status)
    if server_id:
        stmt = stmt.where(Notification.server_id == server_id)
    if keyword:
        stmt = stmt.where(or_(Notification.title.ilike(f"%{keyword}%"), Notification.message.ilike(f"%{keyword}%")))

    result = await db.execute(stmt)
    notifications = result.scalars().all()

    output = io.StringIO()
    output.write("\ufeff")
    writer = csv.writer(output)
    # EN: Format localized column headers using resolved language preference.
    # JA: 解決された言語設定に基づいてローカライズされた列ヘッダーを出力する。
    lang_pref = (lang or getattr(current_user, "language_preference", "") or "").strip() or None

    def _safe_csv_cell(val: object) -> object:
        if val is None:
            return ""
        text = str(val) if not isinstance(val, str) else val
        if text.startswith(("=", "+", "-", "@", "\t", "\r")):
            return f"'{text}"
        return val

    def _loc_enum(prefix: str, val: Optional[str]) -> str:
        if not val:
            return ""
        key = f"{prefix}_{val}"
        resolved = translate(key, lang_pref)
        return resolved if resolved != key else val

    writer.writerow(
        [
            translate("notifications.csv.id", lang_pref),
            translate("notifications.csv.type", lang_pref),
            translate("notifications.csv.status", lang_pref),
            translate("notifications.csv.title", lang_pref),
            translate("notifications.csv.message", lang_pref),
            translate("notifications.csv.progress", lang_pref),
            translate("notifications.csv.created_at", lang_pref),
            translate("notifications.csv.completed_at", lang_pref),
        ]
    )
    for n in notifications:
        writer.writerow(
            [
                _safe_csv_cell(n.id),
                _safe_csv_cell(_loc_enum("notifications.type", n.type)),
                _safe_csv_cell(_loc_enum("notifications.status", n.status)),
                _safe_csv_cell(resolve_i18n_text(n.title, lang_pref)),
                _safe_csv_cell(resolve_i18n_text(n.message, lang_pref)),
                _safe_csv_cell(n.progress),
                _safe_csv_cell(n.created_at),
                _safe_csv_cell(n.completed_at),
            ]
        )

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=notifications.csv"},
    )
