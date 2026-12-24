'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Signed-in application frame: sidebar or tab bar, top bar, account gates, and app-wide dialogs.
 * JA: ログイン後の共通の枠。サイドバーまたはタブバー、上部バー、アカウントの確認、全体で使うダイアログをまとめる。
 */
import { createContext, useContext, useEffect, useMemo, useRef, useState, type CSSProperties, type ReactNode } from 'react'
import { usePathname, useRouter } from 'next/navigation'
import BottomNav from '@/components/layout/BottomNav'
import CommandPaletteModal from '@/components/layout/CommandPaletteModal'
import Header, { type HeaderBackLink } from '@/components/layout/Header'
import NavigationProgress from '@/components/layout/NavigationProgress'
import Sidebar from '@/components/layout/Sidebar'
import AppVersionBadge from '@/components/layout/AppVersionBadge'
import LoadingSpinner from '@/components/LoadingSpinner'
import FirstRunSetupWizard from '@/components/onboarding/FirstRunSetupWizard'
// EN: High-security re-authentication modal triggered by withReauth().
// JA: withReauth() からのイベントで起動される高危険操作の再認証モーダル。
import ReauthModal from '@/components/ReauthModal'
import PasswordChangeCard from '@/components/security/PasswordChangeCard'
import { YumekawaIcon } from '@/components/icons/YumekawaIcon'
import UserSettingsModal from '@/components/users/UserSettingsModal'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'

interface AppShellActions {
  openAccountSettings: () => void
  openSetupGuide: () => void
}

const AppShellContext = createContext<AppShellActions | null>(null)

/**
 * EN: Access to the surrounding frame, or null on a page that has none.
 * JA: 外側の共通の枠を取得する。枠のない画面では null を返す。
 */
export const useAppShell = () => useContext(AppShellContext)

interface AppShellProps {
  children: ReactNode
  title?: string
  back?: HeaderBackLink
  headerLeading?: ReactNode
  headerActions?: ReactNode
  headerBelow?: ReactNode
  /** EN: Height taken by the bars, for screens that fill the window. JA: 画面いっぱいに広げる画面のための、バーの高さ。 */
  offset?: string
}

export default function AppShell({
  children,
  title,
  back,
  headerLeading,
  headerActions,
  headerBelow,
  offset = '8.5rem',
}: AppShellProps) {
  const { user, isLoading, logout } = useAuth()
  const { t } = useI18n()
  const router = useRouter()
  const pathname = usePathname()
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

  const shell = useMemo<AppShellActions>(() => ({ openAccountSettings: () => setUserSettingsOpen(true), openSetupGuide: () => setSetupWizardOpen(true) }), [])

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
                className="btn-puffy text-xs font-bold text-gray-600"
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
    <AppShellContext.Provider value={shell}>
      <div className="flex min-h-screen bg-[var(--color-bg)] text-gray-700 dark:text-gray-100" style={{ '--shell-offset': offset } as CSSProperties}>
        <NavigationProgress />
        <Sidebar />
        <div className="flex min-w-0 flex-1 flex-col pb-tabbar lg:pb-0">
          <Header
            title={title}
            back={back}
            leading={headerLeading}
            actions={headerActions}
            below={headerBelow}
            onOpenCommandPalette={() => setCommandPaletteOpen(true)}
          />
          {/* EN: Prominent security alert banner prompting password change when default admin credentials are in use.
              JA: 初期管理者パスワードが使用されている場合にパスワード変更を促す重要セキュリティ警告バナー。 */}
          {user.default_password_active && (
            <div className="mx-4 mt-4 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-amber-300/80 bg-amber-50 p-4 text-sm font-bold text-amber-900 dark:border-amber-700/40 dark:bg-amber-900/20 dark:text-amber-200 lg:mx-6">
              <span className="flex min-w-0 items-center gap-2">
                <YumekawaIcon name="warning" tone="yellow" size={20} />
                {t('auth.default_password_warning')}
              </span>
              <button type="button" onClick={() => setUserSettingsOpen(true)} className="btn-puffy text-sm">
                {t('auth.change_password')}
              </button>
            </div>
          )}
          <main className="flex-1 p-4 lg:p-6">{children}</main>
          <footer className="hidden flex-wrap items-center justify-center gap-x-3 gap-y-1 px-4 py-3.5 text-xs text-gray-400 lg:flex">
            <span>{t('footer')}</span>
            <span aria-hidden="true">•</span>
            <AppVersionBadge variant="footer" />
          </footer>
        </div>
        <BottomNav />
        {/* EN: Cmd+K / Ctrl+K quick navigation palette. JA: Cmd+K / Ctrl+K クイック移動コマンドパレット。 */}
        <CommandPaletteModal open={commandPaletteOpen} onClose={() => setCommandPaletteOpen(false)} />
        <UserSettingsModal open={userSettingsOpen} onClose={() => setUserSettingsOpen(false)} />
        {/* EN: First-run admin onboarding wizard retained across Step 1 password update.
            JA: パスワード更新後もステップ 2・3 を継続できるよう管理者権限のみでマウント維持。 */}
        {user.role === 'admin' && <FirstRunSetupWizard open={setupWizardOpen} onClose={() => setSetupWizardOpen(false)} />}
        <ReauthModal />
      </div>
    </AppShellContext.Provider>
  )
}
