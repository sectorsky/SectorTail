# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests eliminating trailing-slash 307 redirects and verifying authentication i18n localization.
JA: 末尾スラッシュによる307リダイレクト排除および認証エラーi18nローカライズのテスト。
"""

import asyncio

import pytest

httpx = pytest.importorskip("httpx")
pytest.importorskip("fastapi")

from main import app  # noqa: E402


def _request(method: str, path: str):
    async def _call():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            return await client.request(method, path, follow_redirects=False)

    return asyncio.run(_call())


# [] スラッシュ有り/無しの双方で 307 リダイレクトが発生せず、
# 未認証リクエストが直接 401 を返すこと (主要ルートを網羅)。
@pytest.mark.parametrize(
    "path",
    [
        "/api/notifications",
        "/api/notifications/",
        "/api/servers",
        "/api/servers/",
        "/api/users",
        "/api/users/",
        "/api/roles",
        "/api/roles/",
        "/api/groups",
        "/api/groups/",
        "/api/delegation/rules",
        "/api/delegation/rules/",
        "/api/audit",
        "/api/audit/",
        "/api/settings",
        "/api/settings/",
        "/api/tasks",
        "/api/tasks/",
    ],
)
def test_no_trailing_slash_redirect(path):
    res = _request("GET", path)
    assert res.status_code != 307, f"{path} returned 307 redirect"
    assert res.status_code == 401


# [] トークン欠落時の 401 detail が i18n キー形式であること
# (FastAPI 既定の英語 "Not authenticated" を返さない)。
def test_unauthenticated_detail_is_i18n_key():
    res = _request("GET", "/api/servers")
    assert res.status_code == 401
    assert res.json()["detail"] == "i18n:auth.not_authenticated"


# [] POST も同様 (307 経由だとブラウザが Authorization ヘッダーを剥奪する)。
def test_create_server_post_no_redirect():
    for path in ("/api/servers", "/api/servers/"):
        res = _request("POST", path)
        assert res.status_code != 307, f"POST {path} returned 307 redirect"
        assert res.status_code == 401


# [] 通知 CSV ヘッダーの言語切替 (i18n_helper 経由の解決)。
def test_notification_csv_headers_i18n():
    from services.i18n_helper import translate

    assert translate("notifications.csv.id", "ja_JP") == "ID"
    assert translate("notifications.csv.type", "en_US") == "Type"
    assert translate("notifications.csv.status", "ja_JP") == "ステータス"
    assert translate("notifications.csv.progress", "en_US") == "Progress"
    assert translate("notifications.csv.completed_at", "ja_JP") == "完了日時"
