"""
Core configuration using pydantic-settings
"""
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Application
    APP_NAME: str = "Sector-Tail"
    APP_HOST: str = "0.0.0.0"
    APP_PORT: int = 11443
    APP_DEBUG: bool = False

    # Security
    SECRET_KEY: str = "sector-tail-secret-key-please-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 1440

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./data/sector_tail.db"

    # Bug Fix ③: CORS_ORIGINSをワイルドカードに変更し、あらゆる接続元を許可
    CORS_ORIGINS: List[str] = ["*"]

    # SFTP
    SFTP_PORT: int = 2222
    SFTP_HOST: str = "0.0.0.0"

    # Discord
    DISCORD_BOT_TOKEN: str = ""
    DISCORD_GUILD_ID: str = ""

    # CurseForge
    CURSEFORGE_API_KEY: str = ""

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

    # SSL
    SSL_CERTFILE: str = ""
    SSL_KEYFILE: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=True,
    )

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors(cls, v):
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",")]
        return v


settings = Settings()
