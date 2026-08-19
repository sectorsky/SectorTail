"""
Pydantic スキーマ定義。

[今回修正]
  ・ServerTag 用の Create / Update / Out スキーマを追加。
    サーバー設定画面からの手動タグ管理 (新規追加 / 編集 / 削除) で利用する。
"""
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field, computed_field, field_serializer
def _ensure_utc_iso(dt: datetime | None) -> str | None:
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
    password: str = Field(..., min_length=1, max_length=128)
    display_name: str = ""
    role: str = "user"
    allowed_servers: str = "*"
    language_preference: str = ""
    # [今回追加] 権限レベル (1..100、小さいほど強い)。強度検証はサービス層で行う。
    permission_level: int = Field(default=100, ge=1, le=100)
class UserUpdate(BaseModel):
    display_name: Optional[str] = None
    role: Optional[str] = None
    is_active: Optional[bool] = None
    allowed_servers: Optional[str] = None
    password: Optional[str] = None
    language_preference: Optional[str] = None
    # [今回追加] 権限レベルの編集。admin ユーザーへの設定は無視される (常時 1)。
    permission_level: Optional[int] = Field(default=None, ge=1, le=100)
class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    username: str
    display_name: str
    role: str
    is_active: bool
    allowed_servers: str
    language_preference: str
    permission_level: int = 100
    created_at: datetime
    updated_at: Optional[datetime] = None
    last_login: Optional[datetime]
    @computed_field
    @property
    def status(self) -> str:
        """[今回追加] アカウント状態。is_active から導出する表示用フィールド。"""
        return "active" if self.is_active else "disabled"
    @field_serializer("created_at")
    def _ser_created_at(self, value: datetime) -> str:
        return _ensure_utc_iso(value)
    @field_serializer("updated_at")
    def _ser_updated_at(self, value: Optional[datetime]) -> Optional[str]:
        return _ensure_utc_iso(value)
    @field_serializer("last_login")
    def _ser_last_login(self, value: Optional[datetime]) -> Optional[str]:
        return _ensure_utc_iso(value)
class PasswordChangeSelf(BaseModel):
    """[今回追加] 自分自身のパスワード変更リクエスト。"""
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=1, max_length=128)
class PasswordChangeAdmin(BaseModel):
    """[今回追加] 管理者による他ユーザーのパスワード変更リクエスト。"""
    new_password: str = Field(..., min_length=1, max_length=128)
class ServerCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    display_name: str = ""
    server_type: str = "vanilla"
    mc_version: str = ""
    # [改修①] ここで指定したポートはサーバー作成直後に server.properties へ
    # 書き込まれる (services/server_properties.sync_server_properties)。
    # 未指定時は Java=25565 / Bedrock=19132 起点で空きポートが自動採番される。
    port: Optional[int] = Field(default=None, ge=1, le=65535)
    # [改修④] サブポート (Bedrock=server-portv6 / Java=query.port)。
    # 未指定 (None) の場合は Bedrock=port+1 / Java=port で server.properties を生成する。
    port_secondary: Optional[int] = Field(default=None, ge=1, le=65535)
    max_memory: str = "2G"
    min_memory: str = "1G"
    jvm_args: str = ""
    jar_file: str = "server.jar"
    # [改修①] 起動ファイル名 (Java=jar名 / Bedrock=実行ファイル名)。
    # 空文字の場合は後続ロジックで jar_file にフォールバックする。
    launch_file: str = ""
    motd: str = "A Minecraft Server"
    auto_restart: bool = False
    forge_version: Optional[str] = None
    paper_build: Optional[int] = None
    fabric_loader_version: Optional[str] = None
    fabric_installer_version: Optional[str] = None
    bedrock_manual_url: Optional[str] = None
    # NeoForge: 選択された NeoForge version 文字列
    # 例) "21.1.95" / "21.4.123-beta" 等。Maven の version とそのまま一致する。
    neoforge_version: Optional[str] = None
class ServerUpdate(BaseModel):
    display_name: Optional[str] = None
    server_type: Optional[str] = None
    mc_version: Optional[str] = None
    # [改修①] ポート変更時は routers/servers.py が server.properties へ即時同期する。
    port: Optional[int] = Field(default=None, ge=1, le=65535)
    # [改修④] サブポート (Bedrock=server-portv6 / Java=query.port) も個別に更新可能。
    port_secondary: Optional[int] = Field(default=None, ge=1, le=65535)
    max_memory: Optional[str] = None
    min_memory: Optional[str] = None
    jvm_args: Optional[str] = None
    # [改修③] Fabric loader / installer バージョン (jvm_args から分離した専用フィールド)。
    fabric_loader_version: Optional[str] = None
    fabric_installer_version: Optional[str] = None
    jar_file: Optional[str] = None
    # [改修①] 起動ファイル名を個別更新可能にする。
    launch_file: Optional[str] = None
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
    # [改修④] サブポート (Bedrock=server-portv6 / Java=query.port)。未設定は None。
    port_secondary: Optional[int] = None
    max_memory: str
    min_memory: str
    jvm_args: str
    # [改修③] Fabric loader / installer バージョン (jvm_args から分離した専用フィールド)。
    fabric_loader_version: str = ""
    fabric_installer_version: str = ""
    jar_file: str
    # [改修①] 起動ファイル名 (Java=jar名 / Bedrock=実行ファイル名)。
    launch_file: str = ""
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
    # [今回追加] サーバー最終起動日時 (UTC ISO 文字列)。未起動の場合は None。
    # サーバー詳細画面の「最終起動日時」表示で利用する。
    last_started_at: Optional[datetime] = None
    @field_serializer("created_at")
    def _ser_server_created_at(self, value: datetime) -> str:
        return _ensure_utc_iso(value)
    @field_serializer("last_started_at")
    def _ser_server_last_started_at(self, value: Optional[datetime]) -> Optional[str]:
        # naive datetime (SQLite 由来) を UTC と見なして ISO 化し、
        # フロントの new Date() がローカル時刻と誤解釈しないようにする。
        return _ensure_utc_iso(value)


# ────────────────────────────────────────────────────────────
# [今回追加] サーバータグ (手動付与) のスキーマ
# ────────────────────────────────────────────────────────────
class LaunchPreviewRequest(BaseModel):
    """[改修①] 起動コマンドプレビュー生成リクエスト。

    サーバー設定画面で編集中の値を用いて、実際に起動されるコマンドラインを
    リアルタイムに表示するために使用する。Bedrock 判定は server_type で行う。
    """
    server_type: str = "vanilla"
    launch_file: str = ""
    jar_file: str = ""
    min_memory: str = "1G"
    max_memory: str = "2G"
    jvm_args: str = ""
    java_path: str = "java"
class LaunchPreviewOut(BaseModel):
    """[改修①] 起動コマンドプレビュー (表示用)。"""
    argv: List[str]
    command: str
    edition: str  # "java" | "bedrock"
    notes: Dict[str, Any]


class ServerTagCreate(BaseModel):
    """サーバー設定画面からのタグ新規追加リクエスト。"""
    name: str = Field(..., min_length=1, max_length=64)
class ServerTagUpdate(BaseModel):
    """既存タグの名称変更リクエスト。"""
    name: str = Field(..., min_length=1, max_length=64)
class ServerTagOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    server_id: str
    name: str
    kind: str
    created_at: datetime
    @field_serializer("created_at")
    def _ser_server_tag_created_at(self, value: datetime) -> str:
        return _ensure_utc_iso(value)


class ConsoleCommand(BaseModel):
    command: str
class BackupCreate(BaseModel):
    name: str = ""
class BackupOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    server_id: str
    profile_id: Optional[str]
    profile_name: str = ""
    name: str
    path: str
    format: str = "zip"
    size_bytes: int
    status: str
    checksum_md5: str = ""
    checksum_sha256: str = ""
    checksum_verified: bool = False
    created_at: datetime
    @field_serializer("created_at")
    def _ser_backup_created_at(self, value: datetime) -> str:
        return _ensure_utc_iso(value)
class BackupProfileCreate(BaseModel):
    name: str
    target_include: str = "[]"
    target_exclude: str = "[]"
    max_keep_count: int = 0
    max_keep_bytes: int = 0
    max_keep_days: int = 0
    format: str = "zip"
    compression_mode: str = "preset"
    compression_preset: str = "medium"
    compression_level: int = 6
    pre_tasks: str = "[]"
    post_tasks: str = "[]"
    storage_path: str = ""
    storage_targets: str = "[]"
    retry_limit: int = 2
    storage_id: Optional[str] = None
    encryption_password: str = ""
class BackupProfileOut(BackupProfileCreate):
    model_config = ConfigDict(from_attributes=True)
    id: str
    server_id: str
    created_at: datetime
    @field_serializer("created_at")
    def _ser_profile_created_at(self, value: datetime) -> str:
        return _ensure_utc_iso(value)
class SchedulerProfileCreate(BaseModel):
    name: str
    trigger_type: str = "cron"
    trigger_config: str = "{}"
    tasks: str = "[]"
    is_enabled: bool = True
class SchedulerProfileOut(SchedulerProfileCreate):
    model_config = ConfigDict(from_attributes=True)
    id: str
    server_id: Optional[str]
    last_run: Optional[datetime]
    created_at: datetime
    @field_serializer("last_run")
    def _ser_last_run(self, value: Optional[datetime]) -> Optional[str]:
        return _ensure_utc_iso(value)
    @field_serializer("created_at")
    def _ser_scheduler_created_at(self, value: datetime) -> str:
        return _ensure_utc_iso(value)
class SchedulerCronPreviewRequest(BaseModel):
    """Cron プレビュー API 入力。fields があれば優先、無ければ cron 文字列を使う。"""
    cron: Optional[str] = None
    seconds: Optional[str] = "0"
    year: Optional[str] = "*"
    timezone: Optional[str] = ""
    fields: Optional[Dict[str, Any]] = None
    count: Optional[int] = 5

class SchedulerProfilePreviewRequest(BaseModel):
    """プロファイル全体プレビュー API 入力。"""
    trigger_type: Optional[str] = "composite"
    trigger_config: str = "{}"
    server_id: Optional[str] = None
    count: Optional[int] = 5

class SchedulerExternalEvent(BaseModel):
    """外部イベント (Webhook 等) 受信ペイロード。"""
    kind: str
    value: Optional[Any] = None
    server_id: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None

class StorageConfigCreate(BaseModel):
    name: str
    storage_type: str
    credentials: str = "{}"
    is_enabled: bool = True
    priority: int = 0
class StorageConfigOut(StorageConfigCreate):
    model_config = ConfigDict(from_attributes=True)
    id: str
    created_at: datetime
    @field_serializer("created_at")
    def _ser_storage_created_at(self, value: datetime) -> str:
        return _ensure_utc_iso(value)
class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    user_id: Optional[str]
    server_id: Optional[str]
    type: str
    status: str
    title: str
    message: str
    detail: str
    group_id: str
    progress: int
    created_at: datetime
    completed_at: Optional[datetime]
    @field_serializer("created_at")
    def _ser_notification_created_at(self, value: datetime) -> str:
        return _ensure_utc_iso(value)
    @field_serializer("completed_at")
    def _ser_completed_at(self, value: Optional[datetime]) -> Optional[str]:
        return _ensure_utc_iso(value)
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
    def _ser_task_last_run(self, value: Optional[datetime]) -> Optional[str]:
        return _ensure_utc_iso(value)
    @field_serializer("created_at")
    def _ser_task_created_at(self, value: datetime) -> str:
        return _ensure_utc_iso(value)
class MetricOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    timestamp: datetime
    cpu_percent: float
    memory_mb: float
    player_count: int
    tps: float
    @field_serializer("timestamp")
    def _ser_metric_timestamp(self, value: datetime) -> str:
        return _ensure_utc_iso(value)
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
    def _ser_audit_timestamp(self, value: datetime) -> str:
        return _ensure_utc_iso(value)
class FileTransferRequest(BaseModel):
    source_server_id: str
    destination_server_id: str
    source_path: str
    destination_path: str
    operation: str = "copy"



# ────────────────────────────────────────────────────────────
# [第3回追加] Discord 資格情報セット スキーマ
# ────────────────────────────────────────────────────────────
class DiscordCredentialSetCreate(BaseModel):
    """資格情報セットの新規作成リクエスト。

    - scope と server_id の整合性 (server スコープでは server_id 必須等) は
      サービス層でバリデーションする。
    - secret_value は機密値の平文。サービス層で encrypt_str() 経由で暗号化保存される。
      レスポンス (Out) では絶対に再表示しない。
    """
    name: str = Field(..., min_length=1, max_length=128)
    kind: str = Field(..., pattern=r"^(webhook|bot)$")
    scope: str = Field("global", pattern=r"^(global|server)$")
    server_id: Optional[str] = None
    secret_value: str = Field(..., min_length=1)
    default_channel_id: str = ""
    description: str = ""
    is_enabled: bool = True


class DiscordCredentialSetUpdate(BaseModel):
    """更新リクエスト。secret_value は空 / None のとき機密値変更なし。"""
    name: Optional[str] = None
    description: Optional[str] = None
    default_channel_id: Optional[str] = None
    is_enabled: Optional[bool] = None
    secret_value: Optional[str] = None  # 空文字 or None で「変更しない」


class DiscordCredentialSetInherit(BaseModel):
    """既存セットからの継承作成リクエスト。

    機密値は必ず再入力 (新しい値を渡す) させる。
    name / scope / server_id を新セット側で指定できる。
    """
    new_name: str = Field(..., min_length=1, max_length=128)
    new_secret_value: str = Field(..., min_length=1)
    description: Optional[str] = None
    default_channel_id: Optional[str] = None
    scope: Optional[str] = None
    server_id: Optional[str] = None
    is_enabled: bool = True


class DiscordCredentialSetOut(BaseModel):
    """API レスポンス用 (機密値は has_secret フラグのみ)。"""
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    kind: str
    scope: str
    server_id: Optional[str] = None
    has_secret: bool
    default_channel_id: str
    has_default_channel_id: bool
    description: str
    is_enabled: bool
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
