'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Subscribe to the shared server list and keep it current through realtime events or polling.
 * JA: 共有のサーバー一覧を購読し、リアルタイムイベントまたは定期取得で最新の状態に保つ。
 */
import { useEffect, useSyncExternalStore } from 'react'
import { useAuth } from '@/contexts/AuthContext'
import { useRealtime } from '@/contexts/RealtimeContext'
import { getEmptyServerList, getServerListSnapshot, refreshServerList, setServerListOwner, subscribeServerList } from '@/lib/serverListStore'

const POLL_MS = 8000
const REALTIME_POLL_MS = 30000

export function useServerList(enabled = true) {
  const { user } = useAuth()
  const { connected, subscribe } = useRealtime()
  const { servers, loaded, settled } = useSyncExternalStore(subscribeServerList, getServerListSnapshot, getEmptyServerList)
  const userId = user?.id ?? null

  useEffect(() => {
    if (!enabled || !userId) return
    setServerListOwner(userId)
    const refresh = () => void refreshServerList()
    const refreshNow = () => void refreshServerList({ force: true })
    refresh()
    const timer = window.setInterval(refresh, connected ? REALTIME_POLL_MS : POLL_MS)
    const unsubscribe = subscribe('server_status', (event) => {
      if (event.event === 'server.status_changed') refreshNow()
    })
    window.addEventListener('task-completed', refreshNow)
    document.addEventListener('visibilitychange', refresh)
    return () => {
      window.clearInterval(timer)
      unsubscribe()
      window.removeEventListener('task-completed', refreshNow)
      document.removeEventListener('visibilitychange', refresh)
    }
  }, [connected, enabled, subscribe, userId])

  return { servers, loaded, settled }
}
