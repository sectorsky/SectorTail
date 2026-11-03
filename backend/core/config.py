"""
Core configuration using pydantic-settings
"""

import json
import warnings
from pathlib import Path
from typing import Any, ClassVar, List, Union

from pydantic import BaseModel, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# プロジェクトルート直下の絶対パス (このファイル core/config.py の 2 階層上)
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

# [修正] env_file をカレントディレクトリ非依存の絶対パスにする。
#   従来は相対パス ".env" だったため、起動時のカレントディレクトリ
#   (例: start-termux.sh が `cd backend` してから起動する場合) によって
#   参照先がプロジェクトルートの .env と食い違い、.env が読み込まれずに
#   デフォルトの SECRET_KEY にフォールバックする問題があった。
#   このファイル (core/config.py) の2つ上の階層 = プロジェクトルート直下の
#   .env を常に参照するようにする。
_ENV_FILE = _PROJECT_ROOT / ".env"

# [SSOT 一元管理] アプリケーション基本情報およびライセンス情報の正本ファイル。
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
    # Application
    APP_NAME: str = APP_NAME
    APP_HOST: str = "0.0.0.0"
    APP_PORT: int = 11443
    APP_DEBUG: bool = False

    # Security
    # [F-020] 既定値のまま本番モード (APP_DEBUG=false) で起動すると拒否される。
    # .env で必ずランダムな値に上書きすること (setup スクリプトが自動生成する)。
    SECRET_KEY: str = "sector-tail-secret-key-please-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 1440

    # [F-203] ProxyHeadersMiddleware の信頼ホスト (X-Forwarded-* を信頼する
    # プロキシの IP をカンマ区切りで指定)。既定はループバックのみで、
    # 同一マシンの Next.js rewrites / nginx 構成はそのまま動作する。
    # "*" は全クライアントの X-Forwarded-For を信頼し監査ログ IP の偽装を
    # 許すため使用しないこと (従来の既定挙動は "*" だったため設定で緩和可能)。
    PROXY_TRUSTED_HOSTS: str = "127.0.0.1,::1"

    # [今回追加] MFA (TOTP) / 再認証 / 期限付き権限の自動失効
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
    # [修正] .env 側 (.env.example) では sqlite:///... という同期ドライバの
    #   書式が使われている一方、database.py は create_async_engine() で
    #   非同期エンジンを構築しているため、そのままだと
    #   "asyncio extension requires an async driver" で起動失敗する。
    #   これまで .env が読み込まれず常にこの非同期デフォルト値が使われて
    #   いたため問題が表面化していなかった。下の parse_database_url で
    #   sqlite:// 系のURLは自動的に sqlite+aiosqlite:// に正規化する。
    DATABASE_URL: str = "sqlite+aiosqlite:///./data/sector_tail.db"

    # [F-019] CORS 許可オリジン。ワイルドカードは使用せず、開発用の既定
    # ホワイトリストのみ許可する。本番では .env の CORS_ORIGINS を
    # カンマ区切りの明示オリジンで上書きすること。
    # [修正] 型を `Union[str, List[str]]` にする。
    #   pydantic-settings は複合型 (List[str] 単体) を .env から読む際、
    #   値をまず json.loads() でデコードしようとし、失敗すると即エラーで
    #   起動を停止する。.env.example の書式であるカンマ区切り文字列
    #   ("http://a,http://b") は正当な JSON ではないため、これが原因で
    #   起動失敗していた。
    #   Union 型にすると、JSON デコードに失敗した場合は例外にせず生の
    #   文字列のまま下の parse_cors (mode="before" validator) に渡して
    #   くれるため、カンマ区切り書式をそのまま活かせる。
    CORS_ORIGINS: Union[str, List[str]] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:11443",
    ]

    # SFTP
    SFTP_PORT: int = 2222
    SFTP_HOST: str = "0.0.0.0"

    # Discord
    DISCORD_BOT_TOKEN: str = ""
    DISCORD_GUILD_ID: str = ""

    # CurseForge
    CURSEFORGE_API_KEY: str = ""

    # System Update (プログラム更新・オフラインZIP手動更新)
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

    # [今回追加: インポート刷新 Part 01 / REQ-027] インポート基盤の設定値。
    #   既定値は指示書 全体編 §F-4 の確定仕様。.env の IMPORT_* で上書き可能。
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
    # インポート GC の実行間隔 (秒)〔補完 C-11〕
    IMPORT_GC_INTERVAL_SECONDS: int = 60
    # 空きポート探索の走査上限 (既存デフォルト動作維持の範囲で設定可能化)
    IMPORT_PORT_SCAN_LIMIT: int = 200
    # アップロード帯域制限 (バイト/秒)。0 = 無制限
    IMPORT_UPLOAD_RATE_LIMIT_BYTES: int = 0

    # SSL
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

    # [修正] extra="ignore" を追加。
    #   プロジェクトルートの .env はフロントエンド (Next.js が process.env で
    #   直接参照する FRONTEND_PORT / NEXT_ALLOWED_ORIGINS 等) とバックエンドで
    #   共有されている。pydantic-settings の BaseSettings はデフォルトで
    #   extra="forbid" のため、Settings モデルに未定義のフロントエンド用の
    #   キーが .env に含まれているだけで ValidationError (extra_forbidden) と
    #   なり起動できなかった。extra="ignore" にして、モデルで定義していない
    #   キーは無視するようにする。
    model_config = SettingsConfigDict(
        env_file=_ENV_FILE,
        env_file_encoding="utf-8-sig",
        case_sensitive=True,
        extra="ignore",
    )

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors(cls, v):
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",") if origin.strip()]
        return v

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def parse_database_url(cls, v):
        # sqlite:// / sqlite+pysqlite:// (同期ドライバ) を
        # sqlite+aiosqlite:// (非同期ドライバ) に自動正規化する。
        # 他のDB (postgresql+asyncpg 等) はそのまま通す。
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

    # [F-020] 既定 SECRET_KEY (環境変数では上書きされない固定参照値)
    DEFAULT_SECRET_KEY: ClassVar[str] = "sector-tail-secret-key-please-change-in-production"

    # [修正] .env.example のプレースホルダー ("change-me-to-a-random-secret-key-
    #   at-least-32-chars") は DEFAULT_SECRET_KEY (Pythonコード側のハードコード
    #   デフォルト) と全く別の文字列だった。そのため setup-ubuntu.sh /
    #   setup-windows.ps1 が (誤って DEFAULT_SECRET_KEY の文字列と比較していた
    #   ために) ランダム値への置換に失敗していても、is_default_secret は
    #   .env.example のプレースホルダーをデフォルト値として検知できず、
    #   本番起動拒否ロジックが素通しになってしまう欠陥があった。
    #   既知のプレースホルダーを両方とも "デフォルトのまま" として扱うことで、
    #   セットアップスクリプト側の不具合が残っていても安全側に倒す。
    _KNOWN_PLACEHOLDER_SECRETS: ClassVar[set] = {
        "sector-tail-secret-key-please-change-in-production",
        "change-me-to-a-random-secret-key-at-least-32-chars",
    }

    @property
    def is_default_secret(self) -> bool:
        """SECRET_KEY が既定値 (プレースホルダー) のままかどうか (本番起動拒否の判定用)。"""
        return self.SECRET_KEY in self._KNOWN_PLACEHOLDER_SECRETS


settings = Settings()
