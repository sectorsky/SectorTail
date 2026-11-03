'use client'
/**
 * Sidebar
 *
 * [今回拡張: ロール管理基盤]
 *   - admin セクションに「ロール管理」ナビ項目を追加。
 *   - 表示条件を「user.role === 'admin' もしくは role.read permission を持つ」に緩和。
 *     これにより将来的に admin 以外のユーザーがロール閲覧権限を持てば管理画面へアクセスできる。
 *   - 既存 admin 特権を維持するため、admin ロールの表示挙動は従来通り。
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
  // [第4回追加: 監査 Phase2] アラート運用メニューのアイコン
  BellRing, History,
  // [今回追加: TSK-03] 「アプリについて」導線ボタンのアイコン
  Info,
  // システム更新メニュー用アイコン
  ArrowUpCircle, Sparkles,
} from 'lucide-react'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { useNotificationPoller } from '@/components/NotificationCenter'
// [TSK-01] ロゴなしローリングアニメーションの共通視覚要素（LoadingSpinner と統一）
import { PuffySpinnerVisual } from '@/components/LoadingSpinner'
// [TSK-02] Java 管理メニュー用オリジナル SVG アイコン（商標クリーンな蒸気付きカップ）
import { JavaCupIcon } from '@/components/icons/JavaCupIcon'
// [今回追加: TSK-02/TSK-03] 「アプリについて」共通モーダル (ログイン前後共通)
import AboutAppModal from '@/components/about/AboutAppModal'
import AppVersionBadge from '@/components/layout/AppVersionBadge'
import { useSystemUpdateCheck } from '@/hooks/useSystemUpdateCheck'
import { appInfo, resolveLocalizedText } from '@/lib/appInfo'

interface NavItem {
  href: string
  labelKey: string
  icon: React.ComponentType<{ size?: number; className?: string }>
  adminOnly?: boolean
  /** [今回追加] 表示に必要な permission key。未指定は admin 特権のみで表示。 */
  requiredPermission?: string
  showTaskBadge?: boolean
  showUpdateBadge?: boolean
}

// [今回改修] 各メニュー項目に menu.*.read permission を割り当て、
// 権限を持たない項目はサイドメニューに表示しない (表示制御)。
const NAV_ITEMS: NavItem[] = [
  { href: '/dashboard',  labelKey: 'nav.dashboard',  icon: LayoutDashboard, requiredPermission: 'menu.dashboard.read' },
  { href: '/servers',    labelKey: 'nav.servers',     icon: Server, showTaskBadge: true, requiredPermission: 'menu.servers.read' },
  { href: '/analytics',  labelKey: 'nav.analytics',   icon: BarChart3, requiredPermission: 'menu.metrics.read' },
  // [第4回追加: 監査 Phase2] アラート設定 / インシデント履歴
  { href: '/alerts',     labelKey: 'nav.alerts',      icon: BellRing, requiredPermission: 'menu.alerts.read' },
  { href: '/alerts/incidents', labelKey: 'nav.alert_incidents', icon: History, requiredPermission: 'menu.alerts.read' },
  // { href: '/mods',       labelKey: 'nav.mods',        icon: Package, requiredPermission: 'menu.mods.read' },
  { href: '/files',      labelKey: 'nav.files',       icon: FolderOpen, requiredPermission: 'menu.files.read' },
  // [今回改修] サイドメニューの「サーバー間転送」(/transfer) は削除。
  // 転送機能はファイルマネージャーの右クリック/一括操作メニューに統合された。
  { href: '/notifications', labelKey: 'nav.notifications', icon: Bell, requiredPermission: 'menu.notifications.read' },
]

const ADMIN_NAV: NavItem[] = [
  // ユーザー管理は user.read で表示可能
  { href: '/admin/users',     labelKey: 'nav.users',     icon: Users,       adminOnly: true, requiredPermission: 'user.read' },
  // [今回追加] ロール管理 — role.read で表示可能
  { href: '/admin/roles',     labelKey: 'nav.roles',     icon: ShieldCheck, adminOnly: true, requiredPermission: 'role.read' },
  // [今回追加] グループ管理 — group.read で表示可能
  { href: '/admin/groups',    labelKey: 'nav.groups',    icon: UserPlus,    adminOnly: true, requiredPermission: 'group.read' },
  // [今回追加] 委任管理 — delegation.read で表示可能
  { href: '/admin/delegation', labelKey: 'nav.delegation', icon: UserCog,   adminOnly: true, requiredPermission: 'delegation.read' },
  // [今回追加] セキュリティ設定 (MFA / セッション管理) — user.read で表示可能
  { href: '/admin/security',  labelKey: 'nav.security',  icon: KeyRound,    adminOnly: true, requiredPermission: 'user.read' },
  // [TSK-02] Java 管理アイコンを KeyRound からオリジナルの JavaCupIcon に差し替え。
  // 直上のセキュリティ設定 (KeyRound) との同一アイコン連続を解消し視認性を向上。
  { href: '/admin/java',      labelKey: 'nav.java',      icon: JavaCupIcon, adminOnly: true, requiredPermission: 'menu.settings.read' },
  // [今回改修] 監査 / スケジューラ / 設定も menu.*.read permission で表示制御する。
  { href: '/admin/audit',     labelKey: 'nav.audit',     icon: FileText,    adminOnly: true, requiredPermission: 'menu.audit.read' },
  { href: '/admin/scheduler', labelKey: 'nav.scheduler', icon: Calendar,    adminOnly: true, requiredPermission: 'menu.scheduler.read' },
  { href: '/admin/settings',  labelKey: 'nav.settings',  icon: Settings,    adminOnly: true, requiredPermission: 'menu.settings.read' },
  // システム更新・手動ZIP更新・ロールバック (Admin特権のみ)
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
            {/* [TSK-01] ロゴなしスピナーを LoadingSpinner 側の共通サブコンポーネントに統一 */}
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
 * ナビゲーション項目のアクティブ判定を行う純粋関数。
 *
 * - 完全一致 (pathname === itemHref) は常にアクティブ。
 * - 前方一致 (pathname.startsWith(itemHref + '/')) の場合、
 *   全ナビゲーション項目の中に、現在の pathname にマッチし、かつ itemHref より
 *   長い（深い階層の）パスを持つ項目が存在する場合はそちらを優先し、親項目はアクティブにしない。
 *   例: pathname が /alerts/incidents の場合、/alerts ではなく /alerts/incidents のみがアクティブになる。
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
  // [F-105] Sidebar 独自の通知ポーリング (3 秒周期) を廃止し、共有ストア
  // (lib/notificationStore) の結果を購読する。Header との 2 系統ポーリング
  // (= 不具合⑦の 307/401 ログ洪水の増幅要因) を解消する。
  const { runningCount: runningTaskCount } = useNotificationPoller()
  // [今回追加: TSK-03] 「アプリについて」モーダルの開閉状態。
  // 権限ゲートは一切付けず、全ユーザー・全ロールで常時利用可能とする。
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

  // [今回追加] admin セクション表示判定 — role admin か、いずれかの admin 系 permission を持つ場合。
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

  // [今回追加] 通常メニューも menu.*.read permission でフィルタする。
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
          {/* [改修③] サイドメニュー上部の 🚀 アイコンを icon-pwa.svg に変更 */}
          <div className="w-10 h-10 flex-shrink-0">
            {/* [TSK-03] alt のハードコード英語を廃止し i18n キー common.logo_alt を適用 */}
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
        {/* [今回追加: TSK-03] 「アプリについて」導線ボタン (権限不問・常時表示)。
            ページ遷移は行わず共通モーダルを開く。モバイルドロワーから開く場合は
            ドロワーを閉じてからモーダルを表示する (モーダルは z-[10000] で上位)。 */}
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
      {/* [今回追加: TSK-03] 「アプリについて」共通モーダル。
          fixed 配置のため既存レイアウトへの影響はない。 */}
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
