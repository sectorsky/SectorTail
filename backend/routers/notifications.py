"""
EN: Notification management router providing filtered notification queries and localized CSV export.
JA: フィルタリング対応の通知一覧取得および多言語CSVエクスポートを提供する通知管理ルーター。
"""

import csv
import io
from typing import Annotated, List, Optional

from core.dependencies import DbSession
from core.security import require_permission
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from models import Notification, User
from schemas import NotificationOut

# EN: Resolve localized strings for CSV headers from data/lang/*.json dictionaries.
# JA: data/lang/*.json 辞書からCSVヘッダーのローカライズ文言を解決する。
from services.i18n_helper import translate
from sqlalchemy import desc, or_, select

router = APIRouter()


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
    EN: Return paginated notifications excluding security events, with running import progress items.
    JA: セキュリティイベントを除外し、実行中インポート進捗項目を含めたページ分割通知一覧を返す。
    """
    stmt = select(Notification)
    if type:
        stmt = stmt.where(Notification.type == type)
    if status:
        stmt = stmt.where(Notification.status == status)
    if server_id:
        stmt = stmt.where(Notification.server_id == server_id)
    if keyword:
        stmt = stmt.where(or_(Notification.title.ilike(f"%{keyword}%"), Notification.message.ilike(f"%{keyword}%")))
    # EN: Security notifications (authentication/authorization) are restricted to audit logs.
    # JA: セキュリティ関連通知（認証・認可）は監査ログに集約し、通知センター一覧からは除外する。
    stmt = stmt.where(Notification.type != "security")

    stmt = stmt.order_by(desc(Notification.created_at)).limit(limit).offset(offset)
    result = await db.execute(stmt)
    notifs = list(result.scalars().all())

    # EN: Append synthetic notification entries for active import upload sessions.
    # JA: アップロード中および確定待ちのインポートセッションを進捗通知として合成追加する。
    if (not type or type == "import") and (not status or status == "running"):
        from models import ImportSession
        from services.import_session_service import compute_session_progress

        import_stmt = select(ImportSession).where(ImportSession.status.in_(["uploading", "commit_pending"]))
        if current_user.role != "admin":
            import_stmt = import_stmt.where(ImportSession.user_id == current_user.id)
        if server_id:
            import_stmt = import_stmt.where(ImportSession.server_id == server_id)
        import_res = await db.execute(import_stmt.order_by(desc(ImportSession.created_at)))

        for s in import_res.scalars().all():
            prog = await compute_session_progress(s)
            percent = prog.get("overall_percent", 0) if prog else 0
            # EN: Represent active import as import notification to present non-cancellable task progress.
            # JA: キャンセル不要な進捗表示専用タスクとして import 種別の合成通知を先頭へ挿入する。
            notifs.insert(
                0,
                Notification(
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
                ),
            )

    return notifs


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
    EN: Stream filtered notifications as a localized CSV file attachment.
    JA: フィルタリングされた通知レコードをローカライズ済み CSV 添付ファイルとしてストリーミング配信する。
    """
    stmt = select(Notification).order_by(desc(Notification.created_at))
    if type:
        stmt = stmt.where(Notification.type == type)
    if status:
        stmt = stmt.where(Notification.status == status)
    if server_id:
        stmt = stmt.where(Notification.server_id == server_id)
    if keyword:
        stmt = stmt.where(or_(Notification.title.ilike(f"%{keyword}%"), Notification.message.ilike(f"%{keyword}%")))
    # EN: Exclude security-related notifications from export stream.
    # JA: エクスポート対象からもセキュリティ関連通知を除外する。
    stmt = stmt.where(Notification.type != "security")

    result = await db.execute(stmt)
    notifications = result.scalars().all()

    output = io.StringIO()
    writer = csv.writer(output)
    # EN: Format localized column headers using resolved language preference.
    # JA: 解決された言語設定に基づいてローカライズされた列ヘッダーを出力する。
    lang_pref = (lang or getattr(current_user, "language_preference", "") or "").strip() or None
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
        writer.writerow([n.id, n.type, n.status, n.title, n.message, n.progress, n.created_at, n.completed_at])

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=notifications.csv"},
    )
