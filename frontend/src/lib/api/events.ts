// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Typed API client and WebSocket URL builder for the shared non-console realtime event bus.
 * JA: コンソール以外の共有リアルタイムイベントバス向け型付き API クライアントおよび WebSocket URL 生成ヘルパー。
 */

import api, { getWsBase } from '@/lib/api'

export type RealtimeChannel =
  | 'notifications'
  | 'server_status'
  | 'dashboard_alerts'
  | 'metrics'

export interface RealtimeEventEnvelope {
  type: 'event'
  channel: RealtimeChannel
  event: string
  server_id: string | null
  timestamp: string
  payload: Record<string, unknown>
}

export interface EventsWsTicketResponse {
  ticket: string
  expires_in: number
  expires_at: string
}

export const eventsApi = {
  issueWsTicket: () => api.post<EventsWsTicketResponse>('/events/ws-ticket'),
}

/**
 * EN: Construct the authenticated /api/events/ws URL using a single-use ticket.
 * JA: 単回消費チケットを付与した /api/events/ws WebSocket 接続 URL を構築する。
 */
export function buildEventsWsUrl(ticket: string): string {
  return `${getWsBase()}/api/events/ws?ticket=${encodeURIComponent(ticket)}`
}
