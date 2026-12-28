# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Unit tests for application settings configuration, environment parsing, and validation checks.
JA: アプリケーション設定管理、環境変数パース、およびバリデーションの単体テスト。
"""

import json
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


def test_app_mark_must_belong_to_the_setting():
    """
    EN: A mark counts for the settings right below it or for its whole section, not for later settings.
    JA: 印は、直後に並ぶ設定か節全体に対して有効で、その後の別の設定には及ばない。
    """
    text = (
        "# ---- One ----\n# [app: Here]\nFIRST=1\n# SECOND=2\n# EN: Another\nTHIRD=3\n\n"
        "# ---- Two ----\n# [app: There] (all settings of this section)\nFOURTH=4\n# EN: More\nFIFTH=5\n"
    )
    marked = [name for name in ("FIRST", "SECOND", "THIRD", "FOURTH", "FIFTH") if check_config._has_app_mark(text, name)]
    assert marked == ["FIRST", "SECOND", "FOURTH", "FIFTH"]


def test_check_config_requires_classification():
    """
    EN: A new setting without a classification, and a classified name that no longer exists, are both reported.
    JA: 分類のない新しい設定と、存在しなくなった設定の分類を、どちらも報告する。
    """
    text = check_config.ENV_EXAMPLE_PATH.read_text(encoding="utf-8-sig")
    active, commented = check_config._load_env_example_keys()
    fields = {**Settings.model_fields, "BRAND_NEW_SETTING": None}
    del fields["JAVA_DIR"]
    errors = check_config._check_classification(fields, (set(active) | set(commented)) - {"JAVA_DIR"}, text)
    assert len(errors) == 2
    assert "'BRAND_NEW_SETTING' is missing" in errors[0]
    assert "'JAVA_DIR'" in errors[1]


def test_check_config_detects_reads_of_unknown_settings(tmp_path: Path, monkeypatch):
    """
    EN: Reading a setting that does not exist is reported, whether written as an attribute or through getattr.
    JA: 存在しない設定の参照を、属性と getattr のどちらの書き方でも報告する。
    """
    backend = tmp_path / "backend"
    backend.mkdir()
    (backend / "sample.py").write_text(
        "a = settings.APP_PORT\nb = settings.NO_SUCH_LIMIT\nc = getattr(settings, 'NO_SUCH_PORT', 1)\nd = other.UNRELATED\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(check_config, "ROOT", tmp_path)
    errors = check_config._check_setting_references(Settings.model_fields, Settings)
    assert [error.split(" reads ")[0] for error in errors] == [
        "[Unknown setting] backend/sample.py:2",
        "[Unknown setting] backend/sample.py:3",
    ]


def test_check_config_compares_screen_texts(tmp_path: Path):
    """
    EN: A missing label, choice, or reason and a leftover label are each reported for the language concerned.
    JA: 見出し・選択肢・理由の漏れと、消し忘れた見出しを、該当する言語について報告する。
    """
    for code in check_config.LANGUAGE_CODES:
        texts = json.loads((check_config.ROOT / "data" / "lang" / f"{code}.json").read_text(encoding="utf-8"))
        if code == "ja_JP":
            fields = texts["runtime_settings"]["fields"]
            del fields["SFTP_PORT"]
            del fields["SFTP_HOST"]["option_0_0_0_0"]
            fields["REMOVED_SETTING"] = {"label": "x"}
            texts["settings"]["env_reasons"]["storage"]["desc"] = ""
        (tmp_path / f"{code}.json").write_text(json.dumps(texts), encoding="utf-8")
    errors = check_config._check_screen_texts(tmp_path)
    assert len(errors) == 4
    assert all("ja_JP.json" in error for error in errors)
    for part in ("'SFTP_PORT' is missing", "'REMOVED_SETTING' does not", "'SFTP_HOST.option_0_0_0_0'", "'storage' needs"):
        assert any(part in error for error in errors), part


def test_check_config_compares_reference_tables(tmp_path: Path):
    """
    EN: A name missing from a table, a wrong range, a setting in the wrong table, and a missing description are reported.
    JA: 表からの漏れ、範囲の誤り、別の表への記載、説明の漏れを報告する。
    """
    pages = {}
    for lang in check_config.CLASSIFICATION_HEADINGS:
        source = check_config.ROOT / "docs" / lang / "configuration.md"
        pages[lang] = source.read_text(encoding="utf-8")
        (tmp_path / lang).mkdir()
    changed = pages["en"]
    for old, new in (
        ("`GITHUB_TOKEN` ※", "the token"),
        ("`BACKUP_MAX_COUNT` (1–1000)", "`BACKUP_MAX_COUNT` (1–100)"),
        ("`GITHUB_REPO`, `GITHUB_API_BASE_URL` |", "`GITHUB_REPO`, `GITHUB_API_BASE_URL`, `SFTP_PORT` |"),
        ("| `CURSEFORGE_API_KEY` |", "| the key |"),
    ):
        assert changed.count(old) == 1, old
        changed = changed.replace(old, new)
    (tmp_path / "ja" / "configuration.md").write_text(pages["ja"], encoding="utf-8")
    (tmp_path / "en" / "configuration.md").write_text(changed, encoding="utf-8")
    errors = check_config._check_reference_tables(tmp_path)
    assert len(errors) == 4
    assert all("docs/en/configuration.md" in error for error in errors)
    for part in ("'GITHUB_TOKEN' is missing", "'BACKUP_MAX_COUNT' must be written as 1–1000", "'SFTP_PORT' does not", "'CURSEFORGE_API_KEY' has no"):
        assert any(part in error for error in errors), part

    (tmp_path / "en" / "configuration.md").write_text("# Empty\n", encoding="utf-8")
    assert any("Expected two tables" in error for error in check_config._check_reference_tables(tmp_path))
