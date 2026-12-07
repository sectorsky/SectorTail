# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Unit tests for public read-only community endpoints (/api/community/support and /api/community/contributors).
JA: 外出し JSON から寄付・支援情報および貢献者一覧を配信する公開コミュニティ API の単体テスト。
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from main import app
from routers import community as community_router


@pytest.mark.asyncio
async def test_community_support_and_contributors_default_files():
    """
    EN: Verify shipped data/support.json and data/contributors.json load cleanly via public endpoints.
    JA: リポジトリ標準の data/support.json と data/contributors.json が公開 API から正常取得できることを検証する。
    """
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        sup_res = await client.get("/api/community/support")
        assert sup_res.status_code == 200
        sup_data = sup_res.json()
        assert sup_data["channels"]
        assert any(ch["url"] == "https://github.com/sponsors/sectorsky" for ch in sup_data["channels"])

        con_res = await client.get("/api/community/contributors")
        assert con_res.status_code == 200
        con_data = con_res.json()
        assert isinstance(con_data["contributors"], list)
        assert con_data["privacy_note"]["ja"]
        assert con_data["privacy_note"]["en"]


@pytest.mark.asyncio
async def test_community_live_reload_and_url_sanitization(tmp_path: Path, monkeypatch):
    """
    EN: Verify editing external JSON files reflects immediately and unsafe URLs/avatars are stripped cleanly.
    JA: 外出し JSON の変更が即時反映され、危険な URL やパストラバーサル指定のアバターが安全に除去されることを検証する。
    """
    monkeypatch.setattr(community_router, "_DATA_DIR", tmp_path)
    community_router._cache.clear()

    (tmp_path / "support.json").write_text(
        json.dumps(
            {
                "title": {"en": "Support", "ja": "支援"},
                "channels": [
                    {
                        "id": "valid",
                        "name": {"en": "GitHub Sponsors", "ja": "GitHub Sponsors"},
                        "url": "https://github.com/sponsors/sectorsky",
                        "primary": True,
                    },
                    {
                        "id": "evil",
                        "name": "Evil",
                        "url": "javascript:alert(1)",
                    },
                ],
                "usage_items": [{"en": "CI runners", "ja": "CI 環境"}],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    (tmp_path / "contributors.json").write_text(
        json.dumps(
            {
                "title": {"en": "Contributors", "ja": "貢献者"},
                "contributors": [
                    {
                        "name": "Alice",
                        "avatar": "https://github.com/alice.png",
                        "url": "https://github.com/alice",
                        "categories": ["sponsor", "issue"],
                        "note": {"en": "Great bug report", "ja": "不具合報告"},
                    },
                    {
                        "name": "BobNoAvatar",
                        "avatar": "/images/../secret.png",
                        "url": "javascript:alert(2)",
                        "categories": ["both"],
                    },
                    {
                        "name": "LocalAvatarUser",
                        "avatar": "/images/icon-pwa.svg",
                        "categories": ["issue"],
                    },
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        sup_res = await client.get("/api/community/support")
        assert sup_res.status_code == 200
        channels = sup_res.json()["channels"]
        assert len(channels) == 1
        assert channels[0]["id"] == "valid"

        con_res = await client.get("/api/community/contributors")
        assert con_res.status_code == 200
        entries = con_res.json()["contributors"]
        assert len(entries) == 3
        assert entries[0]["avatar"] == "https://github.com/alice.png"
        assert entries[0]["url"] == "https://github.com/alice"
        assert entries[0]["categories"] == ["sponsor", "issue"]
        assert entries[1]["avatar"] == ""
        assert entries[1]["url"] == ""
        assert entries[1]["categories"] == ["sponsor", "issue"]
        assert entries[2]["avatar"] == "/images/icon-pwa.svg"

        # EN: Corrupt JSON returns a localized 500 error cleanly.
        # JA: 破損した JSON は i18n キー付きの 500 エラーを返す。
        (tmp_path / "contributors.json").write_text("{ broken json", encoding="utf-8")
        community_router._cache.clear()
        corrupt_res = await client.get("/api/community/contributors")
        assert corrupt_res.status_code == 500
        assert corrupt_res.json()["detail"] == "i18n:community.data_corrupt"
