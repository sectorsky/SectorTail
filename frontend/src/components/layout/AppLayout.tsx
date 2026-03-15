'use client'
import { ReactNode, useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { useAuth } from '@/contexts/AuthContext'
import Sidebar from '@/components/layout/Sidebar'
import Header from '@/components/layout/Header'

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
      <div className="min-h-screen flex items-center justify-center bg-gradient-light dark:bg-gradient-dark">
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
    <div className="min-h-screen bg-gray-50 dark:bg-dream-bg">
      <Sidebar />
      {/*
        障害②修正:
        - モバイル (< lg): ml-0 でサイドバーに余白不要（ドロワー式）
        - デスクトップ (>= lg): ml-[272px] で固定サイドバー分を確保
        - モバイル時はヘッダー左端にハンバーガー分の余白を付与
      */}
      <div className="lg:ml-[272px]">
        <Header title={title} />
        {/* モバイル時はハンバーガーボタン（top-4 left-4）と重ならないよう pt を確保 */}
        <main className="p-4 lg:p-6 pt-16 lg:pt-6">{children}</main>
        <footer className="text-center py-4 text-xs text-gray-400">
          © 2026 Shimarisu All Rights Reserved.
        </footer>
      </div>
    </div>
  )
}