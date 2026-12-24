'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: One server group with the members the user can see, kept current while its page is open.
 * JA: サーバーグループと、利用者が見られるメンバー。画面を開いている間、最新の状態に保つ。
 */
import { useCallback, useEffect, useState } from 'react'
import { isDocumentHidden, serverApi } from '@/lib/api'
import { serverGroupApi, type ServerGroup } from '@/lib/api/serverGroups'
import type { MinecraftServer } from '@/types'

const POLL_MS = 8000
const POLL_WORKING_MS = 2000

export function useServerGroup(groupId: string) {
  const [state, setState] = useState<{ group: ServerGroup | null; servers: MinecraftServer[]; everyServer: MinecraftServer[]; loaded: boolean }>({
    group: null, servers: [], everyServer: [], loaded: false,
  })

  const reload = useCallback(async () => {
    try {
      const [groups, servers] = await Promise.all([serverGroupApi.list(), serverApi.list()])
      const everyServer = servers.data as MinecraftServer[]
      setState({
        group: groups.data.find((item) => item.id === groupId) ?? null,
        servers: everyServer.filter((server) => server.group_id === groupId).sort((a, b) => (a.group_position ?? 0) - (b.group_position ?? 0)),
        everyServer,
        loaded: true,
      })
    } catch {
      setState((current) => ({ ...current, loaded: true }))
    }
  }, [groupId])

  const pollMs = state.group?.run?.status === 'running' ? POLL_WORKING_MS : POLL_MS
  useEffect(() => { void reload() }, [reload])
  useEffect(() => {
    const timer = setInterval(() => { if (!isDocumentHidden()) void reload() }, pollMs)
    return () => clearInterval(timer)
  }, [reload, pollMs])

  return { ...state, reload }
}
