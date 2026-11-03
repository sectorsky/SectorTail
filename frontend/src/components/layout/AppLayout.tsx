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
import PermissionGate from '@/components/PermissionGate'
// [今回追加] 高危険操作の再認証モーダル (全認証済みページで共通利用)。
// lib/reauth.ts の withReauth() が発行するイベントで開かれる。
import ReauthModal from '@/components/ReauthModal'
import AppVersionBadge from '@/components/layout/AppVersionBadge'

interface AppLayoutProps {
  children: ReactNode
  title?: string
  /** [今回追加] 表示に必要な permission key。未指定はログインのみで表示。 */
  requiredPermission?: string
  /** 管理者ロール (role === 'admin') のみ表示を許可するか */
  adminOnly?: boolean
}

export default function AppLayout({
  children,
  title,
  requiredPermission,
  adminOnly = false,
}: AppLayoutProps) {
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
          {/* [今回追加] 機能単位権限によるページ表示制御。最終強制はバックエンド API。 */}
          <PermissionGate permission={requiredPermission} adminOnly={adminOnly}>
            {children}
          </PermissionGate>
        </main>
        <footer className="py-3.5 px-4 text-xs text-gray-400 dark:text-gray-500 flex flex-wrap items-center justify-center gap-x-3 gap-y-1">
          <span>{t('footer')}</span>
          <span aria-hidden="true" className="text-gray-300 dark:text-dream-border">
            •
          </span>
          <AppVersionBadge variant="footer" />
        </footer>
      </div>
      {/* [今回追加] 高危険操作時の再認証モーダル */}
      <ReauthModal />
    </div>
  )
}
