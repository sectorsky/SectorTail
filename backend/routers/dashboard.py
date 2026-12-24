# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Customizable operational dashboard router providing per-user layout persistence and aggregated overviews.
JA: ユーザー別ウィジェット配置の永続化および権限に応じた集約概要データを提供するダッシュボードルーター。
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Optional

from core.dependencies import CurrentUser, DbSession
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from models import User
from schemas import DashboardLayoutOut, DashboardLayoutUpdateRequest
from services import permission_service as perms
from services.dashboard_layout_service import (
    get_catalog_items,
    get_preset_ids,
    get_user_dashboard_layout,
    save_user_dashboard_layout,
)
from services.dashboard_overview_service import build_dashboard_overview

router = APIRouter()


async def _require_dashboard_read(db: DbSession, current_user: CurrentUser) -> User:
    """
    EN: Verify menu.dashboard.read permission using the request-scoped database session.
    JA: リクエストに紐付いた DB セッションを利用して menu.dashboard.read 権限を検証する。
    """
    if getattr(current_user, "role", "user") == "admin":
        return current_user
    if not await perms.user_has_permission(db, current_user, "menu.dashboard.read"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="i18n:auth.permission_required?key=menu.dashboard.read",
        )
    return current_user


def _layout_response(items: list[dict]) -> DashboardLayoutOut:
    return DashboardLayoutOut(
        items=items,
        catalog=get_catalog_items(),
        presets=get_preset_ids(),
    )


@router.get("/layout", response_model=DashboardLayoutOut)
async def get_dashboard_layout(
    response: Response,
    current_user: Annotated[User, Depends(_require_dashboard_read)],
):
    """
    EN: Return the authenticated user's dashboard widget layout, catalog, and presets.
    JA: ログイン中ユーザーのダッシュボードウィジェット配置、カタログ、およびプリセット一覧を返す。
    """
    response.headers["Cache-Control"] = "no-store"
    return _layout_response(get_user_dashboard_layout(current_user))


@router.put("/layout", response_model=DashboardLayoutOut)
async def update_dashboard_layout(
    payload: DashboardLayoutUpdateRequest,
    response: Response,
    db: DbSession,
    current_user: Annotated[User, Depends(_require_dashboard_read)],
):
    """
    EN: Persist a customized widget layout or apply a built-in preset for the current user.
    JA: ログイン中ユーザーのカスタムウィジェット配置またはプリセット選択結果を保存する。
    """
    response.headers["Cache-Control"] = "no-store"
    saved = await save_user_dashboard_layout(
        db,
        current_user,
        items=payload.items,
        preset=payload.preset,
    )
    return _layout_response(saved)


@router.get("/overview")
async def get_dashboard_overview(
    request: Request,
    response: Response,
    db: DbSession,
    current_user: Annotated[User, Depends(_require_dashboard_read)],
    widgets: Optional[str] = Query(
        default=None,
        description="Comma-separated widget identifiers to collect",
    ),
    digest_since: Annotated[
        Optional[datetime], Query(description="Start of the period covered by the away_digest widget")
    ] = None,
):
    """
    EN: Collect and return permission-filtered dashboard data strictly for requested active widgets.
    JA: リクエスト指定（省略時は保存済み有効ウィジェット）かつ許可範囲のみに絞って集約データを返す。
    """
    response.headers["Cache-Control"] = "no-store"
    requested_set: Optional[set[str]] = None
    if widgets is not None:
        parsed = {part.strip() for part in widgets.split(",") if part.strip()}
        requested_set = parsed
    return await build_dashboard_overview(db, current_user, request, requested_set, digest_since)
