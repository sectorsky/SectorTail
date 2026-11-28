'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook polling active online player usernames for console Tab completion.
 * JA: コンソール Tab 補完向けに稼働中サーバーのオンラインプレイヤー名一覧を定期取得するカスタムフック。
 */

import { useEffect, useState } from 'react'

import { playerApi } from '@/lib/api'

export function useConsoleMeta(serverId: string, isRunning: boolean) {
  const [onlinePlayers, setOnlinePlayers] = useState<string[]>([])

  useEffect(() => {
    if (!isRunning) {
      setOnlinePlayers([])
      return
    }
    let active = true
    const fetchPlayers = () => {
      playerApi.online(serverId)
        .then((res) => {
          if (active && Array.isArray(res.data?.players)) {
            setOnlinePlayers(res.data.players)
          }
        })
        .catch(() => {})
    }
    fetchPlayers()
    const timer = window.setInterval(fetchPlayers, 5000)
    return () => {
      active = false
      window.clearInterval(timer)
    }
  }, [isRunning, serverId])

  return { onlinePlayers }
}
