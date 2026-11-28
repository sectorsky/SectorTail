// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook managing multi-item selection state and range selection for file lists.
 * JA: ファイル一覧における複数項目選択状態および範囲選択を管理するカスタムフック。
 */

import { useState, useCallback } from 'react'
import { FileItem } from '@/types'

export function useFileSelection(items: FileItem[]) {
  const [selectedPaths, setSelectedPaths] = useState<Set<string>>(new Set())
  const [lastSelectedIndex, setLastSelectedIndex] = useState<number | null>(null)

  const toggleSelection = useCallback((
    path: string,
    index: number,
    isShift: boolean,
    isCtrl: boolean,
  ) => {
    setSelectedPaths(prev => {
      // Shift+クリック: 範囲選択
      if (isShift && lastSelectedIndex !== null) {
        const next = new Set(prev)
        const start = Math.min(lastSelectedIndex, index)
        const end   = Math.max(lastSelectedIndex, index)
        for (let i = start; i <= end; i++) {
          next.add(items[i].path)
        }
        return next
      }

      // Ctrl/Cmd+クリック または チェックボックス操作: 既存選択を維持してトグルする。
      if (isCtrl) {
        const next = new Set(prev)
        if (next.has(path)) {
          next.delete(path)
        } else {
          next.add(path)
        }
        setLastSelectedIndex(index)
        return next
      }

      // 修飾キーなしのチェックボックスクリック: 当該アイテムをトグル（他の選択を維持）
      // これにより複数チェックが可能になる
      const next = new Set(prev)
      if (next.has(path)) {
        next.delete(path)
      } else {
        next.add(path)
      }
      setLastSelectedIndex(index)
      return next
    })
  }, [items, lastSelectedIndex])

  const clearSelection = useCallback(() => {
    setSelectedPaths(new Set())
    setLastSelectedIndex(null)
  }, [])

  const selectAll = useCallback(() => {
    setSelectedPaths(new Set(items.map(i => i.path)))
  }, [items])

  return {
    selectedPaths,
    toggleSelection,
    clearSelection,
    selectAll,
  }
}
