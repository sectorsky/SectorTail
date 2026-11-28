# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Server scope helper router — auxiliary API for server-level access control.
JA: サーバースコープ補助ルーター — サーバー単位アクセス制御の補助API。

    GET /api/server-scope/my   Returns accessible server IDs for the current user.
                               ({"allow_all": true, "allowed": null} = all servers allowed)

Server-level scope configuration endpoints are located according to REST standards:
    GET/PUT /api/roles/{role_id}/server-scope   (Role-level scope)

All errors and responses support internationalization (i18n keys) handled
by frontend extractErrorMessage.
"""

from core.dependencies import CurrentUser, DbSession
from fastapi import APIRouter
from services import permission_service as perms

router = APIRouter()


@router.get("/my")
async def get_my_server_scope(
    *,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Evaluate and return accessible server IDs for the authenticated user.
    JA: ログイン中ユーザーのサーバースコープ評価結果を返す。

    Returns allow_all=True if user has unrestricted access (admin or allow_all role).
    Otherwise returns an array of explicitly permitted server IDs.
    """
    allowed = await perms.allowed_server_ids(db, current_user)
    return {
        "allow_all": allowed is None,
        "allowed": None if allowed is None else sorted(allowed),
    }
