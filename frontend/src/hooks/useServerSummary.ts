'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Name, type, and version of one server. It reads the shared list first, so a page opened inside the server
 *     frame knows them from the first render, and asks the backend only when the list does not hold the server.
 * JA: 1 台のサーバーの名前・種類・バージョン。共有の一覧から読むため、サーバーの枠内で開いた画面では最初の描画から使える。
 *     一覧にない場合だけバックエンドへ問い合わせる。
 */
import { useEffect, useState, useSyncExternalStore } from 'react'
import { serverApi } from '@/lib/api'
import { getEmptyServerList, getServerListSnapshot, subscribeServerList } from '@/lib/serverListStore'
import type { MinecraftServer } from '@/types'

export function useServerSummary(serverId: string): MinecraftServer | null {
  const { servers } = useSyncExternalStore(subscribeServerList, getServerListSnapshot, getEmptyServerList)
  const listed = servers.find((item) => item.id === serverId) ?? null
  const [fetched, setFetched] = useState<MinecraftServer | null>(null)
  const missing = !listed

  useEffect(() => {
    if (!missing || !serverId) return
    let cancelled = false
    serverApi.get(serverId)
      .then((res) => {
        if (!cancelled) setFetched(res.data)
      })
      .catch(() => {
        // EN: Pages work without the summary; they show their own title. JA: 取得できなくても、画面は自身の題名だけで表示できる。
      })
    return () => { cancelled = true }
  }, [missing, serverId])

  return listed ?? (fetched?.id === serverId ? fetched : null)
}
