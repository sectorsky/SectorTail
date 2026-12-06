// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Type definitions for Minecraft server mods, plugins, dependencies, and update statuses.
 * JA: MinecraftサーバーのMod、プラグイン、依存関係、および更新状態に関する型定義。
 */

export type ModProvider = 'modrinth' | 'curseforge' | 'hangar' | 'spigotmc'

export interface ModFileItem {
  url?: string | null
  filename: string
  size?: number
  primary?: boolean
  downloadable?: boolean
}

export interface DependencyItem {
  project_id?: string
  version_id?: string
  title?: string
  filename: string
  file_url?: string | null
  type?: string
  already_installed?: boolean
}

export interface ModVersionItem {
  id: string
  name: string
  version_number?: string
  version_type?: string
  release_type?: number
  downloads?: number
  download_count?: number
  changelog?: string
  file_length?: number
  game_versions?: string[]
  loaders?: string[]
  date_published?: string
  dependencies?: any[]
  external_only?: boolean
  files?: ModFileItem[]
}

export interface ModDetailData {
  id: string
  provider: ModProvider
  project_type?: string
  title: string
  description?: string
  body?: string
  author?: string
  downloads?: number
  icon_url?: string
  website_url?: string
  client_side?: string
  server_side?: string
  external_only?: boolean
  premium?: boolean
  versions: ModVersionItem[]
}

export interface ModHitItem {
  id: string
  provider: ModProvider
  project_type?: string
  slug?: string
  title: string
  description?: string
  author?: string
  downloads?: number
  icon_url?: string
  supported_versions?: string[]
  loaders?: string[]
  external_only?: boolean
  premium?: boolean
}

export interface InstalledMod {
  filename: string
  status: 'enabled' | 'disabled' | 'old'
  size: number
  modified_at: number
  relative_path: string
  name?: string | null
  version?: string | null
  description?: string | null
  authors?: string[] | null
  icon?: string | null
}

export interface UpdateInfo {
  status: 'latest' | 'update_available' | 'check_failed' | 'unknown'
  version?: string
  file_url?: string
  new_filename?: string
  provider?: string
  external_only?: boolean
  website_url?: string
}

export type ModInstallTaskStatus = 'running' | 'done' | 'error'

export interface ModInstallTask {
  id: string
  label: string
  progress: number
  status: ModInstallTaskStatus
  detail?: string
  server_id?: string | null
  created_at?: string
}

export interface ModTaskStartedDetail {
  serverId?: string
  taskIds?: string[]
}
