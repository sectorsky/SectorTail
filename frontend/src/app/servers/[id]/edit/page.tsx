'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Server configuration file editor page (/servers/[id]/edit) embedding dynamic Monaco Editor.
 * JA: 動的ロードされたMonaco Editorを埋め込み設定ファイル編集を提供するエディタ画面 (/servers/[id]/edit)。
 */

import { useEffect, useState } from 'react'
import { useParams, useSearchParams } from 'next/navigation'
import dynamic from 'next/dynamic'
import LoadingSpinner from '@/components/LoadingSpinner'
// EN: Permission gate requiring server file read permission (server.file.read).
// JA: サーバーファイル読込権限 (server.file.read) を要求するパーミッションゲート。
import PermissionGate from '@/components/PermissionGate'
import { useAuth } from '@/contexts/AuthContext'
import { PERM } from '@/lib/permissions'

// EN: Load Monaco Editor dynamically on client side only to avoid SSR issues.
// JA: SSR制約を回避するためクライアントサイド限定でMonaco Editorを動的ロード。
const EditorContainer = dynamic(
  () => import('@/components/editor/EditorContainer'),
  { ssr: false, loading: () => <LoadingSpinner fullPage /> }
)

/**
 * EN: File editor page component.
 * JA: ファイルエディタページコンポーネント。
 */
export default function EditorPage() {
  const params = useParams()
  const searchParams = useSearchParams()
  const serverId = params.id as string
  const initialPath = searchParams.get('file') || ''
  const { hasServerPermission } = useAuth()
  const canWrite = hasServerPermission(PERM.FILE_WRITE, serverId)
  
  const [isDark, setIsDark] = useState(false)
  const[mounted, setMounted] = useState(false)

  useEffect(() => {
    setMounted(true)
    // EN: Initialize theme from local storage or system preference.
    // JA: ローカルストレージまたはシステム環境設定からテーマを初期化。
    const saved = localStorage.getItem('theme')
    if (saved === 'dark' || (!saved && window.matchMedia('(prefers-color-scheme: dark)').matches)) {
      document.documentElement.classList.add('dark')
      setIsDark(true)
    } else {
      document.documentElement.classList.remove('dark')
      setIsDark(false)
    }
    
    // EN: Listen for theme change events dispatched from other components.
    // JA: 他コンポーネントから発行されるテーマ変更イベントを購読。
    const handleThemeChange = (e: Event) => {
      const detail = (e as CustomEvent<{ dark: boolean }>).detail
      setIsDark(detail.dark)
    }
    window.addEventListener('theme-change', handleThemeChange)
    
    return () => window.removeEventListener('theme-change', handleThemeChange)
  },[])

  const toggleTheme = () => {
    const next = !isDark
    setIsDark(next)
    document.documentElement.classList.toggle('dark', next)
    localStorage.setItem('theme', next ? 'dark' : 'light')
    window.dispatchEvent(new CustomEvent('theme-change', { detail: { dark: next } }))
  }

  if (!mounted) return <LoadingSpinner fullPage />

  return (
    <PermissionGate permission={PERM.FILE_READ}>

    <main className="w-full overflow-hidden bg-gray-50 dark:bg-dream-bg">
      <EditorContainer
        serverId={serverId}
        initialPath={initialPath}
        canWrite={canWrite}
        isDark={isDark}
        onToggleTheme={toggleTheme}
      />
    </main>
    </PermissionGate>
  )
}
