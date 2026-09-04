'use client'
import { useEffect, useState } from 'react'
import { useParams, useSearchParams } from 'next/navigation'
import dynamic from 'next/dynamic'
import LoadingSpinner from '@/components/LoadingSpinner'
// [今回追加] ファイルエディタは server.file.read 権限を要求。
import PermissionGate from '@/components/PermissionGate'
import { PERM } from '@/lib/permissions'

// Monaco Editor は SSR できないため、クライアントサイドのみでロードする
const EditorContainer = dynamic(
  () => import('@/components/editor/EditorContainer'),
  { ssr: false, loading: () => <LoadingSpinner fullPage /> }
)

export default function EditorPage() {
  const params = useParams()
  const searchParams = useSearchParams()
  const serverId = params.id as string
  const initialPath = searchParams.get('file') || ''
  
  const [isDark, setIsDark] = useState(false)
  const[mounted, setMounted] = useState(false)

  useEffect(() => {
    setMounted(true)
    // テーマの初期化
    const saved = localStorage.getItem('theme')
    if (saved === 'dark' || (!saved && window.matchMedia('(prefers-color-scheme: dark)').matches)) {
      document.documentElement.classList.add('dark')
      setIsDark(true)
    } else {
      document.documentElement.classList.remove('dark')
      setIsDark(false)
    }
    
    // 他のコンポーネントからのテーマ変更イベントを監視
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

    <div className="w-full overflow-hidden bg-gray-50 dark:bg-dream-bg">
      <EditorContainer
        serverId={serverId}
        initialPath={initialPath}
        isDark={isDark}
        onToggleTheme={toggleTheme}
      />
    </div>
    </PermissionGate>
  )
}
