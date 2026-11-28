# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Routing disambiguation tests ensuring static tags route is not captured by server ID path parameter.
JA: 静的タグエンドポイントがサーバーIDパスパラメータに誤捕捉されないことを保証するルーティングテスト。
"""

import pytest
from core.security import get_current_user
from database import init_db
from httpx import ASGITransport, AsyncClient
from main import app
from models import User


@pytest.mark.anyio
async def test_servers_tags_endpoint_not_captured_by_server_id():
    """
    EN: Verify GET /api/servers/tags resolves to tags handler rather than server_id route.
    JA: GET /api/servers/tagsがサーバーIDハンドラに誤捕捉されずタグハンドラへ解決されることを検証する。
    """
    await init_db()
    admin_user = User(id="u-admin", username="admin", role="admin", is_active=True)
    app.dependency_overrides[get_current_user] = lambda: admin_user

    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            res = await client.get("/api/servers/tags")
            # 200 OK でタグのリスト (List[str]) が返る。
            # 従来仕様では /{server_id} がキャプチャして 404 (i18n:api.servers.not_found) になっていた
            assert res.status_code == 200
            assert isinstance(res.json(), list)

            # 実在しないサーバー ID は通常通り /{server_id} にマッチして 404 になること
            res_srv = await client.get("/api/servers/non-existent-server-id-xyz")
            assert res_srv.status_code == 404
            assert res_srv.json().get("detail") == "i18n:api.servers.not_found"
    finally:
        app.dependency_overrides.pop(get_current_user, None)
