'use client'
import { ReactNode, useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { useAuth } from '@/contexts/AuthContext'
import Sidebar from '@/components/layout/Sidebar'
import Header from '@/components/layout/Header'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'

interface AppLayoutProps {
  children: ReactNode
  title?: string
}

export default function AppLayout({ children, title }: AppLayoutProps) {
  const { user, isLoading } = useAuth()
  const { t } = useI18n()
  const router = useRouter()

  useEffect(() => {
    if (!isLoading && !user) {
      router.push('/')
    }
  }, [user, isLoading, router])

  if (isLoading) {
    return <LoadingSpinner fullPage />
  }

  if (!user) return null

  return (
    <div className="min-h-screen bg-gray-50 dark:bg-dream-bg flex">
      <Sidebar />
      <div className="flex-1 flex flex-col min-w-0">
        {/*
          [タスク②] タスクボタンとポップアップは Header が一元管理するため
          TaskOverlay は AppLayout から削除する。
          Header 内の useTaskPoller がタスクをポーリングし、
          ヘッダーアイコンからポップアップを開閉する。
        */}
        <Header title={title} />
        {/* モバイル時はハンバーガーボタン (top-3 left-3) と重ならないよう pt-14 */}
        <main className="flex-1 p-4 lg:p-6 pt-14 lg:pt-6">
          {children}
        </main>
        <footer className="text-center py-4 text-xs text-gray-400">
          {t('footer')}
        </footer>
      </div>
    </div>
  )
}
