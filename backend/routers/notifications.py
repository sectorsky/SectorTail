import csv
import io
from typing import Annotated, List, Optional

from core.dependencies import DbSession
from core.security import require_permission
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from models import Notification, User
from schemas import NotificationOut

# [F-204] CSV ヘッダーの i18n 化 (バックエンド内で最終文字列が必要なため
# services.i18n_helper 経由で data/lang/*.json から文言を解決する)。
from services.i18n_helper import translate
from sqlalchemy import desc, or_, select

router = APIRouter()


# [F-101] スラッシュ有り/無しの両方で直接マッチさせ、FastAPI の 307 リダイレクト (redirect_slashes) を根絶する。
@router.get("", response_model=List[NotificationOut])
@router.get("/", response_model=List[NotificationOut])
async def list_notifications(
    *, limit: Annotated[int, Query()] = 50,
    offset: Annotated[int, Query()] = 0,
    type: Optional[str] = None,
    status: Optional[str] = None,
    server_id: Optional[str] = None,
    keyword: Optional[str] = None,
    db: DbSession,
    # [今回改修] 通知センターの閲覧は menu.notifications.read を要求。
    current_user: Annotated[User, Depends(require_permission("menu.notifications.read"))],  # noqa: F821
):
    stmt = select(Notification)
    if type:
        stmt = stmt.where(Notification.type == type)
    if status:
        stmt = stmt.where(Notification.status == status)
    if server_id:
        stmt = stmt.where(Notification.server_id == server_id)
    if keyword:
        stmt = stmt.where(or_(Notification.title.ilike(f"%{keyword}%"), Notification.message.ilike(f"%{keyword}%")))
    # [今回改修] セキュリティ関連通知 (権限 / 認証 / 再認証 / セッション等) は
    # 通知センターへ表示せず、監査ログへの記録のみとする (9.1 / 9.2)。
    # サーバー関連通知 (起動 / 停止 / 再起動 / 強制停止 / 削除 / 新規構築 /
    # バックアップ / リストア / ファイルアップロード等) は従来通り表示する (10)。
    stmt = stmt.where(Notification.type != "security")

    stmt = stmt.order_by(desc(Notification.created_at)).limit(limit).offset(offset)
    result = await db.execute(stmt)
    notifs = list(result.scalars().all())

    # ── インポートアップロード中セッションのモック追加 ──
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
            # [今回追加] UI 上で「キャンセル」ボタンは backup/restore にしか出ないため、
            # type="import" としてモックを返せば、安全に進捗だけを表示させられる (Issue 2)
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
async def export_notifications(*, 
    # [F-204] CSV ヘッダーの言語指定 (?lang=en_US 等)。未指定時はユーザーの
    # language_preference、それも無ければ既定 (ja_JP) で解決する。
    lang: Annotated[Optional[str], Query()] = None,
    type: Optional[str] = None,
    status: Optional[str] = None,
    server_id: Optional[str] = None,
    keyword: Optional[str] = None,
    db: DbSession,
    # [今回改修] CSV エクスポートも同じく menu.notifications.read を要求。
    current_user: Annotated[User, Depends(require_permission("menu.notifications.read"))],  # noqa: F821
):
    stmt = select(Notification).order_by(desc(Notification.created_at))
    if type:
        stmt = stmt.where(Notification.type == type)
    if status:
        stmt = stmt.where(Notification.status == status)
    if server_id:
        stmt = stmt.where(Notification.server_id == server_id)
    if keyword:
        stmt = stmt.where(or_(Notification.title.ilike(f"%{keyword}%"), Notification.message.ilike(f"%{keyword}%")))
    # [今回改修] エクスポートでも一覧と同様に security 系通知を除外する (9.1)。
    stmt = stmt.where(Notification.type != "security")

    result = await db.execute(stmt)
    notifications = result.scalars().all()

    output = io.StringIO()
    writer = csv.writer(output)
    # [F-204] CSV ヘッダーの英語ハードコードを廃止し i18n 化する。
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
