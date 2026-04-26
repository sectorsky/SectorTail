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

/**
 * バックアップ保存先の種別。
 * SMB と CIFS は UI 上は同一カテゴリ (`smb`) として扱う (CIFS は旧称)。
 */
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

/** 保存先の認証状態。UI に表示するとともに API ステップも切り替わる。 */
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
 * フロントでは `credentials` (= 平文 JSON) を編集する。
 * サーバーに送出する際は `credentials_json` としてシリアライズする。
 * サーバーから取得する際、シークレットはマスクされた状態で返ってくる。
 */
export interface BackupStorageTarget {
  id: string
  name: string
  storage_type: BackupStorageType
  /** 互換のために残す。実質は root_path_or_id のエイリアス。 */
  remote_path: string
  /** 選択された保存先のフォルダパス or アイテム ID。 */
  root_path_or_id?: string
  /**
   * 修正: Google Drive など ID ベース保存先の「人間が読めるパス」。
   *       例: "My Drive / backups / server1"。
   *       内部処理では remote_path (folder ID) を使い、画面表示だけこちらを使う。
   */
  root_display_path?: string
  priority: number
  is_enabled: boolean
  /** 入力フォームで扱う認証情報 JSON (文字列)。サーバー送信時の互換用。 */
  credentials_json: string
  /** 編集中に展開した認証情報 (UI 状態)。 */
  credentials?: Record<string, any>
  auth_state?: BackupDestinationAuthState
  last_test_at?: string | null
  last_test_status?: 'unknown' | 'success' | 'failure'
  last_test_message?: string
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

/** 保存先のファイルマネージャー風 UI で扱うエントリ。 */
export interface RemoteEntry {
  name: string
  /** クラウド系ではアイテム ID、ファイル系ではパス。 */
  path: string
  is_dir: boolean
  size: number
  modified?: number
  display_path?: string
}

export interface BrowseResult {
  current: string
  parent: string | null
  /**
   * 修正: 人間が読める現ディレクトリ・親ディレクトリのパス。
   *       Google Drive など folder ID ベースの保存先に、
   *       UI の breadcrumb / フッター表示で使う。
   */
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
