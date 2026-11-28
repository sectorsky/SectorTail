// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Pure helper constants and WebSocket/HTTP payload utilities for the live console hook.
 * JA: ライブコンソールフック向けの定数、WebSocket/HTTP ペイロード解析、およびログ追記ユーティリティ。
 */

import type { MutableRefObject } from 'react'

import { isProxyServerType } from '@/lib/serverTypes'

export type ConsoleServerStatus = 'running' | 'stopped' | 'starting' | 'stopping' | 'crashed' | 'lost' | null

export const MAX_LOGS = 2000
export const RECONNECT_DELAY_MS = 4000
export const STATUS_POLL_MS = 3000
export const WS_RETRY_MS = 8000

export type ParsedConsoleWsEvent =
  | { type: 'history'; messages: string[] }
  | { type: 'log'; message: string }
  | { type: 'server_stopped' }

/**
 * EN: Return whether a console server status represents a terminated state.
 * JA: コンソールのサーバーステータスが停止系状態であるかを判定する。
 */
export function isStoppedServerStatus(status: ConsoleServerStatus): boolean {
  return status === 'stopped' || status === 'crashed' || status === 'lost'
}

/**
 * EN: Normalize HTTP fallback log response payloads into a capped array of log lines.
 * JA: HTTP フォールバックのログ取得レスポンスから最大保持件数内の行配列を抽出する。
 */
export function extractHttpLogLines(data: unknown): string[] {
  const payload = data as { logs?: string[]; lines?: string[] } | string[] | null | undefined
  const lines = Array.isArray(payload) ? payload : (payload?.logs ?? payload?.lines ?? [])
  return lines.slice(-MAX_LOGS)
}

/**
 * EN: Append a single incoming console line while keeping memory usage bounded by MAX_LOGS.
 * JA: 単一の受信コンソール行を追記し、保持行数を MAX_LOGS 上限内に制限する。
 */
export function appendConsoleLog(prev: string[], message: string): string[] {
  const next = [...prev, message]
  return next.length > MAX_LOGS ? next.slice(-MAX_LOGS) : next
}

/**
 * EN: Construct WebSocket endpoint URL authenticated via single-use ticket for streaming a server console.
 * JA: ワンタイムチケット認証付きサーバーコンソール WebSocket URL を構築する。
 */
export function buildConsoleWsUrl(wsBase: string, serverId: string, ticket: string): string {
  return `${wsBase}/api/console/${serverId}/ws?ticket=${encodeURIComponent(ticket)}`
}

/**
 * EN: Parse an incoming WebSocket JSON frame into a typed console event or null if ignored/malformed.
 * JA: 受信した WebSocket JSON メッセージを型付きコンソールイベントへ解析し、不正または対象外時は null を返す。
 */
export function parseConsoleWsEvent(raw: string): ParsedConsoleWsEvent | null {
  try {
    const data = JSON.parse(raw)
    if (data?.type === 'history') {
      return { type: 'history', messages: Array.isArray(data.messages) ? data.messages : [] }
    }
    if (data?.type === 'log' && typeof data.message === 'string') {
      return { type: 'log', message: data.message }
    }
    if (data?.type === 'server_stopped') {
      return { type: 'server_stopped' }
    }
    return null
  } catch {
    return null
  }
}

/**
 * EN: Safely clear and reset a mutable browser timeout reference to prevent dangling timers.
 * JA: 残留タイマーを防ぐため、ミュータブルな timeout 参照を安全にクリア・リセットする。
 */
export function clearTimeoutRef(ref: MutableRefObject<ReturnType<typeof setTimeout> | null>): void {
  if (ref.current) {
    clearTimeout(ref.current)
    ref.current = null
  }
}

/**
 * EN: Safely clear and reset a mutable browser interval reference.
 * JA: ミュータブルな interval 参照を安全にクリア・リセットする。
 */
export function clearIntervalRef(ref: MutableRefObject<ReturnType<typeof setInterval> | null>): void {
  if (ref.current) {
    clearInterval(ref.current)
    ref.current = null
  }
}

/**
 * EN: Normalize server status API response into console metadata fields.
 * JA: サーバー詳細 API レスポンスからコンソール制御用のメタデータ項目を正規化抽出する。
 */
export function deriveConsoleServerMeta(data: any): {
  status: ConsoleServerStatus
  serverType: string
  jarReady: boolean
  eulaAccepted: boolean
} {
  const status: ConsoleServerStatus = data?.status ?? null
  const serverType = String(data?.server_type ?? 'vanilla')
  const isProxy = isProxyServerType(serverType)
  return {
    status,
    serverType,
    jarReady: Boolean(data?.jar_ready ?? true),
    eulaAccepted: isProxy || Boolean(data?.eula_accepted ?? false),
  }
}
