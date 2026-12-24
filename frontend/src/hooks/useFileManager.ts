// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook providing aggregated file manager state, URL path sync, recursive search, and item sorting.
 * JA: ディレクトリ移動、URL パス同期、再帰検索、および並び替え状態を提供するファイルマネージャーフック。
 */

import { useCallback, useEffect, useMemo, useState } from 'react'
import toast from 'react-hot-toast'

import { fileApi } from '@/lib/api'
import { FileItem } from '@/types'

export type ViewMode = 'table' | 'grid' | 'list'
export type SortKey = 'name' | 'type' | 'size' | 'modified'
export type SortDirection = 'asc' | 'desc'

export function useFileManager(serverId: string, t: (key: string) => string) {
  const [items, setItems] = useState<FileItem[]>([])
  const [currentPath, setCurrentPath] = useState('')
  const [searchQuery, setSearchQuery] = useState('')
  const [activeSearch, setActiveSearch] = useState('')
  const [loading, setLoading] = useState(true)
  const [viewMode, setViewMode] = useState<ViewMode>('table')
  const [sortKey, setSortKey] = useState<SortKey>('name')
  const [sortDirection, setSortDirection] = useState<SortDirection>('asc')

  // EN: Rewriting the URL cancels a page change that is still loading, so touch it only when the folder really
  //     changed and this screen is still the one shown.
  // JA: URL を書き換えると、読み込み中の画面移動が取り消される。フォルダが実際に変わり、まだこの画面を表示しているときだけ書き換える。
  const syncUrlPath = (nextPath: string) => {
    if (typeof window === 'undefined') return
    const url = new URL(window.location.href)
    if (!url.pathname.endsWith('/files') || (url.searchParams.get('path') ?? '') === nextPath) return
    if (nextPath) url.searchParams.set('path', nextPath)
    else url.searchParams.delete('path')
    window.history.replaceState({}, '', url.toString())
  }

  const loadDir = useCallback(async (path?: string) => {
    const target = path !== undefined ? path : currentPath
    setLoading(true)
    setActiveSearch('')
    try {
      const res = await fileApi.list(serverId, target)
      setItems(res.data.items)
      if (path !== undefined) {
        setCurrentPath(path)
        syncUrlPath(path)
      }
    } catch {
      toast.error(t('files.list_error'))
    } finally {
      setLoading(false)
    }
  }, [serverId, currentPath, t])

  const runSearch = useCallback(async (queryText: string) => {
    const trimmed = queryText.trim()
    if (!trimmed) {
      await loadDir(currentPath)
      return
    }
    setLoading(true)
    setActiveSearch(trimmed)
    try {
      const res = await fileApi.search(serverId, trimmed, currentPath)
      setItems(res.data?.items ?? [])
    } catch {
      toast.error(t('files.search_error'))
    } finally {
      setLoading(false)
    }
  }, [currentPath, loadDir, serverId, t])

  useEffect(() => {
    const paramPath =
      typeof window !== 'undefined'
        ? new URLSearchParams(window.location.search).get('path') || ''
        : ''
    void loadDir(paramPath)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [serverId])

  const handleSort = (key: SortKey) => {
    if (sortKey === key) {
      setSortDirection((prev) => (prev === 'asc' ? 'desc' : 'asc'))
    } else {
      setSortKey(key)
      setSortDirection('asc')
    }
  }

  const sortedItems = useMemo(() => {
    return [...items].sort((a, b) => {
      if (a.is_dir !== b.is_dir) return a.is_dir ? -1 : 1

      let valA: any = a[sortKey === 'type' ? 'name' : sortKey]
      let valB: any = b[sortKey === 'type' ? 'name' : sortKey]

      if (sortKey === 'type') {
        valA = a.is_dir ? '' : (a.name.split('.').pop() || '')
        valB = b.is_dir ? '' : (b.name.split('.').pop() || '')
      } else if (sortKey === 'name') {
        valA = valA.toLowerCase()
        valB = valB.toLowerCase()
      }

      if (valA < valB) return sortDirection === 'asc' ? -1 : 1
      if (valA > valB) return sortDirection === 'asc' ? 1 : -1
      return 0
    })
  }, [items, sortKey, sortDirection])

  return {
    items: sortedItems,
    currentPath,
    searchQuery,
    setSearchQuery,
    activeSearch,
    loading,
    viewMode,
    setViewMode,
    sortKey,
    sortDirection,
    handleSort,
    loadDir,
    runSearch,
  }
}
