"""
backend/tests/test_config.py — SectorTail 設定管理・検証基盤のユニットテスト

検証項目:
  1. Settings デフォルト値・SSOT 遵守
     - APP_NAME が data/app-info.json から自動反映されること
     - MFA_ISSUER_NAME が未設定時に APP_NAME にフォールバックすること
  2. バリデーション & 境界値
     - ポート番号 (1〜65535) の範囲検証
     - 正の整数設定値 (JWT 有効期限、バックアップ保持数など) の 0 以下拒否
     - レート制限 (0 = 無制限) の非負数検証
     - PROXY_TRUSTED_HOSTS の空白除去・正規化
     - CORS_ORIGINS のカンマ区切り文字列デコード
     - DATABASE_URL の sqlite:// -> sqlite+aiosqlite:// 自動正規化
  3. セキュリティ (SECRET_KEY)
     - 既定プレースホルダー検知 (is_default_secret)
     - ランダム生成キーの受付
  4. scripts/init_env.py の冪等性 & 安全生成
     - .env が存在しない場合の新設とランダムキー生成
     - 既存 .env の保護 (上書き防止)
  5. scripts/check_config.py 整合性チェッカー
     - 現在のリポジトリ状態でエラーゼロパス
     - SSOT 違反 (.env.example への APP_NAME 混入) 検知
     - 秘密情報公開 (NEXT_PUBLIC_SECRET 等) 検知
"""

from pathlib import Path

import pytest
from pydantic import ValidationError

import scripts.check_config as check_config
import scripts.init_env as init_env
from backend.core.config import APP_NAME, Settings


def test_settings_default_values_and_ssot():
    """Settings のデフォルト値が SSOT (data/app-info.json) に準拠していることを検証。"""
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
    """MFA_ISSUER_NAME が空文字列の場合は APP_NAME にフォールバックすること。"""
    s = Settings(MFA_ISSUER_NAME="")
    assert s.MFA_ISSUER_NAME == "SectorTail"

    custom = Settings(MFA_ISSUER_NAME="CustomTail")
    assert custom.MFA_ISSUER_NAME == "CustomTail"


def test_settings_port_range_validation():
    """ポート番号が 1〜65535 の範囲外である場合に ValidationError となること。"""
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
    """正の整数が要求されるフィールドに 0 や負数を指定した場合に ValidationError となること。"""
    for field in ("JWT_EXPIRE_MINUTES", "BACKUP_MAX_COUNT", "METRICS_INTERVAL_SECONDS", "IMPORT_MAX_SESSIONS"):
        with pytest.raises(ValidationError):
            Settings(**{field: 0})

        with pytest.raises(ValidationError):
            Settings(**{field: -10})


def test_settings_rate_limit_non_negative_validation():
    """IMPORT_UPLOAD_RATE_LIMIT_BYTES は 0 (無制限) を許容し、負数は拒否すること。"""
    s0 = Settings(IMPORT_UPLOAD_RATE_LIMIT_BYTES=0)
    assert s0.IMPORT_UPLOAD_RATE_LIMIT_BYTES == 0

    s_pos = Settings(IMPORT_UPLOAD_RATE_LIMIT_BYTES=1048576)
    assert s_pos.IMPORT_UPLOAD_RATE_LIMIT_BYTES == 1048576

    with pytest.raises(ValidationError):
        Settings(IMPORT_UPLOAD_RATE_LIMIT_BYTES=-1)


def test_settings_proxy_trusted_hosts_normalization():
    """PROXY_TRUSTED_HOSTS の前後の空白が正規化されること。"""
    s = Settings(PROXY_TRUSTED_HOSTS=" 127.0.0.1 , ::1 , 192.168.1.10 ")
    assert s.PROXY_TRUSTED_HOSTS == "127.0.0.1,::1,192.168.1.10"


def test_settings_cors_origins_parsing():
    """CORS_ORIGINS がカンマ区切り文字列でも List[str] でも正しくパースされること。"""
    s_str = Settings(CORS_ORIGINS="http://localhost:3000, https://sectortail.example.com ")
    assert s_str.CORS_ORIGINS == ["http://localhost:3000", "https://sectortail.example.com"]

    s_list = Settings(CORS_ORIGINS=["http://example.com", "http://test.local"])
    assert s_list.CORS_ORIGINS == ["http://example.com", "http://test.local"]


def test_settings_database_url_normalization():
    """sqlite:// ドライバ URL が sqlite+aiosqlite:// に自動変換されること。"""
    s_sqlite = Settings(DATABASE_URL="sqlite:///./data/test.db")
    assert s_sqlite.DATABASE_URL == "sqlite+aiosqlite:///./data/test.db"

    s_async = Settings(DATABASE_URL="sqlite+aiosqlite:///./data/test.db")
    assert s_async.DATABASE_URL == "sqlite+aiosqlite:///./data/test.db"


def test_settings_secret_key_security_check():
    """既知のプレースホルダーは is_default_secret == True となり、十分なランダムキーは False となること。"""
    s_default = Settings(SECRET_KEY="sectortail-secret-key-please-change-in-production")
    assert s_default.is_default_secret is True

    s_legacy = Settings(SECRET_KEY="sector-tail-secret-key-please-change-in-production")
    assert s_legacy.is_default_secret is True

    s_example = Settings(SECRET_KEY="change-me-to-a-random-secret-key-at-least-32-chars")
    assert s_example.is_default_secret is True

    s_secure = Settings(SECRET_KEY="a" * 48)
    assert s_secure.is_default_secret is False


def test_init_env_lifecycle(tmp_path: Path, monkeypatch):
    """scripts/init_env.py の初回生成と既存ファイル保護 (冪等性) を検証。"""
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
    """現在のリポジトリに対して check_config.check_configuration() が 0 件エラーでパスすること。"""
    errors = check_config.check_configuration()
    assert errors == [], f"Unexpected config check errors: {errors}"


def test_check_config_detects_ssot_violation(tmp_path: Path, monkeypatch):
    """APP_NAME が .env.example に混入した場合に SSOT 違反として検出されること。"""
    fake_example = tmp_path / ".env.example"
    fake_example.write_text(
        "APP_NAME=SectorTail\n"
        "APP_PORT=11443\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(check_config, "ENV_EXAMPLE_PATH", fake_example)

    errors = check_config.check_configuration()
    assert any("[SSOT violation]" in err and "APP_NAME" in err for err in errors)


def test_check_config_detects_sensitive_public_var(tmp_path: Path, monkeypatch):
    """NEXT_PUBLIC_* に機密キーワードが含まれている場合にセキュリティ警告として検出されること。"""
    fake_example = tmp_path / ".env.example"
    fake_example.write_text(
        "NEXT_PUBLIC_ADMIN_SECRET_TOKEN=abc\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(check_config, "ENV_EXAMPLE_PATH", fake_example)

    errors = check_config.check_configuration()
    assert any("[Security Risk]" in err and "NEXT_PUBLIC_ADMIN_SECRET_TOKEN" in err for err in errors)
