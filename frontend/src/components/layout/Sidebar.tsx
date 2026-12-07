'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Responsive application navigation sidebar with permission-filtered links and collapsible admin groups.
 * JA: 保有権限による動的フィルタリングと折りたたみ式管理者グループを備えたレスポンシブサイドバー。
 */
import { useEffect, useMemo, useRef, useState } from 'react'
import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { motion, AnimatePresence } from 'framer-motion'
import { Menu, X, LogOut, Info, Heart, Award } from 'lucide-react'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { useNotificationPoller } from '@/components/NotificationCenter'
import AboutAppModal from '@/components/about/AboutAppModal'
import AppVersionBadge from '@/components/layout/AppVersionBadge'
import NavigationOverlay from '@/components/layout/NavigationOverlay'
import SidebarAdminGroups from '@/components/layout/SidebarAdminGroups'
import {
  ADMIN_NAV_GROUPS,
  NAV_ITEMS,
  canViewNavItem,
} from '@/components/layout/sidebarNavConfig'
import { SidebarNavLink } from '@/components/layout/SidebarNavLink'
import { useSystemUpdateCheck } from '@/hooks/useSystemUpdateCheck'
import { appInfo, resolveLocalizedText } from '@/lib/appInfo'

export { isNavItemActive } from '@/components/layout/sidebarNavConfig'

/**
 * EN: Renders the persistent desktop sidebar and slide-over mobile navigation drawer.
 * JA: デスクトップ用常設サイドバーおよびモバイル用ドロワーナビゲーションを描画。
 */
export default function Sidebar() {
  const pathname = usePathname()
  const { user, logout, hasPermission } = useAuth()
  const { t, lang } = useI18n()
  const [open, setOpen] = useState(false)
  const sidebarRef = useRef<HTMLDivElement>(null)
  // EN: Subscribe to the shared notification store to avoid redundant polling.
  // JA: 重複ポーリングを防ぐため共有通知ストアを購読。
  const { runningCount: runningTaskCount } = useNotificationPoller()
  // EN: Open state of the about modal, accessible to all users.
  // JA: 全ユーザーが利用可能な「アプリについて」モーダルの開閉状態。
  const [aboutOpen, setAboutOpen] = useState(false)
  const { info: updateInfo } = useSystemUpdateCheck()
  const isAdmin = user?.role === 'admin'
  const hasSystemUpdate = Boolean(isAdmin && updateInfo?.has_update)

  useEffect(() => {
    const closeTimer = window.setTimeout(() => setOpen(false), 0)
    return () => window.clearTimeout(closeTimer)
  }, [pathname])

  useEffect(() => {
    if (!open) return
    const handler = (e: MouseEvent) => {
      if (sidebarRef.current && !sidebarRef.current.contains(e.target as Node)) {
        setOpen(false)
      }
    }
    document.addEventListener('mousedown', handler)
    return () => document.removeEventListener('mousedown', handler)
  }, [open])

  const visibleNavItems = useMemo(
    () => NAV_ITEMS.filter(item => canViewNavItem(item, isAdmin, hasPermission)),
    [isAdmin, hasPermission],
  )

  const visibleAdminGroups = useMemo(
    () =>
      ADMIN_NAV_GROUPS.map(group => ({
        ...group,
        items: group.items.filter(item => canViewNavItem(item, isAdmin, hasPermission)),
      })).filter(group => group.items.length > 0),
    [isAdmin, hasPermission],
  )

  const allHrefs = useMemo(
    () => [
      ...visibleNavItems.map(item => item.href),
      ...visibleAdminGroups.flatMap(group => group.items.map(item => item.href)),
    ],
    [visibleNavItems, visibleAdminGroups],
  )

  const roleLabel = isAdmin ? t('users.role_admin') : t('users.role_user')

  const renderSidebarContent = (onClose?: () => void) => (
    <div className="flex flex-col h-full">
      <div className="px-4 py-5 border-b border-pastel-blue/20 dark:border-dream-border">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 flex-shrink-0">
            <img src={appInfo.logo} alt={t('common.logo_alt')} className="w-full h-full object-contain" />
          </div>
          <div className="min-w-0 flex-1">
            <h1 className="font-black text-gray-800 dark:text-white text-lg leading-none truncate">{appInfo.name}</h1>
            <p className="text-xs text-gray-400 font-semibold mt-0.5 truncate">
              {resolveLocalizedText(appInfo.tagline, lang)}
            </p>
          </div>
          {onClose && (
            <button
              type="button"
              onClick={onClose}
              aria-label={t('common.close')}
              className="ml-auto p-1.5 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface"
            >
              <X size={18} className="text-gray-500" />
            </button>
          )}
        </div>
      </div>

      <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
        {visibleNavItems.map(item => (
          <SidebarNavLink
            key={item.href}
            item={item}
            pathname={pathname}
            allHrefs={allHrefs}
            onClick={onClose}
            label={t(item.labelKey)}
            taskCount={runningTaskCount}
          />
        ))}

        {visibleAdminGroups.length > 0 && (
          <SidebarAdminGroups
            groups={visibleAdminGroups}
            pathname={pathname}
            allHrefs={allHrefs}
            onClose={onClose}
            hasSystemUpdate={hasSystemUpdate}
            updateBadgeLabel={t('update.badge_available')}
            sectionTitle={t('nav.admin_section')}
            t={t}
          />
        )}
      </nav>

      <div className="px-3 py-4 border-t border-pastel-blue/20 dark:border-dream-border space-y-2">
        <div className="grid grid-cols-2 gap-1.5">
          <Link
            href="/support"
            onClick={() => onClose?.()}
            className={`flex items-center justify-center gap-1.5 px-2.5 py-2 rounded-2xl font-bold text-xs transition-all ${
              pathname === '/support'
                ? 'bg-gradient-to-r from-pastel-pink/60 to-pastel-purple/60 text-gray-800 dark:from-dream-neon-pink/30 dark:to-dream-neon-purple/30 dark:text-white shadow-btn'
                : 'text-gray-600 dark:text-gray-300 hover:bg-pastel-pink/20 dark:hover:bg-dream-surface'
            }`}
          >
            <Heart size={14} className="text-pink-500 dark:text-dream-neon-pink flex-shrink-0" />
            <span className="truncate">{t('nav.support')}</span>
          </Link>
          <Link
            href="/contributors"
            onClick={() => onClose?.()}
            className={`flex items-center justify-center gap-1.5 px-2.5 py-2 rounded-2xl font-bold text-xs transition-all ${
              pathname === '/contributors'
                ? 'bg-gradient-to-r from-pastel-blue/60 to-pastel-purple/60 text-gray-800 dark:from-dream-neon-blue/30 dark:to-dream-neon-purple/30 dark:text-white shadow-btn'
                : 'text-gray-600 dark:text-gray-300 hover:bg-pastel-blue/20 dark:hover:bg-dream-surface'
            }`}
          >
            <Award size={14} className="text-blue-500 dark:text-dream-neon-blue flex-shrink-0" />
            <span className="truncate">{t('nav.contributors')}</span>
          </Link>
        </div>

        {/* EN: Button triggering About modal without navigation. JA: ページ遷移を行わずに「アプリについて」モーダルを開くボタン。 */}
        <button
          type="button"
          onClick={() => {
            onClose?.()
            setAboutOpen(true)
          }}
          className="w-full flex items-center gap-3 px-4 py-2.5 rounded-2xl font-bold text-sm text-gray-600 dark:text-gray-300 hover:bg-pastel-blue/20 dark:hover:bg-dream-surface transition-all"
        >
          <Info size={18} className="text-gray-400" />
          {t('nav.about')}
        </button>

        <div className="flex items-center gap-3 px-4 py-2.5">
          <div className="w-8 h-8 rounded-full bg-gradient-to-br from-pastel-blue to-pastel-pink flex items-center justify-center text-sm font-black text-white flex-shrink-0">
            {user?.display_name?.charAt(0) || user?.username?.charAt(0) || '?'}
          </div>
          <div className="flex-1 min-w-0">
            <p className="font-bold text-sm text-gray-800 dark:text-white truncate">
              {user?.display_name || user?.username}
            </p>
            <p className="text-xs text-gray-400">{roleLabel}</p>
          </div>
          <button
            type="button"
            onClick={logout}
            className="p-1.5 rounded-xl hover:bg-red-50 dark:hover:bg-red-900/30 text-gray-400 hover:text-red-400 transition-colors flex-shrink-0"
            title={t('nav.logout')}
            aria-label={t('nav.logout')}
          >
            <LogOut size={16} />
          </button>
        </div>

        <div className="px-4 pt-1 flex items-center justify-center">
          <AppVersionBadge variant="sidebar" onNavigate={onClose} />
        </div>
      </div>
    </div>
  )

  return (
    <>
      <NavigationOverlay />
      {/* EN: About application modal. JA: 「アプリについて」共通モーダル。 */}
      <AboutAppModal open={aboutOpen} onClose={() => setAboutOpen(false)} />
      <aside className="hidden lg:flex w-64 flex-shrink-0 bg-white/80 dark:bg-dream-surface/80 backdrop-blur-md border-r border-pastel-blue/20 dark:border-dream-border h-screen sticky top-0 flex-col">
        {renderSidebarContent()}
      </aside>
      <AnimatePresence>
        {!open && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.15 }}
            className="lg:hidden fixed top-3 left-3 z-40"
          >
            <button
              type="button"
              onClick={() => setOpen(true)}
              className="p-2.5 rounded-2xl bg-white/90 dark:bg-dream-surface/90 shadow-puffy backdrop-blur-md relative"
              aria-label={t('nav.open_menu')}
            >
              <Menu size={22} className="text-gray-700 dark:text-white" />
              <AnimatePresence>
                {runningTaskCount > 0 && (
                  <motion.span
                    initial={{ scale: 0 }}
                    animate={{ scale: 1 }}
                    exit={{ scale: 0 }}
                    className="absolute -top-1 -right-1 w-4 h-4 bg-gradient-to-br from-pastel-blue to-pastel-pink rounded-full text-[9px] font-black text-white flex items-center justify-center shadow-btn"
                  >
                    {runningTaskCount > 9 ? '9+' : runningTaskCount}
                  </motion.span>
                )}
              </AnimatePresence>
            </button>
          </motion.div>
        )}
      </AnimatePresence>
      <AnimatePresence>
        {open && (
          <>
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="fixed inset-0 bg-black/30 z-40 lg:hidden"
              onClick={() => setOpen(false)}
            />
            <motion.div
              ref={sidebarRef}
              initial={{ x: -280 }}
              animate={{ x: 0 }}
              exit={{ x: -280 }}
              transition={{ type: 'spring', damping: 25, stiffness: 300 }}
              className="fixed top-0 left-0 h-full w-72 bg-white dark:bg-dream-surface shadow-2xl z-50 lg:hidden flex flex-col"
            >
              {renderSidebarContent(() => setOpen(false))}
            </motion.div>
          </>
        )}
      </AnimatePresence>
    </>
  )
}
