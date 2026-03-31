import { useState, useCallback } from 'react'

export interface EditorTab {
  path: string
  name: string
  content: string
  originalContent: string
  isDirty: boolean
  isReadOnly: boolean
}

export function useEditorState() {
  const[tabs, setTabs] = useState<EditorTab[]>([])
  const [activePath, setActivePath] = useState<string | null>(null)

  const activeTab = tabs.find(t => t.path === activePath) || null

  const openFile = useCallback((path: string, name: string, content: string, isReadOnly: boolean = false) => {
    setTabs(prev => {
      const existing = prev.find(t => t.path === path)
      if (existing) return prev
      return[...prev, { path, name, content, originalContent: content, isDirty: false, isReadOnly }]
    })
    setActivePath(path)
  },[])

  const closeFile = useCallback((path: string) => {
    setTabs(prev => {
      const next = prev.filter(t => t.path !== path)
      if (activePath === path) {
        setActivePath(next.length > 0 ? next[next.length - 1].path : null)
      }
      return next
    })
  }, [activePath])

  const updateContent = useCallback((path: string, newContent: string) => {
    setTabs(prev => prev.map(t => {
      if (t.path !== path) return t
      return { ...t, content: newContent, isDirty: newContent !== t.originalContent }
    }))
  },[])

  const markSaved = useCallback((path: string) => {
    setTabs(prev => prev.map(t => {
      if (t.path !== path) return t
      return { ...t, originalContent: t.content, isDirty: false }
    }))
  },[])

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
    closeFile,
    updateContent,
    markSaved,
    toggleReadOnly,
    setTabs
  }
}