# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests verifying 410 Gone responses for deprecated legacy import endpoints.
JA: 廃止された旧インポートエンドポイントが410 Goneを返すことを検証するテスト。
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

# §-9 の旧 7 エンドポイント (メソッド, ルータ相対パス)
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
    """
    EN: Verify that legacy import endpoints return 410 Gone status.
    JA: 旧インポートエンドポイントが410 Goneステータスを返すことを検証する。
    """
    res = client.request(method, path, json={} if method == "POST" else None)
    assert res.status_code == 410, f"{method} {path} -> {res.status_code}: {res.text}"
    detail = res.json()["detail"]
    assert detail["code"] == "IMPORT_LEGACY_REMOVED"
    assert detail["i18n_key"] == "api.import.legacy_removed"


def test_legacy_removed_i18n_key_exists_in_both_languages():
    """
    EN: Verify that legacy removal i18n translation keys exist in both ja and en catalogs.
    JA: 旧エンドポイント廃止のi18n翻訳キーが日英両辞書に存在することを検証する。
    """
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
