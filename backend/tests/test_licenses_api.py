# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Regression tests for software license distribution and detail API endpoints.
JA: ソフトウェアライセンス配信および詳細取得APIエンドポイントの回帰テスト。
"""

import asyncio
import json
from pathlib import Path
from urllib.parse import quote

import pytest

httpx = pytest.importorskip("httpx")
pytest.importorskip("fastapi")

from main import app  # noqa: E402

_APP_INFO_SSOT = json.loads(
    (Path(__file__).resolve().parents[2] / "data" / "app-info.json").read_text(encoding="utf-8-sig")
)


def _get(path: str):
    async def _call():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            return await client.get(path, follow_redirects=False)

    return asyncio.run(_call())


def test_summary_shape_and_etag():
    """
    EN: Verify summary endpoint payload structure, required keys, and ETag header.
    JA: サマリーエンドポイントのペイロード構造、必須キー、およびETagヘッダーを検証する。
    """
    res = _get("/api/licenses/summary")
    assert res.status_code == 200
    body = res.json()
    assert body["app"]["name"] == _APP_INFO_SSOT["name"]
    assert body["app"]["version"] == _APP_INFO_SSOT["version"]
    assert body["app"]["logo"] == _APP_INFO_SSOT["logo"]
    assert body["app"]["copyright"]["holder"] == _APP_INFO_SSOT["copyright"]["holder"]
    assert body["app"]["copyright"]["year"] == _APP_INFO_SSOT["copyright"]["year"]
    assert body["app"]["license"]["spdx"] == _APP_INFO_SSOT["license"]["spdx"]
    assert isinstance(body["generated"]["node"], int)
    assert isinstance(body["generated"]["python"], int)
    assert isinstance(body["node"], list)
    assert isinstance(body["python"], list)
    # [] 後方互換を保った etag 追加 (既存キーの削除・リネームなし)。
    assert isinstance(body["etag"], str) and body["etag"]
    # [] キャッシュ滞留防止ヘッダ。
    assert res.headers.get("cache-control") == "no-store"


def test_summary_prioritizes_direct_node_dependencies():
    """
    EN: Verify direct frontend runtime packages appear within the initial 50 summary entries for immediate visibility.
    JA: フロントエンドの主要直接依存パッケージがサマリー先頭50件以内に優先配置されることを検証する。
    """
    res = _get("/api/licenses/summary")
    assert res.status_code == 200
    top50_ids = [str(item.get("id", "")) for item in res.json()["node"][:50]]
    assert any(pkg_id.startswith("next@") for pkg_id in top50_ids)
    assert any(pkg_id.startswith("react@") for pkg_id in top50_ids)
    assert any(pkg_id.startswith("axios@") for pkg_id in top50_ids)


def test_summary_rows_exclude_license_text():
    """
    EN: Verify that summary rows exclude verbose license texts to optimize payload size.
    JA: ペイロード軽量化のためサマリー行に長文ライセンス本文が含まれないことを検証する。
    """
    res = _get("/api/licenses/summary")
    assert res.status_code == 200
    body = res.json()
    for row in body["node"] + body["python"]:
        lowered = {str(k).lower() for k in row.keys()}
        assert "licensetext" not in lowered
        assert "noticetext" not in lowered
        for bundled in row.get("bundledLicenses") or []:
            if isinstance(bundled, dict):
                assert "licensetext" not in {str(k).lower() for k in bundled.keys()}


def test_node_detail_returns_license_text():
    """
    EN: Verify that package detail endpoint returns complete license text for known package.
    JA: 既知のパッケージに対して詳細エンドポイントが完全なライセンス本文を返すことを検証する。
    """
    summary = _get("/api/licenses/summary").json()
    assert summary["node"], "node-licenses.json にパッケージが 1 件もありません"
    known_id = summary["node"][0]["id"]
    res = _get(f"/api/licenses/node/detail?id={quote(known_id, safe='')}")
    assert res.status_code == 200
    body = res.json()
    assert body["id"] == known_id
    # 生成パイプライン上 licenseText 欠落パッケージもありうるため、
    # キーの存在 (あるいは欠落フラグ) のいずれかで構造を保証する。
    assert "licenseText" in body or body.get("licenseTextMissing") is True


def test_node_detail_unknown_id_returns_404():
    """
    EN: Verify that requesting non-existent Node package detail returns 404.
    JA: 存在しないNodeパッケージ詳細の要求に対して404が返ることを検証する。
    """
    res = _get("/api/licenses/node/detail?id=__definitely_not_a_package__@0.0.0")
    assert res.status_code == 404
    assert res.json()["detail"] == "licenses:api.package_not_found"


def test_python_detail_unknown_id_returns_404():
    """
    EN: Verify that requesting non-existent Python package detail returns 404.
    JA: 存在しないPythonパッケージ詳細の要求に対して404が返ることを検証する。
    """
    res = _get("/api/licenses/python/detail?id=__definitely_not_a_package__@0.0.0")
    assert res.status_code == 404
    assert res.json()["detail"] == "licenses:api.package_not_found"


def test_meta_returns_etag_only():
    """
    EN: Verify that meta endpoint returns only ETag and matches summary ETag.
    JA: メタエンドポイントがETagのみを返しサマリーのETagと一致することを検証する。
    """
    res = _get("/api/licenses/meta")
    assert res.status_code == 200
    body = res.json()
    assert set(body.keys()) == {"etag"}
    assert isinstance(body["etag"], str) and body["etag"]
    assert res.headers.get("cache-control") == "no-store"
    # 同一タイミングでは /summary の etag と一致する (両者とも mtime_ns + size 由来)。
    summary = _get("/api/licenses/summary").json()
    assert body["etag"] == summary["etag"]
