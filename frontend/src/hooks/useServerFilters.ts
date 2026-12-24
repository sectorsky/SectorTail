'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Search and filter state of the server list. The controls stay closed until asked for, because they only help
 *     people with many servers; the choice is remembered in this browser for those who use them every time.
 * JA: サーバー一覧の検索と絞り込みの状態。サーバーが多い人だけに役立つため、必要とされるまで閉じておく。
 *     毎回使う人のために、開閉はこのブラウザに保存する。
 */
import { useCallback, useMemo, useState } from 'react'
import { getCategoryByServerType } from '@/lib/serverTypes'
import type { MinecraftServer } from '@/types'

const STORAGE_KEY = 'sector-tail-server-filters-open'

export interface ServerFilterValues {
  search: string
  status: string
  category: string
  tag: string
}

const EMPTY: ServerFilterValues = { search: '', status: '', category: '', tag: '' }

function readOpen(): boolean {
  try {
    return window.localStorage.getItem(STORAGE_KEY) === '1'
  } catch {
    return false
  }
}

function matches(server: MinecraftServer, { search, status, category, tag }: ServerFilterValues): boolean {
  if (status && server.status !== status) return false
  if (category && (server.category || getCategoryByServerType(server.server_type)) !== category) return false
  if (tag && !(server.tags || []).includes(tag)) return false
  const query = search.trim().toLowerCase()
  if (!query) return true
  return [server.name, server.display_name, server.group_name, server.mc_version, server.server_type, ...(server.tags || [])]
    .filter(Boolean)
    .join(' ')
    .toLowerCase()
    .includes(query)
}

export function useServerFilters(servers: MinecraftServer[]) {
  const [open, setOpen] = useState(readOpen)
  const [values, setValues] = useState<ServerFilterValues>(EMPTY)

  const update = useCallback((patch: Partial<ServerFilterValues>) => setValues((current) => ({ ...current, ...patch })), [])
  const reset = useCallback(() => setValues(EMPTY), [])

  // EN: Closing also clears the conditions, so servers are never missing from the list without a visible reason.
  // JA: 閉じるときは条件も消す。理由が見えないまま、一覧からサーバーが消えている状態を作らない。
  const toggle = useCallback((next: boolean) => {
    setOpen(next)
    if (!next) setValues(EMPTY)
    try {
      window.localStorage.setItem(STORAGE_KEY, next ? '1' : '0')
    } catch {
      // EN: Storage may be blocked; the choice then lasts until the page closes. JA: 保存できない環境では、画面を閉じるまで有効とする。
    }
  }, [])

  const toggleTag = useCallback((tag: string) => {
    setOpen(true)
    setValues((current) => ({ ...current, tag: current.tag === tag ? '' : tag }))
  }, [])

  const allTags = useMemo(() => Array.from(new Set(servers.flatMap((server) => server.tags || []))).sort(), [servers])
  const apply = useCallback((list: MinecraftServer[]) => list.filter((server) => matches(server, values)), [values])

  return { open, toggle, values, update, reset, toggleTag, allTags, apply, active: Object.values(values).some(Boolean) }
}
