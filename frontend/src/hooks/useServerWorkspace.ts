'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Identity and live player count of the server whose pages are open.
 * JA: 開いているサーバーの基本情報と、現在の参加人数を提供するフック。
 */
import { useCallback, useEffect, useState } from 'react'
import { useRealtime } from '@/contexts/RealtimeContext'
import { useServerList } from '@/hooks/useServerList'
import { isDocumentHidden, serverApi } from '@/lib/api'
import { refreshServerList } from '@/lib/serverListStore'
import type { ServerStatusInfo } from '@/types'

const POLL_MS = 10000
const REALTIME_POLL_MS = 30000

export function useServerWorkspace(serverId: string) {
  const { servers, settled } = useServerList()
  const { connected, subscribe } = useRealtime()
  const [live, setLive] = useState<ServerStatusInfo | null>(null)
  const server = servers.find((item) => item.id === serverId) ?? null
  const running = server?.status === 'running'

  const loadLive = useCallback(async () => {
    if (isDocumentHidden()) return
    try {
      setLive((await serverApi.getStatus(serverId)).data)
    } catch {
      // EN: The player count is supplementary; keep the previous value. JA: 人数は補助情報のため、直前の値を維持する。
    }
  }, [serverId])

  useEffect(() => {
    if (!running) {
      setLive(null)
      return
    }
    void loadLive()
    const timer = window.setInterval(() => void loadLive(), connected ? REALTIME_POLL_MS : POLL_MS)
    const unsubscribe = subscribe('server_status', (event) => {
      if (event.server_id === serverId) void loadLive()
    })
    return () => {
      window.clearInterval(timer)
      unsubscribe()
    }
  }, [connected, loadLive, running, serverId, subscribe])

  const refresh = useCallback(() => {
    void refreshServerList({ force: true })
  }, [])

  return { server, settled, live, refresh }
}
