'use client'
/**
 * AppLayout.tsx
 *
 * [Fix②] router を依存配列から除外してリダイレクトループを防ぐ
 *
 * 旧実装:
 *   useEffect([user, isLoading, router]) に router が含まれていた。
 *   Next.js 16 + React 19 では useRouter() が毎レンダリングで異なる参照を
 *   返す場合があり、router の変化で effect が再実行 → router.push('/') が
 *   繰り返し呼ばれるループが発生していた。
 *   この症状が /servers/[id]/files の無限 GET ループの原因であった。
 *   （files ページで未認証判定が繰り返され、/ へのリダイレクトが連続した）
 *
 * 修正:
 *   page.tsx と同様に routerRef パターンを採用し、router を安定化させる。
 *   また、ヘッダー下の不要な隙間を削除するため、main タグの pt-14 lg:pt-6 を削除。
 */
import { ReactNode, useEffect, useRef } from 'react'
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
  //[Fix②] router を ref で安定化する。
  // useRouter() は毎レンダリングで同一オブジェクトを返すとは限らないため
  // 依存配列には含めず、ref 経由で安全に参照する。
  const routerRef = useRef(router)
  useEffect(() => { routerRef.current = router }, [router])

  useEffect(() => {
    if (!isLoading && !user) {
      routerRef.current.push('/')
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user, isLoading])
  // 意図的に router を依存から外している（ref 経由で参照するため）

  if (isLoading) {
    return <LoadingSpinner fullPage />
  }

  if (!user) return null

  return (
    <div className="min-h-screen bg-gray-50 dark:bg-dream-bg flex">
      <Sidebar />
      <div className="flex-1 flex flex-col min-w-0">
        <Header title={title} />
        {/* [追加修正] ヘッダー下の不要な隙間を削除するため、pt-14 lg:pt-6 を削除 */}
        <main className="flex-1 p-4 lg:p-6">
          {children}
        </main>
        <footer className="text-center py-4 text-xs text-gray-400">
          {t('footer')}
        </footer>
      </div>
    </div>
  )
}
