// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Typed API client functions for world datapack management, Modrinth search, installation, and live console application.
 * JA: ワールドデータパック管理・Modrinth検索・インストール・稼働中コンソール適用の型付き API クライアント。
 */

import api from '@/lib/api'

export interface DatapackItem {
  name: string
  base_name: string
  kind: 'zip' | 'directory'
  enabled: boolean
  size_bytes: number
  modified_at: number
  pack_format: number | null
  supported_formats: string | null
  description: string
  relative_path: string
}

export interface DatapackListResponse {
  supported: boolean
  unsupported_reason: string
  level_name: string
  datapacks_dir: string
  server_running: boolean
  items: DatapackItem[]
}

export interface DatapackSearchHit {
  id: string
  slug: string
  title: string
  description: string
  author: string
  downloads: number
  icon_url?: string | null
  supported_versions: string[]
}

export interface DatapackSearchResponse {
  hits: DatapackSearchHit[]
  total: number
  mc_version: string
}

export interface DatapackVersionFile {
  url: string
  filename: string
  size?: number
  primary?: boolean
}

export interface DatapackVersionItem {
  id: string
  name: string
  version_number: string
  game_versions: string[]
  date_published?: string
  files: DatapackVersionFile[]
}

export interface DatapackDetailsResponse {
  id: string
  title: string
  description: string
  author: string
  downloads: number
  icon_url?: string | null
  website_url: string
  versions: DatapackVersionItem[]
}

export const datapacksApi = {
  list: (serverId: string) =>
    api.get<DatapackListResponse>(`/servers/${serverId}/datapacks`),

  upload: (serverId: string, file: File) => {
    const formData = new FormData()
    formData.append('file', file)
    return api.post<{ message: string; name: string; server_running: boolean }>(
      `/servers/${serverId}/datapacks/upload`,
      formData,
      { headers: { 'Content-Type': 'multipart/form-data' } },
    )
  },

  toggle: (serverId: string, name: string, enable: boolean) =>
    api.post<{ message: string; name: string; base_name: string; enabled: boolean; server_running: boolean }>(
      `/servers/${serverId}/datapacks/toggle`,
      { name, enable },
    ),

  remove: (serverId: string, name: string) =>
    api.delete<{ message: string; server_running: boolean }>(
      `/servers/${serverId}/datapacks/${encodeURIComponent(name)}`,
    ),

  search: (
    serverId: string,
    params: { query?: string; version?: string; sort?: string; limit?: number; offset?: number },
  ) =>
    api.get<DatapackSearchResponse>(`/servers/${serverId}/datapacks/search`, { params }),

  details: (serverId: string, projectId: string) =>
    api.get<DatapackDetailsResponse>(`/servers/${serverId}/datapacks/search/${encodeURIComponent(projectId)}`),

  install: (serverId: string, payload: { file_url: string; filename: string; project_id?: string | null }) =>
    api.post<{ message: string; name: string; server_running: boolean }>(
      `/servers/${serverId}/datapacks/install`,
      payload,
    ),

  applyLive: (serverId: string, payload: { action: 'reload' | 'enable' | 'disable'; name?: string }) =>
    api.post<{ message: string; command: string }>(
      `/servers/${serverId}/datapacks/apply-live`,
      payload,
    ),
}
