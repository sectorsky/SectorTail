import { useState, useCallback } from 'react'
import { FileItem } from '@/types'

export function useFileSelection(items: FileItem[]) {
  const [selectedPaths, setSelectedPaths] = useState<Set<string>>(new Set())
  const [lastSelectedIndex, setLastSelectedIndex] = useState<number | null>(null)

  const toggleSelection = useCallback((path: string, index: number, isShift: boolean, isCtrl: boolean) => {
    setSelectedPaths(prev => {
      const next = new Set(isCtrl ? prev :[])
      
      if (isShift && lastSelectedIndex !== null) {
        const start = Math.min(lastSelectedIndex, index)
        const end = Math.max(lastSelectedIndex, index)
        for (let i = start; i <= end; i++) {
          next.add(items[i].path)
        }
      } else {
        if (prev.has(path) && isCtrl) {
          next.delete(path)
        } else {
          next.add(path)
        }
        setLastSelectedIndex(index)
      }
      return next
    })
  }, [items, lastSelectedIndex])

  const clearSelection = useCallback(() => {
    setSelectedPaths(new Set())
    setLastSelectedIndex(null)
  },[])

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
