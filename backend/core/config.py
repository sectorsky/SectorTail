"""
Core configuration using pydantic-settings
"""

import json
import warnings
from pathlib import Path
from typing import Any, ClassVar, List, Union

from pydantic import BaseModel, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# プロジェクトルート直下の絶対パス (core/config.py の 2 階層上)
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

# .env ファイルへの絶対パス (カレントディレクトリに依存せず常にプロジェクトルートを参照)
_ENV_FILE = _PROJECT_ROOT / ".env"

# アプリケーション基本情報およびライセンス情報の正本ファイル (Single Source of Truth)
_APP_INFO_FILE = _PROJECT_ROOT / "data" / "app-info.json"


class CopyrightConfig(BaseModel):
    holder: str
    year: int


class LocalizedText(BaseModel):
    ja: str
    en: str


class LicenseSummary(BaseModel):
    ja: str
    en: str


class LicenseConfig(BaseModel):
    spdx: str
    name: str
    name_ja: str
    url: str
    summary: LicenseSummary


class AppInfoConfig(BaseModel):
    name: str
    version: str
    logo: str
    copyright: CopyrightConfig
    tagline: LocalizedText
    description: LocalizedText
    license: LicenseConfig


def _load_app_info() -> dict[str, Any]:
    if not _APP_INFO_FILE.exists():
        raise RuntimeError(f"Required app info file not found: {_APP_INFO_FILE}")
    try:
        content = _APP_INFO_FILE.read_text(encoding="utf-8-sig")
        data = json.loads(content)
    except Exception as e:
        raise RuntimeError(f"Failed to parse app info file {_APP_INFO_FILE}: {e}") from e

    try:
        validated = AppInfoConfig.model_validate(data)
        return validated.model_dump()
    except Exception as e:
        raise RuntimeError(f"Invalid app info configuration in {_APP_INFO_FILE}: {e}") from e


APP_INFO: dict[str, Any] = _load_app_info()
APP_NAME: str = APP_INFO["name"]
APP_VERSION: str = APP_INFO["version"]


class Settings(BaseSettings):
    # Application (APP_NAME は data/app-info.json を正本とし、未設定時は自動補完されます)
    APP_NAME: str = APP_NAME
    APP_HOST: str = "0.0.0.0"
    APP_PORT: int = 11443
    APP_DEBUG: bool = False

    # Security
    # 本番運用 (APP_DEBUG=false) では既定プレースホルダーのままの起動は拒否されます。
    # .env で必ず暗号学的に安全なランダム値に上書きしてください。
    SECRET_KEY: str = "sectortail-secret-key-please-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 1440

    # ProxyHeadersMiddleware の信頼ホスト (X-Forwarded-* を解釈するプロキシの IP をカンマ区切りで指定)
    PROXY_TRUSTED_HOSTS: str = "127.0.0.1,::1"

    # MFA (TOTP) / 再認証 / 期限付き権限の自動失効設定
    MFA_ISSUER_NAME: str = APP_NAME
    # ログイン第 1 段階 (パスワード成功) 後に発行する MFA 入力待ちトークンの有効分数
    MFA_PENDING_TOKEN_TTL_MINUTES: int = 5
    # 高危険操作の再認証トークンの有効分数
    REAUTH_TOKEN_TTL_MINUTES: int = 5
    # 期限付き権限の失効チェック間隔 (秒)
    GRANT_EXPIRY_CHECK_INTERVAL_SECONDS: int = 60
    # 失効前通知を出す閾値 (分)。この時間以内に失効する grant が通知対象。
    GRANT_EXPIRY_NOTIFY_MINUTES: int = 60

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./data/sector_tail.db"

    # CORS 許可オリジン (カンマ区切り文字列またはリスト形式に対応)
    CORS_ORIGINS: Union[str, List[str]] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:11443",
    ]

    # SFTP
    SFTP_PORT: int = 2222
    SFTP_HOST: str = "0.0.0.0"

    # Discord (任意)
    DISCORD_BOT_TOKEN: str = ""
    DISCORD_GUILD_ID: str = ""

    # CurseForge (任意)
    CURSEFORGE_API_KEY: str = ""

    # System Update (プログラム更新・オフライン手動更新)
    GITHUB_REPO: str = "sectorsky/SectorTail"
    GITHUB_API_BASE_URL: str = "https://api.github.com"
    GITHUB_TOKEN: str = ""
    UPDATE_CHECK_CACHE_TTL: int = 7200
    UPDATE_MAX_ZIP_SIZE_MB: int = 250

    # Paths
    SERVERS_DIR: str = "./servers"
    BACKUP_DIR: str = "./backups"
    JAVA_DIR: str = "./java_runtimes"
    DATA_DIR: str = "./data"

    # Backup
    BACKUP_MAX_COUNT: int = 10

    # Metrics
    METRICS_INTERVAL_SECONDS: int = 10
    METRICS_RETENTION_DAYS: int = 30

    # サーバーインポート基盤の設定値
    # アーカイブのチャンクサイズ (バイト)。既定 8MiB
    IMPORT_CHUNK_SIZE_BYTES: int = 8388608
    # フォルダアップロードのセッションあたり並列数
    IMPORT_FOLDER_PARALLEL: int = 6
    # 同時インポートセッション数の上限
    IMPORT_MAX_SESSIONS: int = 3
    # 展開後の合計サイズ上限 (バイト)。既定 200GB
    IMPORT_MAX_EXTRACT_BYTES: int = 214748364800
    # 圧縮率異常の検知閾値 (倍)
    IMPORT_MAX_COMPRESSION_RATIO: int = 100
    # 申告容量に対する超過許容率 (%)
    IMPORT_DECLARE_TOLERANCE_PERCENT: int = 110
    # 無更新から interrupted 判定までの分数
    IMPORT_INTERRUPT_MINUTES: int = 30
    # 完了済みセッションの保持日数
    IMPORT_COMPLETED_RETENTION_DAYS: int = 7
    # インポート GC の実行間隔 (秒)
    IMPORT_GC_INTERVAL_SECONDS: int = 60
    # 空きポート探索の走査上限
    IMPORT_PORT_SCAN_LIMIT: int = 200
    # アップロード帯域制限 (バイト/秒)。0 = 無制限
    IMPORT_UPLOAD_RATE_LIMIT_BYTES: int = 0

    # SSL (任意)
    SSL_CERTFILE: str = ""
    SSL_KEYFILE: str = ""

    # Logging (5段階ログレベル制御・ローテーション設定)
    LOG_LEVEL: str = Field(default="INFO", validate_default=True)
    LOG_DIR: str = Field(default="logs", validate_default=True)
    LOG_RETENTION_DAYS: int = 14
    LOG_MAX_BYTES: int = 10485760

    _LOG_LEVEL_ALIASES: ClassVar[dict[str, str]] = {
        "FATAL": "CRITICAL",
        "CRITICAL": "CRITICAL",
        "ERROR": "ERROR",
        "WARN": "WARNING",
        "WARNING": "WARNING",
        "INFO": "INFO",
        "DEBUG": "DEBUG",
    }
    _LOG_LEVEL_NUMERIC: ClassVar[dict[int, str]] = {
        50: "CRITICAL",
        40: "ERROR",
        30: "WARNING",
        20: "INFO",
        10: "DEBUG",
    }

    # extra="ignore" により、フロントエンド専用設定などが .env に同居していても安全に読み込みます。
    model_config = SettingsConfigDict(
        env_file=_ENV_FILE,
        env_file_encoding="utf-8-sig",
        case_sensitive=True,
        extra="ignore",
    )

    @field_validator("APP_NAME", mode="before")
    @classmethod
    def normalize_app_name(cls, v: Any) -> str:
        if not v or not isinstance(v, str) or not v.strip():
            return APP_NAME
        return v.strip()

    @field_validator("MFA_ISSUER_NAME", mode="before")
    @classmethod
    def normalize_mfa_issuer_name(cls, v: Any) -> str:
        if not v or not isinstance(v, str) or not v.strip():
            return APP_NAME
        return v.strip()

    @field_validator("APP_PORT", "SFTP_PORT", mode="after")
    @classmethod
    def validate_port_range(cls, v: int) -> int:
        if not (1 <= v <= 65535):
            raise ValueError(f"Port must be between 1 and 65535, got {v}")
        return v

    @field_validator(
        "JWT_EXPIRE_MINUTES",
        "MFA_PENDING_TOKEN_TTL_MINUTES",
        "REAUTH_TOKEN_TTL_MINUTES",
        "GRANT_EXPIRY_CHECK_INTERVAL_SECONDS",
        "GRANT_EXPIRY_NOTIFY_MINUTES",
        "BACKUP_MAX_COUNT",
        "METRICS_INTERVAL_SECONDS",
        "METRICS_RETENTION_DAYS",
        "IMPORT_CHUNK_SIZE_BYTES",
        "IMPORT_FOLDER_PARALLEL",
        "IMPORT_MAX_SESSIONS",
        "IMPORT_MAX_EXTRACT_BYTES",
        "IMPORT_MAX_COMPRESSION_RATIO",
        "IMPORT_DECLARE_TOLERANCE_PERCENT",
        "IMPORT_INTERRUPT_MINUTES",
        "IMPORT_COMPLETED_RETENTION_DAYS",
        "IMPORT_GC_INTERVAL_SECONDS",
        "IMPORT_PORT_SCAN_LIMIT",
        mode="after",
    )
    @classmethod
    def validate_positive_integers(cls, v: int) -> int:
        if v <= 0:
            raise ValueError(f"Value must be greater than 0, got {v}")
        return v

    @field_validator("IMPORT_UPLOAD_RATE_LIMIT_BYTES", mode="after")
    @classmethod
    def validate_non_negative_rate_limit(cls, v: int) -> int:
        if v < 0:
            raise ValueError(f"Value must be non-negative (0 = unlimited), got {v}")
        return v

    @field_validator("PROXY_TRUSTED_HOSTS", mode="before")
    @classmethod
    def normalize_proxy_trusted_hosts(cls, v: Any) -> str:
        if isinstance(v, str):
            return ",".join(h.strip() for h in v.split(",") if h.strip())
        return "127.0.0.1,::1"

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors(cls, v: Any) -> Any:
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",") if origin.strip()]
        return v

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def parse_database_url(cls, v: Any) -> Any:
        # sqlite:// 形式を非同期ドライバ sqlite+aiosqlite:// に自動正規化
        if isinstance(v, str) and v.startswith("sqlite://") and "+aiosqlite" not in v:
            return v.replace("sqlite://", "sqlite+aiosqlite://", 1)
        if isinstance(v, str) and v.startswith("sqlite+pysqlite://"):
            return v.replace("sqlite+pysqlite://", "sqlite+aiosqlite://", 1)
        return v

    @field_validator("LOG_LEVEL", mode="before")
    @classmethod
    def parse_log_level(cls, v: Any) -> str:
        if v is None:
            return "INFO"
        if isinstance(v, int) and not isinstance(v, bool):
            return cls._LOG_LEVEL_NUMERIC.get(v, "INFO")
        if isinstance(v, str):
            cleaned = v.strip().upper()
            if not cleaned:
                return "INFO"
            if cleaned in cls._LOG_LEVEL_ALIASES:
                return cls._LOG_LEVEL_ALIASES[cleaned]
            warnings.warn(
                f"Unknown LOG_LEVEL={v!r}; falling back to 'INFO'.",
                RuntimeWarning,
                stacklevel=2,
            )
            return "INFO"
        return "INFO"

    @field_validator("LOG_DIR", mode="before")
    @classmethod
    def parse_log_dir(cls, v: Any) -> str:
        if v is None:
            raw_path = Path("logs")
        elif isinstance(v, Path):
            raw_path = v
        elif isinstance(v, str):
            stripped = v.strip()
            raw_path = Path(stripped) if stripped else Path("logs")
        else:
            raw_path = Path(str(v))

        if not raw_path.is_absolute():
            return str((_PROJECT_ROOT / raw_path).resolve())
        return str(raw_path.resolve())

    @field_validator("LOG_RETENTION_DAYS", "LOG_MAX_BYTES", mode="after")
    @classmethod
    def clamp_non_negative_log_ints(cls, v: int) -> int:
        return max(0, v)

    @field_validator("GITHUB_REPO", mode="before")
    @classmethod
    def normalize_github_repo(cls, v: Any) -> str:
        if isinstance(v, str):
            cleaned = v.strip().strip("/")
            return cleaned or "sectorsky/SectorTail"
        return "sectorsky/SectorTail"

    @field_validator("GITHUB_API_BASE_URL", mode="before")
    @classmethod
    def normalize_github_api_base_url(cls, v: Any) -> str:
        if isinstance(v, str):
            cleaned = v.strip().rstrip("/")
            return cleaned or "https://api.github.com"
        return "https://api.github.com"

    @field_validator("UPDATE_CHECK_CACHE_TTL", mode="after")
    @classmethod
    def clamp_update_cache_ttl(cls, v: int) -> int:
        return max(0, v)

    @field_validator("UPDATE_MAX_ZIP_SIZE_MB", mode="after")
    @classmethod
    def clamp_update_max_zip_size(cls, v: int) -> int:
        return max(1, v)

    @field_validator("SSL_CERTFILE", "SSL_KEYFILE", mode="before")
    @classmethod
    def normalize_ssl_paths(cls, v: Any) -> str:
        if isinstance(v, str):
            return v.strip()
        return ""

    # 既定 SECRET_KEY
    DEFAULT_SECRET_KEY: ClassVar[str] = "sectortail-secret-key-please-change-in-production"

    # 既知のプレースホルダー一覧 (本番起動拒否の判定用)
    _KNOWN_PLACEHOLDER_SECRETS: ClassVar[set] = {
        "sectortail-secret-key-please-change-in-production",
        "sector-tail-secret-key-please-change-in-production",
        "change-me-to-a-random-secret-key-at-least-32-chars",
    }

    @property
    def is_default_secret(self) -> bool:
        """SECRET_KEY が既定値 (プレースホルダー) のままかどうか (本番起動拒否の判定用)。"""
        return self.SECRET_KEY in self._KNOWN_PLACEHOLDER_SECRETS


settings = Settings()
