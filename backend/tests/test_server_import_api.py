# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests for import service filename normalization, legacy endpoint responses, and i18n keys.
JA: インポートファイル名正規化、旧API応答、およびi18n言語キー整合性のテスト。
"""

import json
import os
import re
import sys

import pytest

_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

_LANG_DIR = os.path.abspath(os.path.join(_BACKEND_DIR, "..", "data", "lang"))


# ──────────────────────────────────────────────
#  i18n パラメタエスケープ (既存テスト維持)
# ──────────────────────────────────────────────


def test_i18n_param_escapes_query_breakers():
    """
    EN: Verify that special query characters in i18n params are safely percent-encoded.
    JA: i18nパラメータ内の特殊文字が安全にパーセントエンコードされることを検証する。
    """
    from core.i18n_helper import _i18n_param

    assert _i18n_param("a?b&c=d e/f") == "a%3Fb%26c%3Dd%20e%2Ff"
    assert _i18n_param("plain") == "plain"
    assert _i18n_param(123) == "123"
    assert _i18n_param(None) == "None"
    # 日本語もパーセントエンコードされること
    assert "%" in _i18n_param("展開失敗")


# ──────────────────────────────────────────────
# [→Part04] ZIP メンバー名正規化 (import 先を import_engine へ更新)
# ──────────────────────────────────────────────


def test_normalize_member_name_ascii_passthrough():
    from services.import_engine.archives import _normalize_member_name

    assert _normalize_member_name("server.properties") == "server.properties"
    assert _normalize_member_name("world/level.dat") == "world/level.dat"


def test_normalize_member_name_cp932_restore():
    """
    EN: Verify that CP932 encoded Japanese filenames in zip archives are restored.
    JA: zip内のCP932エンコード日本語ファイル名が正確に復元されることを検証する。
    """
    from services.import_engine.archives import _normalize_member_name

    raw = "ワールド".encode("cp932")
    mangled = raw.decode("cp437")  # zipfile の CP437 デコードを再現
    assert _normalize_member_name(mangled) == "ワールド"


def test_normalize_member_name_utf8_flagged_untouched():
    """
    EN: Verify that properly flagged UTF-8 archive member names remain untouched.
    JA: UTF-8フラグ付きエントリ名が変更されず維持されることを検証する。
    """
    from services.import_engine.archives import _normalize_member_name

    assert _normalize_member_name("plugins/設定.yml") == "plugins/設定.yml"


def test_normalize_member_name_reexport_backward_compat():
    """
    EN: Verify that re-exported normalization functions match import engine implementation.
    JA: 再エクスポートされた正規化関数がインポートエンジン実装と一致することを検証する。
    """
    from services import server_import_service
    from services.import_engine import archives

    assert server_import_service._normalize_member_name is archives._normalize_member_name


# ──────────────────────────────────────────────
#  Zip Slip 検証 (既存 validate_archive_members。不変)
# ──────────────────────────────────────────────


def test_validate_archive_members_blocks_zip_slip(tmp_path):
    from services.path_safety import validate_archive_members

    with pytest.raises(ValueError):
        validate_archive_members(tmp_path, ["../evil.txt"])
    with pytest.raises(ValueError):
        validate_archive_members(tmp_path, ["world/../../evil.txt"])
    with pytest.raises(ValueError):
        validate_archive_members(tmp_path, ["/abs/path.txt"])
    with pytest.raises(ValueError):
        validate_archive_members(tmp_path, ["C:\\Windows\\evil.dll"])


def test_validate_archive_members_allows_normal_entries(tmp_path):
    from services.path_safety import validate_archive_members

    validate_archive_members(tmp_path, ["world/level.dat", "server.properties", "mods/"])


# ──────────────────────────────────────────────
# [/] 純粋ヘルパー (router 側。import できる場合のみ)
# ──────────────────────────────────────────────


def test_import_memory_values_bedrock_blank():
    """
    EN: Verify memory configuration handling for Bedrock blank vs Java defaults.
    JA: Bedrockでの空白メモリ値およびJava系での既定値適用を検証する。
    """
    pytest.importorskip("routers.servers")
    from routers.servers import _import_memory_values

    assert _import_memory_values("bedrock", "4G", "2G") == ("", "")
    assert _import_memory_values("vanilla", None, None) == ("2G", "1G")
    assert _import_memory_values("paper", "4G", "2G") == ("4G", "2G")


# ──────────────────────────────────────────────
# [Part 06 / ] 旧インポート API の 410 廃止応答
# ──────────────────────────────────────────────

pytest.importorskip("routers.servers")

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from routers import servers  # noqa: E402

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
def legacy_client():
    app = FastAPI()
    app.include_router(servers.router, prefix="/servers")
    return TestClient(app)


@pytest.mark.parametrize("method,path", _LEGACY_ENDPOINTS)
def test_legacy_import_api_returns_410_gone(legacy_client, method, path):
    """
    EN: Verify that deprecated legacy import routes return 410 Gone status.
    JA: 廃止された旧インポートルートが410 Goneを返すことを検証する。
    """
    res = legacy_client.request(method, path, json={} if method == "POST" else None)
    assert res.status_code == 410
    detail = res.json()["detail"]
    assert detail["code"] == "IMPORT_LEGACY_REMOVED"
    assert detail["i18n_key"] == "api.import.legacy_removed"


# ──────────────────────────────────────────────
# [i18n] キーの ja/en 完全対称性 (旧キー維持 + 新基盤キー)
# ──────────────────────────────────────────────

REQUIRED_I18N_KEYS = [
    # 既存 (インポートメタデータの互換キー。他機能参照のため維持)
    "servers.delete_success",
    "servers.import_done",
    "tasks.phase_scanning",
    "tasks.phase_extracting",
    "tasks.phase_registering",
    "tasks.phase_moving",
    "api.servers.extract_failed",
    "api.servers.zip_too_large",
    "api.servers.dir_permission_denied",
    "api.servers.orphan_out_of_root",
    # 新基盤 (Part 01〜05 で追加済みのバックエンドエラーキー)
    "api.import.not_found",
    "api.import.name_in_use",
    "api.import.port_unavailable",
    "api.import.storage_exhausted",
    "api.import.chunk_order",
    "api.import.chunk_hash_mismatch",
    "api.import.declare_exceeded",
    "api.import.manifest_mismatch",
    "api.import.source_changed",
    "api.import.invalid_request",
    "api.import.internal_error",
    # Part 06 で追加/接続したキー (旧 API 廃止 + 新 UI)
    "api.import.legacy_removed",
    "api.import.archive_unsupported",
    "api.import.too_large",
    "api.import.dir_running",
    "import.title",
    "import.question",
    "import.way_archive",
    "import.way_folder",
    "import.way_local",
    "import.drop_archive",
    "import.drop_folder",
    "import.commit_button",
    "import.commit_pending",
    "import.storage_line",
    "import.warnings_title",
    "import.eula_confirm",
    "import.close_background",
    "import.status_uploading",
    "import.status_commit_pending",
    "import.status_completed",
    "import.notif_summary",
    "import.notif_warnings",
    "import.notif_open_server",
    "notif.import_completed",
    "notif.import_failed",
    "notif.import_cancelled",
    "notif.import_interrupted",
    # 今回追加したキー (壊れたアーカイブ/ディレクトリ一覧/UIピッカー)
    "api.import.archive_invalid",
    "api.import.directory_list_failed",
    "import.local_directory_select",
    "import.local_directory_none",
    "import.local_directory_loading",
    "import.local_directory_load_failed",
]


def _flatten(d: dict, prefix: str = "") -> dict:
    out = {}
    for k, v in d.items():
        key = f"{prefix}{k}"
        if isinstance(v, dict):
            out.update(_flatten(v, key + "."))
        else:
            out[key] = v
    return out


def test_new_i18n_keys_symmetric_ja_en():
    """
    EN: Verify that new i18n keys exist symmetrically in ja_JP and en_US dictionaries.
    JA: 新規i18nキーが日英両辞書に対称に存在しプレースホルダが一致することを検証する。
    """
    with open(os.path.join(_LANG_DIR, "ja_JP.json"), "r", encoding="utf-8") as f:
        ja = _flatten(json.load(f))
    with open(os.path.join(_LANG_DIR, "en_US.json"), "r", encoding="utf-8") as f:
        en = _flatten(json.load(f))
    for key in REQUIRED_I18N_KEYS:
        assert key in ja, f"ja_JP.json に {key} がありません"
        assert key in en, f"en_US.json に {key} がありません"
        ja_ph = set(re.findall(r"\{(\w+)\}", str(ja[key])))
        en_ph = set(re.findall(r"\{(\w+)\}", str(en[key])))
        assert ja_ph == en_ph, f"{key} のプレースホルダが ja/en で不一致: {ja_ph} vs {en_ph}"
