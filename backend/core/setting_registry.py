# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Single definition of which .env settings the app may change, and why the others stay in .env.
JA: .env の設定のうち、アプリ上で変更できるものと、.env に残すものおよびその理由を 1 か所で定義する。

EN: scripts/check_config.py reads this module in a CI job without the backend dependencies, so it must not
    import anything beyond the standard library.
JA: scripts/check_config.py が、バックエンドの依存を入れない CI ジョブでこのモジュールを読むため、標準ライブラリ
    以外を import しない。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Literal

SettingKind = Literal["int", "bool", "text", "choice", "secret"]
EnvOnlyReason = Literal["startup", "storage", "security", "update_source", "recovery", "frontend"]

_MIB = 1024 * 1024
_GIB = 1024 * _MIB
_TRUE_WORDS = frozenset({"true", "1", "yes", "on"})
_FALSE_WORDS = frozenset({"false", "0", "no", "off"})


@dataclass(frozen=True)
class AppSettingSpec:
    """
    EN: One setting that the app may change. The limits apply to changes made in the app, not to values from .env.
    JA: アプリ上で変更できる設定 1 件。範囲はアプリでの変更だけに適用し、.env の値には適用しない。
    """

    name: str
    kind: SettingKind
    minimum: int = 0
    maximum: int = 0
    choices: tuple[str, ...] = ()
    max_length: int = 0
    # EN: Protected settings need an administrator who has just confirmed their identity.
    # JA: 保護された設定の変更には、直前に本人確認を済ませた管理者であることが必要になる。
    protected: bool = False
    stored_as: str = ""
    # EN: Log settings have their own screen and administrator-only API, so the shared API leaves them out.
    # JA: ログの設定には専用の画面と管理者限定の API があるため、共通の API では扱わない。
    own_api: bool = False

    @property
    def key(self) -> str:
        """
        EN: Key of the app_settings row that holds the change.
        JA: 変更を保存する app_settings の行のキー。
        """
        return self.stored_as or self.name.lower()

    def parse(self, raw: Any) -> int | bool | str:
        """
        EN: Turn a submitted or stored value into its typed form. Raises ValueError when it is not acceptable.
        JA: 送信された値や保存済みの値を型付きの値に変換する。受け付けられない値では ValueError を送出する。
        """
        if self.kind == "bool":
            return self._parse_bool(raw)
        if self.kind == "int":
            return self._parse_int(raw)
        text = str("" if raw is None else raw).strip()
        if self.kind == "choice":
            if text not in self.choices:
                raise ValueError(f"{self.name} must be one of {self.choices}")
            return text
        if not text or len(text) > self.max_length or any(ord(char) < 32 or ord(char) == 127 for char in text):
            raise ValueError(f"{self.name} must be 1 to {self.max_length} printable characters")
        # EN: Secrets travel in HTTP headers, and authenticator apps split the issuer name at a colon.
        # JA: 秘密の値は HTTP ヘッダーで送られ、認証アプリは発行者名をコロンで区切って解釈する。
        if self.kind == "secret" and not re.fullmatch(r"[\x21-\x7e]+", text):
            raise ValueError(f"{self.name} must not contain spaces or non-ASCII characters")
        if self.kind == "text" and ":" in text:
            raise ValueError(f"{self.name} must not contain a colon")
        return text

    def _parse_bool(self, raw: Any) -> bool:
        word = str(raw).strip().lower()
        if word in _TRUE_WORDS:
            return True
        if word in _FALSE_WORDS:
            return False
        raise ValueError(f"{self.name} must be true or false")

    def _parse_int(self, raw: Any) -> int:
        text = str("" if raw is None else raw).strip()
        if isinstance(raw, bool) or not re.fullmatch(r"[+-]?[0-9]{1,18}", text):
            raise ValueError(f"{self.name} must be an integer")
        number = int(text)
        if not self.minimum <= number <= self.maximum:
            raise ValueError(f"{self.name} must be between {self.minimum} and {self.maximum}")
        return number

    @staticmethod
    def serialize(value: int | bool | str) -> str:
        """
        EN: Text form kept in app_settings.
        JA: app_settings に保存する文字列へ変換する。
        """
        return str(value).lower() if isinstance(value, bool) else str(value)


def _number(name: str, minimum: int, maximum: int, **options: Any) -> AppSettingSpec:
    return AppSettingSpec(name, "int", minimum=minimum, maximum=maximum, **options)


APP_SETTINGS: tuple[AppSettingSpec, ...] = (
    _number("BACKUP_MAX_COUNT", 1, 1000),
    _number("BACKUP_COMMAND_HOOK_TIMEOUT_SECONDS", 1, 3600),
    AppSettingSpec("BACKUP_ALLOW_PRIVATE_NETWORK", "bool", protected=True),
    _number("METRICS_INTERVAL_SECONDS", 5, 3600),
    # EN: Zero keeps the records forever, as it does for the setting of a single server.
    # JA: サーバーごとの設定と同じく、0 は無期限に残すことを表す。
    _number("METRICS_RETENTION_DAYS", 0, 3650, stored_as="metrics_retention_days_default"),
    AppSettingSpec("CURSEFORGE_API_KEY", "secret", max_length=512, protected=True),
    AppSettingSpec("GITHUB_TOKEN", "secret", max_length=512, protected=True),
    AppSettingSpec("SFTP_ENABLED", "bool", protected=True),
    _number("SFTP_PORT", 1024, 65535, protected=True),
    AppSettingSpec("SFTP_HOST", "choice", choices=("127.0.0.1", "0.0.0.0"), protected=True),
    _number("IMPORT_CHUNK_SIZE_BYTES", _MIB, 64 * _MIB),
    _number("IMPORT_FOLDER_PARALLEL", 1, 4),
    _number("IMPORT_MAX_EXTRACT_BYTES", _GIB, 10 * 1024 * _GIB),
    _number("IMPORT_MAX_COMPRESSION_RATIO", 10, 10_000),
    _number("IMPORT_MAX_ENTRIES", 1_000, 10_000_000),
    _number("IMPORT_DECLARE_TOLERANCE_PERCENT", 100, 200),
    _number("IMPORT_INTERRUPT_MINUTES", 5, 1440),
    _number("IMPORT_COMPLETED_RETENTION_DAYS", 1, 365),
    _number("IMPORT_GC_INTERVAL_SECONDS", 10, 3600),
    _number("IMPORT_PORT_SCAN_LIMIT", 10, 10_000),
    _number("SERVER_DOWNLOAD_CONNECT_TIMEOUT_SECONDS", 5, 300),
    _number("SERVER_DOWNLOAD_STALL_TIMEOUT_SECONDS", 10, 1800),
    _number("SERVER_DOWNLOAD_TOTAL_TIMEOUT_SECONDS", 60, 86_400),
    _number("UPDATE_CHECK_CACHE_TTL", 0, 86_400),
    _number("UPDATE_MAX_ZIP_SIZE_MB", 50, 2048),
    _number("JWT_EXPIRE_MINUTES", 15, 43_200, protected=True),
    AppSettingSpec("HSTS_ENABLED", "bool", protected=True),
    _number("HSTS_MAX_AGE", 0, 63_072_000, protected=True),
    AppSettingSpec("MFA_ISSUER_NAME", "text", max_length=64),
    _number("GRANT_EXPIRY_CHECK_INTERVAL_SECONDS", 10, 3600),
    _number("GRANT_EXPIRY_NOTIFY_MINUTES", 5, 10_080),
    AppSettingSpec(
        "LOG_LEVEL",
        "choice",
        choices=("DEBUG", "INFO", "WARN", "WARNING", "ERROR", "FATAL", "CRITICAL"),
        own_api=True,
    ),
    _number("LOG_RETENTION_DAYS", 0, 3650, own_api=True),
    _number("LOG_MAX_BYTES", 0, _GIB, own_api=True),
)

SPEC_BY_NAME: dict[str, AppSettingSpec] = {spec.name: spec for spec in APP_SETTINGS}
SPEC_BY_KEY: dict[str, AppSettingSpec] = {spec.key: spec for spec in APP_SETTINGS}

# EN: Passkey settings keep their own storage, where an empty value means "decide from the request".
# JA: パスキーの設定は専用の保存方法を使う。空の値が「リクエストから判断する」という意味を持つためである。
PASSKEY_SETTINGS: frozenset[str] = frozenset({"WEBAUTHN_RP_ID", "WEBAUTHN_RP_NAME", "WEBAUTHN_ORIGINS"})

# EN: Settings that only .env can change, with the reason shown on the settings screen.
# JA: .env でだけ変更できる設定と、設定画面に表示する理由。
ENV_ONLY_SETTINGS: dict[str, EnvOnlyReason] = {
    "APP_HOST": "startup",
    "APP_PORT": "startup",
    "APP_DEBUG": "startup",
    "SSL_CERTFILE": "startup",
    "SSL_KEYFILE": "startup",
    "SECTOR_TAIL_CONTAINER": "startup",
    "DATABASE_URL": "storage",
    "SERVERS_DIR": "storage",
    "BACKUP_DIR": "storage",
    "JAVA_DIR": "storage",
    "DATA_DIR": "storage",
    "LOG_DIR": "storage",
    "SECRET_KEY": "security",
    "JWT_ALGORITHM": "security",
    "COOKIE_SECURE_MODE": "security",
    "CORS_ORIGINS": "security",
    "PROXY_TRUSTED_HOSTS": "security",
    "MFA_PENDING_TOKEN_TTL_MINUTES": "security",
    "REAUTH_TOKEN_TTL_MINUTES": "security",
    "BACKUP_ALLOWED_LOCAL_ROOTS": "security",
    "GITHUB_REPO": "update_source",
    "GITHUB_API_BASE_URL": "update_source",
    "ADMIN_RECOVERY_TRIGGER_ENABLED": "recovery",
    "ADMIN_RECOVERY_TEMP_PASSWORD_TTL_MINUTES": "recovery",
    "FRONTEND_HOST": "frontend",
    "FRONTEND_PORT": "frontend",
    "NEXT_ALLOWED_ORIGINS": "frontend",
    "NEXT_PUBLIC_API_URL": "frontend",
    "NEXT_PUBLIC_WS_URL": "frontend",
    "NEXT_PUBLIC_LOG_LEVEL": "frontend",
}
