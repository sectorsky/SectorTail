// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Typed API client functions for LAN router UPnP/NAT-PMP diagnostics, binary setup, and tunnel management.
 * JA: LAN ルーター UPnP/NAT-PMP 診断、外部トンネルバイナリ導入、およびトンネル制御向け型付き API クライアント。
 */

import api from '@/lib/api'
import { withReauth } from '@/lib/reauth'

export type TunnelProvider = 'playit' | 'cloudflared' | 'frpc'

export interface GatewayDiagnostics {
  is_container: boolean
  docker_bridge_suspected: boolean
  is_termux: boolean
  is_windows: boolean
  local_lan_ip: string
  gateway_ip: string | null
  gateway_name: string
  upnp_available: boolean
  natpmp_available: boolean
  external_ip: string
  cgnat_suspected: boolean
  guidance_keys: string[]
}

export interface NetworkSettings {
  panel_upnp_enabled: boolean
  lease_seconds: number
  public_ip_lookup_enabled: boolean
}

export interface PublicAddress {
  status: 'found' | 'failed' | 'disabled'
  address: string
  provider: string
  checked_at: string | null
}

export interface TunnelBinaryStatus {
  provider: TunnelProvider
  installed: boolean
  source: 'system_path' | 'managed' | 'missing'
  path: string
  installable: boolean
  platform_note: string
  official_url: string
}

export interface TunnelEndpoint {
  id: string
  name: string
  provider: TunnelProvider
  target_type: 'server' | 'panel'
  server_id: string | null
  protocol: 'tcp' | 'udp' | 'both' | 'https'
  local_port: number
  enabled: boolean
  auto_start: boolean
  has_secret: boolean
  config_summary: Record<string, unknown>
  public_address: string
  status: string
  last_error: string
  created_at: string
  updated_at: string
}

export interface TunnelEndpointPayload {
  name: string
  provider: TunnelProvider
  target_type: 'server' | 'panel'
  server_id?: string | null
  protocol: 'tcp' | 'udp' | 'both' | 'https'
  local_port: number
  enabled: boolean
  auto_start: boolean
  config: Record<string, unknown>
}

export interface ServerPortMapping {
  id: string
  protocol: string
  internal_port: number
  external_port: number
  mechanism: string
  gateway_ip: string
  external_ip: string
  status: string
  lease_seconds: number
  expires_at: string | null
  last_error: string
  updated_at: string
}

export interface ServerTunnelSummary {
  id: string
  name: string
  provider: TunnelProvider
  protocol: string
  status: string
  public_address: string
}

export interface ServerNetworkStatus {
  server_id: string
  upnp_enabled: boolean
  mappings: ServerPortMapping[]
  tunnels: ServerTunnelSummary[]
}

export const networkApi = {
  getDiagnostics: () => api.get<GatewayDiagnostics>('/network/diagnostics'),
  findPublicAddress: (refresh = false) => api.post<PublicAddress>('/network/public-address', { refresh }),
  getSettings: () => api.get<NetworkSettings>('/network/settings'),
  updateSettings: (payload: NetworkSettings) =>
    withReauth(() => api.put<NetworkSettings>('/network/settings', payload)),
  listBinaries: () => api.get<TunnelBinaryStatus[]>('/network/binaries'),
  installBinary: (provider: TunnelProvider) =>
    withReauth(() => api.post<TunnelBinaryStatus>(`/network/binaries/${provider}/install`)),
  listTunnels: () => api.get<TunnelEndpoint[]>('/network/tunnels'),
  createTunnel: (payload: TunnelEndpointPayload) =>
    withReauth(() => api.post<TunnelEndpoint>('/network/tunnels', payload)),
  updateTunnel: (id: string, payload: Partial<TunnelEndpointPayload>) =>
    withReauth(() => api.put<TunnelEndpoint>(`/network/tunnels/${id}`, payload)),
  deleteTunnel: (id: string) =>
    withReauth(() => api.delete(`/network/tunnels/${id}`)),
  startTunnel: (id: string) =>
    withReauth(() => api.post<TunnelEndpoint>(`/network/tunnels/${id}/start`)),
  stopTunnel: (id: string) =>
    withReauth(() => api.post<TunnelEndpoint>(`/network/tunnels/${id}/stop`)),
  getServerNetworkStatus: (serverId: string) =>
    api.get<ServerNetworkStatus>(`/servers/${serverId}/network/status`),
  syncServerNetworkPorts: (serverId: string) =>
    api.post<ServerNetworkStatus>(`/servers/${serverId}/network/sync`),
}
