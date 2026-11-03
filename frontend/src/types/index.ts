export interface User {
  id: string
  username: string
  display_name: string
  role: 'admin' | 'user'
  is_active: boolean
  // [今回改修] allowed_servers (ユーザー個別スコープ) は廃止したため API から返却されない。
  // アクセス可能なサーバーはロール単位のみで管理する。
  language_preference?: string
  /** [既存] 権限レベル (1..100、小さいほど強い)。admin は常時 1。 */
  permission_level: number
  /** [既存] アカウント状態。is_active から導出される表示用フィールド。 */
  status: 'active' | 'disabled'
  created_at: string
  updated_at?: string
  last_login?: string
  /** [今回追加] このユーザーに割り当てられたロール (最小情報)。 */
  roles?: RoleBrief[]
  /** [今回追加] ロール群から合算した permission key の配列。 */
  permissions?: string[]
  /** [今回追加] MFA が有効か (ユーザー管理画面の MFA 管理用)。 */
  mfa_enabled?: boolean
  /** [今回追加] MFA 運用区分 (required=必須 / optional=任意 / disabled=不要)。 */
  mfa_policy?: 'required' | 'optional' | 'disabled'
}

/**
 * [今回追加] Role 系型定義。ロール管理基盤で利用する。
 * ・is_system_role=true のロールは削除不可・名称変更不可 (システム定義)。
 * ・permissions は resource.action 形式の permission key 配列。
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
  /** ロールに紐付いているユーザー数 (削除時の警告表示用) */
  user_count: number
  /** [今回追加] ロールの「アクセス可能なサーバー」(一覧 / 詳細 API が同梱)。 */
  server_scope?: ServerScope
}

/** [今回追加] permission マスタ (ロール編集画面のチェックボックス生成用)。 */
export interface Permission {
  id: string
  key: string
  description: string
}

/** [今回追加] ユーザー単位個別権限 (permission grant)。 */
export interface UserPermissionGrant {
  id: string
  user_id: string
  permission_key: string
  /** allow / deny (deny は allow より優先) */
  effect: 'allow' | 'deny'
  /** null = 全サーバー (グローバル) */
  server_id?: string | null
  server_name?: string | null
  /** null = 無期限。期限切れは is_active=false になり評価対象外。 */
  expires_at?: string | null
  reason: string
  is_active: boolean
  created_at: string
  updated_at?: string | null
}

/** [今回追加] 実効権限一覧の 1 エントリ (ロール由来 + 個別由来の合成結果)。 */
export interface EffectivePermission {
  key: string
  description: string
  /** サーバー依存キーか (サーバー限定 grant が設定可能か) */
  is_server_scoped: boolean
  /** 実効結果 (disabled 最優先拒否 / deny 優先を合成済み) */
  allowed: boolean
  /** 由来: admin / disabled / role / grant_allow / grant_deny / none */
  source: 'admin' | 'disabled' | 'role' | 'grant_allow' | 'grant_deny' | 'none' |
          'group_role' | 'group_grant_allow' | 'group_grant_deny'
  /** ロール由来で許可されているか (個別権限適用前の評価) */
  role_allowed: boolean
  /** 個別権限の内訳 (付与がある場合のみ) */
  grant?: {
    global_effect?: 'allow' | 'deny' | null
    allow_server_ids: string[]
    deny_server_ids: string[]
  } | null
}

export type ServerCategory = 'official' | 'mod' | 'plugin' | 'proxy' | 'hybrid'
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
  metrics_retention_days?: number | null
  max_memory: string
  min_memory: string
  jvm_args: string
  fabric_loader_version?: string
  fabric_installer_version?: string
  jar_file: string
  launch_file: string
  status: ServerStatus
  auto_restart: boolean
  eula_accepted: boolean
  jar_ready: boolean
  ghost?: boolean
  motd: string
  discord_channel_id: string
  dynmap_url: string
  created_at: string
  bedrock_version?: string | null
  last_started_at?: string | null
}

export interface ServerStatusInfo {
  status: string
  cpu: number
  memory_mb: number
  uptime_seconds: number
  last_started_at?: string | null
  online_players?: number | null
  max_players?: number | null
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
  created_at: string
}

export type RestoreSourceKind = 'local' | 'destination'

export type RestoreSourceUnavailableReason =
  | 'missing'
  | 'unauthorized'
  | 'network_error'
  | 'unsupported'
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
  created_at: string
  sources?: RestoreSource[]
  storage_types?: string[]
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
 * [今回改修: 監査 Phase0 / 改修6, 11] メトリクス応答型。
 * バックエンド schemas.MetricOut と 1:1 で対応する。
 * 各指標は null 許容 (取得不能時)、単位は cpu_percent=% / memory_mb=MB /
 * tps=tick per second / mspt=ms / tick_lag_ms=ms。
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
  /** [今回追加: Phase1] list 応答の最大接続数 (C-13) */
  player_max: number | null
  /** [今回追加: Phase1 改修3,4,5] ホスト/ディスク/ネットワーク/ワールド指標。
   *  取得不能は null、理由は各 *_status で表現。 */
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
  /** [第7回追加: F-14/F-16] JVM / ワールド高度指標。
   *  jvm_heap_*=MB / gc_time_ms=累積ms / world_load_time_ms=ms。欠測は null。 */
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

/** [第3回追加: 改修1] プレイヤー分析 */
export interface DailyUUTrendItem {
  date: string
  uu: number
  new_count: number
  returning_count: number
}

/** [第3回追加 / 第8回拡張: 監査 F-17/F-42] プレイヤー分析 */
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

  // [第8回追加: F-17/F-42] プライバシー配慮型詳細分析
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

/** [今回追加: Phase1 改修1] 1 指標の期間集計。欠測は 0 に置換されず除外される。 */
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

/** [今回追加: Phase1 改修1, 6] GET /api/metrics/{id}/summary の応答型 */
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

/** [今回追加: Phase1 改修2,3,4,5] 計測能力情報。reason は翻訳キー suffix。 */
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
  /** [第7回追加: F-14/F-16] 連携方式 (console/rcon/jmx/plugin) ごとの対応状態 */
  integrations?: Record<string, MetricCapability>
}

/** [今回追加: Phase1 改修7] 全サーバー最新状態サマリー */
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
  cpu_percent: number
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

/** [今回改修] サーバースコープ (ロール単位の構造化表現。ユーザー単位は廃止)。 */
export interface ServerScope {
  /** true = 全サーバー許可。false の場合は server_ids のみ許可 (空 = アクセスなし)。 */
  allow_all: boolean
  server_ids: string[]
  role_id?: string
}


// ═══════════════════════════════════════════════════════════
// [今回追加] グループ管理 / 委任管理の型定義
// ═══════════════════════════════════════════════════════════

/** [今回追加] グループ型定義。 */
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
  /** グループ単位の個別権限 (allow / deny) */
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

/** [今回追加] 委任ルール型定義。 */
export interface DelegationRule {
  id: string
  granter_id: string
  delegatee_id: string
  granter_name: string
  delegatee_name: string
  /** 管理可能ユーザーの最大 permission_level (これ以上強いユーザーは管理不可) */
  max_permission_level: number
  allowed_role_ids: string[]
  allowed_permission_keys: string[]
  /** ["*"] = 全サーバー */
  allowed_server_ids: string[]
  allowed_roles?: { id: string; name: string; is_system_role: boolean }[]
  allowed_permissions?: { key: string; description: string }[]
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
// [第5回追加: 監査 Phase4 / 改修1,2,3,6,7,8,9] メトリクス拡張の型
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
}
