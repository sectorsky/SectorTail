'use client'

/**
 * EN: Responsive application navigation sidebar with permission-filtered links and theme controls.
 * JA: 保有権限による動的フィルタリングとテーマ切替を備えたレスポンシブナビゲーションサイドバー。
 */
import { useEffect, useState, useRef, useCallback } from 'react'
import { usePathname } from 'next/navigation'
import Link from 'next/link'
import { motion, AnimatePresence } from 'framer-motion'
import {
  LayoutDashboard, Server, BarChart3, Settings,
  Users, FileText, Calendar, Menu, X, LogOut,
  Package, Moon, Sun,
  FolderOpen, Bell, ShieldCheck, UserPlus, UserCog, KeyRound,
  // EN: Alert operations and incident history icons.
  // JA: アラート運用およびインシデント履歴アイコン。
  BellRing, History,
  // EN: About application modal icon.
  // JA: 「アプリについて」モーダルアイコン。
  Info,
  // システム更新メニュー用アイコン
  ArrowUpCircle, Sparkles,
} from 'lucide-react'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { useNotificationPoller } from '@/components/NotificationCenter'
// EN: Visual spinner element shared with LoadingSpinner.
// JA: LoadingSpinner と共通化されたスピナー視覚要素。
import { PuffySpinnerVisual } from '@/components/LoadingSpinner'
// EN: Original trademark-clean cup icon for Java management.
// JA: 商標に配慮した Java 管理用のオリジナルカップアイコン。
import { JavaCupIcon } from '@/components/icons/JavaCupIcon'
// EN: Modal displaying application info and licenses.
// JA: アプリケーション情報およびライセンスを表示するモーダル。
import AboutAppModal from '@/components/about/AboutAppModal'
import AppVersionBadge from '@/components/layout/AppVersionBadge'
import { useSystemUpdateCheck } from '@/hooks/useSystemUpdateCheck'
import { appInfo, resolveLocalizedText } from '@/lib/appInfo'

/**
 * EN: Sidebar navigation item definition with permission metadata.
 * JA: 権限メタデータを備えたサイドバーナビゲーション項目定義。
 */
interface NavItem {
  href: string
  labelKey: string
  icon: React.ComponentType<{ size?: number; className?: string }>
  adminOnly?: boolean
  /**
   * EN: Required permission key to view this navigation item.
   * JA: 本ナビゲーション項目の表示に必要な権限キー。
   */
  requiredPermission?: string
  showTaskBadge?: boolean
  showUpdateBadge?: boolean
}

// EN: Navigation menu items mapped to granular read permissions.
// JA: 機能単位の閲覧権限に紐づけられたナビゲーションメニュー項目。
const NAV_ITEMS: NavItem[] = [
  { href: '/dashboard',  labelKey: 'nav.dashboard',  icon: LayoutDashboard, requiredPermission: 'menu.dashboard.read' },
  { href: '/servers',    labelKey: 'nav.servers',     icon: Server, showTaskBadge: true, requiredPermission: 'menu.servers.read' },
  { href: '/analytics',  labelKey: 'nav.analytics',   icon: BarChart3, requiredPermission: 'menu.metrics.read' },
  { href: '/alerts',     labelKey: 'nav.alerts',      icon: BellRing, requiredPermission: 'menu.alerts.read' },
  { href: '/alerts/incidents', labelKey: 'nav.alert_incidents', icon: History, requiredPermission: 'menu.alerts.read' },
  { href: '/files',      labelKey: 'nav.files',       icon: FolderOpen, requiredPermission: 'menu.files.read' },
  { href: '/notifications', labelKey: 'nav.notifications', icon: Bell, requiredPermission: 'menu.notifications.read' },
  { href: '/security',   labelKey: 'nav.personal_security', icon: KeyRound },
]

// EN: Administrative navigation items filtered by granular permissions or admin privilege.
// JA: 管理者特権または個別権限によって表示制御される管理者ナビゲーション項目。
const ADMIN_NAV: NavItem[] = [
  { href: '/admin/users',     labelKey: 'nav.users',     icon: Users,       adminOnly: true, requiredPermission: 'user.read' },
  { href: '/admin/roles',     labelKey: 'nav.roles',     icon: ShieldCheck, adminOnly: true, requiredPermission: 'role.read' },
  { href: '/admin/groups',    labelKey: 'nav.groups',    icon: UserPlus,    adminOnly: true, requiredPermission: 'group.read' },
  { href: '/admin/delegation', labelKey: 'nav.delegation', icon: UserCog,   adminOnly: true, requiredPermission: 'delegation.read' },
  { href: '/admin/security',  labelKey: 'nav.security',  icon: KeyRound,    adminOnly: true, requiredPermission: 'user.read' },
  { href: '/admin/java',      labelKey: 'nav.java',      icon: JavaCupIcon, adminOnly: true, requiredPermission: 'menu.settings.read' },
  { href: '/admin/audit',     labelKey: 'nav.audit',     icon: FileText,    adminOnly: true, requiredPermission: 'menu.audit.read' },
  { href: '/admin/logs',      labelKey: 'nav.admin_logs', icon: FileText,   adminOnly: true },
  { href: '/admin/scheduler', labelKey: 'nav.scheduler', icon: Calendar,    adminOnly: true, requiredPermission: 'menu.scheduler.read' },
  { href: '/admin/settings',  labelKey: 'nav.settings',  icon: Settings,    adminOnly: true, requiredPermission: 'menu.settings.read' },
  { href: '/admin/update',    labelKey: 'nav.system_update', icon: ArrowUpCircle, adminOnly: true, showUpdateBadge: true },
]

function NavigationOverlay() {
  const { t } = useI18n()
  const pathname = usePathname()
  const [navigating, setNavigating] = useState(false)
  const prevPathRef = useRef(pathname)
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  useEffect(() => {
    if (prevPathRef.current !== pathname) {
      prevPathRef.current = pathname
      if (timerRef.current) clearTimeout(timerRef.current)
      setNavigating(false)
    }
  }, [pathname])

  useEffect(() => {
    const handleNavStart = () => {
      if (timerRef.current) clearTimeout(timerRef.current)
      setNavigating(true)
      timerRef.current = setTimeout(() => setNavigating(false), 3000)
    }
    window.addEventListener('navigation-start', handleNavStart)
    return () => window.removeEventListener('navigation-start', handleNavStart)
  }, [])

  return (
    <AnimatePresence>
      {navigating && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.15 }}
          className="fixed inset-0 z-[9999] flex items-center justify-center bg-white/60 dark:bg-gray-900/60 backdrop-blur-sm pointer-events-none"
        >
          <motion.div
            initial={{ scale: 0.8, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            exit={{ scale: 0.8, opacity: 0 }}
            className="flex flex-col items-center gap-3 p-6 rounded-3xl bg-white/90 dark:bg-dream-surface/90 shadow-puffy"
          >
            {/* EN: Shared visual spinner without embedded logo. JA: ロゴを含まない共通スピナー視覚要素。 */}
            <PuffySpinnerVisual sizeClass="w-12 h-12" />
            <p className="text-sm font-black text-gray-600 dark:text-gray-300">
              {t('common.loading')}
            </p>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  )
}

function TaskBadge({ count }: { count: number }) {
  if (count === 0) return null
  return (
    <motion.span
      key={count}
      initial={{ scale: 0.5, opacity: 0 }}
      animate={{ scale: 1, opacity: 1 }}
      exit={{ scale: 0.5, opacity: 0 }}
      transition={{ type: 'spring', damping: 15, stiffness: 400 }}
      className={[
        'flex-shrink-0 min-w-[18px] h-[18px] px-1',
        'rounded-full text-[10px] font-black leading-none',
        'flex items-center justify-center',
        'bg-gradient-to-br from-pastel-blue to-pastel-pink',
        'text-white shadow-btn',
        count > 0 ? 'animate-pulse' : '',
      ].join(' ')}
    >
      {count > 9 ? '9+' : count}
    </motion.span>
  )
}

/**
 * EN: Pure function determining whether a navigation item is active based on exact or longest prefix match.
 * JA: 完全一致または最長前方一致に基づいてナビゲーション項目がアクティブかを判定する純粋関数。
 */
export function isNavItemActive(itemHref: string, allHrefs: string[], pathname: string): boolean {
  if (pathname === itemHref) return true
  if (!pathname.startsWith(itemHref + '/')) return false

  const hasLongerMatch = allHrefs.some(other =>
    other !== itemHref &&
    (pathname === other || pathname.startsWith(other + '/')) &&
    other.length > itemHref.length
  )
  return !hasLongerMatch
}

function NavLink({
  item, pathname, allHrefs, onClick, label, taskCount = 0, hasUpdate = false, updateBadgeLabel = '',
}: {
  item: NavItem
  pathname: string
  allHrefs: string[]
  onClick?: () => void
  label: string
  taskCount?: number
  hasUpdate?: boolean
  updateBadgeLabel?: string
}) {
  const active = isNavItemActive(item.href, allHrefs, pathname)

  const handleClick = () => {
    if (!active) {
      window.dispatchEvent(new CustomEvent('navigation-start'))
    }
    onClick?.()
  }

  return (
    <Link
      href={item.href}
      onClick={handleClick}
      className={`flex items-center gap-3 px-4 py-2.5 rounded-2xl font-bold text-sm transition-all ${
        active
          ? 'bg-gradient-to-r from-pastel-blue to-pastel-pink text-gray-800 shadow-puffy'
          : 'text-gray-600 dark:text-gray-300 hover:bg-pastel-blue/20 dark:hover:bg-dream-surface'
      }`}
    >
      <item.icon size={18} className={active ? 'text-blue-700' : ''} />
      <span className="flex-1 min-w-0 truncate">{label}</span>
      <AnimatePresence>
        {item.showTaskBadge && taskCount > 0 && (
          <TaskBadge count={taskCount} />
        )}
        {item.showUpdateBadge && hasUpdate && (
          <motion.span
            initial={{ scale: 0.6, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            exit={{ scale: 0.6, opacity: 0 }}
            transition={{ type: 'spring', damping: 18, stiffness: 360 }}
            className="flex-shrink-0 inline-flex items-center gap-1 rounded-full border border-amber-300/80 dark:border-dream-neon-yellow/50 bg-pastel-yellow/90 dark:bg-dream-neon-yellow/20 px-2 py-0.5 text-[10px] font-black text-amber-800 dark:text-dream-neon-yellow shadow-sm"
          >
            <Sparkles size={10} className="flex-shrink-0" />
            <span>{updateBadgeLabel}</span>
          </motion.span>
        )}
      </AnimatePresence>
    </Link>
  )
}

export default function Sidebar() {
  const pathname = usePathname()
  const { user, logout, hasPermission } = useAuth()
  const { t, lang } = useI18n()
  const [open, setOpen] = useState(false)
  const sidebarRef = useRef<HTMLDivElement>(null)
  const [dark, setDark] = useState(false)
  const [mounted, setMounted] = useState(false)
  // EN: Subscribe to the shared notification store to avoid redundant polling.
  // JA: 重複ポーリングを防ぐため共有通知ストアを購読。
  const { runningCount: runningTaskCount } = useNotificationPoller()
  // EN: Open state of the about modal, accessible to all users.
  // JA: 全ユーザーが利用可能な「アプリについて」モーダルの開閉状態。
  const [aboutOpen, setAboutOpen] = useState(false)
  const { info: updateInfo } = useSystemUpdateCheck()
  const hasSystemUpdate = Boolean(user?.role === 'admin' && updateInfo?.has_update)

  useEffect(() => {
    setMounted(true)
    const saved = localStorage.getItem('theme')
    if (saved === 'dark' || (!saved && window.matchMedia('(prefers-color-scheme: dark)').matches)) {
      document.documentElement.classList.add('dark')
      setDark(true)
    } else if (saved === 'light') {
      document.documentElement.classList.remove('dark')
      setDark(false)
    }
    const handleThemeChange = (e: Event) => {
      const detail = (e as CustomEvent<{ dark: boolean }>).detail
      setDark(detail.dark)
    }
    window.addEventListener('theme-change', handleThemeChange)
    return () => window.removeEventListener('theme-change', handleThemeChange)
  }, [])

  const toggleDark = () => {
    const next = !dark
    setDark(next)
    document.documentElement.classList.toggle('dark', next)
    localStorage.setItem('theme', next ? 'dark' : 'light')
  }

  useEffect(() => { setOpen(false) }, [pathname])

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

  // EN: Admin section visibility check (admin role or any granted administrative permission).
  // JA: admin セクション表示判定（admin ロールまたはいずれかの管理権限を保持）。
  const isAdmin = user?.role === 'admin'
  const canSeeAdminSection = isAdmin
    || hasPermission('user.read')
    || hasPermission('role.read')
    || hasPermission('group.read')
    || hasPermission('delegation.read')
    || hasPermission('menu.audit.read')
    || hasPermission('menu.scheduler.read')
    || hasPermission('menu.settings.read')

  // 各 admin 項目を表示するかを permission に応じて判定
  const visibleAdminItems = ADMIN_NAV.filter(item => {
    if (isAdmin) return true
    if (!item.requiredPermission) return false
    return hasPermission(item.requiredPermission)
  })

  // EN: Filter navigation items based on granted read permissions.
  // JA: 保有する閲覧権限に基づいて通常メニューをフィルタリング。
  const visibleNavItems = NAV_ITEMS.filter(item => {
    if (isAdmin) return true
    if (!item.requiredPermission) return true
    return hasPermission(item.requiredPermission)
  })

  const allHrefs = [
    ...visibleNavItems.map(item => item.href),
    ...(canSeeAdminSection ? visibleAdminItems.map(item => item.href) : []),
  ]

  const renderSidebarContent = (onClose?: () => void) => (
    <div className="flex flex-col h-full">
      <div className="px-4 py-5 border-b border-pastel-blue/20 dark:border-dream-border">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 flex-shrink-0">
            <img src={appInfo.logo} alt={t('common.logo_alt')} className="w-full h-full object-contain" />
          </div>
          <div>
            <h1 className="font-black text-gray-800 dark:text-white text-lg leading-none">{appInfo.name}</h1>
            <p className="text-xs text-gray-400 font-semibold mt-0.5">{resolveLocalizedText(appInfo.tagline, lang)}</p>
          </div>
          {onClose && (
            <button onClick={onClose} className="ml-auto p-1.5 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface">
              <X size={18} className="text-gray-500" />
            </button>
          )}
        </div>
      </div>

      <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
        {visibleNavItems.map(item => (
          <NavLink
            key={item.href}
            item={item}
            pathname={pathname}
            allHrefs={allHrefs}
            onClick={onClose}
            label={t(item.labelKey)}
            taskCount={runningTaskCount}
          />
        ))}

        {canSeeAdminSection && visibleAdminItems.length > 0 && (
          <>
            <div className="pt-4 pb-2 px-4">
              <p className="text-xs font-black text-gray-400 uppercase tracking-wider">{t('nav.admin_section')}</p>
            </div>
            {visibleAdminItems.map(item => (
              <NavLink
                key={item.href}
                item={item}
                pathname={pathname}
                allHrefs={allHrefs}
                onClick={onClose}
                label={t(item.labelKey)}
                taskCount={0}
                hasUpdate={hasSystemUpdate}
                updateBadgeLabel={t('update.badge_available')}
              />
            ))}
          </>
        )}
      </nav>

      <div className="px-3 py-4 border-t border-pastel-blue/20 dark:border-dream-border space-y-2">
        {!mounted ? (
          <div className="w-full h-[42px] rounded-2xl" aria-hidden />
        ) : (
          <button
            onClick={toggleDark}
            className="w-full flex items-center gap-3 px-4 py-2.5 rounded-2xl font-bold text-sm text-gray-600 dark:text-gray-300 hover:bg-pastel-blue/20 dark:hover:bg-dream-surface transition-all"
          >
            {dark ? <Sun size={18} className="text-yellow-400" /> : <Moon size={18} className="text-blue-400" />}
            {dark ? t('nav.light_mode') : t('nav.dark_mode')}
          </button>
        )}
        {/* EN: Button triggering About modal without navigation. JA: ページ遷移を行わずに「アプリについて」モーダルを開くボタン。 */}
        <button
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
            <p className="text-xs text-gray-400 capitalize">{user?.role}</p>
          </div>
          <button
            onClick={logout}
            className="p-1.5 rounded-xl hover:bg-red-50 dark:hover:bg-red-900/30 text-gray-400 hover:text-red-400 transition-colors flex-shrink-0"
            title={t('nav.logout')}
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
              onClick={() => setOpen(true)}
              className="p-2.5 rounded-2xl bg-white/90 dark:bg-dream-surface/90 shadow-puffy backdrop-blur-md relative"
              aria-label={t('nav.dashboard')}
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
