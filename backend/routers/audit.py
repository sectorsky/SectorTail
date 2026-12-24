# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Administrative audit log querying router.
JA: 管理者向け監査ログ照会ルーター。

Provides REST endpoints for querying system audit trail records with filtering
by action, actor, or target keywords, and retrieving distinct audit action categories.
"""

import csv
import io
import json
from datetime import datetime, timedelta, timezone
from typing import Annotated, Any, Literal, Optional

from core.dependencies import DbSession
from core.security import require_permission
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import StreamingResponse
from models import AuditLog, User
from sqlalchemy import func, or_, select

router = APIRouter()


def _parse_audit_dt(raw: str, *, end_of_day: bool = False) -> tuple[datetime, bool]:
    """
    EN: Parse a YYYY-MM-DD date or ISO-8601 datetime string into UTC, indicating exclusive upper-bound for date-only filters.
    JA: YYYY-MM-DD 日付または ISO-8601 日時文字列を UTC に変換し、日付のみ指定時は翌日未満の排他上限フラグを返す。
    """
    cleaned = raw.strip()
    if len(cleaned) == 10:
        try:
            dt = datetime.strptime(cleaned, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        except ValueError:
            raise HTTPException(400, detail="i18n:api.audit.invalid_date_range") from None
        if end_of_day:
            return dt + timedelta(days=1), True
        return dt, False
    try:
        dt = datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
    except ValueError:
        raise HTTPException(400, detail="i18n:api.audit.invalid_date_range") from None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt, False


def _apply_audit_filters(
    stmt: Any,
    *,
    action: Optional[str] = None,
    keyword: Optional[str] = None,
    actor: Optional[str] = None,
    ip: Optional[str] = None,
    detail_q: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
) -> Any:
    """
    EN: Apply shared multi-axis audit filtering predicates to list, count, and export SQL queries.
    JA: 一覧・件数カウント・エクスポートの各 SQL クエリへ共通の多軸監査フィルタ条件を適用する。
    """
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if actor and actor.strip():
        stmt = stmt.where(User.username.ilike(f"%{actor.strip()}%"))
    if ip and ip.strip():
        stmt = stmt.where(AuditLog.ip_address.ilike(f"%{ip.strip()}%"))
    if detail_q and detail_q.strip():
        stmt = stmt.where(AuditLog.detail.ilike(f"%{detail_q.strip()}%"))
    if date_from and date_from.strip():
        start_dt, _ = _parse_audit_dt(date_from, end_of_day=False)
        stmt = stmt.where(AuditLog.timestamp >= start_dt)
    if date_to and date_to.strip():
        end_dt, exclusive = _parse_audit_dt(date_to, end_of_day=True)
        if exclusive:
            stmt = stmt.where(AuditLog.timestamp < end_dt)
        else:
            stmt = stmt.where(AuditLog.timestamp <= end_dt)
    if keyword and keyword.strip():
        like = f"%{keyword.strip()}%"
        stmt = stmt.where(
            or_(
                AuditLog.target.ilike(like),
                AuditLog.action.ilike(like),
                User.username.ilike(like),
                AuditLog.ip_address.ilike(like),
                AuditLog.detail.ilike(like),
            )
        )
    return stmt


def _actor_from_detail(detail: Optional[str]) -> str:
    """
    EN: Name recorded inside the details, for events that are not tied to a user row.
    JA: ユーザーの行と結び付いていない記録について、詳細に残された名前を返す。
    """
    try:
        parsed = json.loads(detail or "")
    except ValueError:
        return ""
    actor = parsed.get("actor") if isinstance(parsed, dict) else None
    return actor if isinstance(actor, str) else ""


def _serialize_audit_row(log: AuditLog, username: Optional[str]) -> dict[str, Any]:
    """
    EN: Serialize one audit log row. SQLite drops the time zone, so it is restored for the reader's clock to be right.
    JA: 監査ログの 1 行を変換する。SQLite ではタイムゾーンが失われるため、表示時刻がずれないように UTC を補う。
    """
    timestamp = log.timestamp
    if timestamp is not None and timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)
    return {
        "id": log.id,
        "user_id": log.user_id,
        "actor_name": username or _actor_from_detail(log.detail),
        "action": log.action,
        "target": log.target,
        "detail": log.detail,
        "ip_address": log.ip_address,
        "timestamp": timestamp,
        "server_id": log.server_id,
    }


def _csv_safe(value: Any) -> str:
    """
    EN: Neutralize spreadsheet formula injection characters before writing CSV cells.
    JA: CSV セル出力前にスプレッドシート数式インジェクション文字を無害化する。
    """
    text = "" if value is None else str(value)
    stripped = text.lstrip(" ")
    if text and (text[0] in ("=", "+", "-", "@", "\t", "\r") or stripped[:1] in ("=", "+", "-", "@")):
        return f"'{text}"
    return text


@router.get("/actions")
async def list_audit_actions(
    *,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("menu.audit.read"))],
):
    """
    EN: Return distinct recorded audit action names, with an empty entry for 'all'.
    JA: 記録済みのユニークな監査アクション名一覧を返す（'すべて' 用の空文字を含む）。
    """
    result = await db.execute(select(AuditLog.action).distinct().limit(500))
    actions = sorted({row[0] for row in result.all() if row[0]})
    return ["", *actions]


# EN: Support routes with or without trailing slash to avoid HTTP 307 redirects.
# JA: HTTP 307リダイレクトを防止するため末尾スラッシュの有無に関わらずルーティングする。
@router.get("")
@router.get("/")
async def list_audit_logs(
    *,
    response: Response,
    limit: Annotated[int, Query(ge=1, le=1000)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
    action: Optional[str] = None,
    keyword: Optional[str] = None,
    actor: Optional[str] = None,
    ip: Optional[str] = None,
    detail_q: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("menu.audit.read"))],
):
    """
    EN: List audit log entries with pagination metadata and multi-axis filtering.
    JA: ページング用総件数ヘッダおよび多軸フィルタに対応した監査ログ一覧を取得する。
    """
    filter_kwargs = {
        "action": action,
        "keyword": keyword,
        "actor": actor,
        "ip": ip,
        "detail_q": detail_q,
        "date_from": date_from,
        "date_to": date_to,
    }
    count_stmt = _apply_audit_filters(
        select(func.count(AuditLog.id)).select_from(AuditLog).outerjoin(User, User.id == AuditLog.user_id),
        **filter_kwargs,
    )
    total = int((await db.scalar(count_stmt)) or 0)
    response.headers["X-Total-Count"] = str(total)
    response.headers["Cache-Control"] = "no-store"

    data_stmt = (
        _apply_audit_filters(
            select(AuditLog, User.username).outerjoin(User, User.id == AuditLog.user_id),
            **filter_kwargs,
        )
        .order_by(AuditLog.timestamp.desc(), AuditLog.id.desc())
        .offset(offset)
        .limit(limit)
    )
    rows = (await db.execute(data_stmt)).all()
    return [_serialize_audit_row(log, username) for log, username in rows]


@router.get("/export")
async def export_audit_logs(
    *,
    format: Annotated[Literal["csv", "json"], Query()] = "csv",
    limit: Annotated[int, Query(ge=1, le=10000)] = 5000,
    action: Optional[str] = None,
    keyword: Optional[str] = None,
    actor: Optional[str] = None,
    ip: Optional[str] = None,
    detail_q: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("menu.audit.read"))],
):
    """
    EN: Export filtered audit log entries as a formula-safe UTF-8 CSV (with BOM) or JSON attachment.
    JA: フィルタ適用済みの監査ログを数式対策済み UTF-8 CSV（BOM 付き）または JSON としてエクスポートする。
    """
    stmt = (
        _apply_audit_filters(
            select(AuditLog, User.username).outerjoin(User, User.id == AuditLog.user_id),
            action=action,
            keyword=keyword,
            actor=actor,
            ip=ip,
            detail_q=detail_q,
            date_from=date_from,
            date_to=date_to,
        )
        .order_by(AuditLog.timestamp.desc(), AuditLog.id.desc())
        .limit(limit)
    )
    rows = (await db.execute(stmt)).all()
    records = [_serialize_audit_row(log, username) for log, username in rows]
    ts_label = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    if format == "json":
        payload_bytes = json.dumps(
            [
                {
                    **item,
                    "timestamp": item["timestamp"].isoformat() if isinstance(item["timestamp"], datetime) else str(item["timestamp"] or ""),
                }
                for item in records
            ],
            ensure_ascii=False,
            indent=2,
        ).encode("utf-8")
        return StreamingResponse(
            io.BytesIO(payload_bytes),
            media_type="application/json; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="audit_logs_{ts_label}.json"',
                "Cache-Control": "no-store",
            },
        )

    buf = io.StringIO()
    buf.write("\ufeff")
    writer = csv.writer(buf)
    writer.writerow(["id", "timestamp", "actor_name", "user_id", "action", "target", "server_id", "ip_address", "detail"])
    for item in records:
        ts_val = item["timestamp"].isoformat() if isinstance(item["timestamp"], datetime) else str(item["timestamp"] or "")
        writer.writerow(
            [
                _csv_safe(item["id"]),
                _csv_safe(ts_val),
                _csv_safe(item["actor_name"]),
                _csv_safe(item["user_id"]),
                _csv_safe(item["action"]),
                _csv_safe(item["target"]),
                _csv_safe(item["server_id"]),
                _csv_safe(item["ip_address"]),
                _csv_safe(item["detail"]),
            ]
        )
    return StreamingResponse(
        io.BytesIO(buf.getvalue().encode("utf-8")),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="audit_logs_{ts_label}.csv"',
            "Cache-Control": "no-store",
        },
    )
