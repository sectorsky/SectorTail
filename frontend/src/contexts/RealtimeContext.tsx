'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shared application-wide WebSocket realtime event bus provider with silent HTTP polling fallback.
 * JA: アプリ全体で単一の共有イベントバス WebSocket を維持し、切断時は透過的に HTTP ポーリングへ戻るプロバイダ。
 */

import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'

import { useAuth } from '@/contexts/AuthContext'
import { isDocumentHidden } from '@/lib/api'
import {
  buildEventsWsUrl,
  eventsApi,
  type RealtimeChannel,
  type RealtimeEventEnvelope,
} from '@/lib/api/events'
import { refreshNotificationsNow, setRealtimeNotificationsConnected } from '@/lib/notificationStore'

export type RealtimeStatus = 'connected' | 'connecting' | 'polling'
export type RealtimeEventListener = (event: RealtimeEventEnvelope) => void

interface RealtimeContextValue {
  connected: boolean
  status: RealtimeStatus
  subscribe: (channel: RealtimeChannel, listener: RealtimeEventListener) => () => void
}

const DEFAULT_CONTEXT: RealtimeContextValue = {
  connected: false,
  status: 'polling',
  subscribe: () => () => {},
}

const RealtimeContext = createContext<RealtimeContextValue>(DEFAULT_CONTEXT)

const BACKOFF_MS = [1000, 2000, 5000, 10000, 30000]

export function RealtimeProvider({ children }: { children: React.ReactNode }) {
  const { user, isLoading } = useAuth()
  const [connected, setConnected] = useState(false)
  const [status, setStatus] = useState<RealtimeStatus>('polling')

  const listenersRef = useRef<Map<RealtimeChannel, Set<RealtimeEventListener>>>(new Map())
  const wsRef = useRef<WebSocket | null>(null)
  const reconnectTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const notifDebounceRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const attemptsRef = useRef(0)
  const connectingRef = useRef(false)
  const unmountedRef = useRef(false)

  const subscribe = useCallback((channel: RealtimeChannel, listener: RealtimeEventListener) => {
    let bucket = listenersRef.current.get(channel)
    if (!bucket) {
      bucket = new Set()
      listenersRef.current.set(channel, bucket)
    }
    bucket.add(listener)
    return () => {
      bucket?.delete(listener)
    }
  }, [])

  const canConnect =
    !isLoading &&
    Boolean(user?.id) &&
    !user?.must_change_password &&
    typeof WebSocket !== 'undefined'

  useEffect(() => {
    unmountedRef.current = false
    const clearTimers = () => {
      if (reconnectTimerRef.current) {
        clearTimeout(reconnectTimerRef.current)
        reconnectTimerRef.current = null
      }
      if (notifDebounceRef.current) {
        clearTimeout(notifDebounceRef.current)
        notifDebounceRef.current = null
      }
    }

    const teardownSocket = () => {
      connectingRef.current = false
      if (wsRef.current) {
        const old = wsRef.current
        wsRef.current = null
        old.onopen = null
        old.onmessage = null
        old.onerror = null
        old.onclose = null
        try {
          if (old.readyState === WebSocket.OPEN || old.readyState === WebSocket.CONNECTING) {
            old.close()
          }
        } catch {
          // EN: Ignore already-closed WebSocket teardown errors. / JA: 既クローズ済みソケット終了時の例外は無視。
        }
      }
      setRealtimeNotificationsConnected(false)
      setConnected(false)
      setStatus('polling')
    }

    if (!canConnect) {
      clearTimers()
      teardownSocket()
      return () => {
        unmountedRef.current = true
      }
    }

    const scheduleReconnect = () => {
      if (unmountedRef.current || reconnectTimerRef.current) return
      const delay = BACKOFF_MS[Math.min(attemptsRef.current, BACKOFF_MS.length - 1)]
      attemptsRef.current += 1
      reconnectTimerRef.current = setTimeout(() => {
        reconnectTimerRef.current = null
        if (!unmountedRef.current) void connect()
      }, delay)
    }

    const connect = async () => {
      if (unmountedRef.current || connectingRef.current || isDocumentHidden()) return
      if (
        wsRef.current &&
        (wsRef.current.readyState === WebSocket.OPEN || wsRef.current.readyState === WebSocket.CONNECTING)
      ) {
        return
      }
      connectingRef.current = true
      setStatus('connecting')

      let ticket = ''
      try {
        const res = await eventsApi.issueWsTicket()
        ticket = String(res.data?.ticket || '')
      } catch (err: unknown) {
        connectingRef.current = false
        if (unmountedRef.current) return
        const code = (err as { response?: { status?: number } })?.response?.status
        setConnected(false)
        setRealtimeNotificationsConnected(false)
        setStatus('polling')
        if (code !== 401 && code !== 403) {
          scheduleReconnect()
        }
        return
      }

      if (unmountedRef.current || !ticket) {
        connectingRef.current = false
        setStatus('polling')
        return
      }

      const ws = new WebSocket(buildEventsWsUrl(ticket))
      wsRef.current = ws

      ws.onopen = () => {
        connectingRef.current = false
        if (unmountedRef.current) return
        attemptsRef.current = 0
        setConnected(true)
        setRealtimeNotificationsConnected(true)
        setStatus('connected')
      }

      ws.onmessage = (ev: MessageEvent) => {
        if (unmountedRef.current) return
        let parsed: Record<string, unknown> | null = null
        try {
          parsed = JSON.parse(String(ev.data || '')) as Record<string, unknown>
        } catch {
          return
        }
        if (!parsed || typeof parsed !== 'object') return

        if (parsed.type === 'ping') {
          try {
            if (ws.readyState === WebSocket.OPEN) {
              ws.send(JSON.stringify({ type: 'pong' }))
            }
          } catch {
            // EN: Ignore transient WebSocket send errors during pong transmission. / JA: pong 送信時の一時的な失敗は無視。
          }
          return
        }

        if (parsed.type === 'event' && typeof parsed.channel === 'string') {
          const env = parsed as unknown as RealtimeEventEnvelope
          if (env.channel === 'notifications' && env.event === 'notification.upserted') {
            if (!notifDebounceRef.current) {
              notifDebounceRef.current = setTimeout(() => {
                notifDebounceRef.current = null
                refreshNotificationsNow()
              }, 250)
            }
          }
          const bucket = listenersRef.current.get(env.channel)
          if (bucket) {
            bucket.forEach((cb) => {
              try {
                cb(env)
              } catch {
                // EN: Isolate subscriber callback errors cleanly. / JA: 個別リスナー側の例外を隔離して無視。
              }
            })
          }
        }
      }

      ws.onerror = () => {
        connectingRef.current = false
      }

      ws.onclose = (ev: CloseEvent) => {
        connectingRef.current = false
        if (wsRef.current === ws) {
          wsRef.current = null
        }
        if (unmountedRef.current) return
        setConnected(false)
        setRealtimeNotificationsConnected(false)
        setStatus('polling')
        if (ev && (ev.code === 4001 || ev.code === 4003)) {
          return
        }
        scheduleReconnect()
      }
    }

    const handleVisibilityChange = () => {
      if (!isDocumentHidden() && !wsRef.current) {
        void connect()
      }
    }

    document.addEventListener('visibilitychange', handleVisibilityChange)
    void connect()

    return () => {
      unmountedRef.current = true
      document.removeEventListener('visibilitychange', handleVisibilityChange)
      clearTimers()
      teardownSocket()
    }
  }, [canConnect, user?.id])

  return (
    <RealtimeContext.Provider value={{ connected, status, subscribe }}>
      {children}
    </RealtimeContext.Provider>
  )
}

export function useRealtime(): RealtimeContextValue {
  return useContext(RealtimeContext)
}
