'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Mobile tab bar holding the same main destinations as the desktop sidebar.
 * JA: PC のサイドバーと同じ主要な行き先を、画面下部に並べるスマホ用タブバー。
 */
import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { useNotificationPoller } from '@/components/NotificationCenter'
import { findActivePrimary, visiblePrimaryNav } from '@/components/layout/navConfig'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { useSystemUpdateCheck } from '@/hooks/useSystemUpdateCheck'
import { cn } from '@/lib/utils'

export default function BottomNav() {
  const pathname = usePathname()
  const { user, hasPermission } = useAuth()
  const { t } = useI18n()
  const { runningCount, unreadCount } = useNotificationPoller()
  const { info: updateInfo } = useSystemUpdateCheck()
  const isAdmin = user?.role === 'admin'
  const active = findActivePrimary(pathname)
  const noticeCount = runningCount || unreadCount

  return (
    <nav
      aria-label={t('nav.main')}
      className="fixed inset-x-0 bottom-0 z-40 flex border-t border-pastel-blue/30 bg-white/95 pb-[env(safe-area-inset-bottom)] backdrop-blur-md dark:border-dream-border dark:bg-dream-surface lg:hidden"
    >
      {visiblePrimaryNav(isAdmin, hasPermission).map((item) => {
        const Icon = item.icon
        const current = item.key === active
        const dot = item.key === 'settings' && isAdmin && updateInfo?.has_update
        return (
          <Link
            key={item.key}
            href={item.href}
            aria-current={current ? 'page' : undefined}
            onClick={() => pathname !== item.href && window.dispatchEvent(new CustomEvent('navigation-start'))}
            className={cn(
              'flex min-w-0 flex-1 flex-col items-center gap-0.5 pb-1.5 pt-2 text-xs font-bold transition-colors',
              current ? 'text-gray-900 dark:text-white' : 'text-gray-500 dark:text-gray-300',
            )}
          >
            <span className={cn('relative flex h-8 w-14 items-center justify-center rounded-full transition-colors', current && 'bg-gradient-to-r from-pastel-blue to-pastel-pink text-ink')}>
              <Icon size={21} />
              {item.key === 'notices' && noticeCount > 0 && (
                <span className="absolute -top-1 right-1 min-w-5 rounded-full bg-pastel-pink px-1 text-center text-xs font-extrabold leading-5 text-ink ring-2 ring-white dark:ring-dream-surface">
                  {noticeCount > 9 ? '9+' : noticeCount}
                </span>
              )}
              {dot && <span className="absolute right-3 top-0.5 h-2.5 w-2.5 rounded-full bg-amber-400 ring-2 ring-white dark:ring-dream-surface" />}
            </span>
            <span className="max-w-full truncate px-0.5">{t(item.shortLabelKey ?? item.labelKey)}</span>
          </Link>
        )
      })}
    </nav>
  )
}
