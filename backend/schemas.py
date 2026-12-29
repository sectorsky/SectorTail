# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Pydantic schemas for request validation, data serialization, and API contracts.
JA: リクエスト検証、データシリアライズ、およびAPI契約のためのPydanticスキーマ定義。
"""

from datetime import datetime, timezone
from typing import Annotated, Any, Dict, List, Literal, Optional, Tuple

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_serializer, field_validator, model_validator
from services.automation_engine.definitions import MOCKABLE_EVENT_KINDS
from services.automation_engine.models import AutomationDefinition, NotificationCenterMode


def _ensure_utc_iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt.isoformat()


class LoginRequest(BaseModel):
    """
    EN: User login credentials payload.
    JA: ユーザーログイン認証情報のペイロード。
    """

    username: str


class TokenResponse(BaseModel):
    """
    EN: Authentication response containing the JWT bearer access token.
    JA: JWT Bearerアクセストークンを含む認証レスポンス。
    """

    access_token: str
    token_type: str = "bearer"
    # EN: One-time recovery codes returned once when initial MFA activation completes during login.
    # JA: ログイン時の初回 MFA 有効化完了時にのみ 1 回限り同梱されるリカバリコード一覧。
    recovery_codes: Optional[List[str]] = None


class UserCreate(BaseModel):
    """
    EN: Request payload for creating a new user account.
    JA: 新規ユーザーアカウントを作成するためのリクエストペイロード。
    """

    username: str = Field(..., min_length=3, max_length=64)
    password: str = Field(..., min_length=1, max_length=128)
    display_name: str = ""
    role: str = "user"
    # EN: Server access is managed exclusively via role scopes (RoleServerScope).
    # JA: アクセス可能なサーバーはロール単位 (RoleServerScope) のみで管理する。
    language_preference: str = ""
    # EN: Permission level (1..100, where smaller is more privileged). Validated in service layer.
    # JA: 権限レベル (1..100、小さいほど強い)。検証はサービス層で行う。
    permission_level: int = Field(default=100, ge=1, le=100)
    # EN: Optional list of role IDs to assign upon creation.
    # JA: 作成時に付与するロールIDの一覧 (任意)。
    role_ids: Optional[List[str]] = None


class UserUpdate(BaseModel):
    """
    EN: Request payload for updating existing user profile details.
    JA: 既存ユーザーのプロファイル情報を更新するためのリクエストペイロード。
    """

    display_name: Optional[str] = None
    role: Optional[str] = None
    is_active: Optional[bool] = None
    # EN: Server access is managed exclusively via role scopes (RoleServerScope).
    # JA: アクセス可能なサーバーはロール単位 (RoleServerScope) のみで管理する。
    password: Optional[str] = None
    language_preference: Optional[str] = None
    # EN: Permission level update. Ignored for admin users (permanently fixed at 1).
    # JA: 権限レベルの編集。adminユーザーへの設定は無視される (常時 1)。
    permission_level: Optional[int] = Field(default=None, ge=1, le=100)


class RoleBrief(BaseModel):
    """
    EN: Compact role summary embedded within user response payloads.
    JA: ユーザーレスポンスペイロードに埋め込まれるロールの要約情報。
    """

    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    is_system_role: bool = False


class UserOut(BaseModel):
    """
    EN: Detailed user response payload with role and permission information.
    JA: ロールおよび権限情報を含むユーザー詳細レスポンスペイロード。
    """

    model_config = ConfigDict(from_attributes=True)
    id: str
    username: str
    display_name: str
    role: str
    is_active: bool
    # EN: Server access is managed exclusively via role scopes (RoleServerScope).
    # JA: アクセス可能なサーバーはロール単位 (RoleServerScope) のみで管理する。
    language_preference: str
    permission_level: int = 100
    created_at: datetime
    updated_at: Optional[datetime] = None
    last_login: Optional[datetime]
    # EN: Roles assigned to this user and merged permission keys aggregated from them.
    # JA: このユーザーに割り当てられているロールおよび合算された権限キー。
    roles: List[RoleBrief] = []
    permissions: List[str] = []
    # EN: Multi-factor authentication state and remaining recovery codes count.
    # JA: 多要素認証の有効状態、ポリシー区分、および未使用リカバリコード残数。
    mfa_enabled: bool = False
    mfa_policy: str = "optional"
    mfa_recovery_codes_remaining: int = 0
    # EN: Indicates whether account must change password before accessing standard features.
    # JA: 通常機能を利用する前にパスワード変更が必要かどうかを示すフラグ。
    must_change_password: bool = False

    @computed_field
    @property
    def status(self) -> str:
        """
        EN: Account state derived from is_active for display purposes.
        JA: アカウント状態。is_activeから導出する表示用プロパティ。
        """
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
    """
    EN: Request payload for changing the authenticated user's own password.
    JA: 認証中ユーザー自身がパスワードを変更するためのリクエストペイロード。
    """

    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=1, max_length=128)


class PasswordChangeAdmin(BaseModel):
    """
    EN: Request payload for an administrator to reset another user's password.
    JA: 管理者が他ユーザーのパスワードをリセットするためのリクエストペイロード。
    """

    new_password: str = Field(..., min_length=1, max_length=128)


# ────────────────────────────────────────────────────────────
# EN: Role and permission schemas.
# JA: ロールおよび権限定義スキーマ。
# ────────────────────────────────────────────────────────────
class RoleServerScopeSet(BaseModel):
    """
    EN: Request payload for configuring accessible server scopes for a role.
    JA: ロールに対してアクセス可能なサーバースコープを設定するためのリクエストペイロード。
    """

    allow_all: bool = False
    server_ids: List[str] = Field(default_factory=list)


class RoleServerScopeOut(RoleServerScopeSet):
    """
    EN: Response payload representing server scope assignments for a role.
    JA: ロールに割り当てられたサーバースコープ設定を表すレスポンスペイロード。
    """

    role_id: str


class RoleCreate(BaseModel):
    """
    EN: Request payload for creating a new role with permissions and optional server scopes.
    JA: 権限および任意のサーバースコープを指定して新規ロールを作成するためのリクエストペイロード。
    """

    name: str = Field(..., min_length=1, max_length=64)
    description: str = Field("", max_length=256)
    permission_keys: List[str] = Field(default_factory=list)
    # EN: Optional initial server scope configuration upon role creation.
    # JA: ロール作成時に設定するアクセス可能なサーバー範囲 (任意)。
    server_scope: Optional[RoleServerScopeSet] = None


class RoleUpdate(BaseModel):
    """
    EN: Request payload for updating an existing role's name, description, or permissions.
    JA: 既存ロールの名称、説明、または権限リストを更新するためのリクエストペイロード。
    """

    name: Optional[str] = Field(default=None, min_length=1, max_length=64)
    description: Optional[str] = Field(default=None, max_length=256)
    permission_keys: Optional[List[str]] = None


class RoleOut(BaseModel):
    """
    EN: Detailed role response payload with assigned permissions and server scopes.
    JA: 割り当てられた権限およびサーバースコープを含むロール詳細レスポンスペイロード。
    """

    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    description: str
    is_system_role: bool
    created_at: datetime
    updated_at: Optional[datetime] = None
    permissions: List[str] = []
    # EN: Number of users assigned to this role (for UI warnings upon deletion).
    # JA: このロールが割り当てられているユーザー数 (削除警告表示用)。
    user_count: int = 0
    # EN: Role server access scope serialized for administrative management views.
    # JA: 管理画面向けのロール単位サーバースコープ設定。
    server_scope: Optional[dict] = None

    @field_serializer("created_at")
    def _ser_role_created_at(self, value: datetime) -> str:
        return _ensure_utc_iso(value)

    @field_serializer("updated_at")
    def _ser_role_updated_at(self, value: Optional[datetime]) -> Optional[str]:
        return _ensure_utc_iso(value)


class PermissionOut(BaseModel):
    """
    EN: Response payload representing an available permission key definition.
    JA: 利用可能な権限定義キーを表すレスポンスペイロード。
    """

    model_config = ConfigDict(from_attributes=True)
    id: str
    key: str
    description: str


class UserRoleAssign(BaseModel):
    """
    EN: Request payload for batch-assigning roles to a specified user.
    JA: 特定ユーザーに対してロールを一括割り当てするためのリクエストペイロード。
    """

    role_ids: List[str] = Field(default_factory=list)


ServerCategoryLiteral = Literal["official", "mod", "plugin", "proxy", "crossplay", "hybrid"]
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
    "waterdogpe",
    "geyser_standalone",
    "bedrock_connect",
    "mc_xbox_broadcast",
    "viaproxy",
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
    "waterdogpe": "proxy",
    "viaproxy": "proxy",
    "geyser_standalone": "crossplay",
    "bedrock_connect": "crossplay",
    "mc_xbox_broadcast": "crossplay",
    "youer": "hybrid",
}


class DiscordEmbedFieldSpec(BaseModel):
    """
    EN: Single name/value field entry inside a Discord Embed card.
    JA: Discord Embed カード内の単一 name/value フィールド項目定義。
    """

    name: str = ""
    value: str = ""
    inline: bool = False


class DiscordMessageTemplatePayload(BaseModel):
    """
    EN: Structured message, Embed, webhook persona, and mention policy payload for Discord dispatches.
    JA: Discord 送信向けの本文、Embed 各要素、Webhook 表示設定、およびメンション方針ペイロード。
    """

    content: str = ""
    embed_enabled: bool = False
    embed_title: str = ""
    embed_description: str = ""
    embed_color: str = "#5865F2"
    embed_author_name: str = ""
    embed_author_icon_url: str = ""
    embed_thumbnail_url: str = ""
    embed_image_url: str = ""
    embed_footer: str = ""
    embed_footer_icon_url: str = ""
    embed_timestamp: bool = False
    embed_fields: List[DiscordEmbedFieldSpec] = Field(default_factory=list)
    webhook_username: str = ""
    webhook_avatar_url: str = ""
    allow_mentions: bool = False


class ServerDiscordMcToDiscordConfig(BaseModel):
    """
    EN: Per-server customization for relaying Minecraft chat messages to Discord.
    JA: Minecraft から Discord へのチャット中継フォーマット・モード設定。
    """

    mode: str = Field(default="plain", pattern=r"^(plain|embed|webhook_persona)$")
    avatar_style: str = Field(default="2d", pattern=r"^(2d|3d)$")
    template: DiscordMessageTemplatePayload = Field(default_factory=DiscordMessageTemplatePayload)


class ServerDiscordToMcConfig(BaseModel):
    """
    EN: Per-server customization for relaying Discord chat messages into Minecraft.
    JA: Discord から Minecraft へのチャット中継フォーマット・配色・Bedrock 送信方式設定。
    """

    format_template: str = "[Discord] {display_name}: {message}"
    color: str = Field(
        default="aqua",
        pattern=r"^(aqua|gold|green|yellow|light_purple|red|blue|white|gray|dark_aqua|dark_green)$",
    )
    bedrock_mode: str = Field(default="say", pattern=r"^(tellraw|say)$")


class ServerDiscordEventRule(BaseModel):
    """
    EN: Per-event Discord notification toggle, mention rule, and optional custom template override.
    JA: サーバーイベント単位の Discord 通知有効フラグ、メンション許可、およびカスタムテンプレート設定。
    """

    enabled: bool = True
    allow_mentions: bool = False
    use_custom_template: bool = False
    template: DiscordMessageTemplatePayload = Field(default_factory=DiscordMessageTemplatePayload)


class ServerDiscordCustomizationConfig(BaseModel):
    """
    EN: Combined per-server Discord customization bundle covering bidirectional chat relay and lifecycle events.
    JA: 双方向チャット中継およびサーバーイベント通知を統合したサーバー単位 Discord カスタマイズ設定。
    """

    mc_to_discord: ServerDiscordMcToDiscordConfig = Field(default_factory=ServerDiscordMcToDiscordConfig)
    discord_to_mc: ServerDiscordToMcConfig = Field(default_factory=ServerDiscordToMcConfig)
    events: Dict[str, ServerDiscordEventRule] = Field(default_factory=dict)


class ServerCreate(BaseModel):
    """
    EN: Request payload for creating and configuring a new Minecraft server instance.
    JA: 新規Minecraftサーバーインスタンスを作成・設定するためのリクエストペイロード。
    """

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
    auto_start_on_boot: bool = False
    auto_restart_on_crash: bool = False
    max_crash_restarts: int = Field(default=3, ge=1, le=10)
    crash_restart_delay_sec: int = Field(default=10, ge=3, le=300)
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
    bedrock_channel: Optional[str] = None
    neoforge_version: Optional[str] = None
    # EN: RCON integration (Java Edition only). None indicates server default.
    # JA: RCON連携 (Java版のみ)。Noneはサーバー規定値 (有効 / 25575 / 自動生成)。
    rcon_enabled: Optional[bool] = None
    rcon_port: Optional[int] = Field(default=None, ge=1, le=65535)
    java_version: Optional[str] = None
    upnp_enabled: Optional[bool] = None
    level_seed: Optional[str] = None
    memory_max_mb: Optional[int] = Field(default=None, ge=128, le=1048576)
    cpu_quota_percent: Optional[int] = Field(default=None, ge=10, le=1600)
    maintenance_mode: bool = False
    upnp_enabled: bool = False
    dynmap_url: str = ""
    discord_channel_id: str = ""
    discord_bot_token: str = ""
    discord_bot_credential_id: Optional[str] = None
    discord_webhook_url: str = ""
    discord_auto_start_mode: str = Field(default="backend_boot", pattern=r"^(backend_boot|server_lifecycle|manual)$")
    discord_chat_relay_enabled: bool = True
    discord_allowed_role_ids: str = ""
    discord_config: Optional[ServerDiscordCustomizationConfig] = None
    eula_accepted: bool = False
    upnp_enabled: bool = False


class ServerUpdate(BaseModel):
    """
    EN: Request payload for updating server instance configurations and parameters.
    JA: サーバーインスタンスの設定および起動パラメータを更新するためのリクエストペイロード。
    """

    display_name: Optional[str] = None
    server_type: Optional[str] = None
    mc_version: Optional[str] = None
    port: Optional[int] = Field(default=None, ge=1, le=65535)
    port_secondary: Optional[int] = Field(default=None, ge=1, le=65535)
    metrics_retention_days: Optional[int] = Field(default=None, ge=0, le=3650)
    max_memory: Optional[str] = None
    min_memory: Optional[str] = None
    memory_max_mb: Optional[int] = Field(default=None, ge=128, le=1048576)
    cpu_quota_percent: Optional[int] = Field(default=None, ge=10, le=1600)
    jvm_args: Optional[str] = None
    fabric_loader_version: Optional[str] = None
    fabric_installer_version: Optional[str] = None
    jar_file: Optional[str] = None
    launch_file: Optional[str] = None
    motd: Optional[str] = None
    auto_restart: Optional[bool] = None
    auto_start_on_boot: Optional[bool] = None
    auto_restart_on_crash: Optional[bool] = None
    max_crash_restarts: Optional[int] = Field(default=None, ge=1, le=10)
    crash_restart_delay_sec: Optional[int] = Field(default=None, ge=3, le=300)
    eula_accepted: Optional[bool] = None
    discord_channel_id: Optional[str] = None
    discord_bot_token: Optional[str] = None
    discord_bot_credential_id: Optional[str] = None
    clear_discord_bot_token: Optional[bool] = None
    discord_webhook_url: Optional[str] = None
    discord_auto_start_mode: Optional[str] = Field(
        default=None, pattern=r"^(backend_boot|server_lifecycle|manual)$"
    )
    discord_chat_relay_enabled: Optional[bool] = None
    discord_allowed_role_ids: Optional[str] = None
    discord_config: Optional[ServerDiscordCustomizationConfig] = None
    maintenance_mode: Optional[bool] = None
    dynmap_url: Optional[str] = None
    # EN: RCON integration (Java Edition only). Passwords must be regenerated via dedicated API.
    # JA: RCON連携 (Java版のみ)。パスワード更新は専用再生成APIを使用する。
    rcon_enabled: Optional[bool] = None
    rcon_port: Optional[int] = Field(default=None, ge=1, le=65535)
    java_version: Optional[str] = None
    upnp_enabled: Optional[bool] = None


class ServerOut(BaseModel):
    """
    EN: Detailed response payload representing a Minecraft server instance.
    JA: Minecraftサーバーインスタンスの構成および実行状態を表す詳細レスポンスペイロード。
    """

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
    metrics_retention_days: Optional[int] = None
    max_memory: str
    min_memory: str
    memory_max_mb: Optional[int] = None
    cpu_quota_percent: Optional[int] = None
    jvm_args: str
    fabric_loader_version: str = ""
    fabric_installer_version: str = ""
    jar_file: str
    launch_file: str = ""
    status: str
    # EN: Known while running and when the user may read the live state. JA: 稼働中で、稼働状態を見る権限がある場合に入る。
    online_players: Optional[int] = None
    auto_restart: bool
    auto_start_on_boot: bool = False
    auto_restart_on_crash: bool = False
    max_crash_restarts: int = 3
    crash_restart_delay_sec: int = 10
    crash_guard_state: Literal["closed", "half_open", "open"] = "closed"
    eula_accepted: bool
    jar_ready: bool = False
    ghost: bool = False
    motd: str
    discord_channel_id: str
    discord_webhook_url: str = ""
    discord_auto_start_mode: str = "backend_boot"
    discord_chat_relay_enabled: bool = True
    discord_allowed_role_ids: str = ""
    discord_bot_token_set: bool = False
    discord_bot_token_source: Literal["none", "direct", "credential"] = "none"
    discord_bot_credential_id: Optional[str] = None
    discord_bot_credential_name: Optional[str] = None
    discord_bot_credential_scope: Optional[str] = None
    discord_bot_credential_enabled: Optional[bool] = None
    discord_bot_credential_default_channel_id: str = ""
    discord_config: Optional[ServerDiscordCustomizationConfig] = None
    maintenance_mode: bool = False
    upnp_enabled: bool = False
    dynmap_url: str
    created_at: datetime
    bedrock_version: Optional[str] = None
    last_started_at: Optional[datetime] = None
    # EN: RCON configuration. Raw password is never returned; only existence flag is exposed.
    # JA: RCON設定。パスワード本体は返却せず、設定済みフラグのみを返す。
    rcon_enabled: bool = False
    rcon_port: Optional[int] = None
    rcon_password_set: bool = False
    # EN: Indicates whether a custom server-icon.png file exists in the server directory.
    # JA: サーバーディレクトリ直下にカスタムアイコン (server-icon.png) が存在するかどうかを示す。
    has_custom_icon: bool = False
    # EN: Persistent ascending display order index shared across views.
    # JA: 画面全体で共有される永続的な昇順表示順インデックス。
    sort_order: int = 0
    # EN: Server group shown in lists, and this server's place in its starting order.
    # JA: 一覧で表示するサーバーグループと、その中での起動順。
    group_id: Optional[str] = None
    group_name: str = ""
    group_position: int = 0
    # EN: User-defined tags attached to this server instance.
    # JA: このサーバーインスタンスに付与されたユーザー定義タグ一覧。
    tags: List[str] = Field(default_factory=list)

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


class ServerReorderRequest(BaseModel):
    """
    EN: Request payload specifying ordered server IDs for updating display priority.
    JA: 表示順の更新対象となるサーバーIDの並びを指定するリクエストペイロード。
    """

    server_ids: List[str] = Field(default_factory=list)


class ServerCloneRequest(BaseModel):
    """
    EN: Request payload for duplicating an existing Minecraft server instance.
    JA: 既存の Minecraft サーバーインスタンスを複製するためのリクエストペイロード。
    """

    new_name: str = Field(..., min_length=1, max_length=128)
    port_mode: Literal["inherit", "auto", "manual"] = "auto"
    manual_port: Optional[int] = Field(default=None, ge=1, le=65535)
    copy_tags: bool = True
    overwrite_existing_by_name: bool = False


# ────────────────────────────────────────────────────────────
# EN: Server tags, launch preview, and download preview schemas.
# JA: サーバータグ・起動プレビュー・ダウンロードプレビュー スキーマ。
# ────────────────────────────────────────────────────────────
class LaunchPreviewRequest(BaseModel):
    """
    EN: Request payload for previewing server startup command line arguments.
    JA: サーバー起動コマンドライン引数をプレビューするためのリクエストペイロード。
    """

    server_type: str = "vanilla"
    launch_file: str = ""
    jar_file: str = ""
    min_memory: str = "1G"
    max_memory: str = "2G"
    jvm_args: str = ""
    java_path: Optional[str] = None
    java_version: Optional[str] = None


class LaunchPreviewOut(BaseModel):
    """
    EN: Response payload containing parsed startup command arguments and edition metadata.
    JA: 解析済み起動コマンド引数およびエディション情報を含むレスポンスペイロード。
    """

    argv: List[str]
    command: str
    edition: str
    notes: Dict[str, Any]


class DownloadPreviewRequest(BaseModel):
    """
    EN: Request payload for resolving server software download URLs and versions.
    JA: サーバーソフトウェアのダウンロードURLおよびバージョンを解決するためのリクエストペイロード。
    """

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
    bedrock_channel: Optional[str] = None


class DownloadPreviewOut(BaseModel):
    """
    EN: Response payload containing the resolved server software download URL.
    JA: 解決されたサーバーソフトウェアのダウンロードURL情報を含むレスポンスペイロード。
    """

    server_type: str
    category: str
    version: str
    download_url: str
    filename: str = ""


class ServerTypeMetadataOut(BaseModel):
    """
    EN: Metadata payload describing a supported server software type.
    JA: サポート対象のサーバーソフトウェア種別を表すメタデータペイロード。
    """

    server_type: str
    category: str
    label: str


class ServerTypesCatalogOut(BaseModel):
    """
    EN: Catalog response grouping supported server software types by category.
    JA: カテゴリ別に分類されたサポート対象サーバー種別のカタログレスポンス。
    """

    categories: List[str]
    by_category: Dict[str, List[str]]
    category_map: Dict[str, str]
    types: List[ServerTypeMetadataOut]


class ServerTagCreate(BaseModel):
    """
    EN: Request payload for assigning a new tag to a server instance.
    JA: サーバーインスタンスにタグを付与・登録するためのリクエストペイロード。
    """

    name: str = Field(..., min_length=1, max_length=64)


class ServerTagUpdate(BaseModel):
    """
    EN: Request payload for modifying an existing server tag name.
    JA: 既存のサーバータグ名を変更するためのリクエストペイロード。
    """

    name: str = Field(..., min_length=1, max_length=64)


class ServerTagOut(BaseModel):
    """
    EN: Response payload representing a server instance tag.
    JA: サーバーインスタンスに紐づくタグ情報を表すレスポンスペイロード。
    """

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
    """
    EN: Request payload for executing a console command on a running server.
    JA: 稼働中サーバーに対してコンソールコマンドを実行するためのリクエストペイロード。
    """

    command: str


class BackupCreate(BaseModel):
    """
    EN: Request payload for triggering a manual backup creation.
    JA: 手動バックアップの作成を実行するためのリクエストペイロード。
    """

    name: str = ""


class BackupOut(BaseModel):
    """
    EN: Response payload representing a completed or ongoing backup archive.
    JA: バックアップアーカイブの状態およびメタデータを表すレスポンスペイロード。
    """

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
    is_encrypted: bool = False
    remote_artifacts_json: str = "[]"
    created_at: datetime

    @field_serializer("created_at")
    def _ser_backup_created_at(self, value: datetime) -> str:
        return _ensure_utc_iso(value)


class BackupProfileCreate(BaseModel):
    """
    EN: Request payload for creating a backup profile configuration.
    JA: バックアッププロファイル設定を作成するためのリクエストペイロード。
    """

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
    remote_retention_enabled: bool = True
    keep_local: bool = True
    write_mode: Literal["staged", "direct"] = "staged"
    direct_server_mode: Literal["live", "stop"] = "live"
    freeze_limit_minutes: int = Field(15, ge=1, le=120)
    verify_readback: bool = False


class BackupProfileOut(BackupProfileCreate):
    """
    EN: Response payload representing a stored backup profile configuration.
    JA: 保存されたバックアッププロファイル設定を表すレスポンスペイロード。
    """

    model_config = ConfigDict(from_attributes=True)
    id: str
    server_id: str
    created_at: datetime

    @field_serializer("created_at")
    def _ser_profile_created_at(self, value: datetime) -> str:
        return _ensure_utc_iso(value)


class AutomationCreate(AutomationDefinition):
    """
    EN: Request payload creating or replacing an automation. An omitted notification mode uses the trigger default.
    JA: オートメーションを作成・更新するリクエスト。通知表示モードの省略時はトリガー種別の初期値を使う。
    """

    name: str = Field(..., min_length=1, max_length=128)
    tasks: List[Dict[str, Any]] = Field(default_factory=list, max_length=100)
    is_enabled: bool = True
    notification_center_mode: Optional[NotificationCenterMode] = None


class AutomationOut(AutomationDefinition):
    """
    EN: Response payload representing an automation and its last execution time.
    JA: オートメーションおよび最終実行時刻を表すレスポンスペイロード。
    """

    id: str
    server_id: Optional[str]
    group_id: Optional[str] = None
    name: str
    tasks: List[Dict[str, Any]]
    is_enabled: bool
    notification_center_mode: NotificationCenterMode
    last_run: Optional[datetime]
    created_at: datetime

    @field_serializer("last_run", "created_at")
    def _ser_automation_dt(self, value: Optional[datetime]) -> Optional[str]:
        return _ensure_utc_iso(value)


class AutomationCronPreviewRequest(BaseModel):
    """
    EN: Request payload for previewing upcoming run times from a cron expression.
    JA: Cron式から次回以降の実行予定時刻をプレビューするためのリクエストペイロード。
    """

    cron: Optional[str] = None
    seconds: Optional[str] = "0"
    year: Optional[str] = "*"
    timezone: Optional[str] = ""
    fields: Optional[Dict[str, Any]] = None
    count: Optional[int] = 5


class AutomationPreviewRequest(AutomationDefinition):
    """
    EN: Request payload describing an unsaved definition to summarize it and its available run context.
    JA: 未保存の定義について、要約と実行時に得られる情報を確認するリクエストペイロード。
    """

    server_id: Optional[str] = None
    tasks: List[Dict[str, Any]] = Field(default_factory=list, max_length=100)
    count: int = Field(default=5, ge=1, le=20)


class AutomationExternalEvent(BaseModel):
    """
    EN: Payload recording an external event such as a webhook or file change for automations.
    JA: Webhook やファイル変更などの外部イベントをオートメーションへ記録するペイロード。
    """

    kind: str
    value: Optional[Any] = None
    detail: str = Field(default="", max_length=300)
    server_id: Optional[str] = None


class AutomationRunNowRequest(BaseModel):
    """
    EN: Optional request payload specifying execution run_mode and condition bypass for immediate triggers.
    JA: オートメーションの即時実行時に実行モードおよび実行条件スキップ可否を指定するためのリクエストペイロード。
    """

    run_mode: str = Field(default="manual", pattern=r"^(normal|manual|test_safe)$")
    bypass_conditions: bool = False


class AutomationDryRunRequest(BaseModel):
    """
    EN: Request payload configuring isolated dry-run simulation and optional virtual runtime overrides.
    JA: 完全隔離ドライランのシミュレーション条件および任意の仮想ランタイム上書きパラメータ。
    """

    bypass_conditions: bool = False
    simulated_now: Optional[datetime] = None
    mock_server_status: Optional[Literal["running", "stopped", "starting", "stopping", "error", "crashed"]] = None
    mock_player_count: Optional[int] = Field(default=None, ge=0, le=100000)
    mock_tps: Optional[float] = Field(default=None, ge=0.0, le=20.0)
    mock_maintenance_mode: Optional[bool] = None
    mock_events: list[str] = Field(default_factory=list, max_length=20)
    # EN: Player name or external value attached to mock events so event filters can be tested.
    # JA: イベントフィルターを検証できるよう、仮想イベントに付与するプレイヤー名または外部値。
    mock_event_value: str = Field(default="", max_length=256)

    @field_validator("mock_events")
    @classmethod
    def _validate_mock_events(cls, value: list[str]) -> list[str]:
        cleaned = list(dict.fromkeys(name for name in (str(raw or "").strip() for raw in value) if name))
        for name in cleaned:
            if name not in MOCKABLE_EVENT_KINDS:
                raise ValueError(f"Unsupported mock event: {name}")
        return cleaned


class AutomationDraftDryRunRequest(AutomationDefinition):
    """
    EN: Request payload for executing a dry-run simulation on an unsaved automation draft.
    JA: 未保存のオートメーション下書きに対してドライランシミュレーションを実行するためのリクエストペイロード。
    """

    name: str = "Draft"
    server_id: Optional[str] = None
    group_id: Optional[str] = None
    tasks: List[Dict[str, Any]] = Field(default_factory=list, max_length=100)
    is_enabled: bool = True
    dry_run: AutomationDryRunRequest = Field(default_factory=AutomationDryRunRequest)


class AutomationExecutionLogOut(BaseModel):
    """
    EN: Response payload representing a persisted automation execution log record.
    JA: 永続化されたオートメーション実行履歴レコードを表すレスポンスペイロード。
    """

    model_config = ConfigDict(from_attributes=True)
    id: int
    profile_id: Optional[str] = None
    server_id: Optional[str] = None
    group_id: Optional[str] = None
    profile_name: str = ""
    trigger_type: str = "schedule"
    run_mode: str = "normal"
    status: str = "success"
    started_at: datetime
    finished_at: Optional[datetime] = None
    duration_ms: int = 0
    summary: str = ""
    task_results_json: str = "[]"

    @field_serializer("started_at")
    def _ser_exec_started(self, value: datetime) -> str:
        return _ensure_utc_iso(value)

    @field_serializer("finished_at")
    def _ser_exec_finished(self, value: Optional[datetime]) -> Optional[str]:
        return _ensure_utc_iso(value)


class NotificationOut(BaseModel):
    """
    EN: Response payload representing an asynchronous system notification or task progress.
    JA: 非同期システム通知またはタスク進捗状況を表すレスポンスペイロード。
    """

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
    is_read: bool = False

    @field_serializer("created_at")
    def _ser_notification_created_at(self, value: datetime) -> str:
        return _ensure_utc_iso(value)

    @field_serializer("completed_at")
    def _ser_completed_at(self, value: Optional[datetime]) -> Optional[str]:
        return _ensure_utc_iso(value)


class TaskCreate(BaseModel):
    """
    EN: Request payload for registering a background recurring task.
    JA: バックグラウンド定期実行タスクを登録するためのリクエストペイロード。
    """

    server_id: Optional[str] = None
    name: str
    task_type: str
    cron_expression: str
    payload: str = "{}"
    is_enabled: bool = True


class TaskOut(BaseModel):
    """
    EN: Response payload representing a background task configuration and last run time.
    JA: バックグラウンドタスクの設定および最終実行時刻を表すレスポンスペイロード。
    """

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
    """
    EN: Detailed telemetry snapshot response containing host, process, and game performance metrics.
    JA: ホスト・プロセス・ゲーム性能の指標を含む詳細なテレメトリスナップショットレスポンス。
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
    # EN: Extended metrics. Units: host_*=%, disk_free_mb=MB, *_kbps=KB/s, world_size_mb=MB.
    # JA: 拡張指標群。単位: host_*=%、disk_free_mb=MB、*_kbps=KB/s、world_size_mb=MB。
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
    # EN: Advanced JVM and world metrics. Units: jvm_heap_*=MB, gc_time_ms=ms, world_load_time_ms=ms.
    # JA: JVMおよびワールド高度指標。単位: jvm_heap_*=MB、gc_time_ms=ms、world_load_time_ms=ms。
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
    """
    EN: Paginated response contract for querying historical server telemetry metrics.
    JA: サーバーの時系列テレメトリ指標をクエリするためのページネーション対応レスポンス契約。
    """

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
    """
    EN: Statistical summary aggregate (avg, min, max, p95) for a single metric over a time window.
    JA: 指定期間内における単一指標の統計集計値 (平均・最小・最大・95パーセンタイル)。
    """

    avg: Optional[float] = None
    min: Optional[float] = None
    max: Optional[float] = None
    p95: Optional[float] = None
    latest: Optional[float] = None
    measured_count: int = 0
    missing_count: int = 0


class DataQualityOut(BaseModel):
    """
    EN: Data quality summary indicating sample counts, missing rates, and collector status.
    JA: サンプル数、欠測率、およびコレクターの状態を示すデータ品質サマリー。
    """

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
    """
    EN: Server availability summary based on observed sample intervals and state durations.
    JA: 観測サンプル間隔と状態継続時間に基づくサーバー可用性サマリー。
    """

    running_seconds: float = 0.0
    stopped_seconds: float = 0.0
    error_seconds: float = 0.0
    unreachable_seconds: float = 0.0
    unobserved_seconds: float = 0.0
    availability_percent: Optional[float] = None
    unavailable_reason: Optional[str] = None


class MetricsSummaryOut(BaseModel):
    """
    EN: Comprehensive server metrics summary response combining aggregates, data quality, and uptime.
    JA: 統計集計、データ品質、および稼働サマリーを統合した包括的メトリクスレスポンス。
    """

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
    """
    EN: Measurement capability descriptor indicating whether a specific metric is supported.
    JA: 特定の指標が収集可能かどうかを示す計測能力記述スキーマ。
    """

    supported: bool
    reason: Optional[str] = None
    note: Optional[str] = None


class MetricsCapabilitiesOut(BaseModel):
    """
    EN: Metric collection capabilities response across platform, edition, and integrations.
    JA: プラットフォーム、エディション、および連携方式に応じた指標収集能力のレスポンス。
    """

    server_id: Optional[str] = None
    platform: str = ""
    edition: str = ""
    metrics: Dict[str, MetricCapability]
    # EN: Capability states for each integration type (console/rcon/jmx/plugin).
    # JA: 連携方式 (console/rcon/jmx/plugin) ごとの対応状態。
    integrations: Dict[str, MetricCapability] = {}


class ServerSummaryItemOut(BaseModel):
    """
    EN: High-level server status item for the overall dashboard summary view.
    JA: ダッシュボード全体サマリービュー向けのサーバー最新状態行アイテム。
    """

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
    """
    EN: Daily unique player count trend item including new and returning player counts.
    JA: 新規・リピート数を含む日次ユニークプレイヤー推移アイテム。
    """

    date: str
    uu: int
    new_count: int
    returning_count: int


class PlayerAnalysisOut(BaseModel):
    """
    EN: Privacy-preserving player analytics response aggregated via salted hashes without storing plaintext identifiers.
    JA: 個人識別子を平文保存せずソルト付きハッシュで集計するプライバシー配慮型プレイヤー分析レスポンス。
    """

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

    # EN: Privacy-aware detailed player analytics fields.
    # JA: プライバシー配慮型プレイヤー詳細分析フィールド。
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
    """
    EN: Request payload for enabling or disabling detailed privacy-aware player analytics.
    JA: プライバシー配慮型プレイヤー詳細分析の有効/無効を設定するリクエストペイロード。
    """

    enabled: bool


class PlayerDetailSettingsOut(BaseModel):
    """
    EN: Configuration status response for privacy-preserving player detailed analytics.
    JA: プライバシー配慮型プレイヤー詳細分析の設定状態を表すレスポンス。
    """

    enabled: bool
    retention_days: int
    salt_rotated_at: Optional[str] = None


class OrgSummaryItemOut(BaseModel):
    """
    EN: Organization-level summary row item representing high-level server state and resource usage.
    JA: 組織全体サマリー向けのサーバー状態およびリソース使用状況アイテム。
    """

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
    """
    EN: Organization-level aggregate response summarizing status across all accessible servers.
    JA: アクセス可能な全サーバーの状態およびリソースを一括集計した組織サマリーレスポンス。
    """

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
    """
    EN: Single UTC weekday-and-hour cell representation for activity heatmap visualization.
    JA: アクティビティヒートマップ表示用のUTC曜日・時間別セルデータ。
    """

    weekday: int  # EN: 0=Mon..6=Sun / JA: 0=月..6=日
    hour: int  # EN: 0-23 UTC hour / JA: 0-23 UTC時間
    avg: float
    max: float
    min: float
    count: int


class HeatmapOut(BaseModel):
    """
    EN: Activity heatmap response data aggregated across weekday and hourly buckets.
    JA: 曜日および時間バケット別に集計されたアクティビティヒートマップレスポンス。
    """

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
    """
    EN: Time-series telemetry dataset for a single server within a multi-server comparison.
    JA: 複数サーバー比較ビューにおける単一サーバーの時系列テレメトリデータ系列。
    """

    model_config = ConfigDict(from_attributes=True)
    server_id: str
    name: str = ""
    display_name: str = ""
    count: int = 0
    metrics: List[MetricOut] = []


class MetricsCompareOut(BaseModel):
    """
    EN: Comparative time-series telemetry response comparing multiple servers over a common window.
    JA: 共通期間における複数サーバーのテレメトリ指標を比較評価するレスポンス。
    """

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
    """
    EN: Response payload representing an administrative audit log entry.
    JA: 管理操作の監査ログエントリを表すレスポンスペイロード。
    """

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
    """
    EN: Request payload for initiating an inter-server file or directory transfer operation.
    JA: サーバー間のファイルまたはディレクトリ転送ジョブを開始するためのリクエストペイロード。
    """

    source_server_id: str
    destination_server_id: str
    paths: List[str] = []
    destination_dir: str = ""
    operation: str = "copy"
    conflict_strategy: str = "overwrite"
    # EN: Backward compatibility for legacy single-path API callers.
    # JA: 単一パス指定の旧APIクライアント向け後方互換フィールド。
    source_path: Optional[str] = None
    destination_path: Optional[str] = None

    @model_validator(mode="after")
    def _normalize_legacy_fields(self):
        # EN: Normalize legacy source_path/destination_path into paths and destination_dir.
        # JA: 単一パス形式の指定を paths および destination_dir 形式へ正規化する。
        if not self.paths and self.source_path:
            self.paths = [self.source_path]
            if self.destination_path:
                # EN: Extract destination directory and basename from full destination path.
                # JA: 書き込み先フルパスからディレクトリとベース名を抽出して格納する。
                dst = self.destination_path.replace("\\", "/")
                self.destination_dir = dst.rsplit("/", 1)[0] if "/" in dst else ""
        return self


class TransferConflictCheckRequest(BaseModel):
    """
    EN: Request payload for checking naming conflicts within a destination transfer directory.
    JA: 転送先ディレクトリ内における同名競合の有無を事前検出するためのリクエストペイロード。
    """

    source_server_id: Optional[str] = None
    destination_server_id: str
    destination_dir: str = ""
    names: List[str] = []


# ────────────────────────────────────────────────────────────
# EN: Discord credential set schemas.
# JA: Discord 資格情報セット スキーマ。
# ────────────────────────────────────────────────────────────
class DiscordCredentialSetCreate(BaseModel):
    """
    EN: Request payload for creating a Discord credential set (bot token or webhook URL).
    JA: Discord資格情報セット (BotトークンまたはWebhook URL) を作成するためのリクエストペイロード。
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
    """
    EN: Request payload for modifying an existing Discord credential set.
    JA: 既存のDiscord資格情報セットを更新するためのリクエストペイロード。
    """

    name: Optional[str] = None
    description: Optional[str] = None
    default_channel_id: Optional[str] = None
    is_enabled: Optional[bool] = None
    secret_value: Optional[str] = None


class DiscordCredentialSetInherit(BaseModel):
    """
    EN: Request payload for inheriting or cloning a Discord credential set for a specific server.
    JA: 特定サーバー用にDiscord資格情報セットを継承・複製するためのリクエストペイロード。
    """

    new_name: str = Field(..., min_length=1, max_length=128)
    new_secret_value: str = Field(..., min_length=1)
    description: Optional[str] = None
    default_channel_id: Optional[str] = None
    scope: Optional[str] = None
    server_id: Optional[str] = None
    is_enabled: bool = True


class DiscordCredentialTestRequest(BaseModel):
    """
    EN: Optional request payload supplying an override Discord channel ID for credential test delivery.
    JA: 資格情報セットのテスト送信時に送信先チャンネル ID を上書き指定するためのリクエストペイロード。
    """

    channel_id: Optional[str] = None


class DiscordCredentialSetOut(BaseModel):
    """
    EN: Response payload representing Discord credential metadata without exposing raw secrets.
    JA: 生のシークレットを露出させずにメタデータを表すDiscord資格情報レスポンスペイロード。
    """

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
    linked_server_count: int = 0
    linked_server_names: List[str] = Field(default_factory=list)
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class DiscordCustomTemplateCreate(BaseModel):
    """
    EN: Request payload for saving a reusable custom Discord message template.
    JA: 再利用可能なカスタム Discord メッセージテンプレートの作成リクエスト。
    """

    name: str = Field(..., min_length=1, max_length=128)
    category: str = Field(default="custom", pattern=r"^(server_event|player|chat_relay|automation|alert|custom)$")
    scope: str = Field(default="global", pattern=r"^(global|server)$")
    server_id: Optional[str] = None
    description: str = Field(default="", max_length=256)
    template: DiscordMessageTemplatePayload


class DiscordCustomTemplateUpdate(BaseModel):
    """
    EN: Request payload for updating an existing custom Discord message template.
    JA: 既存のカスタム Discord メッセージテンプレート更新リクエスト。
    """

    name: Optional[str] = Field(default=None, min_length=1, max_length=128)
    category: Optional[str] = Field(default=None, pattern=r"^(server_event|player|chat_relay|automation|alert|custom)$")
    description: Optional[str] = Field(default=None, max_length=256)
    template: Optional[DiscordMessageTemplatePayload] = None


class DiscordTemplateOut(BaseModel):
    """
    EN: Response payload representing either a built-in preset or a DB-persisted custom Discord template.
    JA: 組み込みプリセットまたは DB 保存済みカスタム Discord テンプレートを表すレスポンス。
    """

    id: str
    name: str
    category: str
    scope: str
    server_id: Optional[str] = None
    description: str = ""
    is_builtin: bool = False
    label_key: str = ""
    description_key: str = ""
    template: DiscordMessageTemplatePayload
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class DiscordPlaceholderDefOut(BaseModel):
    """
    EN: Metadata descriptor for a dynamic Discord template placeholder variable.
    JA: Discord テンプレート用動的プレースホルダー変数のメタデータ定義。
    """

    key: str
    token: str
    category: str
    label_key: str
    description_key: str
    is_url: bool
    available_in: List[str]
    sample_value: str
    requires: str = ""


# ────────────────────────────────────────────────────────────


# ────────────────────────────────────────────────────────────
# EN: User permission grant schemas.
# JA: ユーザー単位個別権限スキーマ。
# ────────────────────────────────────────────────────────────
class UserPermissionGrantSet(BaseModel):
    """
    EN: Request payload for granting or denying a specific permission directly to a user.
    JA: ユーザーに対して個別の権限を直接付与または拒否するためのリクエストペイロード。
    """

    permission_key: str = Field(..., min_length=1, max_length=128)
    effect: str = Field("allow", pattern=r"^(allow|deny)$")
    server_id: Optional[str] = None
    expires_at: Optional[datetime] = None
    reason: str = Field("", max_length=512)


# ────────────────────────────────────────────────────────────
# EN: Group and delegation management schemas.
# JA: グループ管理・委任管理スキーマ。
# ────────────────────────────────────────────────────────────
class GroupCreate(BaseModel):
    """
    EN: Request payload for creating a user group with optional initial members and roles.
    JA: 初期メンバーおよびロールを指定してユーザーグループを作成するためのリクエストペイロード。
    """

    name: str = Field(..., min_length=1, max_length=64)
    description: str = Field("", max_length=256)
    member_ids: List[str] = Field(default_factory=list)
    role_ids: List[str] = Field(default_factory=list)


class GroupUpdate(BaseModel):
    """
    EN: Request payload for updating a user group's name or description.
    JA: ユーザーグループの名称または説明文を更新するためのリクエストペイロード。
    """

    name: Optional[str] = Field(default=None, min_length=1, max_length=64)
    description: Optional[str] = Field(default=None, max_length=256)


class GroupMemberBrief(BaseModel):
    """
    EN: Compact user member summary within a group detail response.
    JA: グループ詳細レスポンス内に含まれるユーザーメンバーの要約情報。
    """

    id: str
    username: str
    display_name: str = ""
    is_active: bool = True
    permission_level: int = 100


class GroupRoleBrief(BaseModel):
    """
    EN: Compact role summary assigned to a group.
    JA: グループに割り当てられたロールの要約情報。
    """

    id: str
    name: str
    is_system_role: bool = False


class GroupOut(BaseModel):
    """
    EN: Detailed user group response payload containing member, role, and permission grant lists.
    JA: メンバー、ロール、および個別権限リストを含むユーザーグループ詳細レスポンス。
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
    """
    EN: Request payload for batch-updating member assignments of a user group.
    JA: ユーザーグループの所属メンバーを一括更新するためのリクエストペイロード。
    """

    user_ids: List[str] = Field(default_factory=list)


class GroupRolesSet(BaseModel):
    """
    EN: Request payload for batch-updating role assignments granted to a user group.
    JA: ユーザーグループに付与するロールを一括更新するためのリクエストペイロード。
    """

    role_ids: List[str] = Field(default_factory=list)


class GroupPermissionGrantSet(BaseModel):
    """
    EN: Request payload for configuring individual permission grants or denials on a group.
    JA: グループに対して個別の権限を付与または拒否設定するためのリクエストペイロード。
    """

    permission_key: str = Field(..., min_length=1, max_length=128)
    effect: str = Field("allow", pattern=r"^(allow|deny)$")
    server_id: Optional[str] = None
    expires_at: Optional[datetime] = None
    reason: str = Field("", max_length=512)


class DelegationRuleCreate(BaseModel):
    """
    EN: Request payload for creating a permission delegation rule to an intermediary manager.
    JA: 中間管理者に対する権限委任ルールを作成するためのリクエストペイロード。
    """

    delegatee_id: str = Field(..., min_length=1)
    max_permission_level: int = Field(default=100, ge=1, le=100)
    allowed_role_ids: List[str] = Field(default_factory=list)
    allowed_permission_keys: List[str] = Field(default_factory=list)
    allowed_server_ids: List[str] = Field(default_factory=lambda: ["*"])
    is_active: bool = True
    expires_at: Optional[datetime] = None


class DelegationRuleUpdate(BaseModel):
    """
    EN: Request payload for modifying an existing permission delegation rule.
    JA: 既存の権限委任ルールを更新するためのリクエストペイロード。
    """

    delegatee_id: Optional[str] = Field(default=None, min_length=1)
    max_permission_level: Optional[int] = Field(default=None, ge=1, le=100)
    allowed_role_ids: Optional[List[str]] = None
    allowed_permission_keys: Optional[List[str]] = None
    allowed_server_ids: Optional[List[str]] = None
    is_active: Optional[bool] = None
    expires_at: Optional[datetime] = None


class DelegationRuleOut(BaseModel):
    """
    EN: Response payload representing an active permission delegation rule.
    JA: 有効な権限委任ルールの設定内容を表すレスポンスペイロード。
    """

    model_config = ConfigDict(from_attributes=True)
    id: str
    granter_id: str
    delegatee_id: str
    max_permission_level: int = 100
    allowed_role_ids: List[str] = Field(default_factory=list)
    allowed_permission_keys: List[str] = Field(default_factory=list)
    allowed_server_ids: List[str] = Field(default_factory=lambda: ["*"])
    is_active: bool = True
    expires_at: Optional[datetime] = None
    is_expired: bool = False
    created_at: datetime
    updated_at: Optional[datetime] = None
    granter_name: str = ""
    delegatee_name: str = ""
    allowed_roles: List[dict] = Field(default_factory=list)
    allowed_permissions: List[dict] = Field(default_factory=list)

    @field_serializer("expires_at")
    def _ser_deleg_expires_at(self, value: Optional[datetime]) -> Optional[str]:
        return _ensure_utc_iso(value)

    @field_serializer("created_at")
    def _ser_deleg_created_at(self, value: datetime) -> str:
        return _ensure_utc_iso(value)

    @field_serializer("updated_at")
    def _ser_deleg_updated_at(self, value: Optional[datetime]) -> Optional[str]:
        return _ensure_utc_iso(value)


class UserPermissionGrantOut(BaseModel):
    """
    EN: Response payload representing an individual permission grant assigned to a user.
    JA: ユーザーに割り当てられた個別権限付与設定を表すレスポンスペイロード。
    """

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
    is_expired: bool = False
    expired_at: Optional[datetime] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    @field_serializer("expires_at")
    def _ser_grant_expires_at(self, value: Optional[datetime]) -> Optional[str]:
        return _ensure_utc_iso(value)

    @field_serializer("expired_at")
    def _ser_grant_expired_at(self, value: Optional[datetime]) -> Optional[str]:
        return _ensure_utc_iso(value)

    @field_serializer("created_at")
    def _ser_grant_created_at(self, value: datetime) -> str:
        return _ensure_utc_iso(value)

    @field_serializer("updated_at")
    def _ser_grant_updated_at(self, value: Optional[datetime]) -> Optional[str]:
        return _ensure_utc_iso(value)


# ────────────────────────────────────────────────────────────
# EN: MFA, reauthentication, and session management schemas.
# JA: MFA・再認証・セッション管理スキーマ。
# ────────────────────────────────────────────────────────────
class MfaVerifyRequest(BaseModel):
    """
    EN: Second-stage login request payload with MFA pending token and TOTP verification code.
    JA: MFA保留トークンおよびTOTP検証コードによる2段階ログインリクエストペイロード。
    """

    token: str = Field(..., min_length=1)
    code: str = Field(..., min_length=6, max_length=32)


class MfaBootstrapRequest(BaseModel):
    """
    EN: Request payload to initiate MFA setup during login when MFA enrollment is required.
    JA: MFA必須ポリシー適用時にログイン途中でセットアップを開始するためのリクエストペイロード。
    """

    token: str = Field(..., min_length=1)


class MfaConfirmRequest(BaseModel):
    """
    EN: Request payload for confirming MFA enrollment by validating a TOTP code against secret.
    JA: 発行済みシークレットに対するTOTPコードを検証してMFA有効化を確定するリクエスト。
    """

    code: str = Field(..., min_length=6, max_length=8)


class MfaDismissRequest(BaseModel):
    """
    EN: Request payload for dismissing the login MFA setup prompt for the current user.
    JA: 現在のユーザーに対してログイン時のMFA設定案内を非表示化するためのリクエスト。
    """

    token: str = Field(..., min_length=1)


class MfaDisableRequest(BaseModel):
    """
    EN: Request payload for disabling MFA requiring confirmation with current password and TOTP or recovery code.
    JA: 現在のパスワードおよび認証コード（TOTP / リカバリーコード）確認を経て MFA を無効化するリクエストペイロード。
    """

    password: str = Field(..., min_length=1, max_length=128)
    totp_code: str = Field(..., min_length=1, max_length=32)


class MfaStatusOut(BaseModel):
    """
    EN: Response payload representing the user's current MFA enrollment status and policy.
    JA: ユーザーの現在のMFA設定状態および適用ポリシーを表すレスポンスペイロード。
    """

    enabled: bool = False
    required: bool = False
    # EN: MFA policy mode (required / optional / disabled).
    # JA: MFA運用区分 (required / optional / disabled)。
    policy: str = "optional"
    # EN: Current flag indicating whether login MFA setup prompt has been dismissed.
    # JA: ログイン時のMFA設定案内を非表示にする設定の現在値。
    setup_dismissed: bool = False
    # EN: Count of unused one-time MFA recovery codes remaining for this user.
    # JA: 未使用のまま残っている使い捨て MFA リカバリコード件数。
    recovery_codes_remaining: int = 0
    # EN: Number of WebAuthn passkeys registered for this user.
    # JA: このユーザーに登録されている WebAuthn パスキー件数。
    passkey_count: int = 0


class MfaSetupDismissedRequest(BaseModel):
    """
    EN: Request payload for toggling whether the MFA setup recommendation prompt is shown.
    JA: MFA設定推奨案内の再表示または非表示を切り替えるためのリクエストペイロード。
    """

    dismissed: bool


class ReauthRequest(BaseModel):
    """
    EN: Request payload for sensitive action step-up reauthentication with password and TOTP.
    JA: パスワードおよびTOTPによる機密操作前のステップアップ再認証リクエストペイロード。
    """

    password: str = Field(..., min_length=1, max_length=128)
    totp_code: Optional[str] = Field(default=None, max_length=32)


class ReauthResponse(BaseModel):
    """
    EN: Response payload returning a short-lived reauthentication token for sensitive actions.
    JA: 機密操作APIに提示するための短命再認証トークンを返すレスポンスペイロード。
    """

    reauth_token: str
    expires_in: int


class SessionOut(BaseModel):
    """
    EN: Response payload representing an active user session and client device metadata.
    JA: アクティブなユーザーセッションおよびクライアント端末メタデータを表すレスポンス。
    """

    jti: str
    ip_address: str = ""
    user_agent: str = ""
    # EN: Client device, OS, browser, and approximate geographical region metadata.
    # JA: クライアント端末・OS・ブラウザ・概算地域のメタデータ情報。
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
    """
    EN: Administrative session response payload including associated user account details.
    JA: 紐づくユーザーアカウント情報を含んだ管理者向けセッションレスポンスペイロード。
    """

    user_id: str = ""
    username: str = ""
    display_name: str = ""


class MfaPolicySetRequest(BaseModel):
    """
    EN: Request payload for an administrator to update another user's MFA policy requirement.
    JA: 管理者が他ユーザーのMFA適用ポリシー (必須/任意/無効) を変更するリクエスト。
    """

    policy: str = Field(..., pattern=r"^(required|optional|disabled)$")


class MfaUserStateOut(BaseModel):
    """
    EN: Response payload detailing a managed user's MFA status and applied policy for admins.
    JA: 管理者向けに管理対象ユーザーのMFA状態および適用ポリシーを表すレスポンス。
    """

    user_id: str
    username: str
    display_name: str = ""
    role: str = "user"
    permission_level: int = 100
    mfa_enabled: bool = False
    mfa_policy: str = "optional"


# ────────────────────────────────────────────────────────────
# EN: Alert, incident, and event correlation schemas.
# JA: アラート・インシデント・イベント相関スキーマ。
# ────────────────────────────────────────────────────────────
class AlertRuleCreate(BaseModel):
    """
    EN: Request payload for creating an alerting rule with thresholds and notification channels.
    JA: しきい値および通知チャネルを指定してアラートルールを作成するためのリクエスト。
    """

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
    """
    EN: Request payload for updating an existing alert rule's thresholds or configuration.
    JA: 既存アラートルールのしきい値や構成設定を更新するためのリクエストペイロード。
    """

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
    silenced_until: Optional[datetime] = None


class AlertRuleSilenceRequest(BaseModel):
    """
    EN: Request payload to temporarily mute an alert rule or clear an active silence window.
    JA: アラートルールを一時的にサイレンス化またはサイレンス解除するためのリクエストペイロード。
    """

    minutes: Optional[int] = Field(default=None, ge=1, le=43200)
    silenced_until: Optional[datetime] = None
    clear: bool = False


class AlertRuleDryRunRequest(BaseModel):
    """
    EN: Request payload to dry-run an unsaved or modified alert rule against current telemetry.
    JA: 未保存または編集中のアラートルールを最新テレメトリに対してドライラン評価するリクエストペイロード。
    """

    server_id: Optional[str] = None
    name: str = Field(default="", max_length=128)
    metric: str = Field(..., max_length=32)
    operator: str = Field(..., max_length=32)
    threshold: float
    unit: str = Field(default="", max_length=16)
    severity: str = Field(default="warning", max_length=16)
    duration_seconds: int = Field(default=0, ge=0, le=86400)
    recover_threshold: Optional[float] = None
    schedule_config: Dict[str, Any] = Field(default_factory=dict)


class AlertRuleOut(BaseModel):
    """
    EN: Response payload representing an active alert rule configuration.
    JA: 有効なアラートルール設定を表すレスポンスペイロード。
    """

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
    silenced_until: Optional[datetime] = None
    created_by: str = ""
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    @field_serializer("silenced_until", "created_at", "updated_at")
    def _ser_rule_dt(self, value: Optional[datetime]) -> Optional[str]:
        return _ensure_utc_iso(value)


class AlertIncidentOut(BaseModel):
    """
    EN: Response payload representing a triggered alert incident and its lifecycle state.
    JA: 発火したアラートインシデントおよびそのライフサイクル状態を表すレスポンス。
    """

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
    # EN: Optional display fields populated via JOIN queries.
    # JA: 表示用に結合して返す任意フィールド。
    rule_name: str = ""
    server_name: str = ""

    @field_serializer("fired_at", "resolved_at", "last_notified_at", "created_at")
    def _ser_incident_dt(self, value: Optional[datetime]) -> Optional[str]:
        return _ensure_utc_iso(value)


class AlertIncidentsResponse(BaseModel):
    """
    EN: Paginated list response for querying alert incidents.
    JA: アラートインシデントの一覧および総件数を表すレスポンス。
    """

    incidents: List[AlertIncidentOut] = []
    total: int = 0


class AlertIncidentUpdateRequest(BaseModel):
    """
    EN: Request payload for updating an incident's status, assignee, or resolution comments.
    JA: インシデントの状態、担当者、または対応コメントを更新するためのリクエスト。
    """

    status: Optional[str] = Field(default=None, max_length=16)
    assignee_id: Optional[str] = None
    comment: Optional[str] = Field(default=None, max_length=2000)


class AlertIncidentEntryOut(BaseModel):
    """
    EN: Response payload representing a timeline or comment entry on an alert incident.
    JA: アラートインシデントのタイムラインまたはコメント履歴を表すレスポンスペイロード。
    """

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
    """
    EN: Response payload containing full details and timeline entries for an alert incident.
    JA: アラートインシデントの詳細情報およびタイムライン履歴を含むレスポンスペイロード。
    """

    incident: AlertIncidentOut
    entries: List[AlertIncidentEntryOut] = []


class AlertCapabilitiesOut(BaseModel):
    """
    EN: Response payload indicating currently configured and available notification channels.
    JA: 設定済みで現在利用可能な通知チャネルの状態を示すレスポンスペイロード。
    """

    channels: Dict[str, bool] = {}


class AlertActionExecuteRequest(BaseModel):
    """
    EN: Request payload for manually triggering an approved remediation action on an incident.
    JA: インシデントに対して承認された自動対応アクションを手動実行するリクエスト。
    """

    action: str = Field(..., max_length=32)  # warning / backup / restart


class AlertActionApproveRequest(BaseModel):
    """
    EN: Request payload for approving or rejecting a proposed remediation action on an alert incident.
    JA: アラートインシデントに対する自動対応提案を承認または却下するリクエスト。
    """

    decision: Literal["approve", "reject"]
    action: Optional[str] = Field(default=None, max_length=32)


class AlertChannelTestRequest(BaseModel):
    """
    EN: Request payload for triggering a test notification delivery on email or webhook channels.
    JA: メールまたは汎用 Webhook 通知チャネルのテスト送信を実行するリクエスト。
    """

    channel: Literal["email", "webhook", "discord"]


class MetricEventOut(BaseModel):
    """
    EN: Response payload representing a metric annotation or server configuration change event.
    JA: 指標グラフ上の注記またはサーバー構成変更イベントを表すレスポンスペイロード。
    """

    id: str
    server_id: Optional[str] = None
    event_type: str
    label: str = ""
    detail: Dict[str, Any] = {}
    occurred_at: Optional[str] = None
    # EN: Auditability tracking (creator identity and originating source).
    # JA: 監査証跡情報 (作成者および作成元種別)。
    created_by: str = "system"
    source: str = "auto"


class MetricsEventsResponse(BaseModel):
    """
    EN: Response payload listing metric annotation events within a specified time range.
    JA: 指定期間内における指標注記イベント一覧を返却するレスポンスペイロード。
    """

    server_id: str
    since: Optional[str] = None
    until: Optional[str] = None
    events: List[MetricEventOut] = []


# ────────────────────────────────────────────────────────────
# EN: Extended metrics aggregation and forecasting schemas.
# JA: メトリクス拡張集計・容量予測スキーマ。
# ────────────────────────────────────────────────────────────
class MetricBucketMetricOut(BaseModel):
    """
    EN: Statistical metrics summary aggregated within a specific time bucket.
    JA: 特定の時間バケット内で集計された統計指標サマリー。
    """

    min: Optional[float] = None
    max: Optional[float] = None
    avg: Optional[float] = None
    p95: Optional[float] = None
    measured_count: int = 0
    missing_count: int = 0


class MetricBucketOut(BaseModel):
    """
    EN: Single time-bucket representation within an aggregated metrics response.
    JA: 集計メトリクスレスポンスにおける単一の時間バケットデータ。
    """

    bucket_start: datetime
    sample_count: int = 0
    quality: str = "no_data"
    metrics: Dict[str, MetricBucketMetricOut] = {}

    @field_serializer("bucket_start")
    def _ser_bucket_start(self, value: datetime) -> str:
        return _ensure_utc_iso(value)


class AggregateResponseOut(BaseModel):
    """
    EN: Response contract for querying metrics downsampled into uniform time buckets.
    JA: 均等な時間バケットにダウンサンプリングされた集計メトリクスを返すレスポンス契約。
    """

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
    """
    EN: Statistical metric summary computed over a baseline comparison time window.
    JA: ベースライン比較期間において算出された統計指標サマリー。
    """

    avg: Optional[float] = None
    min: Optional[float] = None
    max: Optional[float] = None
    measured_count: int = 0
    missing_count: int = 0
    sample_count: int = 0


class BaselineCompareOut(BaseModel):
    """
    EN: Metric comparison response comparing the current time window against a historical baseline.
    JA: 現在の対象期間と過去のベースライン期間の指標を比較評価するレスポンス。
    """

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
    """
    EN: Projected metric forecast point with 95% confidence intervals.
    JA: 95%信頼区間を伴うメトリクスの将来予測値データ点。
    """

    at: str
    value: float
    lower: float
    upper: float


class ForecastOut(BaseModel):
    """
    EN: Resource capacity forecast response based on historical trend extrapolation.
    JA: 過去のトレンド外挿に基づくリソース容量予測レスポンス。
    """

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
    threshold: Optional[float] = None
    days_until_threshold: Optional[float] = None
    threshold_status: Optional[str] = None
    threshold_reason: Optional[str] = None


class MetricChangeEventCreate(BaseModel):
    """
    EN: Request payload for manually recording a configuration change or maintenance event.
    JA: 構成変更またはメンテナンスイベントを手動記録するためのリクエストペイロード。
    """

    event_type: str = Field(..., min_length=1, max_length=32)
    label: str = Field(default="", max_length=256)
    detail: Dict[str, Any] = Field(default_factory=dict)
    occurred_at: Optional[datetime] = None


class SavedViewCreate(BaseModel):
    """
    EN: Request payload for saving a customized metrics dashboard view configuration.
    JA: カスタマイズされたメトリクスダッシュボード表示設定を保存するリクエスト。
    """

    name: str = Field(..., min_length=1, max_length=128)
    config: Dict[str, Any] = Field(default_factory=dict)
    share_scope: str = Field(default="private", pattern=r"^(private|all)$")
    shared_user_ids: List[str] = Field(default_factory=list)


class SavedViewUpdate(BaseModel):
    """
    EN: Request payload for modifying an existing saved metrics dashboard view.
    JA: 既存の保存済みダッシュボード表示設定を更新するためのリクエストペイロード。
    """

    name: Optional[str] = Field(default=None, min_length=1, max_length=128)
    config: Optional[Dict[str, Any]] = None
    share_scope: Optional[str] = Field(default=None, pattern=r"^(private|all)$")
    shared_user_ids: Optional[List[str]] = None


class SavedViewOut(BaseModel):
    """
    EN: Response payload representing a saved metrics dashboard view configuration.
    JA: 保存されたメトリクスダッシュボード表示設定を表すレスポンスペイロード。
    """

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
# EN: Anomaly detection and Bollinger Bands schemas.
# JA: 統計的異常検知・ボリンジャーバンド スキーマ。
# ────────────────────────────────────────────────────────────
class AnomalyBandPointOut(BaseModel):
    """
    EN: Time point within a Bollinger Band anomaly detection envelope.
    JA: ボリンジャーバンド異常検知エンベロープにおける時系列データ点。
    """

    epoch: float
    epoch_ms: Optional[int] = None
    value: Optional[float] = None
    upper: Optional[float] = None
    lower: Optional[float] = None
    sma: Optional[float] = None
    is_anomaly: bool = False


class AnomalyEventOut(BaseModel):
    """
    EN: Detected statistical anomaly event with deviation score and classification.
    JA: 偏差スコアおよび分類種別を含む検出された統計的異常イベント。
    """

    epoch: float
    epoch_ms: Optional[int] = None
    type: str
    value: float
    z_score: Optional[float] = None
    deviation_str: str = ""
    reason: str = ""


class AnomalyDetectionResponseOut(BaseModel):
    """
    EN: Response payload containing statistical anomaly detection bands and detected events.
    JA: 統計的異常検知バンドおよび検出された異常イベントを含むレスポンスペイロード。
    """

    server_id: str
    metric: str
    sensitivity: str
    sigma_threshold: float
    points_count: int
    anomalies_count: int
    bands: List[AnomalyBandPointOut] = []
    anomalies: List[AnomalyEventOut] = []


# ────────────────────────────────────────────────────────────
# EN: Import session and local import schemas.
# JA: インポートセッション・ローカルインポート スキーマ。
class ImportErrorDetail(BaseModel):
    """
    EN: Standardized error detail structure for import session failures with i18n support.
    JA: 国際化対応されたインポートセッション失敗時の標準エラー詳細構造。
    """

    code: str
    i18n_key: str
    params: Dict[str, Any] = {}


class ImportSessionCreate(BaseModel):
    """
    EN: Request payload for initializing a server import session from an archive or folder.
    JA: アーカイブまたはフォルダからサーバーインポートセッションを開始するリクエスト。
    """

    import_type: Literal["archive", "folder"]
    file_name: Optional[str] = None
    # EN: A folder is described either by its name and totals, with the files registered afterwards, or by a manifest.
    # JA: フォルダは、名前と合計で作成して後からファイルを登録するか、manifest で一度に渡す。
    folder_name: Optional[str] = Field(default=None, max_length=128)
    total_files: int = Field(default=0, ge=0)
    total_bytes: int = Field(default=0, ge=0)
    manifest: Optional[Dict[str, Any]] = None


ImportListedPath = Annotated[str, Field(min_length=1, max_length=4096)]


class ImportFilesRegister(BaseModel):
    """
    EN: One page of the file list of a folder, as (path, size, modification time) tuples.
    JA: フォルダのファイル一覧の 1 ページ。（パス、サイズ、更新日時）の組で渡す。
    """

    scan: str = Field(min_length=1, max_length=64)
    files: List[Tuple[ImportListedPath, Annotated[int, Field(ge=0)], float]] = Field(max_length=2000)
    empty_dirs: List[ImportListedPath] = Field(default_factory=list, max_length=2000)
    final: bool = False


class ImportFilesSkip(BaseModel):
    """
    EN: Files that the user decided to leave out because they could not be sent.
    JA: 送れなかったため、利用者が除外すると決めたファイル。
    """

    file_ids: List[int] = Field(min_length=1, max_length=10000)


class FileUploadCreate(BaseModel):
    """
    EN: Start of an upload of the file manager. An upload that only creates folders has no files.
    JA: ファイルマネージャーのアップロードの開始。フォルダを作るだけのアップロードでは、ファイルは 0 件になる。
    """

    path: str = Field(default="", max_length=4096)
    total_files: int = Field(ge=0)
    total_bytes: int = Field(ge=0)


class FileUploadAnswer(BaseModel):
    """
    EN: What to do with every file whose name is taken at the destination.
    JA: 送り先で名前が使われているファイルすべての扱い。
    """

    policy: Literal["overwrite", "skip", "keep_both"]


class FileUploadPlace(BaseModel):
    """
    EN: How to place world files while the server is running: stop it first, or go ahead.
    JA: サーバーの稼働中にワールドのファイルを配置する方法。先に停止するか、そのまま進めるか。
    """

    mode: Optional[Literal["stop", "now"]] = None


class ImportSessionPatch(BaseModel):
    """
    EN: Request payload for updating metadata or configuration on an active import session.
    JA: 進行中のインポートセッションのメタデータまたは構成設定を更新するリクエスト。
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
    jar_file: Optional[str] = None


class ImportSessionCommit(BaseModel):
    """
    EN: Request payload for committing an import session to create the final server instance.
    JA: インポートセッションをコミットしサーバーインスタンス生成を実行するリクエスト。
    """

    eula_accepted: bool = False


class ImportLocalCreate(BaseModel):
    """
    EN: Request payload for importing a local directory or orphaned server on the host filesystem.
    JA: ホスト上のローカルディレクトリまたは孤立サーバーをインポートするリクエスト。
    """

    import_type: Literal["directory", "orphan"]
    path: str
    target_server_name: Optional[str] = None
    display_name: Optional[str] = None
    server_type: Optional[str] = None
    mc_version: Optional[str] = None
    java_version: Optional[str] = None
    assigned_port: Optional[int] = None
    port_secondary: Optional[int] = None
    max_memory: Optional[str] = None
    min_memory: Optional[str] = None
    eula_accepted: Optional[bool] = None


class ImportLocalDirectoryItem(BaseModel):
    """
    EN: Representation of a candidate directory available for local filesystem import.
    JA: ローカルファイルシステムからインポート可能な候補ディレクトリを表すアイテム。
    """

    name: str
    path: str


class ImportLocalDirectoriesOut(BaseModel):
    """
    EN: Response payload listing candidate directories available for local import.
    JA: ローカルインポート可能な候補ディレクトリの一覧を返すレスポンスペイロード。
    """

    items: List[ImportLocalDirectoryItem]


class ImportKeptData(BaseModel):
    """
    EN: Received data of an unfinished import, and when it is deleted if nobody continues.
    JA: 終わっていない取り込みの受信済みデータと、続きを行わない場合に削除される日時。
    """

    bytes: int
    until: datetime


class ImportSessionOut(BaseModel):
    """
    EN: Detailed response payload representing the progress and state of an import session.
    JA: インポートセッションの進捗および実行状態を表す詳細レスポンスペイロード。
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
    upload_complete: bool = False
    warnings_count: int = 0
    kept: Optional[ImportKeptData] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    last_heartbeat: Optional[datetime] = None

    @field_serializer("created_at", "updated_at", "last_heartbeat")
    def _ser_import_dt(self, value: Optional[datetime]) -> Optional[str]:
        return _ensure_utc_iso(value)


# ──────────────────────────────────────────────
# EN: Schemas for server.properties, world management, upgrade, and player inspection.
# JA: server.properties、ワールド管理、バージョン更新、およびプレイヤーデータ閲覧用スキーマ。
# ──────────────────────────────────────────────


class ServerPropertiesResponse(BaseModel):
    """
    EN: Categorized server.properties response payload with edition schema metadata.
    JA: エディション別スキーマメタデータを含む分類済み server.properties レスポンス。
    """

    edition: str
    server_type: str
    has_game_properties: bool
    is_proxy: bool = False
    config_file: Optional[str] = None
    properties: Dict[str, str] = Field(default_factory=dict)
    schema_definitions: List[Dict[str, Any]] = Field(default_factory=list, alias="schema")
    custom_properties: Dict[str, str] = Field(default_factory=dict)
    model_config = ConfigDict(populate_by_name=True)


class ServerPropertiesUpdate(BaseModel):
    """
    EN: Request payload for updating or deleting server.properties key-value pairs.
    JA: server.properties のキー・値ペアを更新・削除するためのリクエストペイロード。
    """

    properties: Dict[str, Any] = Field(default_factory=dict)
    updates: Dict[str, Any] = Field(default_factory=dict)
    deleted_keys: List[str] = Field(default_factory=list)


class DimensionInfoOut(BaseModel):
    """
    EN: Details of a single Minecraft world dimension.
    JA: 単一の Minecraft ワールドディメンション詳細情報。
    """

    id: str
    name: str
    path: str
    exists: bool
    size_bytes: int
    size_mb: float
    resettable: bool


class ServerWorldInfoOut(BaseModel):
    """
    EN: Server world configuration, seed, and dimensions response payload.
    JA: サーバーワールド構成、シード値、およびディメンション一覧レスポンス。
    """

    has_worlds: bool
    is_proxy: bool
    level_name: str
    seed: Optional[str] = None
    level_seed: Optional[str] = None
    dimensions: List[DimensionInfoOut] = Field(default_factory=list)
    total_size_mb: float


class WorldResetBackupOut(BaseModel):
    """
    EN: Metadata entry describing a saved pre-reset dimension backup ZIP archive.
    JA: ディメンション初期化時に退避されたバックアップ ZIP アーカイブのメタデータ項目。
    """

    filename: str
    dimension: str
    size_bytes: int
    size_mb: float
    created_at: str


class WorldRestoreResetRequest(BaseModel):
    """
    EN: Request payload identifying a dimension reset backup archive filename to restore.
    JA: 復元対象のディメンション退避アーカイブファイル名を指定するリクエストペイロード。
    """

    filename: str = Field(..., min_length=5, max_length=255)


class DimensionResetRequest(BaseModel):
    """
    EN: Request payload to wipe and reset a specified dimension (overworld, nether, or the_end).
    JA: 対象ディメンション（overworld, nether, the_end）を初期化するためのリクエストペイロード。
    """

    dimension_id: str


class ServerUpgradeRequest(BaseModel):
    """
    EN: Request payload for in-place Minecraft version or server core upgrade.
    JA: 既存データ保持インプレース・バージョンまたはサーバーコア更新リクエストペイロード。
    """

    target_version: str = ""
    target_type: Optional[str] = None
    target_server_type: Optional[str] = None
    target_build: Optional[str] = None
    loader_version: Optional[str] = None
    installer_version: Optional[str] = None
    forge_version: Optional[str] = None
    neoforge_version: Optional[str] = None
    bedrock_manual_url: Optional[str] = None
    bedrock_channel: Optional[str] = None

    @model_validator(mode="before")
    @classmethod
    def unify_target_type(cls, values: Any) -> Any:
        if isinstance(values, dict):
            if "target_server_type" in values and not values.get("target_type"):
                values["target_type"] = values["target_server_type"]
        return values


class ServerResourceLimitsUpdate(BaseModel):
    """
    EN: Request payload for process-level physical memory and CPU quota limits.
    JA: プロセス単位の物理メモリ上限および CPU クォータ設定更新リクエストペイロード。
    """

    memory_max_mb: Optional[int] = Field(default=None, ge=128, le=1048576)
    cpu_quota_percent: Optional[int] = Field(default=None, ge=10, le=1600)


class PlayerSummaryOut(BaseModel):
    """
    EN: Summary item representing a player who has joined the server with online status and metrics.
    JA: オンライン状態および統計情報を含むプレイヤー一覧アイテム。
    """

    uuid: str
    name: str
    is_online: bool
    last_seen: Optional[str] = None
    stats: Dict[str, Any] = Field(default_factory=dict)
    has_data: bool


class ItemEnchantmentOut(BaseModel):
    """
    EN: Enchantment metadata representing identifier, power level, and resolved display name.
    JA: 識別子、レベル、および解決された表示名を含むエンチャント情報。
    """

    id: str
    level: int = 1
    display_name: str = ""


class ItemSummaryOut(BaseModel):
    """
    EN: Parsed item stack representation with slot, identifier, count, display name, and rich metadata.
    JA: スロット番号、アイテムID、個数、表示名、および詳細メタデータを含むアイテムスタック表現。
    """

    slot: int
    id: str
    item_id: str = ""
    raw_id: str = ""
    count: int = 1
    display_name: str = ""
    custom_name: Optional[str] = None
    lore: List[str] = Field(default_factory=list)
    enchantments: List[ItemEnchantmentOut] = Field(default_factory=list)
    has_glint: bool = False
    tint_color: Optional[str] = None
    damage: Optional[int] = None
    max_damage: Optional[int] = None
    sub_type_key: Optional[str] = None
    icon_url: Optional[str] = None
    render_hash: str = ""
    icon_cached: bool = False

    @model_validator(mode="before")
    @classmethod
    def populate_fallback_ids(cls, values: Any) -> Any:
        if isinstance(values, dict):
            item_id = values.get("item_id") or values.get("id") or "minecraft:air"
            raw_id = values.get("raw_id") or values.get("id") or item_id
            values["item_id"] = item_id
            values["raw_id"] = raw_id
            if not values.get("id"):
                values["id"] = item_id
        return values


class InventoryCategorizedOut(BaseModel):
    """
    EN: Player inventory categorized into hotbar, main, armor, offhand, and dynamic mod slots.
    JA: ホットバー、メイン、防具、オフハンド、および動的 MOD スロットへ分類されたインベントリ。
    """

    hotbar: List[ItemSummaryOut] = Field(default_factory=list)
    main: List[ItemSummaryOut] = Field(default_factory=list)
    armor: Dict[str, Optional[ItemSummaryOut]] = Field(default_factory=dict)
    offhand: Optional[ItemSummaryOut] = None
    extended_slots: List[ItemSummaryOut] = Field(default_factory=list)


class PlayerDetailOut(BaseModel):
    """
    EN: Complete player state including health, food, XP, coordinates, inventory, and ender chest.
    JA: 体力、満腹度、経験値、座標、インベントリ、エンダーチェストを含むプレイヤー詳細状態。
    """

    uuid: str
    name: str
    is_online: bool
    health: float
    food_level: int
    xp_level: int
    xp_progress: float
    score: int
    dimension: str
    pos: List[float] = Field(default_factory=list)
    inventory: InventoryCategorizedOut
    ender_chest: List[ItemSummaryOut] = Field(default_factory=list)
    stats: Dict[str, Any] = Field(default_factory=dict)


class MfaRecoveryCodesRegenerateRequest(BaseModel):
    """
    EN: Request payload for regenerating one-time MFA recovery codes with identity verification.
    JA: 本人確認を経て使い捨て MFA リカバリコードを再発行するためのリクエストペイロード。
    """

    password: str = Field(..., min_length=1, max_length=128)
    totp_code: Optional[str] = Field(default=None, max_length=32)


class AutomationConfirmationOut(BaseModel):
    """
    EN: Response payload representing a pending or resolved automation approval request.
    JA: オートメーションの承認待ち・承認済み状態を表すレスポンスペイロード。
    """

    model_config = ConfigDict(from_attributes=True)
    id: str
    profile_id: str
    profile_name: str = ""
    server_id: Optional[str] = None
    server_name: str = ""
    status: str = "pending"
    requested_at: datetime
    expires_at: datetime
    decided_by: str = ""
    decided_at: Optional[datetime] = None

    @field_serializer("requested_at", "expires_at", "decided_at")
    def _ser_sched_confirm_dt(self, value: Optional[datetime]) -> Optional[str]:
        return _ensure_utc_iso(value)


class DashboardWidgetItem(BaseModel):
    """
    EN: Single widget visibility, width, and position entry in a user dashboard layout.
    JA: ダッシュボードレイアウト内の 1 ウィジェット分の表示有無・幅設定を表すスキーマ。
    """

    id: str = Field(..., min_length=1, max_length=64)
    enabled: bool = True
    width: Literal["full", "half"] = "full"


class DashboardLayoutUpdateRequest(BaseModel):
    """
    EN: Request payload updating user dashboard layout via explicit item order or named preset.
    JA: ウィジェット配列またはプリセット名によりダッシュボード配置を更新するリクエスト。
    """

    items: Optional[List[DashboardWidgetItem]] = None
    preset: Optional[str] = Field(default=None, max_length=32)


class DashboardCatalogItemOut(BaseModel):
    """
    EN: Metadata describing a registered dashboard widget and its defaults.
    JA: 利用可能なダッシュボードウィジェット定義の既定値メタデータ。
    """

    id: str
    default_enabled: bool
    default_width: Literal["full", "half"]


class DashboardLayoutOut(BaseModel):
    """
    EN: User dashboard layout configuration alongside catalog and preset metadata.
    JA: ユーザーの現在配置とカタログ・プリセット一覧を含むレスポンス。
    """

    items: List[DashboardWidgetItem]
    catalog: List[DashboardCatalogItemOut]
    presets: List[str]
