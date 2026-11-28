// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook managing editor buffer state, dirty flags, and active file metadata.
 * JA: エディタバッファ状態、変更検知フラグ、およびアクティブファイルメタデータを管理するカスタムフック。
 */

import { useState, useCallback, useEffect } from 'react'
import { logger } from '@/lib/logger'

export interface EditorTab {
  path: string
  name: string
  content: string
  originalContent: string
  isDirty: boolean
  isReadOnly: boolean
  encoding?: string
}

export function useEditorState(serverId: string) {
  const[tabs, setTabs] = useState<EditorTab[]>([])
  const [activePath, setActivePath] = useState<string | null>(null)
  const [isLoaded, setIsLoaded] = useState(false)

  const draftKey = `sector-tail-draft-${serverId}`

  // 初期ロード時にドラフトを復元
  useEffect(() => {
    try {
      const draft = localStorage.getItem(draftKey)
      if (draft) {
        const parsedTabs = JSON.parse(draft) as EditorTab[]
        if (parsedTabs.length > 0) {
          setTabs(parsedTabs)
          setActivePath(parsedTabs[parsedTabs.length - 1].path)
        }
      }
    } catch (e) {
      logger.error('Failed to load draft', e)
    } finally {
      setIsLoaded(true)
    }
  }, [draftKey])

  // tabsが変更されたらドラフトを保存（isLoaded以降）
  useEffect(() => {
    if (!isLoaded) return
    try {
      const dirtyTabs = tabs.filter(t => t.isDirty)
      if (dirtyTabs.length > 0) {
        localStorage.setItem(draftKey, JSON.stringify(dirtyTabs))
      } else {
        localStorage.removeItem(draftKey)
      }
    } catch (e) {
      logger.error('Failed to save draft', e)
    }
  }, [tabs, isLoaded, draftKey])

  const activeTab = tabs.find(t => t.path === activePath) || null

  const openFile = useCallback((path: string, name: string, content: string, isReadOnly: boolean = false) => {
    setTabs(prev => {
      const existing = prev.find(t => t.path === path)
      if (existing) return prev
      return [...prev, { path, name, content, originalContent: content, isDirty: false, isReadOnly, encoding: 'utf-8' }]
    })
    setActivePath(path)
  }, [])

  const reloadFile = useCallback((path: string, content: string, encoding: string) => {
    setTabs(prev => prev.map(t => {
      if (t.path !== path) return t
      return { ...t, content, originalContent: content, isDirty: false, encoding }
    }))
  }, [])

  const closeFile = useCallback((path: string) => {
    setTabs(prev => {
      const next = prev.filter(t => t.path !== path)
      if (activePath === path) {
        setActivePath(next.length > 0 ? next[next.length - 1].path : null)
      }
      return next
    })
  }, [activePath])

  const closeOtherTabs = useCallback((keepPath: string) => {
    setTabs(prev => prev.filter(t => t.path === keepPath))
    setActivePath(keepPath)
  }, [])

  const closeAllTabs = useCallback(() => {
    setTabs([])
    setActivePath(null)
  }, [])

  const updateContent = useCallback((path: string, newContent: string) => {
    setTabs(prev => prev.map(t => {
      if (t.path !== path) return t
      return { ...t, content: newContent, isDirty: newContent !== t.originalContent }
    }))
  },[])

  const markSaved = useCallback((path: string, encoding?: string) => {
    setTabs(prev => prev.map(t => {
      if (t.path !== path) return t
      return { ...t, originalContent: t.content, isDirty: false, ...(encoding ? { encoding } : {}) }
    }))
  }, [])

  const toggleReadOnly = useCallback((path: string) => {
    setTabs(prev => prev.map(t => {
      if (t.path !== path) return t
      return { ...t, isReadOnly: !t.isReadOnly }
    }))
  },[])

  return {
    tabs,
    activePath,
    activeTab,
    setActivePath,
    openFile,
    reloadFile,
    closeFile,
    closeOtherTabs,
    closeAllTabs,
    updateContent,
    markSaved,
    toggleReadOnly,
    setTabs,
    isLoaded
  }
}
