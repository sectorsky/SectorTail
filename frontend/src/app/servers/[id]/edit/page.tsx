'use client'
import { useEffect, useState } from 'react'
import { useParams, useSearchParams } from 'next/navigation'
import dynamic from 'next/dynamic'
import LoadingSpinner from '@/components/LoadingSpinner'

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

  useEffect(() => {
    // テーマの初期化と監視
    const checkTheme = () => {
      setIsDark(document.documentElement.classList.contains('dark'))
    }
    checkTheme()
    
    const observer = new MutationObserver(checkTheme)
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] })
    
    return () => observer.disconnect()
  },[])

  return (
    <div className="h-[100dvh] w-full overflow-hidden bg-gray-50 dark:bg-dream-bg">
      <EditorContainer
        serverId={serverId}
        initialPath={initialPath}
        isDark={isDark}
      />
    </div>
  )
}
