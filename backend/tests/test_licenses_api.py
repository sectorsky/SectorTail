"""[TSK-06] ライセンス配信 API (routers/licenses.py) のリグレッションテスト。

pytest プラグイン (pytest-asyncio 等) に依存しないよう、ASGI 呼び出しは
asyncio.run() で包んだ同期テストとして実装する (tests/test_no_redirect_slashes.py 準拠)。

検証項目 (修正指示書 セクション 4 TSK-06):
  1. GET /api/licenses/summary が 200 で app.name / app.version /
     node (配列) / python (配列) / etag を含むこと。
  2. /summary の各行に licenseText / noticeText が含まれないこと (軽量化の保証)。
  3. GET /api/licenses/node/detail?id=<既知のパッケージ> が 200 で
     licenseText を含むこと。
  4. 存在しない id で 404 + detail == "licenses:api.package_not_found" であること。
  5. GET /api/licenses/meta が etag のみを返すこと。
"""

import asyncio
from urllib.parse import quote

import pytest

httpx = pytest.importorskip("httpx")
pytest.importorskip("fastapi")

from main import app  # noqa: E402


def _get(path: str):
    async def _call():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            return await client.get(path, follow_redirects=False)

    return asyncio.run(_call())


def test_summary_shape_and_etag():
    """[TSK-03/TSK-06-1] /summary が 200 で必須キー (app/generated/node/python/etag) を含むこと。"""
    res = _get("/api/licenses/summary")
    assert res.status_code == 200
    body = res.json()
    assert body["app"]["name"] == "SectorTail"
    assert body["app"]["version"] == "0.0.1"
    assert body["app"]["logo"] == "/images/icon-pwa.svg"
    assert body["app"]["copyright"]["holder"] == "SectorSky"
    assert body["app"]["copyright"]["year"] == 2026
    assert body["app"]["license"]["spdx"] == "GPL-3.0-or-later"
    assert isinstance(body["generated"]["node"], int)
    assert isinstance(body["generated"]["python"], int)
    assert isinstance(body["node"], list)
    assert isinstance(body["python"], list)
    # [TSK-03] 後方互換を保った etag 追加 (既存キーの削除・リネームなし)。
    assert isinstance(body["etag"], str) and body["etag"]
    # [TSK-03] キャッシュ滞留防止ヘッダ。
    assert res.headers.get("cache-control") == "no-store"


def test_summary_rows_exclude_license_text():
    """[TSK-06-2] サマリー行に licenseText / noticeText を含まないこと (軽量化の保証)。"""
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
    """[TSK-06-3] 既知の Node パッケージ id で 200 + licenseText を含むこと。"""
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
    """[TSK-06-4] 存在しない id で 404 + detail == "licenses:api.package_not_found"。"""
    res = _get("/api/licenses/node/detail?id=__definitely_not_a_package__@0.0.0")
    assert res.status_code == 404
    assert res.json()["detail"] == "licenses:api.package_not_found"


def test_python_detail_unknown_id_returns_404():
    """[TSK-06-4] Python 詳細も同様 (O(1) インデックス参照経路の確認)。"""
    res = _get("/api/licenses/python/detail?id=__definitely_not_a_package__@0.0.0")
    assert res.status_code == 404
    assert res.json()["detail"] == "licenses:api.package_not_found"


def test_meta_returns_etag_only():
    """[TSK-03/TSK-06-5] /meta が etag のみを返し、/summary と一致すること。"""
    res = _get("/api/licenses/meta")
    assert res.status_code == 200
    body = res.json()
    assert set(body.keys()) == {"etag"}
    assert isinstance(body["etag"], str) and body["etag"]
    assert res.headers.get("cache-control") == "no-store"
    # 同一タイミングでは /summary の etag と一致する (両者とも mtime_ns + size 由来)。
    summary = _get("/api/licenses/summary").json()
    assert body["etag"] == summary["etag"]
