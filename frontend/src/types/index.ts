// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Global TypeScript interface and type definitions across models, metrics, auth, and system states.
 * JA: モデル、メトリクス、認証、およびシステム状態にわたるグローバルTypeScript型・インターフェース定義。
 */

export interface User {
  id: string
  username: string
  display_name: string
  role: 'admin' | 'user'
  is_active: boolean
  // EN: Accessible servers are scoped strictly at the role level rather than per user.
  // JA: アクセス可能なサーバーはロール単位でのみ管理する。
  language_preference?: string
  /**
   * EN: Permission level (1..100, lower is stronger). Admin is always 1.
   * JA: 権限レベル (1..100、小さいほど強い)。adminは常に1。
   */
  permission_level: number
  /**
   * EN: Display account status derived from is_active.
   * JA: is_activeから導出されるアカウント表示状態。
   */
  status: 'active' | 'disabled'
  created_at: string
  updated_at?: string
  last_login?: string
  /**
   * EN: Roles assigned to this user (minimal summary).
   * JA: ユーザーに割り当てられたロール概要。
   */
  roles?: RoleBrief[]
  /**  ロール群から合算した permission key の配列。 */
  permissions?: string[]
  /**
   * EN: Indicates whether MFA is enabled for user administration.
   * JA: MFAが有効化されているかを示すフラグ。
   */
  mfa_enabled?: boolean
  /**
   * EN: MFA operation state (required, optional, or disabled).
   * JA: MFA運用区分（required=必須 / optional=任意 / disabled=不要）。
   */
  mfa_policy?: 'required' | 'optional' | 'disabled'
  /**
   * EN: Indicates whether the initial default administrator password is still in use.
   * JA: 初期管理者パスワードがそのまま使用されているかを示す警告フラグ。
   */
  default_password_active?: boolean
  /**
   * EN: Indicates whether user must rotate password before accessing standard features.
   * JA: 通常機能を利用する前にパスワード変更が必須であるかを示す強制変更フラグ。
   */
  must_change_password?: boolean
}

/**
 * EN: Role interface definitions used by RBAC administration; system roles cannot be renamed or deleted.
 * JA: ロール管理基盤用の型定義 (`is_system_role=true` は削除・名称変更不可、`permissions` は `resource.action` 配列)。
 */
export interface RoleBrief {
  id: string
  name: string
  is_system_role: boolean
}

export interface Role extends RoleBrief {
  description: string
  created_at: string
  updated_at?: string | null
  permissions: string[]
  /**
   * EN: Count of users assigned to this role for deletion warning checks.
   * JA: ロールに紐づくユーザー数 (削除警告判定用)。
   */
  user_count: number
  /**
   * EN: Accessible server identifiers bundled with role.
   * JA: ロールがアクセス可能なサーバー識別子一覧。
   */
  server_scope?: ServerScope
}

/**
   * EN: Master permission definitions for role editor checkboxes.
   * JA: ロール編集画面用パーミッションマスター定義。
   */
export interface Permission {
  id: string
  key: string
  description: string
}

/**  ユーザー単位個別権限 (permission grant)。 */
export interface UserPermissionGrant {
  id: string
  user_id: string
  permission_key: string
  /**
   * EN: Grant effect (allow / deny, with deny taking precedence).
   * JA: 付与効果 (allow / deny、deny優先)。
   */
  effect: 'allow' | 'deny'
  /**
   * EN: Target server ID (null represents global scope).
   * JA: 対象サーバーID (nullはグローバルスコープ)。
   */
  server_id?: string | null
  server_name?: string | null
  /**
   * EN: Expiration timestamp (null indicates indefinite).
   * JA: 有効期限日時 (nullは無期限)。
   */
  expires_at?: string | null
  reason: string
  is_active: boolean
  created_at: string
  updated_at?: string | null
}

/**
   * EN: Single effective permission entry synthesized from roles and grants.
   * JA: ロールおよび個別権限から合成された実効権限エントリ。
   */
export interface EffectivePermission {
  key: string
  description: string
  /**
   * EN: Whether permission can be scoped to specific servers.
   * JA: サーバー限定スコープを設定可能かどうか。
   */
  is_server_scoped: boolean
  /**
   * EN: Final evaluated permission result.
   * JA: 最終評価された実効権限結果。
   */
  allowed: boolean
  /**
   * EN: Origin source of permission evaluation (admin, disabled, role, grant, or none).
   * JA: 権限評価の判定由来（admin / disabled / role / grant_allow / grant_deny / none）。
   */
  source: 'admin' | 'disabled' | 'role' | 'grant_allow' | 'grant_deny' | 'none' |
          'group_role' | 'group_grant_allow' | 'group_grant_deny'
  /**
   * EN: Whether permission is granted via role prior to individual grants.
   * JA: 個別権限適用前のロール由来許可状態。
   */
  role_allowed: boolean
  /**
   * EN: Individual grant breakdown details if applicable.
   * JA: 個別権限付与の内訳詳細。
   */
  grant?: {
    global_effect?: 'allow' | 'deny' | null
    allow_server_ids: string[]
    deny_server_ids: string[]
  } | null
}

export type ServerCategory = 'official' | 'mod' | 'plugin' | 'proxy' | 'crossplay' | 'hybrid'
export type ServerType =
  | 'vanilla'
  | 'bedrock'
  | 'forge'
  | 'neoforge'
  | 'fabric'
  | 'paper'
  | 'purpur'
  | 'folia'
  | 'velocity'
  | 'bungeecord'
  | 'waterdogpe'
  | 'geyser_standalone'
  | 'bedrock_connect'
  | 'mc_xbox_broadcast'
  | 'viaproxy'
  | 'youer'
export type ServerStatus = 'running' | 'stopped' | 'starting' | 'stopping' | 'crashed' | 'lost'

export interface DownloadPreview {
  server_type: ServerType
  category: ServerCategory
  version: string
  download_url: string
  filename: string
}

export type BackupStorageType =
  | 'local'
  | 'google_drive'
  | 's3'
  | 'onedrive'
  | 'dropbox'
  | 'ftp'
  | 'ftps'
  | 'sftp'
  | 'smb'
  | 'cifs'
  | 'webdav'

export type BackupCompressionPreset = 'none' | 'low' | 'medium' | 'high' | 'max' | 'store'

export type BackupDestinationAuthState =
  | 'not_configured'
  | 'configured'
  | 'authenticated'
  | 'expired'
  | 'error'

export interface MinecraftServer {
  id: string
  name: string
  display_name: string
  server_type: ServerType
  category?: ServerCategory
  mc_version: string
  java_version?: string | null
  port: number
  port_secondary?: number | null
  online_players?: number | null
  metrics_retention_days?: number | null
  max_memory: string
  min_memory: string
  jvm_args: string
  fabric_loader_version?: string
  fabric_installer_version?: string
  jar_file: string
  launch_file: string
  status: ServerStatus
  crash_guard_state?: CrashGuardState
  auto_restart: boolean
  auto_start_on_boot?: boolean
  auto_restart_on_crash?: boolean
  max_crash_restarts?: number
  crash_restart_delay_sec?: number
  eula_accepted: boolean
  jar_ready: boolean
  ghost?: boolean
  motd: string
  discord_channel_id: string
  discord_webhook_url?: string
  discord_auto_start_mode?: 'backend_boot' | 'server_lifecycle' | 'manual'
  discord_chat_relay_enabled?: boolean
  discord_allowed_role_ids?: string
  discord_bot_token_set?: boolean
  discord_bot_token_source?: 'none' | 'direct' | 'credential'
  discord_bot_credential_id?: string | null
  discord_bot_credential_name?: string | null
  discord_bot_credential_scope?: 'global' | 'server' | null
  discord_bot_credential_enabled?: boolean | null
  discord_bot_credential_default_channel_id?: string
  discord_config?: ServerDiscordCustomizationConfig | null
  dynmap_url: string
  created_at: string
  bedrock_version?: string | null
  last_started_at?: string | null
  has_custom_icon?: boolean
  memory_max_mb?: number | null
  cpu_quota_percent?: number | null
  level_seed?: string | null
  maintenance_mode?: boolean
  upnp_enabled?: boolean
  sort_order?: number
  /** EN: Server group, if any, and the place in its starting order. JA: 属するサーバーグループと、その中での起動順。 */
  group_id?: string | null
  group_name?: string
  group_position?: number
  tags?: string[]
}

/**
 * EN: Single name/value field entry inside a Discord Embed card.
 * JA: Discord Embed カード内の単一 name/value フィールド定義。
 */
export interface DiscordEmbedFieldSpec {
  name: string
  value: string
  inline: boolean
}

/**
 * EN: Structured Discord message, Embed, webhook persona, and mention policy payload.
 * JA: Discord 送信向けの本文、Embed 各要素、Webhook 表示設定、およびメンション方針ペイロード。
 */
export interface DiscordMessageTemplatePayload {
  content: string
  embed_enabled: boolean
  embed_title: string
  embed_description: string
  embed_color: string
  embed_author_name: string
  embed_author_icon_url: string
  embed_thumbnail_url: string
  embed_image_url: string
  embed_footer: string
  embed_footer_icon_url: string
  embed_timestamp: boolean
  embed_fields: DiscordEmbedFieldSpec[]
  webhook_username: string
  webhook_avatar_url: string
  allow_mentions: boolean
}

export interface ServerDiscordMcToDiscordConfig {
  mode: 'plain' | 'embed' | 'webhook_persona'
  avatar_style: '2d' | '3d'
  template: DiscordMessageTemplatePayload
}

export type ServerDiscordToMcColor =
  | 'aqua'
  | 'gold'
  | 'green'
  | 'yellow'
  | 'light_purple'
  | 'red'
  | 'blue'
  | 'white'
  | 'gray'
  | 'dark_aqua'
  | 'dark_green'

export interface ServerDiscordToMcConfig {
  format_template: string
  color: ServerDiscordToMcColor
  bedrock_mode: 'tellraw' | 'say'
}

export type ServerDiscordEventKey =
  | 'start'
  | 'stop'
  | 'crash'
  | 'restart'
  | 'force_kill'
  | 'backup'

export interface ServerDiscordEventRule {
  enabled: boolean
  allow_mentions: boolean
  use_custom_template: boolean
  template: DiscordMessageTemplatePayload
}

export interface ServerDiscordCustomizationConfig {
  mc_to_discord: ServerDiscordMcToDiscordConfig
  discord_to_mc: ServerDiscordToMcConfig
  events: Record<string, ServerDiscordEventRule>
}

export type DiscordTemplateCategory =
  | 'server_event'
  | 'player'
  | 'chat_relay'
  | 'automation'
  | 'alert'
  | 'custom'

export interface DiscordTemplateItem {
  id: string
  name: string
  category: DiscordTemplateCategory | string
  scope: 'builtin' | 'global' | 'server' | string
  server_id?: string | null
  description: string
  is_builtin: boolean
  label_key: string
  description_key: string
  template: DiscordMessageTemplatePayload
  created_at?: string | null
  updated_at?: string | null
}

export type DiscordPlaceholderContext =
  | 'chat_relay'
  | 'server_event'
  | 'automation'
  | 'alert'

export interface DiscordPlaceholderDef {
  key: string
  token: string
  category: 'player' | 'server' | 'metrics' | 'context' | 'time'
  label_key: string
  description_key: string
  is_url: boolean
  available_in: DiscordPlaceholderContext[]
  sample_value: string
  /**
   * EN: Automation run context needed to fill this value, such as "player"; empty when always available.
   * JA: 値の取得に必要なオートメーションの実行情報（"player" など）。常に取得できる場合は空。
   */
  requires?: string
}

/**
 * EN: Live runtime status of a per-server Discord bot instance.
 * JA: サーバー単位の Discord Bot インスタンスの実行時稼働ステータス。
 */
export interface DiscordBotStatus {
  running: boolean
  status: 'running' | 'starting' | 'stopped' | 'error'
  last_error?: string | null
  user?: string | null
  guild_count?: number
  auto_start_mode?: 'backend_boot' | 'server_lifecycle' | 'manual'
  chat_relay_enabled?: boolean
}

/**
 * EN: Pending or decided automation execution confirmation request item.
 * JA: 承認待ちまたは決定済みのスケジュール実行承認リクエスト項目。
 */
export interface AutomationConfirmationItem {
  id: string
  profile_id: string
  profile_name: string
  server_id?: string | null
  server_name: string
  status: 'pending' | 'approved' | 'rejected' | 'expired'
  requested_at: string
  expires_at: string
  decided_by: string
  decided_at?: string | null
}

/**
 * EN: Persisted automation execution history log entry.
 * JA: 永続化されたオートメーション実行履歴ログエントリ。
 */
export interface AutomationExecutionLog {
  id: number
  profile_id?: string | null
  server_id?: string | null
  profile_name: string
  trigger_type: string
  run_mode: string
  status: string
  started_at: string
  finished_at?: string | null
  duration_ms: number
  summary: string
  task_results_json: string
}

/**
 * EN: Request payload for cloning an existing server instance.
 * JA: 既存サーバーインスタンスを複製するためのリクエストペイロード。
 */
export interface ServerClonePayload {
  new_name: string
  port_mode: 'inherit' | 'auto' | 'manual'
  manual_port?: number | null
  copy_tags?: boolean
  overwrite_existing_by_name?: boolean
}

export interface ServerStatusInfo {
  status: string
  cpu: number
  memory_mb: number
  uptime_seconds: number
  last_started_at?: string | null
  online_players?: number | null
  max_players?: number | null
  backup_running?: boolean
  fetchedAt?: number
}

export interface LaunchPreview {
  argv: string[]
  command: string
  edition: 'java' | 'bedrock'
  notes: { memory_relevant: boolean; jvm_args_relevant: boolean }
}

export interface ServerTag {
  id: string
  server_id: string
  name: string
  kind: 'user' | 'auto'
  created_at: string
}

export interface BackupTaskItem {
  type: 'stop_server' | 'start_server' | 'restart_server' | 'command'
  command?: string
}

export interface BackupStorageTarget {
  id: string
  name: string
  storage_type: BackupStorageType
  remote_path: string
  root_path_or_id?: string
  root_display_path?: string
  priority: number
  is_enabled: boolean
  credentials_json: string
  credentials?: Record<string, any>
  auth_state?: BackupDestinationAuthState
  last_test_at?: string | null
  last_test_status?: 'unknown' | 'success' | 'failure'
  last_test_message?: string
  _saved_secret_keys?: string[]
  has_client_secret?: boolean
  vault_configured?: boolean
  has_access_token?: boolean
  has_refresh_token?: boolean
  expires_at?: number | null
}

export interface BackupProfile {
  id: string
  server_id: string
  name: string
  target_include: string
  target_exclude: string
  max_keep_count: number
  max_keep_bytes: number
  max_keep_days: number
  format: 'zip' | 'tar.gz' | '7z'
  compression_mode: 'preset' | 'custom'
  compression_preset: BackupCompressionPreset
  compression_level: number
  pre_tasks: string
  post_tasks: string
  storage_path: string
  storage_targets: string
  retry_limit: number
  storage_id?: string | null
  encryption_password?: string
  has_encryption_password?: boolean
  remote_retention_enabled?: boolean
  keep_local?: boolean
  write_mode?: BackupWriteMode
  direct_server_mode?: 'live' | 'stop'
  freeze_limit_minutes?: number
  verify_readback?: boolean
  /** EN: Backups that exist only at a destination of these settings. JA: この設定の保存先にしかないバックアップの数。 */
  external_only_count?: number
  external_only_by_target?: Record<string, number>
  created_at: string
}

/** EN: Whether the archive is built locally first or written straight to the destination. JA: アーカイブを先にローカルで作るか、保存先へ直接書き込むか。 */
export type BackupWriteMode = 'staged' | 'direct'

/** EN: Connection kept only because old backups still need it. JA: 以前のバックアップのためだけに保持している接続情報。 */
export interface RetainedBackupConnection {
  id: string
  name: string
  storage_type: string
  backup_count: number
}

export interface RestorePlan {
  mode: 'normal' | 'direct' | 'impossible'
  reason: string
  needed_bytes: number
  free_bytes: number
}

export interface FetchState {
  state: 'none' | 'running' | 'ready' | 'failed'
  received_bytes: number
  total_bytes: number
  error: string
}

export type RestoreSourceKind = 'local' | 'destination'

export type RestoreSourceUnavailableReason =
  | 'missing'
  | 'unauthorized'
  | 'network_error'
  | 'unsupported'
  | 'disconnected'
  | null
  | undefined

export interface RestoreSource {
  kind: RestoreSourceKind
  storage_type: string
  destination_id?: string | null
  destination_name?: string
  label?: string
  remote_path?: string
  remote_root?: string
  remote_filename?: string
  remote_file_id?: string
  display_path?: string
  size_bytes?: number
  available?: boolean | null
  unavailable_reason?: RestoreSourceUnavailableReason
}

export interface Backup {
  id?: string
  profile_id?: string | null
  profile_name?: string
  name: string
  path: string
  format?: string
  size_bytes: number
  status: string
  checksum_md5?: string
  checksum_sha256?: string
  checksum_verified?: boolean
  is_encrypted?: boolean
  created_at: string
  sources?: RestoreSource[]
  storage_types?: string[]
  local_state?: 'kept' | 'none' | 'held'
  /** EN: No destination accepted it, so it waits locally to be sent again. JA: どこにも保存できず、送り直しを待ってローカルにある。 */
  is_held?: boolean
  purpose?: string
  failed_destinations?: { name: string; storage_type: string; detail: string }[]
  delete_pending?: string[]
}

export interface ScheduledTask {
  id: string
  server_id?: string
  name: string
  task_type: string
  cron_expression: string
  payload: string
  is_enabled: boolean
  last_run?: string
  created_at: string
}

/**
 * EN: Metrics response types corresponding 1:1 with backend schemas.MetricOut.
 * JA: バックエンド schemas.MetricOut と1:1で対応するメトリクス応答型定義。
 */
export type MetricCollectionStatus =
  | 'ok'
  | 'partial'
  | 'failed'
  | 'not_running'
  | 'unreachable'

export type MetricTpsStatus =
  | 'measured'
  | 'not_supported'
  | 'timeout'
  | 'error'
  | 'not_measured'

export type MetricServerState =
  | 'running'
  | 'starting'
  | 'stopping'
  | 'stopped'
  | 'crashed'
  | 'unreachable'
  | 'unknown'

export interface Metric {
  timestamp: string
  sampled_at: string
  collected_at: string | null
  duration_ms: number | null
  cpu_percent: number | null
  memory_mb: number | null
  player_count: number | null
  tps: number | null
  mspt: number | null
  tick_lag_ms: number | null
  /**
   * EN: Maximum player capacity parsed from list command response.
   * JA: listコマンド応答から取得された最大接続数。
   */
  player_max: number | null
  /**
   * EN: Host, disk, network, and world metrics where unavailable values are null.
   * JA: ホスト、ディスク、ネットワーク、ワールド指標（取得不能時はnull）。
   */
  host_cpu_percent: number | null
  host_memory_percent: number | null
  disk_used_percent: number | null
  disk_free_mb: number | null
  disk_read_kbps: number | null
  disk_write_kbps: number | null
  net_sent_kbps: number | null
  net_recv_kbps: number | null
  io_wait_percent: number | null
  entity_count: number | null
  tile_entity_count: number | null
  world_size_mb: number | null
  loaded_chunks_count: number | null
  host_status: string
  disk_status: string
  io_status: string
  net_status: string
  iowait_status: string
  world_probe_status: string
  /**
   * EN: Advanced JVM and world metrics (heap in MB, GC in ms, world load in ms).
   * JA: JVMおよびワールド高度指標 (ヒープ=MB、GC=累積ms、ワールドロード=ms)。
   */
  jvm_heap_used_mb: number | null
  jvm_heap_max_mb: number | null
  gc_time_ms: number | null
  world_load_time_ms: number | null
  jvm_status: string
  jvm_error_code: string | null
  server_state: MetricServerState
  collection_status: MetricCollectionStatus
  error_code: string | null
  error_message: string
  tps_status: MetricTpsStatus
}

/**
   * EN: Player concurrency and analytics snapshot.
   * JA: プレイヤー同時接続数および分析スナップショット。
   */
export interface DailyUUTrendItem {
  date: string
  uu: number
  new_count: number
  returning_count: number
}

/**
   * EN: Player analytics aggregation including new vs returning counts and session metrics.
   * JA: 新規・リピーター比率および滞在時間を含むプレイヤー分析集約。
   */
export interface PlayerAnalysis {
  server_id: string
  since: string
  until: string
  avg_concurrent: number | null
  max_concurrent: number | null
  latest_concurrent: number | null
  measured_count: number
  peak_concurrent: number | null
  peak_at: string | null
  peak_hour: number | null
  peak_hour_avg: number | null
  session_count: number
  avg_session_seconds: number | null
  unavailable_reason: string | null

  //  プライバシー配慮型詳細分析
  detailed_analytics_enabled?: boolean
  consent_required?: boolean
  daily_uu?: number | null
  weekly_uu?: number | null
  monthly_uu?: number | null
  period_uu?: number | null
  new_players_count?: number
  returning_players_count?: number
  new_ratio?: number
  returning_ratio?: number
  avg_playtime_seconds?: number | null
  daily_uu_trend?: DailyUUTrendItem[]
  salt_rotated_at?: string | null
}

export interface PlayerDetailSettings {
  enabled: boolean
  retention_days: number
  salt_rotated_at?: string | null
}

export interface OrgSummaryItem {
  server_id: string
  name: string
  display_name: string
  running: boolean
  player_count: number | null
  cpu_percent: number | null
  memory_mb: number | null
  tps: number | null
  last_sampled_at: string | null
}

export interface OrganizationSummary {
  generated_at: string
  server_count: number
  running_count: number
  overall_uptime_percent: number
  total_online_players: number
  total_concurrent_players: number
  total_memory_mb: number
  avg_cpu_percent: number | null
  total_cpu_percent: number | null
  window_hours: number
  excluded_servers: number
  servers: OrgSummaryItem[]
}

export type HeatmapField = 'player_count' | 'cpu_percent' | 'tps' | 'mspt' | 'tick_lag_ms'
export interface HeatmapCell { weekday: number; hour: number; avg: number; max: number; min: number; count: number }
export interface Heatmap {
  server_id: string; field: string; unit: string; timezone_basis: string
  since: string; until: string; cells: HeatmapCell[]
  max_value: number | null; measured_count: number; missing_count: number
}

export interface CompareSeries { server_id: string; name: string; display_name: string; count: number; metrics: Metric[] }
export type CompareNormalize = 'none' | 'max' | 'capacity'
export interface MetricsCompareResponse {
  metric: string; normalize: string; since: string; until: string
  series: CompareSeries[]; excluded_servers: number
}

export interface MetricsResponse {
  server_id: string
  granularity: 'raw'
  count: number
  has_more: boolean
  metrics: Metric[]
}

/**
   * EN: Metric aggregate across period where missing samples are excluded.
   * JA: 欠測値を除外して算出された特定指標の期間集計。
   */
export interface MetricAggregate {
  avg: number | null
  min: number | null
  max: number | null
  p95: number | null
  latest: number | null
  measured_count: number
  missing_count: number
}

export interface DataQuality {
  total: number
  ok: number
  partial: number
  failed: number
  not_running: number
  unreachable: number
  other: number
  missing_samples: number
  missing_rate: number | null
  last_collected_at: string | null
  truncated: boolean
}

export interface UptimeSummary {
  running_seconds: number
  stopped_seconds: number
  error_seconds: number
  unreachable_seconds: number
  unobserved_seconds: number
  availability_percent: number | null
  unavailable_reason: string | null
}

/**
   * EN: Response structure for server metrics summary endpoint.
   * JA: サーバーメトリクスサマリーエンドポイントの応答構造。
   */
export interface MetricsSummaryResponse {
  server_id: string
  since: string
  until: string
  nominal_interval_seconds: number
  granularity: string
  sample_count: number
  aggregates: Record<string, MetricAggregate>
  data_quality: DataQuality
  uptime: UptimeSummary
}

/**
   * EN: Metric capability descriptor indicating support and reason key suffix.
   * JA: 計測対応可否および理由翻訳キーを示す計測能力記述子。
   */
export interface MetricCapability {
  supported: boolean
  reason: string | null
  note: string | null
}

export interface MetricsCapabilities {
  server_id: string | null
  platform: string
  edition: string
  metrics: Record<string, MetricCapability>
  /**
   * EN: Integration capability matrix for console, RCON, JMX, and plugin probes.
   * JA: コンソール、RCON、JMX、プラグイン各連携方式の対応状態マトリクス。
   */
  integrations?: Record<string, MetricCapability>
}

/**
   * EN: Latest status and metrics summary across all servers.
   * JA: 全サーバーの最新稼働状態およびメトリクスサマリー。
   */
export interface ServerSummaryItem {
  server_id: string
  name: string
  display_name: string
  server_type: string
  status: string
  latest: Metric | null
  threshold_alerts: string[]
  data_missing: boolean
  data_missing_reason: string | null
  last_sampled_at: string | null
}

export interface SystemInfo {
  os?: string
  is_termux?: boolean
  cpu_percent: number
  cpu_quota_mode?: 'os_hard_cap' | 'priority_and_watchdog' | string
  memory_percent: number
  memory_used_mb: number
  memory_total_mb: number
  disk_percent: number
  disk_used_gb: number
  disk_total_gb: number
}

export interface AuditLog {
  id: number
  user_id?: string
  action: string
  target: string
  detail: string
  ip_address: string
  timestamp: string
}

export interface FileItem {
  name: string
  path: string
  is_dir: boolean
  size: number
  modified: number
}

export interface TokenResponse {
  access_token: string
  token_type: string
}

export interface RemoteEntry {
  name: string
  path: string
  is_dir: boolean
  size: number
  modified?: number
  display_path?: string
}

export interface BrowseResult {
  current: string
  parent: string | null
  current_display_path?: string
  parent_display_path?: string
  entries: RemoteEntry[]
}

export interface ConnectionTestResult {
  success: boolean
  message: string
  latency_ms: number
  auth_state: BackupDestinationAuthState
}

/**
   * EN: Server scope definition structured per role.
   * JA: ロール単位で定義されるサーバースコープ構造。
   */
export interface ServerScope {
  /**
   * EN: Flag granting access to all servers when true, or restricted to server_ids when false.
   * JA: 全サーバー許可時はtrue、特定サーバー限定時はfalse。
   */
  allow_all: boolean
  server_ids: string[]
  role_id?: string
}


// ═══════════════════════════════════════════════════════════
//  グループ管理 / 委任管理の型定義
// ═══════════════════════════════════════════════════════════

/**
   * EN: User group definition container.
   * JA: ユーザーグループ定義コンテナ。
   */
export interface Group {
  id: string
  name: string
  description: string
  created_at: string
  updated_at?: string | null
  member_count: number
  role_count: number
  members?: GroupMemberBrief[]
  roles?: GroupRoleBrief[]
  /** グループに付与されたロール由来の permission key (グループ由来) */
  role_permission_keys?: string[]
  /**
   * EN: Group-level individual permissions (allow / deny).
   * JA: グループ単位の個別権限設定。
   */
  permission_grants?: GroupPermissionGrant[]
}

export interface GroupMemberBrief {
  id: string
  username: string
  display_name: string
  is_active: boolean
  permission_level: number
}

export interface GroupRoleBrief {
  id: string
  name: string
  is_system_role: boolean
}

export interface GroupPermissionGrant {
  id: string
  group_id: string
  permission_key: string
  effect: 'allow' | 'deny'
  server_id?: string | null
  server_name?: string | null
  expires_at?: string | null
  reason: string
  is_active: boolean
  created_at: string
  updated_at?: string | null
}

/**
   * EN: Delegation rule definition container.
   * JA: 権限委任ルール定義コンテナ。
   */
export interface DelegationRule {
  id: string
  granter_id: string
  delegatee_id: string
  granter_name: string
  delegatee_name: string
  /**
   * EN: Maximum permission level of users eligible for delegation management.
   * JA: 委任管理が可能な対象ユーザーの最大権限レベル。
   */
  max_permission_level: number
  allowed_role_ids: string[]
  allowed_permission_keys: string[]
  /** ["*"] = 全サーバー */
  allowed_server_ids: string[]
  allowed_roles?: { id: string; name: string; is_system_role: boolean }[]
  allowed_permissions?: { key: string; description: string }[]
  is_active?: boolean
  expires_at?: string | null
  is_expired?: boolean
  created_at: string
  updated_at?: string | null
}

export interface DelegationSummary {
  active: boolean
  max_permission_level: number
  allowed_role_ids: string[]
  allowed_permission_keys: string[]
  allowed_server_ids: string[]
  own_permission_count: number
}

// ────────────────────────────────────────────────────────────
//  メトリクス拡張の型
// ────────────────────────────────────────────────────────────
export interface MetricBucketMetric {
  min: number | null; max: number | null; avg: number | null; p95: number | null
  measured_count: number; missing_count: number
}
export interface MetricBucket {
  bucket_start: string; sample_count: number; quality: string
  metrics: Record<string, MetricBucketMetric>
}
export interface BaselineWindow {
  avg: number | null; min: number | null; max: number | null
  measured_count: number; missing_count: number; sample_count: number
}
export interface BaselineCompare {
  status: string; coverage: number
  diff: number | null; pct_change: number | null
  current: BaselineWindow; baseline_window: BaselineWindow
  since: string; until: string; baseline_since: string; baseline_until: string
}
export interface ForecastPrediction { at: string; value: number; lower: number; upper: number }
export interface Forecast {
  status: string; reason?: string | null; method?: string | null
  window_days?: number | null; points: number
  slope_per_day?: number | null; r2?: number | null
  rmse?: number | null; seasonality_eta2?: number | null; horizon_days?: number
  threshold?: number | null; days_until_threshold?: number | null
  threshold_status?: string | null; threshold_reason?: string | null
  prediction?: ForecastPrediction | null
}
export interface SavedView {
  id: string; owner_id: string; owner_name: string; name: string
  config: Record<string, any>; share_scope: string; shared_user_ids: string[]
  created_at?: string | null; updated_at?: string | null
}

export interface JavaRuntime {
  version: string
  major?: number
  path: string
  installed: boolean
  vendor?: string
  arch?: string
  server_count?: number
}

// ────────────────────────────────────────────────────────────
// システム更新・オフラインZIP手動更新・ロールバック型定義
// ────────────────────────────────────────────────────────────
export interface SystemUpdateCheckResponse {
  current_version: string
  latest_version: string
  has_update: boolean
  release_published: boolean
  is_offline: boolean
  offline_reason?: string | null
  release_name: string | null
  release_notes: string | null
  published_at: string | null
  html_url: string | null
  download_url?: string | null
  is_container?: boolean
  can_rollback: boolean
  last_backup_version: string | null
  last_backup_at?: string | null
  running_servers_count: number
  checked_at: string | null
}

export interface SystemUpdateZipInspectResponse {
  valid: boolean
  upload_token: string
  filename: string
  size_bytes: number
  file_size?: number
  target_version: string
  current_version: string
  app_name?: string
  entries_count?: number
  is_newer?: boolean
  is_same_version: boolean
  is_downgrade: boolean
  inspected_at?: string
}

export interface SystemUpdateStartResponse {
  status: 'started'
  mode: 'online' | 'manual_zip' | 'rollback'
  task_id: string
  notification_id: string
  current_version: string
  target_version: string
  backup_id?: string | null
}

export interface SystemUpdateJobStatus {
  status: 'idle' | 'running' | 'completed' | 'failed'
  mode: 'online' | 'manual_zip' | 'rollback' | null
  task_id: string | null
  notification_id: string | null
  current_version: string | null
  target_version: string | null
  progress: number
  step: string | null
  detail: string
  error: string | null
  rolled_back: boolean
  updated_at: string | null
}

export interface SystemHealthResponse {
  status: string
  version: string
  ready?: boolean
  phase?: string
  checks?: Record<string, string>
  retry_count?: number
  max_retries?: number
  detail?: string
}

/**
 * EN: Category classification for server logs and crash reports.
 * JA: サーバーログおよびクラッシュレポートのカテゴリ区分。
 */
export type ServerLogCategory = 'active' | 'archive' | 'crash_report'

/**
 * EN: Severity level classification for structured log lines.
 * JA: 構造化されたログ行の重要度レベル区分。
 */
export type ServerLogLevel = 'INFO' | 'WARN' | 'ERROR' | 'DEBUG' | 'OTHER'

/**
 * EN: Metadata for an individual server log file, archive (.log.gz), crash report, or memory console buffer.
 * JA: 個別のサーバーログファイル、過去ログアーカイブ（.log.gz）、クラッシュレポート、またはオンメモリ出力バッファのメタデータ。
 */
export interface ServerLogFileItem {
  id: string
  name: string
  category: ServerLogCategory
  size_bytes: number
  modified_at: string
  is_compressed: boolean
}

/**
 * EN: Response payload returned by GET /servers/{serverId}/logs/files.
 * JA: GET /servers/{serverId}/logs/files が返すログ一覧レスポンス。
 */
export interface ServerLogFileListResponse {
  server_id?: string
  files: ServerLogFileItem[]
  default_log_id: string | null
  has_crash_reports: boolean
  categories?: {
    active: ServerLogFileItem[]
    archive: ServerLogFileItem[]
    crash_report: ServerLogFileItem[]
  }
}

/**
 * EN: Structured log line item with 1-based line number and inferred severity level.
 * JA: 1始まりの行番号と推定ログレベルを持つ構造化ログ行アイテム。
 */
export interface ServerLogLineItem {
  line_number: number
  raw: string
  level: ServerLogLevel
}

/**
 * EN: Response payload returned by GET /servers/{serverId}/logs/content.
 * JA: GET /servers/{serverId}/logs/content が返すログ本文および構造化行レスポンス。
 */
export interface ServerLogContentResponse {
  log_id: string
  name: string
  category: ServerLogCategory
  content: string
  total_lines: number
  returned_lines?: number
  truncated: boolean
  size_bytes: number
  modified_at: string
  is_compressed?: boolean
  encoding?: string
  level_counts?: Record<ServerLogLevel, number>
  lines?: ServerLogLineItem[]
}

export type CrashCategory =
  | 'java_version'
  | 'jvm_option'
  | 'out_of_memory'
  | 'mod_dependency'
  | 'mod_error'
  | 'port_in_use'
  | 'world_locked'
  | 'watchdog'
  | 'jvm_fatal'
  | 'killed'
  | 'unknown'

export interface CrashSuspect {
  id: string
  name: string
  version: string
  file: string
  confidence: 'high' | 'medium' | 'low'
  evidence: string
}

export interface CrashAnalysis {
  category: CrashCategory
  params: Record<string, string | number>
  suspects: CrashSuspect[]
  evidence: string[]
  source_log_id: string
}

export interface ServerCrashRecord extends CrashAnalysis {
  id: string
  occurred_at: string
  exit_code: number | null
  uptime_seconds: number | null
  guard_reason: string
}

export type CrashGuardState = 'closed' | 'half_open' | 'open'
export type CrashGuardReason =
  | 'window_limit'
  | 'consecutive_limit'
  | 'unrecoverable'
  | 'recurred'
  | 'restart_failed'

export interface ServerCrashOverview {
  guard: {
    state: CrashGuardState
    reason: CrashGuardReason | ''
    tripped_at: string | null
    window_minutes: number
    max_restarts: number
  }
  items: ServerCrashRecord[]
}

/**
 * EN: Response of start and restart. background means that the launch follows later, after a reserved world reset or
 *     once the port is free.
 * JA: 起動・再起動の応答。background は、予約済みのワールドリセットの後、またはポートが空いた後に起動することを表す。
 */
export interface ServerLaunchResponse {
  message: string
  background?: boolean
}

export interface WorldResetTarget {
  id: string
  label: string
  kind: 'main' | 'dimension' | 'world'
  ambiguous: boolean
}

export interface WorldResetTargets {
  supported: boolean
  is_bedrock: boolean
  level_name: string
  targets: WorldResetTarget[]
  error: string
}

export interface WorldResetJob {
  id: string
  status: 'pending' | 'running' | 'succeeded' | 'failed' | 'cancelled'
  timing: 'scheduled' | 'next_start'
  mode: 'terrain' | 'recreate'
  automation_id: string | null
  automation_name: string
  error: string
  backup_filename: string
  created_at: string
  started_at: string | null
  finished_at: string | null
}

export interface WorldResetPlanned {
  automation_id: string
  automation_name: string
  is_global: boolean
  timing: 'scheduled' | 'next_start'
  mode: 'terrain' | 'recreate'
  next_run: string | null
}

export interface WorldResetOverview {
  active: WorldResetJob | null
  planned: WorldResetPlanned[]
  history: WorldResetJob[]
}

export type DashboardWidgetId =
  | 'triage'
  | 'live_servers'
  | 'away_digest'
  | 'next_steps'
  | 'kpi_host'
  | 'backup_schedule'
  | 'activity_timeline'
  | 'quick_actions'
  | 'online_players'
  | 'storage_breakdown'
  | 'services_host'
  | 'port_map'

export type DashboardWidgetWidth = 'full' | 'half'
export type DashboardPresetId = 'home' | 'cockpit' | 'monitoring' | 'minimal' | 'all'

export interface DashboardLayoutItem {
  id: DashboardWidgetId
  enabled: boolean
  width: DashboardWidgetWidth
}

export interface DashboardCatalogItem {
  id: DashboardWidgetId
  default_enabled: boolean
  default_width: DashboardWidgetWidth
}

export interface DashboardLayoutResponse {
  items: DashboardLayoutItem[]
  catalog: DashboardCatalogItem[]
  presets: DashboardPresetId[]
}

export interface DashboardTriageAlert {
  id: string
  server_id?: string | null
  server_name: string
  metric: string
  severity: string
  status: string
  rule_name: string
  has_proposal: boolean
  fired_at?: string | null
}

export interface DashboardTriageConfirmation {
  id: string
  profile_id: string
  profile_name: string
  server_id?: string | null
  server_name: string
  group_id?: string | null
  group_name?: string
  requested_at?: string | null
  expires_at?: string | null
  can_decide: boolean
}

export interface DashboardTriageProblemServer {
  id: string
  name: string
  display_name: string
  status: string
  ghost: boolean
  crash_guard_open?: boolean
}

export interface DashboardTriageFailedNotification {
  id: string
  title: string
  message: string
  server_id?: string | null
  created_at?: string | null
}

export interface DashboardUpdateNotice {
  has_update: boolean
  current_version: string
  latest_version: string
  release_url: string
  checked_at: string
}

export interface DashboardTriageData {
  issue_count: number
  open_alerts: DashboardTriageAlert[]
  pending_confirmations: DashboardTriageConfirmation[]
  problem_servers: DashboardTriageProblemServer[]
  failed_notifications: DashboardTriageFailedNotification[]
  system_update?: DashboardUpdateNotice | null
}

export interface DashboardHostSnapshot {
  ts: string
  os: string
  is_termux: boolean
  cpu_quota_mode: string
  uptime_seconds?: number | null
  cpu_percent: number
  memory_total_mb: number
  memory_used_mb: number
  memory_percent: number
  disk_total_gb: number
  disk_used_gb: number
  disk_percent: number
}

export interface DashboardKpiHostData {
  running_servers: number
  total_servers: number
  online_players_total: number
  host: DashboardHostSnapshot
  history: DashboardHostSnapshot[]
}

export interface DashboardLiveServerItem {
  id: string
  group_id?: string | null
  group_name?: string
  group_position?: number
  name: string
  display_name: string
  server_type: string
  status: string
  port: number
  ghost: boolean
  maintenance_mode: boolean
  has_custom_icon: boolean
  cpu_percent?: number | null
  memory_mb?: number | null
  player_count?: number | null
  player_max?: number | null
  tps?: number | null
  mspt?: number | null
  threshold_alerts: string[]
  data_missing: boolean
  can_start: boolean
  can_stop: boolean
  can_restart: boolean
  can_console: boolean
}

export interface DashboardOnlinePlayersServer {
  server_id: string
  name: string
  display_name: string
  players: string[]
  count: number
  source: string
}

export interface DashboardOnlinePlayersData {
  total_players: number
  servers: DashboardOnlinePlayersServer[]
}

export interface DashboardBackupHealthItem {
  server_id: string
  name: string
  display_name: string
  last_backup_at?: string | null
  last_status: string
  size_bytes: number
  is_encrypted: boolean
  stale: boolean
}

export interface DashboardUpcomingScheduleItem {
  profile_id: string
  name: string
  server_id?: string | null
  server_name: string
  group_id?: string | null
  group_name?: string
  next_run_at: string
}

export interface DashboardBackupScheduleData {
  backup_health: DashboardBackupHealthItem[]
  upcoming_schedules: DashboardUpcomingScheduleItem[]
}

export interface DashboardActivityNotificationItem {
  id: string
  type: string
  status: string
  title: string
  message: string
  detail: string
  server_id?: string | null
  progress: number
  created_at?: string | null
}

export interface DashboardActivityAuditItem {
  id: number
  action: string
  target: string
  actor_name: string
  server_id?: string | null
  timestamp?: string | null
}

export interface DashboardActivityTimelineData {
  can_view_notifications: boolean
  can_view_audit: boolean
  notifications: DashboardActivityNotificationItem[]
  audit_logs: DashboardActivityAuditItem[]
}

export interface DashboardStorageTopServer {
  server_id: string
  name: string
  display_name: string
  size_bytes: number
}

export interface DashboardStorageBreakdownData {
  scope: 'global' | 'scoped'
  servers_bytes: number
  backups_bytes?: number | null
  logs_bytes?: number | null
  total_bytes: number
  top_servers: DashboardStorageTopServer[]
}

export interface DashboardServicesHostData {
  discord_running: number
  discord_configured: number
  sftp?: { enabled: boolean; running: boolean; port?: number | null } | null
  java_count?: number | null
  host_os: string
  is_termux: boolean
  uptime_seconds?: number | null
  cpu_quota_mode: string
}

export interface DashboardPortMapItem {
  server_id: string
  name: string
  display_name: string
  server_type: string
  status: string
  ghost: boolean
  port?: number | null
  port_secondary?: number | null
  rcon_enabled: boolean
  rcon_port?: number | null
  duplicate_ports: number[]
}

/** EN: Figures the user may not read are null. JA: 閲覧権限のない項目は null。 */
export interface DashboardAwayDigestServer {
  server_id: string
  display_name: string
  played_minutes: number | null
  peak_players: number | null
  crashes: number | null
  backups: number | null
  failed_backups: number | null
}

export interface DashboardAwayDigest {
  since: string
  servers: DashboardAwayDigestServer[]
}

export interface DashboardNextStep {
  kind: 'create_server' | 'start_server' | 'auto_backup' | 'invite_friends'
  server_id: string | null
  server_name: string
}

export interface DashboardOverview {
  generated_at: string
  requested_widgets: DashboardWidgetId[]
  triage?: DashboardTriageData
  kpi_host?: DashboardKpiHostData
  live_servers?: DashboardLiveServerItem[]
  away_digest?: DashboardAwayDigest
  next_steps?: DashboardNextStep[]
  online_players?: DashboardOnlinePlayersData
  backup_schedule?: DashboardBackupScheduleData
  activity_timeline?: DashboardActivityTimelineData
  storage_breakdown?: DashboardStorageBreakdownData
  services_host?: DashboardServicesHostData
  port_map?: DashboardPortMapItem[]
}
