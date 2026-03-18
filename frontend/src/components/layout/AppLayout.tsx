'use client'
import { ReactNode, useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { useAuth } from '@/contexts/AuthContext'
import Sidebar from '@/components/layout/Sidebar'
import Header from '@/components/layout/Header'
import TaskOverlay from '@/components/TaskOverlay'

interface AppLayoutProps {
  children: ReactNode
  title?: string
}

export default function AppLayout({ children, title }: AppLayoutProps) {
  const { user, isLoading } = useAuth()
  const router = useRouter()

  useEffect(() => {
    if (!isLoading && !user) {
      router.push('/')
    }
  }, [user, isLoading, router])

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50 dark:bg-dream-bg">
        <div className="text-center">
          <div className="w-16 h-16 mx-auto mb-4 bg-gradient-to-br from-pastel-blue to-pastel-pink rounded-3xl shadow-puffy flex items-center justify-center text-3xl animate-bounce">
            🌿
          </div>
          <p className="font-bold text-gray-600 dark:text-gray-300">読み込み中...</p>
        </div>
      </div>
    )
  }

  if (!user) return null

  return (
    /*
      ④ PC レイアウト修正:
      flex にしてサイドバー (w-64 flex-shrink-0) と
      メインコンテンツ (flex-1 min-w-0) を横並びにする。
      lg:ml-[272px] の margin 方式は hidden/block の干渉でコンテンツが消えるため廃止。
    */
    <div className="min-h-screen bg-gray-50 dark:bg-dream-bg flex">
      <Sidebar />
      <div className="flex-1 flex flex-col min-w-0">
        <Header title={title} />
        {/* モバイル時はハンバーガーボタン (top-3 left-3) と重ならないよう pt-14 */}
        <main className="flex-1 p-4 lg:p-6 pt-14 lg:pt-6">
          {children}
        </main>
        <footer className="text-center py-4 text-xs text-gray-400">
          © 2026 Shimarisu All Rights Reserved.
        </footer>
      </div>
      {/* ⑤ 全画面共通タスク進捗オーバーレイ */}
      <TaskOverlay />
    </div>
  )
}
