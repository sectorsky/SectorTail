export interface User {
  id: string
  username: string
  display_name: string
  role: 'admin' | 'user'
  is_active: boolean
  allowed_servers: string
  created_at: string
  last_login?: string
}

export type ServerType = 'vanilla' | 'paper' | 'forge' | 'neoforge' | 'fabric' | 'bedrock'
export type ServerStatus = 'running' | 'stopped' | 'starting' | 'stopping' | 'crashed' | 'lost'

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
  mc_version: string
  java_version: string
  port: number
  max_memory: string
  min_memory: string
  jvm_args: string
  jar_file: string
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
}

/**
 * [今回追加] サーバー単位のユーザー定義タグ。
 * サーバー設定画面のタグ管理 UI から手動追加 / 編集 / 削除される。
 * kind: "user" (手動) | "auto" (自動 — 将来の拡張)
 */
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

export interface Metric {
  timestamp: string
  cpu_percent: number
  memory_mb: number
  player_count: number
  tps: number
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
