'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Permission-filtered quick launcher widget linking directly to core management and monitoring routes.
 * JA: ユーザーの保有権限に応じて利用可能な管理画面・主要操作画面へ直行できるクイックアクセスウィジェット。
 */

import Link from 'next/link'
import {
  ArrowUpCircle,
  BarChart3,
  Bell,
  BellRing,
  Calendar,
  Coffee,
  FileText,
  FolderOpen,
  PlusCircle,
  Server,
  Sparkles,
  Upload,
  Users,
} from 'lucide-react'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'

interface ShortcutDef {
  href: string
  labelKey: string
  icon: React.ComponentType<{ size?: number; className?: string }>
  toneClass: string
  requiredPermission?: string
  adminOnly?: boolean
}

const SHORTCUTS: ShortcutDef[] = [
  {
    href: '/servers',
    labelKey: 'dashboard.qa_servers',
    icon: Server,
    toneClass: 'bg-pastel-blue/25 dark:bg-dream-bg/70 text-blue-600 dark:text-dream-neon-blue border-pastel-blue/40',
    requiredPermission: 'menu.servers.read',
  },
  {
    href: '/analytics',
    labelKey: 'dashboard.qa_analytics',
    icon: BarChart3,
    toneClass: 'bg-pastel-purple/25 dark:bg-dream-bg/70 text-purple-600 dark:text-dream-neon-purple border-pastel-purple/40',
    requiredPermission: 'menu.metrics.read',
  },
  {
    href: '/alerts',
    labelKey: 'dashboard.qa_alerts',
    icon: BellRing,
    toneClass: 'bg-pastel-pink/25 dark:bg-dream-bg/70 text-pink-600 dark:text-dream-neon-pink border-pastel-pink/40',
    requiredPermission: 'menu.alerts.read',
  },
  {
    href: '/files',
    labelKey: 'dashboard.qa_files',
    icon: FolderOpen,
    toneClass: 'bg-pastel-green/25 dark:bg-dream-bg/70 text-emerald-600 dark:text-dream-neon-green border-pastel-green/40',
    requiredPermission: 'menu.files.read',
  },
  {
    href: '/notifications',
    labelKey: 'dashboard.qa_notifications',
    icon: Bell,
    toneClass: 'bg-pastel-yellow/35 dark:bg-dream-bg/70 text-amber-700 dark:text-dream-neon-yellow border-amber-200',
    requiredPermission: 'menu.notifications.read',
  },
  {
    href: '/admin/automation',
    labelKey: 'dashboard.qa_automation',
    icon: Calendar,
    toneClass: 'bg-pastel-blue/20 dark:bg-dream-bg/70 text-blue-600 dark:text-dream-neon-blue border-pastel-blue/40',
    requiredPermission: 'menu.automation.read',
  },
  {
    href: '/admin/users',
    labelKey: 'dashboard.qa_users',
    icon: Users,
    toneClass: 'bg-pastel-purple/20 dark:bg-dream-bg/70 text-purple-600 dark:text-dream-neon-purple border-pastel-purple/40',
    requiredPermission: 'user.read',
  },
  {
    href: '/admin/logs',
    labelKey: 'dashboard.qa_logs',
    icon: FileText,
    toneClass: 'bg-pastel-pink/20 dark:bg-dream-bg/70 text-pink-600 dark:text-dream-neon-pink border-pastel-pink/40',
    adminOnly: true,
  },
  {
    href: '/servers?openCreate=1',
    labelKey: 'dashboard.qa_create_server',
    icon: PlusCircle,
    toneClass: 'bg-pastel-blue/25 dark:bg-dream-bg/70 text-blue-600 dark:text-dream-neon-blue border-pastel-blue/40',
    requiredPermission: 'server.create',
  },
  {
    href: '/servers?openImport=1',
    labelKey: 'dashboard.qa_import_server',
    icon: Upload,
    toneClass: 'bg-pastel-pink/25 dark:bg-dream-bg/70 text-pink-600 dark:text-dream-neon-pink border-pastel-pink/40',
    requiredPermission: 'server.create',
  },
  {
    href: '/admin/java',
    labelKey: 'dashboard.qa_java',
    icon: Coffee,
    toneClass: 'bg-pastel-yellow/35 dark:bg-dream-bg/70 text-amber-700 dark:text-dream-neon-yellow border-amber-200',
    requiredPermission: 'menu.settings.read',
  },
  {
    href: '/admin/update',
    labelKey: 'dashboard.qa_update',
    icon: ArrowUpCircle,
    toneClass: 'bg-pastel-green/20 dark:bg-dream-bg/70 text-emerald-600 dark:text-dream-neon-green border-pastel-green/40',
    adminOnly: true,
  },
]

/**
 * EN: Render permission-filtered quick navigation cards in a responsive grid.
 * JA: 保有権限に基づいてフィルタリングされた機能ショートカットタイルを描画する。
 */
export default function QuickActionsWidget() {
  const { t } = useI18n()
  const { user, hasPermission } = useAuth()
  const isAdmin = user?.role === 'admin'

  const visible = SHORTCUTS.filter((item) => {
    if (isAdmin) return true
    if (item.adminOnly) return false
    return !item.requiredPermission || hasPermission(item.requiredPermission)
  })

  return (
    <div className="card-puffy p-5 space-y-4">
      <div className="flex items-center gap-2">
        <Sparkles size={18} className="text-purple-500 dark:text-dream-neon-purple" />
        <h2 className="font-black text-base text-gray-800 dark:text-white">
          {t('dashboard.widget_quick_actions')}
        </h2>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-2.5">
        {visible.map((item) => {
          const Icon = item.icon
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`flex items-center gap-2.5 p-3 rounded-2xl border dark:border-dream-border hover:scale-[1.02] transition-transform shadow-xs ${item.toneClass}`}
            >
              <Icon size={17} className="shrink-0" />
              <span className="text-xs font-black text-gray-700 dark:text-gray-100 truncate">
                {t(item.labelKey)}
              </span>
            </Link>
          )
        })}
      </div>
    </div>
  )
}
