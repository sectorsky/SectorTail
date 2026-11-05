/**
 * EN: Custom hook providing aggregated file manager state, directory navigation, and item actions.
 * JA: ディレクトリ移動、ファイル操作、および統合ファイルマネージャー状態を提供するカスタムフック。
 */

import { useState, useCallback, useMemo, useEffect } from 'react'
import { fileApi } from '@/lib/api'
import { FileItem } from '@/types'
import toast from 'react-hot-toast'

export type ViewMode = 'table' | 'grid' | 'list'
export type SortKey = 'name' | 'type' | 'size' | 'modified'
export type SortDirection = 'asc' | 'desc'

export function useFileManager(serverId: string, t: (key: string) => string) {
  const [items, setItems] = useState<FileItem[]>([])
  const [currentPath, setCurrentPath] = useState('')
  //  初期値を true にすることで、最初の loadDir 完了前に
  // 「空のディレクトリです」が表示されるのを防ぐ
  const [loading, setLoading] = useState(true)
  const [viewMode, setViewMode] = useState<ViewMode>('table')
  const [sortKey, setSortKey] = useState<SortKey>('name')
  const [sortDirection, setSortDirection] = useState<SortDirection>('asc')

  const loadDir = useCallback(async (path?: string) => {
    const target = path !== undefined ? path : currentPath
    setLoading(true)
    try {
      const res = await fileApi.list(serverId, target)
      setItems(res.data.items)
      if (path !== undefined) setCurrentPath(path)
    } catch {
      toast.error(t('files.list_error'))
    } finally {
      setLoading(false)
    }
  }, [serverId, currentPath, t])

  //  マウント時にルートディレクトリを自動ロードする
  // serverId が変わった場合も再ロードする
  useEffect(() => {
    loadDir('')
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [serverId])

  const handleSort = (key: SortKey) => {
    if (sortKey === key) {
      setSortDirection(prev => prev === 'asc' ? 'desc' : 'asc')
    } else {
      setSortKey(key)
      setSortDirection('asc')
    }
  }

  const sortedItems = useMemo(() => {
    return [...items].sort((a, b) => {
      // 常にフォルダを上に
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
    loading,
    viewMode,
    setViewMode,
    sortKey,
    sortDirection,
    handleSort,
    loadDir,
  }
}
