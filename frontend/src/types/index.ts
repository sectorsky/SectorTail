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

export type ServerType = 'vanilla' | 'paper' | 'forge' | 'fabric' | 'bedrock'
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

export interface BackupTaskItem {
  type: 'stop_server' | 'start_server' | 'restart_server' | 'command'
  command?: string
}

/**
 * 外部ストレージ保存先 1 件分。
 *
 * 修正 (不具合 ①):
 *   平文 token を UI に返さない設計のため、保存済み有無を表す
 *   `has_*` 系フラグ・`expires_at`・`_saved_secret_keys` を追加。
 *   フロントの `deriveAuthState` はこれらを参照して認証状態を再計算する。
 */
export interface BackupStorageTarget {
  id: string
  name: string
  storage_type: BackupStorageType
  remote_path: string
  root_path_or_id?: string
  /**
   * 修正 (不具合 ②):
   *   Google Drive など ID ベース保存先の「人間が読めるパス」。
   *   例: "My Drive / backups / server1"。UI 表示専用。
   */
  root_display_path?: string
  priority: number
  is_enabled: boolean
  credentials_json: string
  credentials?: Record<string, any>
  auth_state?: BackupDestinationAuthState
  last_test_at?: string | null
  last_test_status?: 'unknown' | 'success' | 'failure'
  last_test_message?: string

  // ── 修正 (不具合 ①): 保存済みシークレットの metadata (バックエンドが返す) ──
  /** 保存済みシークレットキー一覧 (例: ["client_secret","access_token","refresh_token"]) */
  _saved_secret_keys?: string[]
  /** Client Secret が保存済みかどうか */
  has_client_secret?: boolean
  /** Access Token が保存済みかどうか (実値はマスクで返ってくる) */
  has_access_token?: boolean
  /** Refresh Token が保存済みかどうか — true なら期限切れでも自動更新可能 */
  has_refresh_token?: boolean
  /** access_token の有効期限 (UNIX 秒) */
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

/**
 * 不具合 ② (今回): バックアップ履歴 1 行に複数の保存先 (sources) を集約する。
 *   - 同一バックアップファイルが複数保存先にある場合、重複表示しない。
 *   - リストア時にどの source を使うかを UI で選べるように、その集約リストを返す。
 *
 * 不具合 ① (今回追加):
 *   - `unavailable_reason` を追加し、"missing" / "unauthorized" / "network_error" /
 *     "unsupported" を区別できるようにする。
 *     UI はこの値をもとに「削除済み」「アクセス不可」「未確認」「対応していない」を
 *     使い分ける。
 */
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
  /** true=取得可能 / false=不可 / null=未確認 */
  available?: boolean | null
  /** 不具合 ① (今回): false / null の理由 */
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
  /** 不具合 ②: このバックアップを実際に取得可能な保存先一覧。 */
  sources?: RestoreSource[]
  /** 不具合 ②: 保存先フィルタ用に storage_type の一覧。 */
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
