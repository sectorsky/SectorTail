# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Unit tests for application metadata loader (data/app-info.json) and schema verification.
JA: アプリケーション基本情報ロード機能およびスキーマ検証の単体テスト。
"""

import json
from pathlib import Path

import pytest

from backend.core import config
from backend.core.config import (
    APP_INFO,
    APP_NAME,
    APP_VERSION,
    AppInfoConfig,
    _load_app_info,
)


def _ssot_app_info() -> dict:
    root = Path(__file__).resolve().parents[2]
    return json.loads((root / "data" / "app-info.json").read_text(encoding="utf-8-sig"))


def test_app_info_constants():
    """
    EN: Verify values and types of constants loaded from Single Source of Truth app-info.json.
    JA: SSOTファイル（app-info.json）からロードされた定数の値と型を検証する。
    """
    expected = _ssot_app_info()
    assert APP_NAME == expected["name"]
    assert APP_VERSION == expected["version"]
    assert APP_INFO["name"] == expected["name"]
    assert APP_INFO["version"] == expected["version"]
    assert APP_INFO["logo"] == expected["logo"]
    assert APP_INFO["copyright"]["holder"] == expected["copyright"]["holder"]
    assert APP_INFO["copyright"]["year"] == expected["copyright"]["year"]
    assert APP_INFO["tagline"]["ja"]
    assert APP_INFO["tagline"]["en"]
    assert APP_INFO["description"]["ja"]
    assert APP_INFO["description"]["en"]
    assert APP_INFO["license"]["spdx"] == expected["license"]["spdx"]
    assert "GNU General Public License" in APP_INFO["license"]["name"]
    assert APP_INFO["license"]["url"] == expected["license"]["url"]
    assert APP_INFO["license"]["summary"]["ja"]
    assert APP_INFO["license"]["summary"]["en"]
    assert APP_INFO["legal"]["disclaimer"]["ja"]
    assert APP_INFO["legal"]["disclaimer"]["en"]
    assert APP_INFO["legal"]["trademarks"]["ja"]
    assert APP_INFO["legal"]["trademarks"]["en"]
    assert APP_INFO["legal"]["artwork"]["ja"]
    assert APP_INFO["legal"]["artwork"]["en"]


def test_app_info_pydantic_schema_validation():
    """
    EN: Validate valid dictionary payloads against AppInfoConfig Pydantic model.
    JA: AppInfoConfigモデルで正常な辞書が検証できることを確認する。
    """
    expected = _ssot_app_info()
    cfg = AppInfoConfig.model_validate(APP_INFO)
    assert cfg.name == expected["name"]
    assert cfg.version == expected["version"]
    assert cfg.copyright.holder == expected["copyright"]["holder"]


def test_load_app_info_utf8_bom(monkeypatch, tmp_path: Path):
    """
    EN: Verify that app-info.json files with UTF-8 BOM are loaded correctly.
    JA: UTF-8 BOM付きファイルでも正常にロードできることを検証する。
    """
    expected = _ssot_app_info()
    bom_file = tmp_path / "app-info-bom.json"
    content = json.dumps(APP_INFO, ensure_ascii=False)
    bom_file.write_bytes(b"\xef\xbb\xbf" + content.encode("utf-8"))

    monkeypatch.setattr(config, "_APP_INFO_FILE", bom_file)
    loaded = _load_app_info()
    assert loaded["name"] == expected["name"]
    assert loaded["version"] == expected["version"]


def test_load_app_info_missing_file(monkeypatch, tmp_path: Path):
    """
    EN: Verify that RuntimeError is raised when app-info.json is missing.
    JA: app-info.jsonが存在しない場合にRuntimeErrorが発生することを検証する。
    """
    missing_file = tmp_path / "non_existent.json"
    monkeypatch.setattr(config, "_APP_INFO_FILE", missing_file)

    with pytest.raises(RuntimeError, match="Required app info file not found"):
        _load_app_info()


def test_load_app_info_invalid_json(monkeypatch, tmp_path: Path):
    """
    EN: Verify that RuntimeError is raised when app-info.json contains invalid JSON syntax.
    JA: JSON構文不正の場合にRuntimeErrorが発生することを検証する。
    """
    broken_file = tmp_path / "broken.json"
    broken_file.write_text("{ broken json: true ", encoding="utf-8")
    monkeypatch.setattr(config, "_APP_INFO_FILE", broken_file)

    with pytest.raises(RuntimeError, match="Failed to parse app info file"):
        _load_app_info()


def test_load_app_info_missing_required_key(monkeypatch, tmp_path: Path):
    """
    EN: Verify that RuntimeError is raised when required keys are missing from app-info.json.
    JA: 必須フィールドが欠落している場合にRuntimeErrorが発生することを検証する。
    """
    invalid_data = {
        "name": "SectorTail",
        "version": "0.0.1",
        # EN: Omit required copyright, tagline, description, and license fields.
        # JA: copyright, tagline, description, license を欠落させる。
    }
    invalid_file = tmp_path / "invalid_schema.json"
    invalid_file.write_text(json.dumps(invalid_data), encoding="utf-8")
    monkeypatch.setattr(config, "_APP_INFO_FILE", invalid_file)

    with pytest.raises(RuntimeError, match="Invalid app info configuration"):
        _load_app_info()


def test_get_live_app_info_reloads_modified_legal_notices(monkeypatch, tmp_path: Path):
    """
    EN: Verify get_live_app_info reloads updated disclaimer/trademark fields when data/app-info.json changes on disk.
    JA: data/app-info.json の免責事項・商標表示を編集した際、get_live_app_info が最新値を再読込することを検証する。
    """
    target = tmp_path / "app-info.json"
    updated = json.loads(json.dumps(APP_INFO))
    updated["legal"] = {
        "disclaimer": {"ja": "更新済み免責", "en": "Updated disclaimer"},
        "trademarks": {"ja": "更新済み商標", "en": "Updated trademarks"},
    }
    target.write_text(json.dumps(updated, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(config, "_APP_INFO_FILE", target)
    monkeypatch.setattr(config, "_app_info_live_cache", None)

    live = config.get_live_app_info()
    assert live["legal"]["disclaimer"]["en"] == "Updated disclaimer"
    assert live["legal"]["trademarks"]["ja"] == "更新済み商標"
