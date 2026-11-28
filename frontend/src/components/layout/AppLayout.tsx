'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Primary authenticated application layout providing persistent sidebar, header, and permission gates.
 * JA: 永続サイドバー、ヘッダー、および権限制御ゲートを提供する認証済みメインレイアウト。
 */
import { ReactNode, useEffect, useRef, useState } from 'react'
import { usePathname, useRouter } from 'next/navigation'
import { useAuth } from '@/contexts/AuthContext'
import Sidebar from '@/components/layout/Sidebar'
import Header from '@/components/layout/Header'
import CommandPaletteModal from '@/components/layout/CommandPaletteModal'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'
import PermissionGate from '@/components/PermissionGate'
// EN: High-security re-authentication modal triggered by withReauth().
// JA: withReauth() からのイベントで起動される高危険操作の再認証モーダル。
import ReauthModal from '@/components/ReauthModal'
import AppVersionBadge from '@/components/layout/AppVersionBadge'
import UserSettingsModal from '@/components/users/UserSettingsModal'
import FirstRunSetupWizard from '@/components/onboarding/FirstRunSetupWizard'
import PasswordChangeCard from '@/components/security/PasswordChangeCard'
import { YumekawaIcon } from '@/components/icons/YumekawaIcon'

/**
 * EN: Maximum desktop width presets applied inside AppLayout main containers.
 * JA: AppLayout のメインコンテンツ領域に適用するデスクトップ向け最大幅プリセット。
 */
export type AppLayoutMaxWidth = 'narrow' | 'form' | 'standard' | 'wide' | 'full'

const MAX_WIDTH_CLASSES: Record<AppLayoutMaxWidth, string> = {
  narrow: 'mx-auto w-full max-w-4xl',
  form: 'mx-auto w-full max-w-5xl',
  standard: 'mx-auto w-full max-w-7xl',
  wide: 'mx-auto w-full max-w-[1600px]',
  full: 'w-full',
}

/**
 * EN: Props for AppLayout component.
 * JA: AppLayout コンポーネントのプロパティ定義。
 */
interface AppLayoutProps {
  children: ReactNode
  title?: string
  /**
   * EN: Required permission key to view content (only login required if omitted).
   * JA: 表示に必要な権限キー（未指定時はログインのみで閲覧可能）。
   */
  requiredPermission?: string
  /**
   * EN: When true, restricts view access strictly to administrator accounts.
   * JA: true の場合、管理者ロール (role === 'admin') のみにアクセスを限定。
   */
  adminOnly?: boolean
  /**
   * EN: Controls the maximum content container width on desktop viewports.
   * JA: PC 表示時のコンテンツ最大幅プリセットを指定（既定値は standard）。
   */
  maxWidth?: AppLayoutMaxWidth
}

export default function AppLayout({
  children,
  title,
  requiredPermission,
  adminOnly = false,
  maxWidth = 'standard',
}: AppLayoutProps) {
  const { user, isLoading, logout } = useAuth()
  const { t } = useI18n()
  const router = useRouter()
  const pathname = usePathname()
  // EN: State controlling visibility of personal account settings and password change modal.
  // JA: 個人アカウント設定およびパスワード変更モーダルの表示状態。
  const [userSettingsOpen, setUserSettingsOpen] = useState(false)
  const [commandPaletteOpen, setCommandPaletteOpen] = useState(false)
  const [setupWizardOpen, setSetupWizardOpen] = useState(false)
  const setupWizardAutoShownRef = useRef(false)
  // EN: Stabilize router and pathname references via refs to avoid redirect loops in React 19.
  // JA: React 19 での無限リダイレクトループを防ぐため router と pathname 参照を ref で安定化。
  const routerRef = useRef(router)
  const pathnameRef = useRef(pathname)
  useEffect(() => { routerRef.current = router }, [router])
  useEffect(() => { pathnameRef.current = pathname }, [pathname])

  useEffect(() => {
    if (!isLoading && !user) {
      const search = typeof window !== 'undefined' ? window.location.search : ''
      const currentTarget = `${pathnameRef.current || ''}${search}`
      const safeTarget = currentTarget && currentTarget.startsWith('/') && !currentTarget.startsWith('//') && currentTarget !== '/'
        ? `/?next=${encodeURIComponent(currentTarget)}`
        : '/'
      routerRef.current.push(safeTarget)
    }
  }, [user, isLoading])
  // EN: Router and pathname intentionally omitted from dependencies and referenced through refs.
  // JA: ref 経由で参照するため router と pathname は意図的に依存配列から除外。

  useEffect(() => {
    if (!user) return
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        setCommandPaletteOpen(prev => !prev)
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [user])

  useEffect(() => {
    if (!isLoading && user?.must_change_password && pathnameRef.current !== '/security') {
      routerRef.current.replace('/security')
    }
  }, [user, isLoading])

  useEffect(() => {
    if (!user || user.role !== 'admin' || !user.default_password_active || user.must_change_password || setupWizardAutoShownRef.current) return
    let dismissed = false
    try {
      dismissed = sessionStorage.getItem('sectortail_setup_wizard_dismissed') === '1'
    } catch {
      dismissed = false
    }
    if (dismissed) return
    setupWizardAutoShownRef.current = true
    const timer = window.setTimeout(() => setSetupWizardOpen(true), 0)
    return () => window.clearTimeout(timer)
  }, [user])

  if (isLoading) {
    return <LoadingSpinner fullPage />
  }

  if (!user) return null

  if (user.must_change_password) {
    if (pathname !== '/security') {
      return <LoadingSpinner fullPage />
    }
    return (
      <div className="min-h-screen bg-gray-50 dark:bg-dream-bg flex flex-col justify-between p-4 lg:p-8">
        <main className="mx-auto my-auto w-full max-w-lg space-y-4">
          <div className="card-puffy p-6 space-y-4">
            <div className="rounded-2xl border border-amber-300/80 bg-pastel-yellow/40 p-4 dark:border-dream-neon-yellow/40 dark:bg-dream-neon-yellow/10">
              <div className="flex items-start gap-3">
                <YumekawaIcon name="warning" tone="yellow" size={20} className="mt-0.5 shrink-0" />
                <div className="space-y-1">
                  <h1 className="text-sm font-black text-amber-900 dark:text-dream-neon-yellow">
                    {t('auth.password_change_required_title')}
                  </h1>
                  <p className="text-xs leading-relaxed font-semibold text-amber-800 dark:text-gray-200">
                    {t('auth.password_change_required_desc')}
                  </p>
                </div>
              </div>
            </div>

            <PasswordChangeCard onSuccess={() => routerRef.current.replace('/dashboard')} />

            <div className="flex justify-end pt-1">
              <button
                type="button"
                onClick={() => { void logout() }}
                className="btn-puffy text-xs font-bold text-gray-600 dark:text-gray-200"
              >
                {t('nav.logout')}
              </button>
            </div>
          </div>
        </main>
        <footer className="py-3.5 px-4 text-xs text-gray-400 dark:text-gray-500 flex flex-wrap items-center justify-center gap-x-3 gap-y-1">
          <span>{t('footer')}</span>
          <span aria-hidden="true" className="text-gray-300 dark:text-dream-border">
            •
          </span>
          <AppVersionBadge variant="footer" />
        </footer>
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-gray-50 dark:bg-dream-bg flex">
      <Sidebar />
      <div className="flex-1 flex flex-col min-w-0">
        <Header
          title={title}
          onOpenSettings={() => setUserSettingsOpen(true)}
          onOpenCommandPalette={() => setCommandPaletteOpen(true)}
        />
        {/* EN: Prominent security alert banner prompting password change when default admin credentials are in use.
            JA: 初期管理者パスワードが使用されている場合にパスワード変更を促す重要セキュリティ警告バナー。 */}
        {user.default_password_active && (
          <div className="px-4 pt-4 lg:px-6">
            <div className={`${MAX_WIDTH_CLASSES[maxWidth]} flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-amber-300/80 bg-amber-50 dark:border-amber-700/40 dark:bg-amber-900/20 p-3.5 text-xs font-bold text-amber-800 dark:text-amber-200 shadow-sm`}>
              <div className="flex items-center gap-2">
                <YumekawaIcon name="warning" tone="yellow" size={18} />
                <span>{t('auth.default_password_warning')}</span>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {user.role === 'admin' && (
                  <button
                    type="button"
                    onClick={() => setSetupWizardOpen(true)}
                    className="btn-puffy btn-puffy-violet text-xs whitespace-nowrap"
                  >
                    {t('onboarding.open_wizard_btn')}
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => setUserSettingsOpen(true)}
                  className="btn-puffy text-xs whitespace-nowrap"
                >
                  {t('auth.change_password')}
                </button>
              </div>
            </div>
          </div>
        )}
        {/* EN: Main content container constrained by the selected desktop width preset.
            JA: 画面種別に応じた最大幅プリセットで中央配置されるメインコンテンツ描画領域。 */}
        <main className="flex-1 p-4 lg:p-6">
          {/* EN: Granular UI permission gating with ultimate enforcement at API endpoints. JA: 機能単位権限による表示制御（最終強制は API）。 */}
          <div className={MAX_WIDTH_CLASSES[maxWidth]}>
            <PermissionGate permission={requiredPermission} adminOnly={adminOnly}>
              {children}
            </PermissionGate>
          </div>
        </main>
        <footer className="py-3.5 px-4 text-xs text-gray-400 dark:text-gray-500 flex flex-wrap items-center justify-center gap-x-3 gap-y-1">
          <span>{t('footer')}</span>
          <span aria-hidden="true" className="text-gray-300 dark:text-dream-border">
            •
          </span>
          <AppVersionBadge variant="footer" />
        </footer>
      </div>
      {/* EN: Cmd+K / Ctrl+K quick navigation palette. JA: Cmd+K / Ctrl+K クイック移動コマンドパレット。 */}
      <CommandPaletteModal open={commandPaletteOpen} onClose={() => setCommandPaletteOpen(false)} />
      {/* EN: Personal account settings and password change modal. JA: 個人アカウント設定およびパスワード変更モーダル。 */}
      <UserSettingsModal open={userSettingsOpen} onClose={() => setUserSettingsOpen(false)} />
      {/* EN: First-run admin onboarding wizard retained across Step 1 password update.
          JA: パスワード更新後もステップ 2・3 を継続できるよう管理者権限のみでマウント維持。 */}
      {user.role === 'admin' && (
        <FirstRunSetupWizard open={setupWizardOpen} onClose={() => setSetupWizardOpen(false)} />
      )}
      {/* EN: Re-authentication modal for high-privilege actions. JA: 高危険操作用の再認証モーダル。 */}
      <ReauthModal />
    </div>
  )
}
