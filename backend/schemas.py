"""
Pydantic schemas for request/response validation

[TZ FIX] Root cause of 9-hour offset bug:
  SQLite stores DateTime(timezone=True) as plain text without offset info.
  SQLAlchemy reads it back as a *naive* datetime (no tzinfo).
  Pydantic serializes naive datetime as "2024-01-01T12:00:00" (no offset).
  JavaScript's new Date("2024-01-01T12:00:00") interprets that as LOCAL time.
  In a UTC+9 browser this adds 9h, then SettingsContext adds another 9h → +18h.

  Fix: custom Pydantic serializer that ensures every datetime field is
       returned with explicit UTC offset (+00:00 / Z), so JS always treats
       it as UTC and only the frontend display layer applies the user's TZ.
"""
from datetime import datetime, timezone
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_serializer


def _ensure_utc_iso(dt: datetime | None) -> str | None:
    """
    Convert a datetime to an ISO-8601 string with explicit UTC offset.

    - If dt is None → return None
    - If dt is timezone-aware (e.g. already UTC) → convert to UTC and format
    - If dt is naive (SQLite artifact) → assume UTC, attach +00:00

    Result is always "YYYY-MM-DDTHH:MM:SS+00:00" so that
    JavaScript's new Date(...) unambiguously parses it as UTC.
    """
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt.isoformat()


class LoginRequest(BaseModel):
    username: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    password: str = Field(..., min_length=6)
    display_name: str = ""
    role: str = "user"
    allowed_servers: str = "*"
    language_preference: str = ""


class UserUpdate(BaseModel):
    display_name: Optional[str] = None
    role: Optional[str] = None
    is_active: Optional[bool] = None
    allowed_servers: Optional[str] = None
    password: Optional[str] = None
    language_preference: Optional[str] = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    username: str
    display_name: str
    role: str
    is_active: bool
    allowed_servers: str
    language_preference: str
    created_at: datetime
    last_login: Optional[datetime]

    @field_serializer("created_at")
    def _ser_created_at(self, v: datetime) -> str:
        return _ensure_utc_iso(v)

    @field_serializer("last_login")
    def _ser_last_login(self, v: Optional[datetime]) -> Optional[str]:
        return _ensure_utc_iso(v)


class ServerCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    display_name: str = ""
    server_type: str = "vanilla"
    mc_version: str = ""
    port: Optional[int] = None
    max_memory: str = "2G"
    min_memory: str = "1G"
    jvm_args: str = ""
    jar_file: str = "server.jar"
    motd: str = "A Minecraft Server"
    auto_restart: bool = False
    forge_version: Optional[str] = None
    paper_build: Optional[int] = None
    fabric_loader_version: Optional[str] = None
    fabric_installer_version: Optional[str] = None
    bedrock_manual_url: Optional[str] = None


class ServerUpdate(BaseModel):
    display_name: Optional[str] = None
    server_type: Optional[str] = None
    mc_version: Optional[str] = None
    port: Optional[int] = None
    max_memory: Optional[str] = None
    min_memory: Optional[str] = None
    jvm_args: Optional[str] = None
    jar_file: Optional[str] = None
    motd: Optional[str] = None
    auto_restart: Optional[bool] = None
    eula_accepted: Optional[bool] = None
    discord_channel_id: Optional[str] = None
    discord_bot_token: Optional[str] = None
    dynmap_url: Optional[str] = None


class ServerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    display_name: str
    server_type: str
    mc_version: str
    java_version: str
    port: int
    max_memory: str
    min_memory: str
    jvm_args: str
    jar_file: str
    status: str
    auto_restart: bool
    eula_accepted: bool
    jar_ready: bool = False
    ghost: bool = False
    motd: str
    discord_channel_id: str
    dynmap_url: str
    created_at: datetime
    bedrock_version: Optional[str] = None

    @field_serializer("created_at")
    def _ser_created_at(self, v: datetime) -> str:
        return _ensure_utc_iso(v)


class ConsoleCommand(BaseModel):
    command: str


class BackupCreate(BaseModel):
    name: str = ""


class BackupOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    server_id: str
    name: str
    path: str
    size_bytes: int
    status: str
    created_at: datetime

    @field_serializer("created_at")
    def _ser_created_at(self, v: datetime) -> str:
        return _ensure_utc_iso(v)


class TaskCreate(BaseModel):
    server_id: Optional[str] = None
    name: str
    task_type: str
    cron_expression: str
    payload: str = "{}"
    is_enabled: bool = True


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    server_id: Optional[str]
    name: str
    task_type: str
    cron_expression: str
    payload: str
    is_enabled: bool
    last_run: Optional[datetime]
    created_at: datetime

    @field_serializer("last_run")
    def _ser_last_run(self, v: Optional[datetime]) -> Optional[str]:
        return _ensure_utc_iso(v)

    @field_serializer("created_at")
    def _ser_created_at(self, v: datetime) -> str:
        return _ensure_utc_iso(v)


class MetricOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    timestamp: datetime
    cpu_percent: float
    memory_mb: float
    player_count: int
    tps: float

    @field_serializer("timestamp")
    def _ser_timestamp(self, v: datetime) -> str:
        return _ensure_utc_iso(v)


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: Optional[str]
    action: str
    target: str
    detail: str
    ip_address: str
    timestamp: datetime

    @field_serializer("timestamp")
    def _ser_timestamp(self, v: datetime) -> str:
        return _ensure_utc_iso(v)


class FileTransferRequest(BaseModel):
    source_server_id: str
    destination_server_id: str
    source_path: str
    destination_path: str
    operation: str = "copy"
