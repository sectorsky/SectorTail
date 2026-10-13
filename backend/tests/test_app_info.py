"""[SSOT] アプリケーション基本情報 (data/app-info.json) ロード機能のユニットテスト。

検証項目:
  1. 正常系:
     - backend.core.config.APP_INFO, APP_NAME, APP_VERSION が期待通りの値を持つこと。
     - name == "SectorTail", version == "0.0.1", copyright.holder == "SectorSky", year == 2026.
     - license.spdx == "GPL-3.0-or-later".
     - UTF-8 with BOM 付きファイルが正しくロードされること。
  2. 異常系:
     - ファイルが存在しない場合に RuntimeError が送出されること。
     - 不正な JSON 構文の場合に RuntimeError が送出されること。
     - 必須キー欠落・不正な型の場合に Pydantic 検証エラーに起因する RuntimeError が送出されること。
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


def test_app_info_constants():
    """正本ファイル (data/app-info.json) からロードされた定数の値と型を検証。"""
    assert APP_NAME == "SectorTail"
    assert APP_VERSION == "0.0.1"
    assert APP_INFO["name"] == "SectorTail"
    assert APP_INFO["version"] == "0.0.1"
    assert APP_INFO["logo"] == "/images/icon-pwa.svg"
    assert APP_INFO["copyright"]["holder"] == "SectorSky"
    assert APP_INFO["copyright"]["year"] == 2026
    assert APP_INFO["tagline"]["ja"]
    assert APP_INFO["tagline"]["en"]
    assert APP_INFO["description"]["ja"]
    assert APP_INFO["description"]["en"]
    assert APP_INFO["license"]["spdx"] == "GPL-3.0-or-later"
    assert "GNU General Public License" in APP_INFO["license"]["name"]
    assert APP_INFO["license"]["url"] == "https://www.gnu.org/licenses/gpl-3.0.html"
    assert APP_INFO["license"]["summary"]["ja"]
    assert APP_INFO["license"]["summary"]["en"]


def test_app_info_pydantic_schema_validation():
    """AppInfoConfig モデルで正常な辞書が検証できること。"""
    cfg = AppInfoConfig.model_validate(APP_INFO)
    assert cfg.name == "SectorTail"
    assert cfg.version == "0.0.1"
    assert cfg.copyright.holder == "SectorSky"


def test_load_app_info_utf8_bom(monkeypatch, tmp_path: Path):
    """UTF-8 BOM 付きファイルでも正常にロードできること。"""
    bom_file = tmp_path / "app-info-bom.json"
    content = json.dumps(APP_INFO, ensure_ascii=False)
    bom_file.write_bytes(b"\xef\xbb\xbf" + content.encode("utf-8"))

    monkeypatch.setattr(config, "_APP_INFO_FILE", bom_file)
    loaded = _load_app_info()
    assert loaded["name"] == "SectorTail"
    assert loaded["version"] == "0.0.1"


def test_load_app_info_missing_file(monkeypatch, tmp_path: Path):
    """ファイルが存在しない場合に RuntimeError が発生すること。"""
    missing_file = tmp_path / "non_existent.json"
    monkeypatch.setattr(config, "_APP_INFO_FILE", missing_file)

    with pytest.raises(RuntimeError, match="Required app info file not found"):
        _load_app_info()


def test_load_app_info_invalid_json(monkeypatch, tmp_path: Path):
    """JSON 構文不正の場合に RuntimeError が発生すること。"""
    broken_file = tmp_path / "broken.json"
    broken_file.write_text("{ broken json: true ", encoding="utf-8")
    monkeypatch.setattr(config, "_APP_INFO_FILE", broken_file)

    with pytest.raises(RuntimeError, match="Failed to parse app info file"):
        _load_app_info()


def test_load_app_info_missing_required_key(monkeypatch, tmp_path: Path):
    """必須フィールド (例: license, copyright) が欠落している場合に RuntimeError が発生すること。"""
    invalid_data = {
        "name": "SectorTail",
        "version": "0.0.1",
        # copyright, tagline, description, license 欠落
    }
    invalid_file = tmp_path / "invalid_schema.json"
    invalid_file.write_text(json.dumps(invalid_data), encoding="utf-8")
    monkeypatch.setattr(config, "_APP_INFO_FILE", invalid_file)

    with pytest.raises(RuntimeError, match="Invalid app info configuration"):
        _load_app_info()
