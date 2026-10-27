"""/api/servers/tags のルーティング先勝ちマッチ回避テスト。"""

import pytest
from core.security import get_current_user
from httpx import ASGITransport, AsyncClient
from main import app
from models import User


@pytest.mark.anyio
async def test_servers_tags_endpoint_not_captured_by_server_id():
    """GET /api/servers/tags が /{server_id} に誤キャプチャされず、server_tags_router にルーティングされること"""
    admin_user = User(id="u-admin", username="admin", role="admin", is_active=True)
    app.dependency_overrides[get_current_user] = lambda: admin_user

    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            res = await client.get("/api/servers/tags")
            # 200 OK でタグのリスト (List[str]) が返る。
            # 以前は /{server_id} がキャプチャして 404 (i18n:api.servers.not_found) になっていた
            assert res.status_code == 200
            assert isinstance(res.json(), list)

            # 実在しないサーバー ID は通常通り /{server_id} にマッチして 404 になること
            res_srv = await client.get("/api/servers/non-existent-server-id-xyz")
            assert res_srv.status_code == 404
            assert res_srv.json().get("detail") == "i18n:api.servers.not_found"
    finally:
        app.dependency_overrides.pop(get_current_user, None)
