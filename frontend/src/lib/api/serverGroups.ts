// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: API client for server groups.
 * JA: サーバーグループの API クライアント。
 */
import api from '@/lib/api'

export interface ServerGroup {
  id: string
  name: string
  revision: number
  ready_timeout_seconds: number
  /** EN: Servers the user can see, in starting order. JA: 利用者が見られるサーバー。起動する順に並ぶ。 */
  server_ids: string[]
  has_hidden_servers: boolean
  can_edit: boolean
}

export interface ServerGroupInput {
  name: string
  server_ids: string[]
  ready_timeout_seconds: number
  revision?: number
}

export const serverGroupApi = {
  list: () => api.get<ServerGroup[]>('/server-groups'),
  create: (data: ServerGroupInput) => api.post<ServerGroup>('/server-groups', data),
  update: (id: string, data: ServerGroupInput) => api.put<ServerGroup>(`/server-groups/${id}`, data),
  remove: (id: string) => api.delete(`/server-groups/${id}`),
}
