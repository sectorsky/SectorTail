'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Sticky top bar. Pages show a title by default; an area such as a server can place its own identity, main
 *     action, and tabs here instead, so they stay in view while scrolling.
 * JA: 上部に固定するバー。通常は画面名を表示し、サーバー画面などでは、名前・主な操作・タブを代わりに置いて
 *     スクロール中も見えるようにする。
 */
import { useState, type ReactNode } from 'react'
import Link from 'next/link'
import { Bell, ChevronLeft, Search } from 'lucide-react'
import { NotificationCenter, useNotificationPoller } from '@/components/NotificationCenter'
import ThemeToggle from '@/components/ThemeToggle'
import { useI18n } from '@/contexts/I18nContext'
import { appInfo } from '@/lib/appInfo'
import { cn } from '@/lib/utils'

export interface HeaderBackLink {
  href: string
  label: string
}

interface HeaderProps {
  title?: string
  back?: HeaderBackLink
  /** EN: Replaces the title. JA: 画面名の代わりに表示する内容。 */
  leading?: ReactNode
  actions?: ReactNode
  /** EN: Second row, used for tabs. JA: タブなどを置く 2 段目。 */
  below?: ReactNode
  onOpenCommandPalette: () => void
}

export default function Header({ title, back, leading, actions, below, onOpenCommandPalette }: HeaderProps) {
  const { t } = useI18n()
  const [centerOpen, setCenterOpen] = useState(false)
  const { notifications, runningCount, unreadCount } = useNotificationPoller()
  const attentionCount = runningCount > 0 ? runningCount : unreadCount

  return (
    <>
      <header className="sticky top-0 z-30 border-b border-pastel-blue/25 bg-white/85 pt-[env(safe-area-inset-top)] backdrop-blur-md dark:border-dream-border dark:bg-dream-surface/85">
        <div className="flex h-14 items-center gap-2 px-3 sm:gap-3 sm:px-4 lg:h-16 lg:px-6">
          {back && (
            <Link
              href={back.href}
              aria-label={back.label}
              title={back.label}
              className="inline-flex min-h-11 shrink-0 items-center gap-0.5 rounded-2xl pl-1 pr-2 text-sm font-bold text-gray-600 transition-colors hover:bg-pastel-blue/20 dark:text-gray-200 dark:hover:bg-dream-border/40"
            >
              <ChevronLeft size={22} aria-hidden="true" />
              <span className="hidden sm:inline">{back.label}</span>
            </Link>
          )}
          <div className="min-w-0 flex-1">
            {leading ?? (
              <h1 className="truncate text-lg font-black text-gray-800 dark:text-white lg:text-xl">{title || appInfo.name}</h1>
            )}
          </div>
          {actions && <div className="hidden shrink-0 items-center gap-2 sm:flex">{actions}</div>}
          <button
            type="button"
            onClick={onOpenCommandPalette}
            aria-label={t('command_palette.trigger')}
            title={t('command_palette.trigger')}
            className={cn(
              'flex min-h-11 min-w-11 shrink-0 items-center justify-center gap-2 rounded-2xl text-sm font-bold text-gray-600 transition-colors hover:bg-pastel-blue/20 dark:text-gray-200 dark:hover:bg-dream-border/40',
              !leading && 'lg:min-w-52 lg:justify-between lg:border lg:border-pastel-blue/40 lg:bg-pastel-blue/10 lg:px-3.5 dark:lg:border-dream-border dark:lg:bg-dream-bg/40',
            )}
          >
            <span className="flex items-center gap-2">
              <Search size={19} aria-hidden="true" />
              {!leading && <span className="hidden lg:inline">{t('command_palette.trigger')}</span>}
            </span>
            {!leading && (
              <kbd className="hidden rounded-md border border-pastel-blue/30 bg-white/80 px-1.5 text-xs font-bold text-gray-500 dark:border-dream-border dark:bg-dream-bg dark:text-gray-300 lg:inline">
                Ctrl K
              </kbd>
            )}
          </button>
          <button
            type="button"
            onClick={() => setCenterOpen((open) => !open)}
            aria-label={attentionCount > 0 ? t('nav.notifications_with_count', { count: attentionCount }) : t('notifications.title')}
            title={t('notifications.title')}
            className="relative hidden min-h-11 min-w-11 shrink-0 items-center justify-center rounded-2xl text-gray-600 transition-colors hover:bg-pastel-blue/20 dark:text-gray-200 dark:hover:bg-dream-border/40 lg:flex"
          >
            <Bell size={20} className={runningCount > 0 ? 'animate-pulse' : undefined} aria-hidden="true" />
            {attentionCount > 0 && (
              <span className="absolute right-0.5 top-0.5 min-w-5 rounded-full bg-pastel-pink px-1 text-center text-xs font-black leading-5 text-ink">
                {attentionCount > 9 ? '9+' : attentionCount}
              </span>
            )}
          </button>
          <ThemeToggle />
        </div>
        {below && <div className="px-3 pb-2 sm:px-4 lg:px-6">{below}</div>}
      </header>
      <NotificationCenter open={centerOpen} onClose={() => setCenterOpen(false)} notifications={notifications} />
    </>
  )
}
