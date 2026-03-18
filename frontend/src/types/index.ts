// TypeScript types for Sector-Tail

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
  // Bedrock バージョン表示用（バックエンドが .bedrock_version ファイルから返す）
  bedrock_version?: string | null
}

export interface ServerStatusInfo {
  status: ServerStatus
  uptime_seconds: number
  cpu: number
  memory_mb: number
}

export interface SystemInfo {
  cpu_percent: number
  memory_total_mb: number
  memory_used_mb: number
  memory_percent: number
  disk_total_gb: number
  disk_used_gb: number
  disk_percent: number
}

export interface Backup {
  id?: string
  name: string
  path: string
  size_bytes: number
  status: string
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

// タスク進捗オーバーレイ用
export interface BgTask {
  id: string
  label: string
  type: string
  progress: number
  status: 'running' | 'done' | 'error'
  detail?: string
  created_at: string
  server_id?: string | null
}
