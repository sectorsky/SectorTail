"""
Pydantic schemas for request/response validation
"""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


# ── Auth ──────────────────────────────────────────────
class LoginRequest(BaseModel):
    username: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"

# ── User ──────────────────────────────────────────────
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
    id: str
    username: str
    display_name: str
    role: str
    is_active: bool
    allowed_servers: str
    language_preference: str
    created_at: datetime
    last_login: Optional[datetime]
    class Config:
        from_attributes = True

# ── Server ────────────────────────────────────────────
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
    # Forge 専用: バージョンを別フィールドで受け取る
    forge_version: Optional[str] = None
    # Paper 専用: ビルド番号
    paper_build: Optional[int] = None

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
    # Bedrock バージョン表示用
    bedrock_version: Optional[str] = None
    class Config:
        from_attributes = True

# ── Console ───────────────────────────────────────────
class ConsoleCommand(BaseModel):
    command: str

# ── Backup ────────────────────────────────────────────
class BackupCreate(BaseModel):
    name: str = ""

class BackupOut(BaseModel):
    id: str
    server_id: str
    name: str
    path: str
    size_bytes: int
    status: str
    created_at: datetime
    class Config:
        from_attributes = True

# ── Scheduled Task ────────────────────────────────────
class TaskCreate(BaseModel):
    server_id: Optional[str] = None
    name: str
    task_type: str
    cron_expression: str
    payload: str = "{}"
    is_enabled: bool = True

class TaskOut(BaseModel):
    id: str
    server_id: Optional[str]
    name: str
    task_type: str
    cron_expression: str
    payload: str
    is_enabled: bool
    last_run: Optional[datetime]
    created_at: datetime
    class Config:
        from_attributes = True

# ── Metrics ───────────────────────────────────────────
class MetricOut(BaseModel):
    timestamp: datetime
    cpu_percent: float
    memory_mb: float
    player_count: int
    tps: float
    class Config:
        from_attributes = True

# ── Audit Log ─────────────────────────────────────────
class AuditLogOut(BaseModel):
    id: int
    user_id: Optional[str]
    action: str
    target: str
    detail: str
    ip_address: str
    timestamp: datetime
    class Config:
        from_attributes = True

# ── File Transfer ─────────────────────────────────────
class FileTransferRequest(BaseModel):
    source_server_id: str
    destination_server_id: str
    source_path: str
    destination_path: str
    operation: str = "copy"  # copy / move
