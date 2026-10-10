"""[インポート刷新 Part 06] 旧インポート API の 410 廃止応答テスト (REQ-028)。

routers/servers.py の旧 7 エンドポイント
(POST /import/zip, /import/folder/start, /import/folder/upload,
 /import/folder/finalize, /import/directory, /import/orphan, GET /import/orphans)
が HTTP 410 Gone と安定コード IMPORT_LEGACY_REMOVED
(i18n_key=api.import.legacy_removed) を返すことを検証する。

廃止応答は副作用を持たないため、認証・DB 依存なしにサーバールータのみを
マウントした最小アプリで検証できる (prefix は main.py 側の責務であり、
410 挙動はパスプレフィックスに依存しない)。
"""

import os
import sys

import pytest

_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

pytest.importorskip("routers.servers")

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from routers import servers  # noqa: E402

# §F-3-9 の旧 7 エンドポイント (メソッド, ルータ相対パス)
_LEGACY_ENDPOINTS = [
    ("POST", "/servers/import/zip"),
    ("POST", "/servers/import/folder/start"),
    ("POST", "/servers/import/folder/upload"),
    ("POST", "/servers/import/folder/finalize"),
    ("POST", "/servers/import/directory"),
    ("POST", "/servers/import/orphan"),
    ("GET", "/servers/import/orphans"),
]


@pytest.fixture()
def client():
    app = FastAPI()
    app.include_router(servers.router, prefix="/servers")
    return TestClient(app)


@pytest.mark.parametrize("method,path", _LEGACY_ENDPOINTS)
def test_legacy_import_endpoints_return_410(client, method, path):
    """旧エンドポイントが 410 + IMPORT_LEGACY_REMOVED を返すこと。"""
    res = client.request(method, path, json={} if method == "POST" else None)
    assert res.status_code == 410, f"{method} {path} -> {res.status_code}: {res.text}"
    detail = res.json()["detail"]
    assert detail["code"] == "IMPORT_LEGACY_REMOVED"
    assert detail["i18n_key"] == "api.import.legacy_removed"


def test_legacy_removed_i18n_key_exists_in_both_languages():
    """api.import.legacy_removed が ja/en 両辞書に存在すること (REQ-025)。"""
    import json

    lang_dir = os.path.abspath(os.path.join(_BACKEND_DIR, "..", "data", "lang"))

    def _flatten(d, prefix=""):
        out = {}
        for k, v in d.items():
            key = f"{prefix}{k}"
            if isinstance(v, dict):
                out.update(_flatten(v, key + "."))
            else:
                out[key] = v
        return out

    with open(os.path.join(lang_dir, "ja_JP.json"), encoding="utf-8") as f:
        ja = _flatten(json.load(f))
    with open(os.path.join(lang_dir, "en_US.json"), encoding="utf-8") as f:
        en = _flatten(json.load(f))
    assert "api.import.legacy_removed" in ja
    assert "api.import.legacy_removed" in en
