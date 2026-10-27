"""
Pydantic スキーマ定義。

[今回追加: グループ管理 / 委任管理]
  ・グループ管理: GroupCreate / GroupUpdate / GroupOut / GroupMembersSet /
    GroupRolesSet / GroupPermissionGrantSet。
  ・委任管理: DelegationRuleCreate / DelegationRuleUpdate / DelegationRuleOut。
    - max_permission_level は「管理可能ユーザーの最大 permission_level」。
      数値が小さいほど強いため、委任先が管理できるのは
      permission_level >= max_permission_level のユーザーのみ。
    - allowed_role_ids / allowed_permission_keys / allowed_server_ids で
      付与可能ロール・付与可能権限・管理可能サーバー範囲を限定する。

[今回修正: ロール管理基盤]
  ・Role / Permission / UserRole 系スキーマを追加。
    - RoleCreate / RoleUpdate / RoleOut
    - PermissionOut
    - UserRoleAssign (ユーザーへのロール割り当て一括更新)
  ・UserOut に roles / permissions を追加し、フロントで permission key に基づく
    表示制御 (ボタン活性/非活性) をできるようにする。

[過去修正]
  ・ServerTag 用の Create / Update / Out スキーマ (維持)
  ・User の permission_level / status / updated_at (維持)
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_serializer, model_validator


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
    # [今回改修] allowed_servers (ユーザー個別スコープ) は廃止。
    # アクセス可能なサーバーはロール単位 (RoleServerScope) のみで管理する。
    language_preference: str = ""
    # [既存] 権限レベル (1..100、小さいほど強い)。強度検証はサービス層で行う。
    permission_level: int = Field(default=100, ge=1, le=100)
    # [今回追加] 作成時に付与するロール ID の一覧 (任意)。
    # 未指定なら role 基本区分に応じたシステムロールがサービス層で自動割り当てされる。
    role_ids: Optional[List[str]] = None


class UserUpdate(BaseModel):
    display_name: Optional[str] = None
    role: Optional[str] = None
    is_active: Optional[bool] = None
    # [今回改修] allowed_servers (ユーザー個別スコープ) は廃止。
    password: Optional[str] = None
    language_preference: Optional[str] = None
    # [既存] 権限レベルの編集。admin ユーザーへの設定は無視される (常時 1)。
    permission_level: Optional[int] = Field(default=None, ge=1, le=100)


class RoleBrief(BaseModel):
    """[今回追加] UserOut に埋め込むための最小ロール情報。"""

    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    is_system_role: bool = False


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    username: str
    display_name: str
    role: str
    is_active: bool
    # [今回改修] allowed_servers (ユーザー個別スコープ) は廃止したため返却しない。
    language_preference: str
    permission_level: int = 100
    created_at: datetime
    updated_at: Optional[datetime] = None
    last_login: Optional[datetime]
    # [今回追加] このユーザーに割り当てられているロールと、そこから合算した permission key。
    # 一覧 API では routers/users.py がここに詰めてから返す。
    roles: List[RoleBrief] = []
    permissions: List[str] = []

    @computed_field
    @property
    def status(self) -> str:
        """[既存] アカウント状態。is_active から導出する表示用フィールド。"""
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
    """[既存] 自分自身のパスワード変更リクエスト。"""

    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=1, max_length=128)


class PasswordChangeAdmin(BaseModel):
    """[既存] 管理者による他ユーザーのパスワード変更リクエスト。"""

    new_password: str = Field(..., min_length=1, max_length=128)


# ────────────────────────────────────────────────────────────
# [今回追加] ロール管理基盤スキーマ
# ────────────────────────────────────────────────────────────
class RoleServerScopeSet(BaseModel):
    """ロールの「アクセス可能なサーバー」一括設定。

    ・allow_all=True  : 全サーバー許可 (server_ids は無視される)。
    ・allow_all=False : server_ids に列挙したサーバーのみ許可。空配列 = アクセスなし。
    """

    allow_all: bool = False
    server_ids: List[str] = Field(default_factory=list)


class RoleServerScopeOut(RoleServerScopeSet):
    role_id: str


class RoleCreate(BaseModel):
    """ロール新規作成リクエスト。

    permission_keys は permissions テーブルに既に登録された key の配列を渡す。
    未登録キーは routers/roles.py で 400 として拒否される。
    [今回追加] server_scope を同梱すると、ロール作成と同時に
    「アクセス可能なサーバー」も設定される (省略時はデフォルト: 全サーバー許可)。
    """

    name: str = Field(..., min_length=1, max_length=64)
    description: str = Field("", max_length=256)
    permission_keys: List[str] = Field(default_factory=list)
    # [今回追加] 作成時に設定する「アクセス可能なサーバー」(任意)。
    server_scope: Optional[RoleServerScopeSet] = None


class RoleUpdate(BaseModel):
    """ロール編集リクエスト。

    ・name はシステムロールでは変更禁止 (サービス層でチェック)。
    ・permission_keys が None なら権限は据え置き、[] を渡すと全解除。
    """

    name: Optional[str] = Field(default=None, min_length=1, max_length=64)
    description: Optional[str] = Field(default=None, max_length=256)
    permission_keys: Optional[List[str]] = None


class RoleOut(BaseModel):
    """ロール詳細レスポンス。permissions は permission key の一覧。"""

    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    description: str
    is_system_role: bool
    created_at: datetime
    updated_at: Optional[datetime] = None
    permissions: List[str] = []
    # [表示用] 何ユーザーに割り当てられているか (削除時の警告表示用)。
    user_count: int = 0
    # [今回改修⑤] ロールのサーバースコープを応答に含める。
    # ルーター (routers/roles.py) 側では既に同梱しているが、本フィールドが
    # 未定義だったためシリアライズ時に破棄され、管理画面の「アクセス可能な
    # サーバー」列が常に「アクセスなし」と表示される不具合の原因となっていた。
    server_scope: Optional[dict] = None

    @field_serializer("created_at")
    def _ser_role_created_at(self, value: datetime) -> str:
        return _ensure_utc_iso(value)

    @field_serializer("updated_at")
    def _ser_role_updated_at(self, value: Optional[datetime]) -> Optional[str]:
        return _ensure_utc_iso(value)


class PermissionOut(BaseModel):
    """permission key 一覧レスポンス (ロール編集画面のチェックボックス生成用)。"""

    model_config = ConfigDict(from_attributes=True)
    id: str
    key: str
    description: str


class UserRoleAssign(BaseModel):
    """ユーザーへのロール割り当て一括更新リクエスト。

    role_ids に含まれるロールだけをユーザーに残す (含まれないロールは解除)。
    ・admin システムロールを外そうとするような要求は routers/users.py 側で個別
      バリデートする (最後の admin 保護と同様に「最後のシステム admin 解除」を防ぐ)。
    """

    role_ids: List[str] = Field(default_factory=list)


ServerCategoryLiteral = Literal["official", "mod", "plugin", "proxy", "hybrid"]
ServerTypeLiteral = Literal[
    "vanilla",
    "bedrock",
    "forge",
    "neoforge",
    "fabric",
    "paper",
    "purpur",
    "folia",
    "velocity",
    "bungeecord",
    "youer",
]

_SCHEMA_SERVER_CATEGORY_MAP: Dict[str, str] = {
    "vanilla": "official",
    "bedrock": "official",
    "forge": "mod",
    "neoforge": "mod",
    "fabric": "mod",
    "paper": "plugin",
    "purpur": "plugin",
    "folia": "plugin",
    "velocity": "proxy",
    "bungeecord": "proxy",
    "youer": "hybrid",
}


class ServerCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    display_name: str = ""
    server_type: str = "vanilla"
    mc_version: str = ""
    port: Optional[int] = Field(default=None, ge=1, le=65535)
    port_secondary: Optional[int] = Field(default=None, ge=1, le=65535)
    metrics_retention_days: Optional[int] = Field(default=None, ge=0, le=3650)
    max_memory: str = "2G"
    min_memory: str = "1G"
    jvm_args: str = ""
    jar_file: str = "server.jar"
    launch_file: str = ""
    motd: str = "A Minecraft Server"
    auto_restart: bool = False
    forge_version: Optional[str] = None
    paper_build: Optional[int] = None
    purpur_build: Optional[str] = None
    folia_build: Optional[int] = None
    velocity_build: Optional[int] = None
    youer_build: Optional[str] = None
    build: Optional[str] = None
    fabric_loader_version: Optional[str] = None
    fabric_installer_version: Optional[str] = None
    bedrock_manual_url: Optional[str] = None
    neoforge_version: Optional[str] = None
    # [TSK-06] RCON 連携 (Java 版のみ)。None = サーバー既定 (有効 / 25575 / 自動生成)。
    rcon_enabled: Optional[bool] = None
    rcon_port: Optional[int] = Field(default=None, ge=1, le=65535)
    java_version: Optional[str] = None


class ServerUpdate(BaseModel):
    display_name: Optional[str] = None
    server_type: Optional[str] = None
    mc_version: Optional[str] = None
    port: Optional[int] = Field(default=None, ge=1, le=65535)
    port_secondary: Optional[int] = Field(default=None, ge=1, le=65535)
    max_memory: Optional[str] = None
    min_memory: Optional[str] = None
    jvm_args: Optional[str] = None
    fabric_loader_version: Optional[str] = None
    fabric_installer_version: Optional[str] = None
    jar_file: Optional[str] = None
    launch_file: Optional[str] = None
    motd: Optional[str] = None
    auto_restart: Optional[bool] = None
    eula_accepted: Optional[bool] = None
    discord_channel_id: Optional[str] = None
    discord_bot_token: Optional[str] = None
    dynmap_url: Optional[str] = None
    # [TSK-06] RCON 連携 (Java 版のみ)。パスワードは更新不可 (再生成 API を使用)。
    rcon_enabled: Optional[bool] = None
    rcon_port: Optional[int] = Field(default=None, ge=1, le=65535)
    java_version: Optional[str] = None


class ServerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    display_name: str
    server_type: str
    category: str = ""
    mc_version: str
    java_version: Optional[str] = None
    port: int
    port_secondary: Optional[int] = None
    max_memory: str
    min_memory: str
    jvm_args: str
    fabric_loader_version: str = ""
    fabric_installer_version: str = ""
    jar_file: str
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
    last_started_at: Optional[datetime] = None
    # [TSK-06] RCON 設定。パスワード本体は絶対に返さず、設定済みフラグのみ返却する。
    rcon_enabled: bool = False  # [TSK-02] シリアライズ時の既定も OFF に統一
    rcon_port: Optional[int] = None
    rcon_password_set: bool = False

    @model_validator(mode="after")
    def _populate_server_category(self) -> "ServerOut":
        if not self.category:
            self.category = _SCHEMA_SERVER_CATEGORY_MAP.get((self.server_type or "").lower(), "official")
        return self

    @field_serializer("created_at")
    def _ser_server_created_at(self, value: datetime) -> str:
        return _ensure_utc_iso(value)

    @field_serializer("last_started_at")
    def _ser_server_last_started_at(self, value: Optional[datetime]) -> Optional[str]:
        return _ensure_utc_iso(value)


# ────────────────────────────────────────────────────────────
# [既存] サーバータグ / 起動プレビュー / ダウンロードURLプレビュー
# ────────────────────────────────────────────────────────────
class LaunchPreviewRequest(BaseModel):
    server_type: str = "vanilla"
    launch_file: str = ""
    jar_file: str = ""
    min_memory: str = "1G"
    max_memory: str = "2G"
    jvm_args: str = ""
    java_path: Optional[str] = None
    java_version: Optional[str] = None


class LaunchPreviewOut(BaseModel):
    argv: List[str]
    command: str
    edition: str
    notes: Dict[str, Any]


class DownloadPreviewRequest(BaseModel):
    server_type: str
    version: str = ""
    mc_version: Optional[str] = None
    build: Optional[str] = None
    paper_build: Optional[int] = None
    forge_version: Optional[str] = None
    neoforge_version: Optional[str] = None
    loader_version: Optional[str] = None
    installer_version: Optional[str] = None
    fabric_loader_version: Optional[str] = None
    fabric_installer_version: Optional[str] = None
    bedrock_manual_url: Optional[str] = None


class DownloadPreviewOut(BaseModel):
    server_type: str
    category: str
    version: str
    download_url: str
    filename: str = ""


class ServerTypeMetadataOut(BaseModel):
    server_type: str
    category: str
    label: str


class ServerTypesCatalogOut(BaseModel):
    categories: List[str]
    by_category: Dict[str, List[str]]
    category_map: Dict[str, str]
    types: List[ServerTypeMetadataOut]


class ServerTagCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=64)


class ServerTagUpdate(BaseModel):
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
    cron: Optional[str] = None
    seconds: Optional[str] = "0"
    year: Optional[str] = "*"
    timezone: Optional[str] = ""
    fields: Optional[Dict[str, Any]] = None
    count: Optional[int] = 5


class SchedulerProfilePreviewRequest(BaseModel):
    trigger_type: Optional[str] = "composite"
    trigger_config: str = "{}"
    server_id: Optional[str] = None
    count: Optional[int] = 5


class SchedulerExternalEvent(BaseModel):
    kind: str
    value: Optional[Any] = None
    server_id: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


# [今回改修: 残骸削除] StorageConfigCreate / StorageConfigOut を削除。
# models.StorageConfig 自体を削除したため、対応する Pydantic スキーマも除去する
# (どのルーターからも参照されていなかったデッドコード)。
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
    """[今回改修: 監査 Phase0 / 改修9] メトリクス応答スキーマ。

    - timestamp / sampled_at / collected_at は UTC ISO-8601 (+00:00 付き) で返す。
    - 各指標 (cpu_percent, memory_mb, player_count, tps, mspt, tick_lag_ms) は
      nullable。単位: cpu_percent=% / memory_mb=MB / tps=tick per second /
      mspt=milliseconds / tick_lag_ms=milliseconds。
    - collection_status / error_code / tps_status によりデータ品質を明示する。
    """

    model_config = ConfigDict(from_attributes=True)
    timestamp: datetime
    sampled_at: datetime
    collected_at: Optional[datetime] = None
    duration_ms: Optional[int] = None
    cpu_percent: Optional[float] = None
    memory_mb: Optional[float] = None
    player_count: Optional[int] = None
    tps: Optional[float] = None
    mspt: Optional[float] = None
    tick_lag_ms: Optional[float] = None
    # [今回追加: 監査 Phase1 / ダッシュボード改修3, 4, 5, C-13] 拡張指標。
    # 単位: host_*= % / disk_free_mb=MB / *_kbps=KB/s / *_count=個 / world_size_mb=MB。
    # 取得不能は None のまま返し、各 *_status で理由を表現する。
    player_max: Optional[int] = None
    host_cpu_percent: Optional[float] = None
    host_memory_percent: Optional[float] = None
    disk_used_percent: Optional[float] = None
    disk_free_mb: Optional[float] = None
    disk_read_kbps: Optional[float] = None
    disk_write_kbps: Optional[float] = None
    net_sent_kbps: Optional[float] = None
    net_recv_kbps: Optional[float] = None
    io_wait_percent: Optional[float] = None
    entity_count: Optional[int] = None
    tile_entity_count: Optional[int] = None
    world_size_mb: Optional[float] = None
    loaded_chunks_count: Optional[int] = None
    host_status: str = "not_measured"
    disk_status: str = "not_measured"
    io_status: str = "not_measured"
    net_status: str = "not_measured"
    iowait_status: str = "not_measured"
    world_probe_status: str = "not_measured"
    server_state: str = "running"
    collection_status: str = "ok"
    error_code: Optional[str] = None
    error_message: str = ""
    tps_status: str = "not_measured"
    # [第7回追加: 監査 F-14/F-16] JVM / ワールド高度指標。
    # 単位: jvm_heap_*=MB / gc_time_ms=ms (JVM 起動からの累積) /
    # world_load_time_ms=ms。取得不能は None + jvm_status/jvm_error_code。
    jvm_heap_used_mb: Optional[float] = None
    jvm_heap_max_mb: Optional[float] = None
    gc_time_ms: Optional[float] = None
    world_load_time_ms: Optional[float] = None
    jvm_status: str = "not_measured"
    jvm_error_code: Optional[str] = None

    @field_serializer("timestamp")
    def _ser_metric_timestamp(self, value: datetime) -> str:
        return _ensure_utc_iso(value)

    @field_serializer("sampled_at")
    def _ser_metric_sampled_at(self, value: datetime) -> str:
        return _ensure_utc_iso(value)

    @field_serializer("collected_at")
    def _ser_metric_collected_at(self, value: Optional[datetime]) -> Optional[str]:
        return _ensure_utc_iso(value) if value is not None else None


class MetricsResponseOut(BaseModel):
    """[今回追加: 監査 改修9] GET /api/metrics/{server_id} のレスポンス契約。

    [第5回拡張: 改修2] ページング強化。total (総件数推定) / next_cursor /
    sort / since / until (集計範囲) を追加。既存クライアントは追加フィールドを
    無視できるため後方互換を維持する。"""

    model_config = ConfigDict(from_attributes=True)
    server_id: str
    granularity: str = "raw"
    count: int
    total: int = 0
    has_more: bool = False
    next_cursor: Optional[str] = None
    sort: str = "asc"
    since: Optional[datetime] = None
    until: Optional[datetime] = None
    metrics: List[MetricOut]

    @field_serializer("since", "until")
    def _ser_resp_bounds(self, value: Optional[datetime]) -> Optional[str]:
        return _ensure_utc_iso(value) if value is not None else None


class MetricAggregateOut(BaseModel):
    """[今回追加: 監査 Phase1 / ダッシュボード改修1] 1 指標の期間集計。
    欠測 (None) は集計から除外し、0 へ置換しない。実測が 0 件なら全て None。"""

    avg: Optional[float] = None
    min: Optional[float] = None
    max: Optional[float] = None
    p95: Optional[float] = None
    latest: Optional[float] = None
    measured_count: int = 0
    missing_count: int = 0


class DataQualityOut(BaseModel):
    """[今回追加: 改修1] サンプル数・欠測数・欠測率・最終収集時刻。"""

    total: int = 0
    ok: int = 0
    partial: int = 0
    failed: int = 0
    not_running: int = 0
    unreachable: int = 0
    other: int = 0
    missing_samples: int = 0
    missing_rate: Optional[float] = None
    last_collected_at: Optional[datetime] = None
    truncated: bool = False

    @field_serializer("last_collected_at")
    def _ser_last_collected(self, value: Optional[datetime]) -> str | None:
        return _ensure_utc_iso(value)


class UptimeSummaryOut(BaseModel):
    """[今回追加: 改修6] サンプル間隔ベースの稼働時間集計。
    availability_percent が計算不能な場合は None + unavailable_reason (理由コード)。"""

    running_seconds: float = 0.0
    stopped_seconds: float = 0.0
    error_seconds: float = 0.0
    unreachable_seconds: float = 0.0
    unobserved_seconds: float = 0.0
    availability_percent: Optional[float] = None
    unavailable_reason: Optional[str] = None


class MetricsSummaryOut(BaseModel):
    """[今回追加: 改修1, 6] GET /api/metrics/{server_id}/summary のレスポンス契約。"""

    model_config = ConfigDict(from_attributes=True)
    server_id: str
    since: datetime
    until: datetime
    nominal_interval_seconds: int = 10
    granularity: str = "raw"
    sample_count: int = 0
    aggregates: Dict[str, MetricAggregateOut]
    data_quality: DataQualityOut
    uptime: UptimeSummaryOut

    @field_serializer("since", "until")
    def _ser_summary_bounds(self, value: datetime) -> str:
        return _ensure_utc_iso(value)


class MetricCapability(BaseModel):
    """[今回追加: 改修2, 3, 4, 5] 1 指標の計測能力。
    supported=false の場合、reason (理由コード) を UI が翻訳表示する。
    note は supported=true でも注意事項を示す補助コード (例: Carpet MOD が必要)。"""

    supported: bool
    reason: Optional[str] = None
    note: Optional[str] = None


class MetricsCapabilitiesOut(BaseModel):
    """[今回追加: 改修2,3,4,5] エディション×プラットフォームの計測能力情報。"""

    server_id: Optional[str] = None
    platform: str = ""
    edition: str = ""
    metrics: Dict[str, MetricCapability]
    # [第7回追加: F-14/F-16] 連携方式 (console/rcon/jmx/plugin) ごとの対応状態。
    integrations: Dict[str, MetricCapability] = {}


class ServerSummaryItemOut(BaseModel):
    """[今回追加: 改修7] 全サーバー最新状態サマリーの 1 行分。"""

    model_config = ConfigDict(from_attributes=True)
    server_id: str
    name: str
    display_name: str = ""
    server_type: str = "vanilla"
    status: str = "unknown"
    latest: Optional[MetricOut] = None
    threshold_alerts: List[str] = []
    data_missing: bool = False
    data_missing_reason: Optional[str] = None
    last_sampled_at: Optional[datetime] = None

    @field_serializer("last_sampled_at")
    def _ser_summary_sampled(self, value: Optional[datetime]) -> str | None:
        return _ensure_utc_iso(value)


class DailyUUTrendItem(BaseModel):
    """[第8回追加: F-17] 日次 UU 推移アイテム。"""

    date: str
    uu: int
    new_count: int
    returning_count: int


class PlayerAnalysisOut(BaseModel):
    """[第3回追加: 改修1] プレイヤー分析。
    個人識別子は保存しない。ユニークユーザー数・初回/再訪は本フェーズ非対象。"""

    """[第3回追加 / 第8回拡張: 監査 F-17/F-42] プレイヤー分析。
    個人識別子は平文で保存しない。管理者が同意した期間のみソルト付きハッシュで集計。"""
    model_config = ConfigDict(from_attributes=True)
    server_id: str
    since: datetime
    until: datetime
    avg_concurrent: Optional[float] = None
    max_concurrent: Optional[int] = None
    latest_concurrent: Optional[int] = None
    measured_count: int = 0
    peak_concurrent: Optional[int] = None
    peak_at: Optional[datetime] = None
    peak_hour: Optional[int] = None
    peak_hour_avg: Optional[float] = None
    session_count: int = 0
    avg_session_seconds: Optional[float] = None
    unavailable_reason: Optional[str] = None

    # [第8回追加: F-17/F-42] プライバシー配慮型詳細分析フィールド
    detailed_analytics_enabled: bool = False
    consent_required: bool = True
    daily_uu: Optional[int] = None
    weekly_uu: Optional[int] = None
    monthly_uu: Optional[int] = None
    period_uu: Optional[int] = None
    new_players_count: int = 0
    returning_players_count: int = 0
    new_ratio: float = 0.0
    returning_ratio: float = 0.0
    avg_playtime_seconds: Optional[float] = None
    daily_uu_trend: List[DailyUUTrendItem] = []
    salt_rotated_at: Optional[str] = None

    @field_serializer("since", "until", "peak_at")
    def _ser_pa_bounds(self, value: Optional[datetime]) -> Optional[str]:
        return _ensure_utc_iso(value) if value is not None else None


class PlayerDetailSettingsIn(BaseModel):
    enabled: bool


class PlayerDetailSettingsOut(BaseModel):
    enabled: bool
    retention_days: int
    salt_rotated_at: Optional[str] = None


class OrgSummaryItemOut(BaseModel):
    server_id: str
    name: str
    display_name: str
    running: bool
    player_count: Optional[int] = None
    cpu_percent: Optional[float] = None
    memory_mb: Optional[float] = None
    tps: Optional[float] = None
    last_sampled_at: Optional[str] = None


class OrgSummaryOut(BaseModel):
    generated_at: str
    server_count: int
    running_count: int
    overall_uptime_percent: float
    total_online_players: int
    total_concurrent_players: int
    total_memory_mb: float
    avg_cpu_percent: Optional[float] = None
    total_cpu_percent: Optional[float] = None
    window_hours: int
    excluded_servers: int
    servers: List[OrgSummaryItemOut]


class HeatmapCellOut(BaseModel):
    """[第3回追加: 改修2] 曜日×時間ヒートマップの 1 セル (UTC バケット)。"""

    weekday: int  # 0=月 〜 6=日
    hour: int  # 0-23
    avg: float
    max: float
    min: float
    count: int


class HeatmapOut(BaseModel):
    """[第3回追加: 改修2] ヒートマップ応答。
    セル分類は UTC 基準 (DST の影響を受けない)。ローカル TZ への変換と
    DST ポリシー (欠落=観測なし / 二重=同一セル加重平均) は FE の表示責務。"""

    model_config = ConfigDict(from_attributes=True)
    server_id: str
    field: str = "player_count"
    unit: str = "count"
    timezone_basis: str = "UTC"
    since: datetime
    until: datetime
    cells: List[HeatmapCellOut] = []
    max_value: Optional[float] = None
    measured_count: int = 0
    missing_count: int = 0

    @field_serializer("since", "until")
    def _ser_hm_bounds(self, value: datetime) -> str:
        return _ensure_utc_iso(value)


class CompareSeriesOut(BaseModel):
    """[第3回追加: 改修3] 複数サーバー比較の 1 サーバー分の系列。"""

    model_config = ConfigDict(from_attributes=True)
    server_id: str
    name: str = ""
    display_name: str = ""
    count: int = 0
    metrics: List[MetricOut] = []


class MetricsCompareOut(BaseModel):
    """[第3回追加: 改修3] 複数サーバー比較応答。
    権限の無いサーバーは series に含めず excluded_servers で件数のみ示す。"""

    model_config = ConfigDict(from_attributes=True)
    metric: str = "player_count"
    normalize: str = "none"
    since: datetime
    until: datetime
    series: List[CompareSeriesOut] = []
    excluded_servers: int = 0

    @field_serializer("since", "until")
    def _ser_cmp_bounds(self, value: datetime) -> str:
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
    """[今回改修] サーバー間転送ジョブの開始リクエスト。

    ファイル管理統合に伴い、単一パス (source_path/destination_path) から
    複数パス (paths) + 転送先ディレクトリ (destination_dir) 指定へ変更した。
    旧フィールドは後方互換のため残し、指定された場合は paths/destination_dir
    へ正規化する。

    - paths: 転送対象 (ファイル/ディレクトリ混在・複数選択可)。
    - destination_dir: 転送先ディレクトリ (FM UI で選択)。
      各パスは destination_dir/<basename> へ書き込まれる。
    - conflict_strategy: 重複時の競合解決方法。
      overwrite_delete (削除して上書き) / overwrite (上書き) / skip (重複除外)。
    """

    source_server_id: str
    destination_server_id: str
    paths: List[str] = []
    destination_dir: str = ""
    operation: str = "copy"
    conflict_strategy: str = "overwrite"
    # 後方互換 (旧 API 呼び出し元向け)。
    source_path: Optional[str] = None
    destination_path: Optional[str] = None

    @model_validator(mode="after")
    def _normalize_legacy_fields(self):
        # 旧形式 (source_path / destination_path) が来た場合は新形式へ変換する。
        if not self.paths and self.source_path:
            self.paths = [self.source_path]
            if self.destination_path:
                # 旧仕様は「destination_path = 書き込み先フルパス」だった。
                # 新仕様の destination_dir + basename へ分解する。
                dst = self.destination_path.replace("\\", "/")
                self.destination_dir = dst.rsplit("/", 1)[0] if "/" in dst else ""
        return self


class TransferConflictCheckRequest(BaseModel):
    """[今回追加] 転送先ディレクトリ内の同名競合検出リクエスト。"""

    destination_server_id: str
    destination_dir: str = ""
    names: List[str] = []


# ────────────────────────────────────────────────────────────
# [第3回追加] Discord 資格情報セット スキーマ (既存維持)
# ────────────────────────────────────────────────────────────
class DiscordCredentialSetCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    kind: str = Field(..., pattern=r"^(webhook|bot)$")
    scope: str = Field("global", pattern=r"^(global|server)$")
    server_id: Optional[str] = None
    secret_value: str = Field(..., min_length=1)
    default_channel_id: str = ""
    description: str = ""
    is_enabled: bool = True


class DiscordCredentialSetUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    default_channel_id: Optional[str] = None
    is_enabled: Optional[bool] = None
    secret_value: Optional[str] = None


class DiscordCredentialSetInherit(BaseModel):
    new_name: str = Field(..., min_length=1, max_length=128)
    new_secret_value: str = Field(..., min_length=1)
    description: Optional[str] = None
    default_channel_id: Optional[str] = None
    scope: Optional[str] = None
    server_id: Optional[str] = None
    is_enabled: bool = True


class DiscordCredentialSetOut(BaseModel):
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


# ────────────────────────────────────────────────────────────
# [今回改修] ユーザー単位スコープ用スキーマ (UserServerScopeSet / Out) は廃止。
# 「アクセス可能なサーバー」はロール単位 (RoleServerScopeSet / Out、上部に移動) のみで管理する。
# ────────────────────────────────────────────────────────────


# ────────────────────────────────────────────────────────────
# [今回追加] ユーザー単位個別権限 (permission grant) スキーマ
# ────────────────────────────────────────────────────────────
class UserPermissionGrantSet(BaseModel):
    """ユーザーへの個別権限付与 / 更新リクエスト。

    ・permission_key: permissions テーブルに登録済みのキーのみ許可 (未登録は 400)。
    ・effect: "allow" / "deny"。deny は allow より優先される。
    ・server_id: None = 全サーバー (グローバル)。サーバー依存キーのみ指定可。
    ・expires_at: None = 無期限。期限切れ grant は実効権限評価から除外される。
    ・reason: 監査・運用管理のための理由メモ (任意)。
    """

    permission_key: str = Field(..., min_length=1, max_length=128)
    effect: str = Field("allow", pattern=r"^(allow|deny)$")
    server_id: Optional[str] = None
    expires_at: Optional[datetime] = None
    reason: str = Field("", max_length=512)


# ────────────────────────────────────────────────────────────
# [今回追加] グループ管理 / 委任管理スキーマ
# ────────────────────────────────────────────────────────────
class GroupCreate(BaseModel):
    """グループ新規作成リクエスト。

    ・member_ids: 初期メンバー (任意)。
    ・role_ids: 初期付与ロール (任意)。
    ・permission_grants: 初期個別権限 (任意)。
    """

    name: str = Field(..., min_length=1, max_length=64)
    description: str = Field("", max_length=256)
    member_ids: List[str] = Field(default_factory=list)
    role_ids: List[str] = Field(default_factory=list)


class GroupUpdate(BaseModel):
    """グループ編集リクエスト (名称 / 説明のみ)。"""

    name: Optional[str] = Field(default=None, min_length=1, max_length=64)
    description: Optional[str] = Field(default=None, max_length=256)


class GroupMemberBrief(BaseModel):
    """グループメンバー情報 (一覧 / 詳細用の最小セット)。"""

    id: str
    username: str
    display_name: str = ""
    is_active: bool = True
    permission_level: int = 100


class GroupRoleBrief(BaseModel):
    """グループに付与されたロール情報。"""

    id: str
    name: str
    is_system_role: bool = False


class GroupOut(BaseModel):
    """グループ詳細レスポンス。

    ・roles: 付与ロールの一覧 (権限の「グループ由来」部分に相当)。
    ・members: メンバー一覧。
    ・permission_grants: グループ単位の個別権限 (allow / deny)。
    ・member_count / role_count: 一覧表示用の集計。
    """

    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    description: str = ""
    created_at: datetime
    updated_at: Optional[datetime] = None
    member_count: int = 0
    role_count: int = 0
    members: List[GroupMemberBrief] = Field(default_factory=list)
    roles: List[GroupRoleBrief] = Field(default_factory=list)
    role_permission_keys: List[str] = Field(default_factory=list)
    permission_grants: List[dict] = Field(default_factory=list)

    @field_serializer("created_at")
    def _ser_group_created_at(self, value: datetime) -> str:
        return _ensure_utc_iso(value)

    @field_serializer("updated_at")
    def _ser_group_updated_at(self, value: Optional[datetime]) -> Optional[str]:
        return _ensure_utc_iso(value)


class GroupMembersSet(BaseModel):
    """グループメンバーの一括設定。

    user_ids に含まれるユーザーのみをメンバーとして残す (含まれないユーザーは外れる)。
    """

    user_ids: List[str] = Field(default_factory=list)


class GroupRolesSet(BaseModel):
    """グループへ付与するロールの一括設定。

    role_ids に含まれるロールのみを付与する (含まれないロールは解除)。
    ・システムロール "admin" はグループへ付与不可 (グループ経由の管理者権限付与を防止)。
    ・委任モードでは付与可能ロールが委任ルールの制限を受ける。
    """

    role_ids: List[str] = Field(default_factory=list)


class GroupPermissionGrantSet(BaseModel):
    """グループへの個別権限付与 / 更新リクエスト。

    ユーザー単位の UserPermissionGrantSet と同一のセマンティクス:
    ・permission_key: permissions テーブルに登録済みのキーのみ許可。
    ・effect: "allow" / "deny" (deny は allow より優先)。
    ・server_id: None = 全サーバー。サーバー依存キーのみ指定可。
    ・expires_at: None = 無期限。期限切れは評価対象外。
    ・reason: 監査用メモ。
    """

    permission_key: str = Field(..., min_length=1, max_length=128)
    effect: str = Field("allow", pattern=r"^(allow|deny)$")
    server_id: Optional[str] = None
    expires_at: Optional[datetime] = None
    reason: str = Field("", max_length=512)


class DelegationRuleCreate(BaseModel):
    """委任ルール新規作成リクエスト。

    ・delegatee_id: 委任先 (中間管理者)。granter (作成者) 自身は指定不可。
    ・max_permission_level: 管理可能ユーザーの最大権限レベル。
      指定値以上の permission_level を持つユーザーのみ管理可能
      (数値が小さいほど強いため、これより強いユーザーは管理不可)。
      1..100 の範囲。
    ・allowed_role_ids: 付与可能ロール ID の一覧 (空 = ロール付与禁止)。
    ・allowed_permission_keys: 付与可能 permission key の一覧 (空 = 個別権限付与禁止)。
    ・allowed_server_ids: 管理可能サーバー範囲。["*"] = 全サーバー、
      空配列 = サーバー操作なし、それ以外はサーバー ID の一覧。
    """

    delegatee_id: str = Field(..., min_length=1)
    max_permission_level: int = Field(default=100, ge=1, le=100)
    allowed_role_ids: List[str] = Field(default_factory=list)
    allowed_permission_keys: List[str] = Field(default_factory=list)
    allowed_server_ids: List[str] = Field(default_factory=lambda: ["*"])


class DelegationRuleUpdate(BaseModel):
    """委任ルール編集リクエスト (全フィールド任意)。

    [改修⑨] delegatee_id (委任先) も変更可能。変更時のみ指定する
    (省略時は従来通り委任先は据え置き)。存在チェック / admin 禁止 /
    自分自身禁止 / 同一 granter × delegatee の重複禁止は
    ルータ側 (routers/delegation.py) で検証する。
    """

    delegatee_id: Optional[str] = Field(default=None, min_length=1)
    max_permission_level: Optional[int] = Field(default=None, ge=1, le=100)
    allowed_role_ids: Optional[List[str]] = None
    allowed_permission_keys: Optional[List[str]] = None
    allowed_server_ids: Optional[List[str]] = None


class DelegationRuleOut(BaseModel):
    """委任ルールレスポンス。

    ・granter_name / delegatee_name: 管理画面表示用のユーザー名。
    ・allowed_roles / allowed_permissions: 制限内容の人間可読な展開 (名前 / 説明)。
    """

    model_config = ConfigDict(from_attributes=True)
    id: str
    granter_id: str
    delegatee_id: str
    max_permission_level: int = 100
    allowed_role_ids: List[str] = Field(default_factory=list)
    allowed_permission_keys: List[str] = Field(default_factory=list)
    allowed_server_ids: List[str] = Field(default_factory=lambda: ["*"])
    created_at: datetime
    updated_at: Optional[datetime] = None
    granter_name: str = ""
    delegatee_name: str = ""
    allowed_roles: List[dict] = Field(default_factory=list)
    allowed_permissions: List[dict] = Field(default_factory=list)

    @field_serializer("created_at")
    def _ser_deleg_created_at(self, value: datetime) -> str:
        return _ensure_utc_iso(value)

    @field_serializer("updated_at")
    def _ser_deleg_updated_at(self, value: Optional[datetime]) -> Optional[str]:
        return _ensure_utc_iso(value)


class UserPermissionGrantOut(BaseModel):
    """個別権限のレスポンス。is_active=False は期限切れ (評価対象外)。"""

    model_config = ConfigDict(from_attributes=True)
    id: str
    user_id: str
    permission_key: str
    effect: str
    server_id: Optional[str] = None
    server_name: Optional[str] = None
    expires_at: Optional[datetime] = None
    reason: str = ""
    is_active: bool = True
    created_at: datetime
    updated_at: Optional[datetime] = None

    @field_serializer("expires_at")
    def _ser_grant_expires_at(self, value: Optional[datetime]) -> Optional[str]:
        return _ensure_utc_iso(value)

    @field_serializer("created_at")
    def _ser_grant_created_at(self, value: datetime) -> str:
        return _ensure_utc_iso(value)

    @field_serializer("updated_at")
    def _ser_grant_updated_at(self, value: Optional[datetime]) -> Optional[str]:
        return _ensure_utc_iso(value)


# ────────────────────────────────────────────────────────────
# [今回追加] MFA / 再認証 / セッション管理スキーマ
# ────────────────────────────────────────────────────────────
class MfaVerifyRequest(BaseModel):
    """ログイン第 2 段階: MFA 入力待ちトークン + TOTP コード。

    ・token: /api/auth/login が返した mfa_token (scope=mfa_pending の短期 JWT)。
    ・code: 認証アプリの 6 桁コード (前後空白はサーバー側で除去)。
    """

    token: str = Field(..., min_length=1)
    code: str = Field(..., min_length=6, max_length=8)


class MfaBootstrapRequest(BaseModel):
    """[今回追加] 管理者の初回 MFA セットアップ開始 (ログイン途中)。

    mfa_setup_required=True のログイン応答に続いて呼び出し、
    セットアップ用シークレットを取得する。scope=mfa_pending トークンのみ有効。
    """

    token: str = Field(..., min_length=1)


class MfaConfirmRequest(BaseModel):
    """MFA 有効化の確定 (セットアップ済みシークレットに対するコード検証)。"""

    code: str = Field(..., min_length=6, max_length=8)


class MfaDismissRequest(BaseModel):
    """[今回追加] ログイン時の MFA 設定案内を「次回から表示しない」にする。

    ・token: /api/auth/login が返した mfa_token (scope=mfa_pending の短期 JWT)。
      トークン所有者本人のみが変更できる (ログイン画面のチェックボックス用)。
    """

    token: str = Field(..., min_length=1)


class MfaDisableRequest(BaseModel):
    """MFA 無効化。現在のパスワードによる本人確認を必須とする。"""

    password: str = Field(..., min_length=1, max_length=128)


class MfaStatusOut(BaseModel):
    """MFA 状態。required=True は「運用区分が必須かつ未設定」。"""

    enabled: bool = False
    required: bool = False
    # [今回追加] MFA 運用区分 (required / optional / disabled)。
    policy: str = "optional"
    # [今回追加] ログイン時の MFA 案内を表示しない選択の現在値。
    setup_dismissed: bool = False


class MfaSetupDismissedRequest(BaseModel):
    """[今回追加] ログイン時の MFA 設定案内の再表示制御リクエスト。

    dismissed=True  で「次回から表示しない」。セキュリティ設定画面から
    dismissed=False に戻せば再び案内が表示される。
    """

    dismissed: bool


class ReauthRequest(BaseModel):
    """高危険操作前の再認証リクエスト。

    ・password: 現在のパスワード (必須)。
    ・totp_code: MFA 有効ユーザーのみ必須 (未設定なら省略可)。
    """

    password: str = Field(..., min_length=1, max_length=128)
    totp_code: Optional[str] = Field(default=None, max_length=8)


class ReauthResponse(BaseModel):
    """再認証トークン。X-Reauth-Token ヘッダで高危険操作 API に提示する。"""

    reauth_token: str
    expires_in: int


class SessionOut(BaseModel):
    """アクティブセッション情報 (自分の端末一覧用)。"""

    jti: str
    ip_address: str = ""
    user_agent: str = ""
    # [今回追加] 端末 / OS / ブラウザ / 概算地域 (セッション管理拡張)。
    device_info: str = ""
    os_info: str = ""
    browser_info: str = ""
    geo_region: str = ""
    created_at: Optional[datetime] = None
    last_seen_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    current: bool = False

    @field_serializer("created_at", "last_seen_at", "expires_at")
    def _ser_session_dt(self, value: Optional[datetime]) -> Optional[str]:
        return _ensure_utc_iso(value)


class AdminSessionOut(SessionOut):
    """[今回追加] 管理者向け全ユーザーセッション情報 (ユーザー情報を同梱)。"""

    user_id: str = ""
    username: str = ""
    display_name: str = ""


class MfaPolicySetRequest(BaseModel):
    """[今回追加] 他ユーザーの MFA 運用区分変更リクエスト。

    required (必須) / optional (任意) / disabled (不要) のいずれか。
    """

    policy: str = Field(..., pattern=r"^(required|optional|disabled)$")


class MfaUserStateOut(BaseModel):
    """[今回追加] ユーザー管理画面向けの対象ユーザー MFA 状態。"""

    user_id: str
    username: str
    display_name: str = ""
    role: str = "user"
    permission_level: int = 100
    mfa_enabled: bool = False
    mfa_policy: str = "optional"


# ────────────────────────────────────────────────────────────
# [第4回追加: 監査 Phase2] アラート / インシデント / イベント相関スキーマ
# ────────────────────────────────────────────────────────────
class AlertRuleCreate(BaseModel):
    """アラートルール作成リクエスト。metric / operator / severity / channels の
    値域検証はルーター側で行い (i18n キー付き 422)、ここでは型と範囲のみ検証する。"""

    server_id: Optional[str] = None
    name: str = Field(default="", max_length=128)
    metric: str = Field(..., max_length=32)
    operator: str = Field(..., max_length=32)
    threshold: float
    unit: str = Field(default="", max_length=16)
    severity: str = Field(default="warning", max_length=16)
    duration_seconds: int = Field(default=0, ge=0, le=86400)
    recover_threshold: Optional[float] = None
    cooldown_seconds: int = Field(default=300, ge=0, le=86400)
    renotify_interval_seconds: int = Field(default=3600, ge=0, le=604800)
    max_notifications: int = Field(default=10, ge=0, le=1000)
    channels: List[str] = Field(default_factory=lambda: ["web"])
    schedule_config: Dict[str, Any] = Field(default_factory=dict)
    action_config: Dict[str, Any] = Field(default_factory=lambda: {"action": "none"})
    is_enabled: bool = True


class AlertRuleUpdate(BaseModel):
    """アラートルール更新リクエスト (部分更新)。"""

    server_id: Optional[str] = None
    name: Optional[str] = Field(default=None, max_length=128)
    metric: Optional[str] = Field(default=None, max_length=32)
    operator: Optional[str] = Field(default=None, max_length=32)
    threshold: Optional[float] = None
    unit: Optional[str] = Field(default=None, max_length=16)
    severity: Optional[str] = Field(default=None, max_length=16)
    duration_seconds: Optional[int] = Field(default=None, ge=0, le=86400)
    recover_threshold: Optional[float] = None
    cooldown_seconds: Optional[int] = Field(default=None, ge=0, le=86400)
    renotify_interval_seconds: Optional[int] = Field(default=None, ge=0, le=604800)
    max_notifications: Optional[int] = Field(default=None, ge=0, le=1000)
    channels: Optional[List[str]] = None
    schedule_config: Optional[Dict[str, Any]] = None
    action_config: Optional[Dict[str, Any]] = None
    is_enabled: Optional[bool] = None


class AlertRuleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    server_id: Optional[str] = None
    name: str = ""
    metric: str
    operator: str
    threshold: float
    unit: str = ""
    severity: str = "warning"
    duration_seconds: int = 0
    recover_threshold: Optional[float] = None
    cooldown_seconds: int = 300
    renotify_interval_seconds: int = 3600
    max_notifications: int = 10
    channels: List[str] = []
    schedule_config: Dict[str, Any] = {}
    action_config: Dict[str, Any] = {}
    is_enabled: bool = True
    created_by: str = ""
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    @field_serializer("created_at", "updated_at")
    def _ser_rule_dt(self, value: Optional[datetime]) -> Optional[str]:
        return _ensure_utc_iso(value)


class AlertIncidentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    rule_id: Optional[str] = None
    server_id: Optional[str] = None
    metric: str = ""
    severity: str = "warning"
    status: str = "open"
    fired_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    last_notified_at: Optional[datetime] = None
    notify_count: int = 0
    fire_value: Optional[float] = None
    resolve_value: Optional[float] = None
    detail: Dict[str, Any] = {}
    assignee_id: Optional[str] = None
    acknowledged_by: str = ""
    resolved_by: str = ""
    created_at: Optional[datetime] = None
    # 表示用に結合して返す任意フィールド
    rule_name: str = ""
    server_name: str = ""

    @field_serializer("fired_at", "resolved_at", "last_notified_at", "created_at")
    def _ser_incident_dt(self, value: Optional[datetime]) -> Optional[str]:
        return _ensure_utc_iso(value)


class AlertIncidentsResponse(BaseModel):
    incidents: List[AlertIncidentOut] = []
    total: int = 0


class AlertIncidentUpdateRequest(BaseModel):
    """インシデント更新 (状態 / 担当者 / コメント)。状態遷移の妥当性はルーターで検証。"""

    status: Optional[str] = Field(default=None, max_length=16)
    assignee_id: Optional[str] = None
    comment: Optional[str] = Field(default=None, max_length=2000)


class AlertIncidentEntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    incident_id: str
    entry_type: str = "comment"
    actor: str = ""
    body: str = ""
    detail: Dict[str, Any] = {}
    created_at: Optional[datetime] = None

    @field_serializer("created_at")
    def _ser_entry_dt(self, value: Optional[datetime]) -> Optional[str]:
        return _ensure_utc_iso(value)


class AlertIncidentDetailOut(BaseModel):
    incident: AlertIncidentOut
    entries: List[AlertIncidentEntryOut] = []


class AlertCapabilitiesOut(BaseModel):
    """現在有効な通知チャネル (設定済みのものだけ True)。"""

    channels: Dict[str, bool] = {}


class AlertActionExecuteRequest(BaseModel):
    """承認された自動対応の手動実行リクエスト。"""

    action: str = Field(..., max_length=32)  # warning / backup / restart


class MetricEventOut(BaseModel):
    id: str
    server_id: Optional[str] = None
    event_type: str
    label: str = ""
    detail: Dict[str, Any] = {}
    occurred_at: Optional[str] = None
    # [第5回追加: 改修7] 監査可能性 (作成者 / 作成元)
    created_by: str = "system"
    source: str = "auto"


class MetricsEventsResponse(BaseModel):
    server_id: str
    since: Optional[str] = None
    until: Optional[str] = None
    events: List[MetricEventOut] = []


# ────────────────────────────────────────────────────────────
# [第5回追加: 監査 Phase4 / 改修2,3,6,7,8,9] メトリクス拡張スキーマ
# ────────────────────────────────────────────────────────────
class MetricBucketMetricOut(BaseModel):
    """[改修3] バケット内 1 指標の集計。欠測は 0 にせず件数で表現する。"""

    min: Optional[float] = None
    max: Optional[float] = None
    avg: Optional[float] = None
    p95: Optional[float] = None
    measured_count: int = 0
    missing_count: int = 0


class MetricBucketOut(BaseModel):
    """[改修3] 粒度バケット 1 件。quality: ok / degraded / poor / no_data。"""

    bucket_start: datetime
    sample_count: int = 0
    quality: str = "no_data"
    metrics: Dict[str, MetricBucketMetricOut] = {}

    @field_serializer("bucket_start")
    def _ser_bucket_start(self, value: datetime) -> str:
        return _ensure_utc_iso(value)


class AggregateResponseOut(BaseModel):
    """[改修3] GET /api/metrics/{server_id}/aggregate のレスポンス契約。
    boundary_basis: "utc_epoch" (5m/1h) | "local_calendar" (1d、DST で 23/25h)。"""

    server_id: str
    granularity: str = "1h"
    timezone_basis: str = "UTC"
    boundary_basis: str = "utc_epoch"
    since: datetime
    until: datetime
    max_buckets: int = 2000
    buckets: List[MetricBucketOut] = []

    @field_serializer("since", "until")
    def _ser_agg_bounds(self, value: datetime) -> str:
        return _ensure_utc_iso(value)


class BaselineWindowOut(BaseModel):
    """[改修6] 比較窓の集計 (avg/min/max と信頼できるサンプル数)。"""

    avg: Optional[float] = None
    min: Optional[float] = None
    max: Optional[float] = None
    measured_count: int = 0
    missing_count: int = 0
    sample_count: int = 0


class BaselineCompareOut(BaseModel):
    """[改修6] ベースライン比較。status='insufficient_data' では diff/pct_change=None
    (期間不足の場合は推測値を表示しない)。"""

    server_id: str
    metric: str
    baseline: str = "prev_day"
    status: str = "ok"  # ok / insufficient_data
    coverage: float = 0.0
    diff: Optional[float] = None
    pct_change: Optional[float] = None
    current: BaselineWindowOut
    baseline_window: BaselineWindowOut
    since: datetime
    until: datetime
    baseline_since: datetime
    baseline_until: datetime

    @field_serializer("since", "until", "baseline_since", "baseline_until")
    def _ser_bl_bounds(self, value: datetime) -> str:
        return _ensure_utc_iso(value)


class ForecastPredictionOut(BaseModel):
    """[改修8] 予測点。95% 信頼区間 (lower/upper) を必ず持つ。"""

    at: str
    value: float
    lower: float
    upper: float


class ForecastOut(BaseModel):
    """[改修8] 容量予測。status: ok / insufficient_data / unstable / seasonal。
    ok 以外では prediction=None (予測不能を明示し推測値を出さない)。"""

    server_id: str
    metric: str
    status: str = "insufficient_data"
    reason: Optional[str] = None
    method: Optional[str] = None
    window_days: Optional[float] = None
    points: int = 0
    slope_per_day: Optional[float] = None
    r2: Optional[float] = None
    rmse: Optional[float] = None
    seasonality_eta2: Optional[float] = None
    horizon_days: float = 30.0
    prediction: Optional[ForecastPredictionOut] = None


class MetricChangeEventCreate(BaseModel):
    """[改修7] 変更イベント (グラフマーカー) の手動登録リクエスト。
    event_type: config.mc_version / config.mod / config.settings /
    config.jvm_args / restore.manual / maintenance / note。"""

    event_type: str = Field(..., min_length=1, max_length=32)
    label: str = Field(default="", max_length=256)
    detail: Dict[str, Any] = Field(default_factory=dict)
    occurred_at: Optional[datetime] = None


class SavedViewCreate(BaseModel):
    """[改修9] 保存済みビュー作成。config の許可キーはルーターで検証する。"""

    name: str = Field(..., min_length=1, max_length=128)
    config: Dict[str, Any] = Field(default_factory=dict)
    share_scope: str = Field(default="private", pattern=r"^(private|all)$")
    shared_user_ids: List[str] = Field(default_factory=list)


class SavedViewUpdate(BaseModel):
    """[改修9] 保存済みビュー更新 (部分更新)。"""

    name: Optional[str] = Field(default=None, min_length=1, max_length=128)
    config: Optional[Dict[str, Any]] = None
    share_scope: Optional[str] = Field(default=None, pattern=r"^(private|all)$")
    shared_user_ids: Optional[List[str]] = None


class SavedViewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    owner_id: str
    owner_name: str = ""
    name: str
    config: Dict[str, Any] = {}
    share_scope: str = "private"
    shared_user_ids: List[str] = []
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    @field_serializer("created_at", "updated_at")
    def _ser_view_dt(self, value: Optional[datetime]) -> Optional[str]:
        return _ensure_utc_iso(value)


# ────────────────────────────────────────────────────────────
# [第8回追加: 監査 F-30] 統計的異常検知・ボリンジャーバンド スキーマ
# ────────────────────────────────────────────────────────────
class AnomalyBandPointOut(BaseModel):
    epoch: float
    value: Optional[float] = None
    upper: Optional[float] = None
    lower: Optional[float] = None
    sma: Optional[float] = None
    is_anomaly: bool = False


class AnomalyEventOut(BaseModel):
    epoch: float
    type: str
    value: float
    z_score: Optional[float] = None
    deviation_str: str = ""
    reason: str = ""


class AnomalyDetectionResponseOut(BaseModel):
    server_id: str
    metric: str
    sensitivity: str
    sigma_threshold: float
    points_count: int
    anomalies_count: int
    bands: List[AnomalyBandPointOut] = []
    anomalies: List[AnomalyEventOut] = []


# ────────────────────────────────────────────────────────────
# [今回追加: インポート刷新 Part 01 基盤] 共通 Import Session 基盤のスキーマ。
#   要件 REQ-001 / REQ-002。フィールド構成は指示書 全体編 §F-3 / 契約 §H-4 の
#   確定仕様どおり。既存スキーマへの変更は行わない (追加のみ)。
# ────────────────────────────────────────────────────────────
class ImportErrorDetail(BaseModel):
    """[今回追加] 新 import API 共通のエラー形式〔補完 C-02〕。

    HTTPException の detail に格納する言語非依存の安定エラー表現。
    表示文言はフロントが i18n_key + params から翻訳する。
    """

    code: str
    i18n_key: str
    params: Dict[str, Any] = {}


class ImportSessionCreate(BaseModel):
    """[今回追加] POST /api/v1/import/sessions の要求 (archive / folder)。

    - archive: file_name と total_bytes (申告容量) を持つ。
    - folder: manifest = {"files": [{"path","size","last_modified"}...],
      "empty_dirs": [...], "total_files": N, "total_bytes": N}。
    """

    import_type: Literal["archive", "folder"]
    file_name: Optional[str] = None
    total_bytes: int = 0
    manifest: Optional[Dict[str, Any]] = None


class ImportSessionPatch(BaseModel):
    """[今回追加] PATCH /api/v1/import/sessions/{id} の要求。

    全体編 §F-3-2 の任意フィールド群。許可状態は
    created / uploading / commit_pending のみ (検証はサービス層)。
    """

    target_server_name: Optional[str] = None
    display_name: Optional[str] = None
    assigned_port: Optional[int] = None
    port_secondary: Optional[int] = None
    max_memory: Optional[str] = None
    min_memory: Optional[str] = None
    server_type: Optional[str] = None
    mc_version: Optional[str] = None
    java_version: Optional[str] = None


class ImportSessionCommit(BaseModel):
    """[今回追加: インポート刷新 Part 05] POST /api/v1/import/sessions/{id}/commit の要求。

    全体編 §F-3-6〔補完 C-18〕どおり。``eula_accepted`` は明示同意の記録で、
    Phase 4 の EULA 処理 (REQ-016) で ``eula.txt`` 生成/更新の可否に使われる。
    """

    eula_accepted: bool = False


class ImportLocalCreate(BaseModel):
    """[今回追加] POST /api/v1/import/local の要求 (directory / orphan)。

    全体編 §F-3-8 どおり。orphan は SERVERS_DIR 直下のみ許可する
    (検証はサービス層 / Part 04)。
    """

    import_type: Literal["directory", "orphan"]
    path: str
    target_server_name: Optional[str] = None
    server_type: Optional[str] = None
    mc_version: Optional[str] = None
    assigned_port: Optional[int] = None
    max_memory: Optional[str] = None
    min_memory: Optional[str] = None
    eula_accepted: Optional[bool] = None


class ImportLocalDirectoryItem(BaseModel):
    """[今回追加] GET /api/v1/import/local/directories の各アイテム。"""

    name: str
    path: str


class ImportLocalDirectoriesOut(BaseModel):
    """[今回追加] GET /api/v1/import/local/directories の応答。"""

    items: List[ImportLocalDirectoryItem]


class ImportSessionOut(BaseModel):
    """[今回追加] GET /api/v1/import/sessions/{id} の応答 (§F-3-3)。

    progress / error / resume はサービス層が組み立てる dict をそのまま格納する。
    """

    id: str
    import_type: str
    status: str
    target_server_name: str = ""
    display_name: str = ""
    assigned_port: Optional[int] = None
    port_secondary: Optional[int] = None
    config: Dict[str, Any] = {}
    total_bytes: int = 0
    received_bytes: int = 0
    total_files: int = 0
    received_files: int = 0
    next_chunk_index: int = 0
    commit_requested: bool = False
    progress: Dict[str, Any] = {}
    error: Optional[ImportErrorDetail] = None
    task_id: Optional[str] = None
    server_id: Optional[str] = None
    resume: Dict[str, Any] = {}
    warnings_count: int = 0
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    last_heartbeat: Optional[datetime] = None

    @field_serializer("created_at", "updated_at", "last_heartbeat")
    def _ser_import_dt(self, value: Optional[datetime]) -> Optional[str]:
        return _ensure_utc_iso(value)
