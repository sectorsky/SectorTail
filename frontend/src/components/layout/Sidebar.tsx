'use client'
import { useEffect, useState, useRef, useCallback } from 'react'
import { usePathname } from 'next/navigation'
import Link from 'next/link'
import { motion, AnimatePresence } from 'framer-motion'
import {
  LayoutDashboard, Server, BarChart3, Settings,
  Users, FileText, Calendar, Menu, X, LogOut,
  ArrowLeftRight, Package, Moon, Sun
} from 'lucide-react'
import { useAuth } from '@/contexts/AuthContext'

interface NavItem {
  href: string
  label: string
  icon: React.ComponentType<{ size?: number; className?: string }>
  adminOnly?: boolean
}

const NAV_ITEMS: NavItem[] = [
  { href: '/dashboard',  label: 'ダッシュボード', icon: LayoutDashboard },
  { href: '/servers',    label: 'サーバー管理',   icon: Server },
  { href: '/analytics',  label: '分析・メトリクス', icon: BarChart3 },
  { href: '/mods',       label: 'Mod/Plugin',     icon: Package },
  { href: '/transfer',   label: 'ファイル転送',   icon: ArrowLeftRight },
]

const ADMIN_NAV: NavItem[] = [
  { href: '/admin/users',     label: 'ユーザー管理', icon: Users,       adminOnly: true },
  { href: '/admin/audit',     label: '監査ログ',     icon: FileText,    adminOnly: true },
  { href: '/admin/scheduler', label: 'スケジューラ', icon: Calendar,    adminOnly: true },
  { href: '/admin/settings',  label: '全体設定',     icon: Settings,    adminOnly: true },
]

function NavLink({
  item,
  pathname,
  onClick,
}: {
  item: NavItem
  pathname: string
  onClick?: () => void
}) {
  const active = pathname === item.href || pathname.startsWith(item.href + '/')
  return (
    <Link
      href={item.href}
      onClick={onClick}
      className={`flex items-center gap-3 px-4 py-2.5 rounded-2xl font-bold text-sm transition-all ${
        active
          ? 'bg-gradient-to-r from-pastel-blue to-pastel-pink text-gray-800 shadow-puffy'
          : 'text-gray-600 dark:text-gray-300 hover:bg-pastel-blue/20 dark:hover:bg-dream-surface'
      }`}
    >
      <item.icon size={18} className={active ? 'text-blue-700' : ''} />
      {item.label}
    </Link>
  )
}

export default function Sidebar() {
  const pathname = usePathname()
  const { user, logout } = useAuth()
  // Bug Fix: モバイルサイドバーの状態を外部クリックで閉じる
  const [open, setOpen] = useState(false)
  const sidebarRef = useRef<HTMLDivElement>(null)
  const [dark, setDark] = useState(false)

  // ダークモード初期化
  useEffect(() => {
    const saved = localStorage.getItem('theme')
    if (saved === 'dark' || (!saved && window.matchMedia('(prefers-color-scheme: dark)').matches)) {
      document.documentElement.classList.add('dark')
      setDark(true)
    }
  }, [])

  const toggleDark = () => {
    const next = !dark
    setDark(next)
    document.documentElement.classList.toggle('dark', next)
    localStorage.setItem('theme', next ? 'dark' : 'light')
  }

  // ページ遷移時にモバイルサイドバーを閉じる
  useEffect(() => { setOpen(false) }, [pathname])

  // Bug Fix: 外部クリックでモバイルサイドバーを閉じる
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

  const SidebarContent = ({ onClose }: { onClose?: () => void }) => (
    <div className="flex flex-col h-full">
      {/* ブランドヘッダー */}
      <div className="px-4 py-5 border-b border-pastel-blue/20 dark:border-dream-border">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-2xl bg-gradient-to-br from-pastel-blue to-pastel-pink flex items-center justify-center shadow-btn">
            <span className="text-xl">🚀</span>
          </div>
          <div>
            <h1 className="font-black text-gray-800 dark:text-white text-lg leading-none">Sector-Tail</h1>
            <p className="text-xs text-gray-400 font-semibold mt-0.5">MC Server Manager</p>
          </div>
          {onClose && (
            <button onClick={onClose} className="ml-auto p-1.5 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface">
              <X size={18} className="text-gray-500" />
            </button>
          )}
        </div>
      </div>

      {/* ナビゲーション */}
      <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
        {NAV_ITEMS.map(item => (
          <NavLink key={item.href} item={item} pathname={pathname} onClick={onClose} />
        ))}

        {user?.role === 'admin' && (
          <>
            <div className="pt-4 pb-2 px-4">
              <p className="text-xs font-black text-gray-400 uppercase tracking-wider">管理者</p>
            </div>
            {ADMIN_NAV.map(item => (
              <NavLink key={item.href} item={item} pathname={pathname} onClick={onClose} />
            ))}
          </>
        )}
      </nav>

      {/* フッター */}
      <div className="px-3 py-4 border-t border-pastel-blue/20 dark:border-dream-border space-y-2">
        {/* ダークモード切替 */}
        <button
          onClick={toggleDark}
          className="w-full flex items-center gap-3 px-4 py-2.5 rounded-2xl font-bold text-sm text-gray-600 dark:text-gray-300 hover:bg-pastel-blue/20 dark:hover:bg-dream-surface transition-all"
        >
          {dark ? <Sun size={18} className="text-yellow-400" /> : <Moon size={18} className="text-blue-400" />}
          {dark ? 'ライトモード' : 'ダークモード'}
        </button>
        {/* ユーザー情報 */}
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
            title="ログアウト"
          >
            <LogOut size={16} />
          </button>
        </div>
      </div>
    </div>
  )

  return (
    <>
      {/* ── デスクトップ固定サイドバー ─────────────────────────────── */}
      <aside className="hidden lg:flex w-64 flex-shrink-0 bg-white/80 dark:bg-dream-surface/80 backdrop-blur-md border-r border-pastel-blue/20 dark:border-dream-border h-screen sticky top-0 flex-col">
        <SidebarContent />
      </aside>

      {/* ── モバイル: ハンバーガーボタン ─────────────────────────────── */}
      <div className="lg:hidden fixed top-4 left-4 z-50">
        <button
          onClick={() => setOpen(true)}
          className="p-2.5 rounded-2xl bg-white/90 dark:bg-dream-surface/90 shadow-puffy backdrop-blur-md"
          aria-label="メニューを開く"
        >
          <Menu size={22} className="text-gray-700 dark:text-white" />
        </button>
      </div>

      {/* ── モバイル: ドロワーサイドバー ──────────────────────────────── */}
      <AnimatePresence>
        {open && (
          <>
            {/* オーバーレイ */}
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="fixed inset-0 bg-black/30 z-40 lg:hidden"
              onClick={() => setOpen(false)}
            />
            {/* ドロワー本体 */}
            <motion.div
              ref={sidebarRef}
              initial={{ x: -280 }}
              animate={{ x: 0 }}
              exit={{ x: -280 }}
              transition={{ type: 'spring', damping: 25, stiffness: 300 }}
              className="fixed top-0 left-0 h-full w-72 bg-white dark:bg-dream-surface shadow-2xl z-50 lg:hidden flex flex-col"
            >
              <SidebarContent onClose={() => setOpen(false)} />
            </motion.div>
          </>
        )}
      </AnimatePresence>
    </>
  )
}
