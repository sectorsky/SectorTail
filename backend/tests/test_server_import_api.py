"""[TSK-01〜05 / TSK-BUG-A〜D] インポート改修のユニットテスト (新規)。

FastAPI アプリ全体を起動せず、今回追加した純粋ロジック
(i18n パラメタエスケープ / ZIP メンバー名正規化 / Zip Slip 検証 /
フォルダアップロードセッション / i18n キー対称性) を検証する。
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
# [TSK-BUG-C] i18n パラメタエスケープ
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
# [TSK-03] ZIP メンバー名正規化 (Shift_JIS ZIP 対応)
# ──────────────────────────────────────────────

def test_normalize_member_name_ascii_passthrough():
    from services.server_import_service import _normalize_member_name
    assert _normalize_member_name("server.properties") == "server.properties"
    assert _normalize_member_name("world/level.dat") == "world/level.dat"


def test_normalize_member_name_cp932_restore():
    """CP932 (Shift_JIS 拡張) で作られた ZIP の日本語名が復元できること。"""
    from services.server_import_service import _normalize_member_name
    raw = "ワールド".encode("cp932")
    mangled = raw.decode("cp437")  # zipfile の CP437 デコードを再現
    assert _normalize_member_name(mangled) == "ワールド"


def test_normalize_member_name_utf8_flagged_untouched():
    """UTF-8 フラグ付きで正しくデコード済みの名前は変化しないこと。"""
    from services.server_import_service import _normalize_member_name
    assert _normalize_member_name("plugins/設定.yml") == "plugins/設定.yml"


# ──────────────────────────────────────────────
# [TSK-BUG-D] Zip Slip 検証 (既存 validate_archive_members の適用確認)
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
# [TSK-04] フォルダアップロードセッション
# ──────────────────────────────────────────────

def test_folder_session_lifecycle(tmp_path, monkeypatch):
    from services import server_import_service as svc
    root = tmp_path / "staging"
    monkeypatch.setattr(svc, "folder_staging_root", lambda: root)
    session = svc.folder_session_create("task-1", {"name": "s1"}, total_files=3)
    assert session.upload_id
    assert session.staging_dir.is_dir()
    assert svc.folder_session_get(session.upload_id) is session
    assert svc.folder_session_pop(session.upload_id) is session
    assert svc.folder_session_get(session.upload_id) is None


def test_folder_session_expiry_is_collected(tmp_path, monkeypatch):
    from services import server_import_service as svc
    root = tmp_path / "staging2"
    monkeypatch.setattr(svc, "folder_staging_root", lambda: root)
    session = svc.folder_session_create("task-2", {"name": "s2"})
    session.created_at -= svc._FOLDER_SESSION_TTL + 10
    # 期限切れセッションは get で回収され None が返る
    assert svc.folder_session_get(session.upload_id) is None
    # ステージング残骸も削除されている
    assert not session.staging_dir.exists()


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
# [i18n] 新規キーの ja/en 完全対称性
# ──────────────────────────────────────────────

# 今回の改修で追加・更新したキー (ドット記法)。
REQUIRED_I18N_KEYS = [
    "servers.delete_success",
    "servers.import_tab_dir",
    "servers.import_tab_orphan",
    "servers.import_tab_folder",
    "servers.import_orphan_title",
    "servers.import_orphan_desc",
    "servers.import_orphan_empty",
    "servers.import_orphan_scan_error",
    "servers.import_orphan_select",
    "servers.import_orphan_detected_type",
    "servers.import_orphan_detected_version",
    "servers.import_orphan_size",
    "servers.import_orphan_mtime",
    "servers.import_folder_click",
    "servers.import_folder_selected",
    "servers.import_folder_queued",
    "servers.import_folder_uploading",
    "servers.import_no_folder",
    "servers.import_zip_queued",
    "servers.import_mc_version_hint",
    "servers.import_done",
    "servers.memory_not_required_bedrock",
    "tasks.phase_scanning",
    "tasks.phase_extracting",
    "tasks.phase_registering",
    "tasks.phase_moving",
    "api.servers.import_queued",
    "api.servers.mc_version_required_or_invalid",
    "api.servers.extract_failed",
    "api.servers.zip_unsafe_member",
    "api.servers.zip_too_large",
    "api.servers.dir_permission_denied",
    "api.servers.orphan_out_of_root",
    "api.servers.folder_path_escape",
    "api.servers.folder_upload_expired",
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
    """新規 i18n キーが ja_JP / en_US 双方に存在し、プレースホルダが一致すること。"""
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
