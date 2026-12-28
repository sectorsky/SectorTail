# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Unit tests for application settings configuration, environment parsing, and validation checks.
JA: アプリケーション設定管理、環境変数パース、およびバリデーションの単体テスト。
"""

from pathlib import Path

import pytest
from pydantic import ValidationError

import scripts.check_config as check_config
import scripts.init_env as init_env
from backend.core.config import APP_NAME, Settings


def test_settings_default_values_and_ssot():
    """
    EN: Verify that default settings adhere to SSOT configuration in app-info.json.
    JA: Settingsのデフォルト値がapp-info.jsonのSSOTに準拠していることを検証する。
    """
    s = Settings(_env_file=None)
    assert s.APP_NAME == APP_NAME
    assert s.APP_NAME == "SectorTail"
    assert s.MFA_ISSUER_NAME == APP_NAME
    assert s.APP_PORT == 11443
    assert s.SFTP_PORT == 2222
    assert s.JWT_EXPIRE_MINUTES == 1440
    assert s.BACKUP_MAX_COUNT == 10
    assert s.METRICS_INTERVAL_SECONDS == 10
    assert s.METRICS_RETENTION_DAYS == 30
    assert s.is_default_secret is True


def test_settings_mfa_issuer_fallback():
    """
    EN: Verify that MFA_ISSUER_NAME falls back to APP_NAME when empty.
    JA: MFA_ISSUER_NAMEが空文字列の場合はAPP_NAMEにフォールバックすることを検証する。
    """
    s = Settings(MFA_ISSUER_NAME="")
    assert s.MFA_ISSUER_NAME == "SectorTail"

    custom = Settings(MFA_ISSUER_NAME="CustomTail")
    assert custom.MFA_ISSUER_NAME == "CustomTail"


def test_settings_port_range_validation():
    """
    EN: Verify that port numbers outside 1-65535 trigger ValidationError.
    JA: ポート番号が1〜65535の範囲外である場合にValidationErrorとなることを検証する。
    """
    # 正常値
    s1 = Settings(APP_PORT=1, SFTP_PORT=65535)
    assert s1.APP_PORT == 1
    assert s1.SFTP_PORT == 65535

    # 異常値 (0 または負数)
    with pytest.raises(ValidationError):
        Settings(APP_PORT=0)

    with pytest.raises(ValidationError):
        Settings(SFTP_PORT=-1)

    # 異常値 (65536 以上)
    with pytest.raises(ValidationError):
        Settings(APP_PORT=65536)

    with pytest.raises(ValidationError):
        Settings(SFTP_PORT=70000)


def test_settings_positive_integers_validation():
    """
    EN: Verify that zero or negative values in positive-integer fields trigger ValidationError.
    JA: 正の整数が要求されるフィールドに0や負数を指定した場合にValidationErrorとなることを検証する。
    """
    for field in ("JWT_EXPIRE_MINUTES", "BACKUP_MAX_COUNT", "METRICS_INTERVAL_SECONDS", "IMPORT_FOLDER_PARALLEL"):
        with pytest.raises(ValidationError):
            Settings(**{field: 0})

        with pytest.raises(ValidationError):
            Settings(**{field: -10})


def test_settings_ignores_retired_import_variables(monkeypatch):
    """
    EN: An existing .env may still hold variables that no longer exist, whatever their value. They must not stop startup.
    JA: 既存の .env には、廃止した変数が残っていることがある。値が何であっても、起動を妨げてはならない。
    """
    monkeypatch.setenv("IMPORT_MAX_SESSIONS", "not-a-number")
    monkeypatch.setenv("IMPORT_UPLOAD_RATE_LIMIT_BYTES", "-1")
    loaded = Settings()
    assert not hasattr(loaded, "IMPORT_MAX_SESSIONS")
    assert not hasattr(loaded, "IMPORT_UPLOAD_RATE_LIMIT_BYTES")


def test_settings_proxy_trusted_hosts_normalization():
    """
    EN: Verify that whitespace around PROXY_TRUSTED_HOSTS items is normalized.
    JA: PROXY_TRUSTED_HOSTSの前後の空白が正規化されることを検証する。
    """
    s = Settings(PROXY_TRUSTED_HOSTS=" 127.0.0.1 , ::1 , 192.168.1.10 ")
    assert s.PROXY_TRUSTED_HOSTS == "127.0.0.1,::1,192.168.1.10"


def test_settings_cors_origins_parsing():
    """
    EN: Verify that CORS_ORIGINS parses comma-separated strings and lists accurately.
    JA: CORS_ORIGINSがカンマ区切り文字列でもリストでも正しくパースされることを検証する。
    """
    s_str = Settings(CORS_ORIGINS="http://localhost:3000, https://sectortail.example.com ")
    assert s_str.CORS_ORIGINS == ["http://localhost:3000", "https://sectortail.example.com"]

    s_list = Settings(CORS_ORIGINS=["http://example.com", "http://test.local"])
    assert s_list.CORS_ORIGINS == ["http://example.com", "http://test.local"]


def test_settings_database_url_normalization():
    """
    EN: Verify that sqlite:// URLs are automatically normalized to async sqlite+aiosqlite://.
    JA: sqlite://ドライバURLが非同期用sqlite+aiosqlite://に自動変換されることを検証する。
    """
    s_sqlite = Settings(DATABASE_URL="sqlite:///./data/test.db")
    assert s_sqlite.DATABASE_URL == "sqlite+aiosqlite:///./data/test.db"

    s_async = Settings(DATABASE_URL="sqlite+aiosqlite:///./data/test.db")
    assert s_async.DATABASE_URL == "sqlite+aiosqlite:///./data/test.db"


def test_settings_secret_key_security_check():
    """
    EN: Verify detection of default insecure placeholder secret keys.
    JA: デフォルトの危険なプレースホルダー秘密鍵が正しく検知されることを検証する。
    """
    s_default = Settings(SECRET_KEY="sectortail-secret-key-please-change-in-production")
    assert s_default.is_default_secret is True

    s_legacy = Settings(SECRET_KEY="sector-tail-secret-key-please-change-in-production")
    assert s_legacy.is_default_secret is True

    s_example = Settings(SECRET_KEY="change-me-to-a-random-secret-key-at-least-32-chars")
    assert s_example.is_default_secret is True

    s_secure = Settings(SECRET_KEY="a" * 48)
    assert s_secure.is_default_secret is False


def test_init_env_lifecycle(tmp_path: Path, monkeypatch):
    """
    EN: Verify initial environment generation and non-destructive idempotency.
    JA: 環境設定スクリプトの初回生成と既存ファイル保護（冪等性）を検証する。
    """
    env_file = tmp_path / ".env"
    example_file = tmp_path / ".env.example"

    example_content = (
        "APP_PORT=11443\n"
        "SECRET_KEY=change-me-to-a-random-secret-key-at-least-32-chars\n"
        "CORS_ORIGINS=http://localhost:3000\n"
    )
    example_file.write_text(example_content, encoding="utf-8")

    monkeypatch.setattr(init_env, "ENV_FILE", env_file)
    monkeypatch.setattr(init_env, "ENV_EXAMPLE_FILE", example_file)

    # 1. .env が存在しない状態で実行 -> 新規生成成功
    assert init_env.ensure_env_file(quiet=True) is True
    assert env_file.is_file()

    created_content = env_file.read_text(encoding="utf-8")
    assert "APP_PORT=11443" in created_content
    assert "change-me-to-a-random-secret-key-at-least-32-chars" not in created_content
    assert "SECRET_KEY=" in created_content

    # 2. 既存の .env が存在する場合 -> 上書きせずそのまま保護
    custom_content = "APP_PORT=9999\nSECRET_KEY=user-custom-secret-key\n"
    env_file.write_text(custom_content, encoding="utf-8")

    assert init_env.ensure_env_file(quiet=True) is True
    assert env_file.read_text(encoding="utf-8") == custom_content


def test_check_config_current_repository_passes():
    """
    EN: Verify that check_config passes with zero errors on current repository.
    JA: 現在のリポジトリに対してcheck_configがエラー0件でパスすることを検証する。
    """
    errors = check_config.check_configuration()
    assert errors == [], f"Unexpected config check errors: {errors}"


def test_check_config_detects_ssot_violation(tmp_path: Path, monkeypatch):
    """
    EN: Verify that check_config detects hardcoded SSOT values in sample env files.
    JA: サンプル環境ファイル内にSSOT値が混入した場合に正しく検出されることを検証する。
    """
    fake_example = tmp_path / ".env.example"
    fake_example.write_text(
        "APP_NAME=SectorTail\nAPP_PORT=11443\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(check_config, "ENV_EXAMPLE_PATH", fake_example)

    errors = check_config.check_configuration()
    assert any("[SSOT violation]" in err and "APP_NAME" in err for err in errors)


def test_check_config_detects_sensitive_public_var(tmp_path: Path, monkeypatch):
    """
    EN: Verify that check_config detects sensitive tokens in public frontend variables.
    JA: 公開フロントエンド変数に機密キーワードが含まれる場合に警告されることを検証する。
    """
    fake_example = tmp_path / ".env.example"
    fake_example.write_text(
        "NEXT_PUBLIC_ADMIN_SECRET_TOKEN=abc\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(check_config, "ENV_EXAMPLE_PATH", fake_example)

    errors = check_config.check_configuration()
    assert any("[Security Risk]" in err and "NEXT_PUBLIC_ADMIN_SECRET_TOKEN" in err for err in errors)
