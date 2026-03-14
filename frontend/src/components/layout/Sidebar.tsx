'use client'
import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { motion } from 'framer-motion'
import { useAuth } from '@/contexts/AuthContext'
import {
  LayoutDashboard, Server, HardDrive, Calendar, Users,
  ClipboardList, Settings, LogOut, ChevronRight, Activity,
  Globe
} from 'lucide-react'
import { cn } from '@/lib/utils'

const navItems = [
  { href: '/dashboard',       icon: LayoutDashboard, label: 'ダッシュボード' },
  { href: '/servers',          icon: Server,          label: 'サーバー管理' },
  { href: '/analytics',        icon: Activity,        label: 'アナリティクス' },
  { href: '/admin/scheduler',  icon: Calendar,        label: 'スケジューラ',   adminOnly: true },
  { href: '/admin/users',      icon: Users,           label: 'ユーザー管理',   adminOnly: true },
  { href: '/admin/audit',      icon: ClipboardList,   label: '監査ログ',       adminOnly: true },
  { href: '/admin/settings',   icon: Settings,        label: '全体設定',       adminOnly: true },
]

export default function Sidebar() {
  const pathname = usePathname()
  const { user, logout } = useAuth()

  return (
    <aside className="fixed left-0 top-0 h-full w-64 z-40">
      <div className="h-full card-puffy m-3 rounded-3xl flex flex-col overflow-hidden">
        {/* Brand */}
        <div className="p-6 pb-4">
          <Link href="/dashboard" className="flex items-center gap-3">
            <div className="w-12 h-12 bg-gradient-to-br from-pastel-blue to-pastel-pink rounded-2xl shadow-btn flex items-center justify-center text-2xl">
              🌿
            </div>
            <div>
              <h1 className="text-xl font-black text-gray-800 dark:text-white">Sector-Tail</h1>
              <p className="text-xs text-gray-400">Server Manager</p>
            </div>
          </Link>
        </div>

        {/* Nav */}
        <nav className="flex-1 px-3 py-2 space-y-1 overflow-y-auto">
          {navItems.map((item) => {
            if (item.adminOnly && user?.role !== 'admin') return null
            const active = pathname === item.href || pathname.startsWith(item.href + '/')
            return (
              <Link key={item.href} href={item.href}>
                <motion.div
                  whileHover={{ x: 3 }}
                  className={cn(
                    'flex items-center gap-3 px-4 py-3 rounded-2xl font-semibold transition-colors cursor-pointer',
                    active
                      ? 'bg-gradient-to-r from-pastel-blue to-pastel-pink text-gray-700 shadow-btn'
                      : 'text-gray-500 dark:text-gray-400 hover:bg-pastel-blue/20 dark:hover:bg-dream-surface'
                  )}
                >
                  <item.icon size={18} />
                  <span>{item.label}</span>
                  {active && <ChevronRight size={14} className="ml-auto" />}
                </motion.div>
              </Link>
            )
          })}
        </nav>

        {/* User info */}
        <div className="p-4 border-t border-pastel-blue/20 dark:border-dream-border">
          <div className="flex items-center gap-3 mb-3">
            <div className="w-9 h-9 bg-gradient-to-br from-pastel-pink to-pastel-purple rounded-xl flex items-center justify-center font-black text-white text-sm">
              {user?.display_name?.[0] || user?.username?.[0] || '?'}
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-sm font-bold text-gray-700 dark:text-white truncate">
                {user?.display_name || user?.username}
              </p>
              <p className="text-xs text-gray-400 capitalize">{user?.role}</p>
            </div>
          </div>
          <button
            onClick={logout}
            className="w-full flex items-center gap-2 px-3 py-2 rounded-xl text-sm font-semibold text-red-400 hover:bg-red-50 dark:hover:bg-red-900/20 transition-colors"
          >
            <LogOut size={15} />
            ログアウト
          </button>
        </div>
      </div>
    </aside>
  )
}
