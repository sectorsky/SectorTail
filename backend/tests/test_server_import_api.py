"""[インポート刷新 Part 06] インポート関連テスト (旧 TSK-01〜05 スイートの更新版)。

旧インポート基盤 (run_zip_import / FolderUploadSession / 旧 /import/* API) は
Part 06 で廃止・削除された (REQ-028)。本スイートは次を検証する:
  1. i18n パラメタエスケープ (既存・不変)
  2. ZIP メンバー名正規化 (_normalize_member_name は Part 04 で
     services/import_engine/archives へ移設。import 先を更新)
  3. Zip Slip 検証 (既存 validate_archive_members。不変)
  4. 旧 7 エンドポイントが 410 IMPORT_LEGACY_REMOVED を返すこと (REQ-028)
  5. i18n キー対称性 (旧キー + 新基盤の api.import.* / import.* / notif.import_*)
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
# [TSK-BUG-C] i18n パラメタエスケープ (既存テスト維持)
# ──────────────────────────────────────────────


def test_i18n_param_escapes_query_breakers():
    """? & = / 空白 を含む値がパーサを壊さないよう全て %XX 化されること。"""
    from core.i18n_helper import _i18n_param

    assert _i18n_param("a?b&c=d e/f") == "a%3Fb%26c%3Dd%20e%2Ff"
    assert _i18n_param("plain") == "plain"
    assert _i18n_param(123) == "123"
    assert _i18n_param(None) == "None"
    # 日本語もパーセントエンコードされること
    assert "%" in _i18n_param("展開失敗")


# ──────────────────────────────────────────────
# [TSK-03→Part04] ZIP メンバー名正規化 (import 先を import_engine へ更新)
# ──────────────────────────────────────────────


def test_normalize_member_name_ascii_passthrough():
    from services.import_engine.archives import _normalize_member_name

    assert _normalize_member_name("server.properties") == "server.properties"
    assert _normalize_member_name("world/level.dat") == "world/level.dat"


def test_normalize_member_name_cp932_restore():
    """CP932 (Shift_JIS 拡張) で作られた ZIP の日本語名が復元できること。"""
    from services.import_engine.archives import _normalize_member_name

    raw = "ワールド".encode("cp932")
    mangled = raw.decode("cp437")  # zipfile の CP437 デコードを再現
    assert _normalize_member_name(mangled) == "ワールド"


def test_normalize_member_name_utf8_flagged_untouched():
    """UTF-8 フラグ付きで正しくデコード済みの名前は変化しないこと。"""
    from services.import_engine.archives import _normalize_member_name

    assert _normalize_member_name("plugins/設定.yml") == "plugins/設定.yml"


def test_normalize_member_name_reexport_backward_compat():
    """server_import_service の再エクスポートが import_engine と同一であること。"""
    from services import server_import_service
    from services.import_engine import archives

    assert server_import_service._normalize_member_name is archives._normalize_member_name


# ──────────────────────────────────────────────
# [TSK-BUG-D] Zip Slip 検証 (既存 validate_archive_members。不変)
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
# [TSK-01/TSK-05] 純粋ヘルパー (router 側。import できる場合のみ)
# ──────────────────────────────────────────────


def test_import_memory_values_bedrock_blank():
    """Bedrock ではメモリ値が "" に、Java 系では既定値が使われること。"""
    pytest.importorskip("routers.servers")
    from routers.servers import _import_memory_values

    assert _import_memory_values("bedrock", "4G", "2G") == ("", "")
    assert _import_memory_values("vanilla", None, None) == ("2G", "1G")
    assert _import_memory_values("paper", "4G", "2G") == ("4G", "2G")


# ──────────────────────────────────────────────
# [Part 06 / REQ-028] 旧インポート API の 410 廃止応答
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
    """旧 API が HTTP 410 + IMPORT_LEGACY_REMOVED (api.import.legacy_removed) を返すこと。"""
    res = legacy_client.request(method, path, json={} if method == "POST" else None)
    assert res.status_code == 410
    detail = res.json()["detail"]
    assert detail["code"] == "IMPORT_LEGACY_REMOVED"
    assert detail["i18n_key"] == "api.import.legacy_removed"


# ──────────────────────────────────────────────
# [i18n] キーの ja/en 完全対称性 (旧キー維持 + 新基盤キー)
# ──────────────────────────────────────────────

REQUIRED_I18N_KEYS = [
    # 既存 (旧インポート改修時のキー。他機能も参照するため維持)
    "servers.delete_success",
    "servers.import_done",
    "servers.memory_not_required_bedrock",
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
    "import.tab_upload",
    "import.tab_local",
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
    """i18n キーが ja_JP / en_US 双方に存在し、プレースホルダが一致すること。"""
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
