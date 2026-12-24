'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Desktop sidebar with the main destinations and a direct link to each server.
 * JA: 主要な行き先と、各サーバーへの直接リンクを並べる PC 用サイドバー。
 */
import { useState } from 'react'
import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { Boxes, Heart, Info, LogOut } from 'lucide-react'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { useNotificationPoller } from '@/components/NotificationCenter'
import AboutAppModal from '@/components/about/AboutAppModal'
import AppVersionBadge from '@/components/layout/AppVersionBadge'
import { findActivePrimary, serverHref, visiblePrimaryNav, type PrimaryNavItem } from '@/components/layout/navConfig'
import { StatusDot } from '@/components/ui/StatusPill'
import { useServerList } from '@/hooks/useServerList'
import { useSystemUpdateCheck } from '@/hooks/useSystemUpdateCheck'
import { appInfo } from '@/lib/appInfo'
import { toServerUnits } from '@/lib/serverGroups'
import { cn } from '@/lib/utils'
import type { MinecraftServer } from '@/types'

const MAX_SERVER_LINKS = 8

const signalNavigation = () => window.dispatchEvent(new CustomEvent('navigation-start'))

function ServerLinks({ pathname }: { pathname: string }) {
  const { t } = useI18n()
  const { servers } = useServerList()
  if (servers.length === 0) return null
  const units = toServerUnits(toServerUnits(servers).flatMap((unit) => unit.servers).slice(0, MAX_SERVER_LINKS))
  const link = (server: MinecraftServer) => {
    const href = serverHref(server.id)
    const current = pathname === href || pathname.startsWith(`${href}/`)
    return (
      <li key={server.id}>
        <Link
          href={href}
          aria-current={current ? 'true' : undefined}
          onClick={() => !current && signalNavigation()}
          className={cn(
            'flex items-center gap-2.5 rounded-xl px-2.5 py-2 text-sm transition-colors',
            current
              ? 'bg-pastel-blue/30 font-extrabold text-gray-900 dark:bg-dream-border/60 dark:text-white'
              : 'font-medium text-gray-600 hover:bg-pastel-blue/15 dark:text-gray-300 dark:hover:bg-dream-border/40',
          )}
        >
          <StatusDot status={server.status} className="h-2 w-2" />
          <span className="min-w-0 truncate">{server.display_name || server.name}</span>
          <span className="sr-only">{t(`server.status.${server.status}`)}</span>
        </Link>
      </li>
    )
  }
  return (
    <ul aria-label={t('nav.server_links')} className="ml-5 space-y-0.5 border-l-2 border-pastel-blue/30 pl-2 dark:border-dream-border">
      {units.map((unit) => (unit.group ? (
        <li key={unit.key} className="space-y-0.5 pt-1">
          <Link
            href={`/server-groups/${unit.group.id}`}
            aria-current={pathname.startsWith(`/server-groups/${unit.group.id}`) ? 'true' : undefined}
            onClick={() => signalNavigation()}
            className="flex items-center gap-1.5 rounded-xl px-2.5 py-1 text-xs font-bold text-gray-600 hover:bg-pastel-blue/15 dark:text-gray-300 dark:hover:bg-dream-border/40"
          >
            <Boxes size={13} aria-hidden="true" className="shrink-0" />
            <span className="min-w-0 truncate">{unit.group.name}</span>
          </Link>
          <ul aria-label={unit.group.name} className="space-y-0.5 pl-2">{unit.servers.map(link)}</ul>
        </li>
      ) : link(unit.servers[0])))}
    </ul>
  )
}

export default function Sidebar() {
  const pathname = usePathname()
  const { user, logout, hasPermission } = useAuth()
  const { t } = useI18n()
  const { runningCount, unreadCount } = useNotificationPoller()
  const { info: updateInfo } = useSystemUpdateCheck()
  const [aboutOpen, setAboutOpen] = useState(false)
  const isAdmin = user?.role === 'admin'
  const active = findActivePrimary(pathname)
  const name = user?.display_name || user?.username || ''

  const badgeFor = (item: PrimaryNavItem): string => {
    if (item.key === 'notices') {
      const count = runningCount || unreadCount
      return count > 9 ? '9+' : count > 0 ? String(count) : ''
    }
    return item.key === 'settings' && isAdmin && updateInfo?.has_update ? t('update.badge_available') : ''
  }

  return (
    <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col border-r border-pastel-blue/25 bg-white/80 backdrop-blur-md dark:border-dream-border dark:bg-dream-surface lg:flex">
      <Link href="/dashboard" className="mx-3 mt-4 flex items-center gap-3 rounded-2xl px-3 py-2">
        <img src={appInfo.logo} alt="" className="h-10 w-10 object-contain" />
        <span className="text-xl font-extrabold text-gray-800 dark:text-white">{appInfo.name}</span>
      </Link>

      <nav aria-label={t('nav.main')} className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
        {visiblePrimaryNav(isAdmin, hasPermission).map((item) => {
          const Icon = item.icon
          const current = item.key === active
          const badge = badgeFor(item)
          return (
            <div key={item.key} className="space-y-1">
              <Link
                href={item.href}
                aria-current={current ? 'page' : undefined}
                onClick={() => pathname !== item.href && signalNavigation()}
                className={cn(
                  'flex min-h-12 items-center gap-3 rounded-2xl px-4 text-base font-bold transition-colors',
                  current
                    ? 'bg-gradient-to-r from-pastel-blue to-pastel-pink text-ink shadow-puffy'
                    : 'text-gray-700 hover:bg-pastel-blue/20 dark:text-gray-200 dark:hover:bg-dream-border/40',
                )}
              >
                <Icon size={20} className="shrink-0" />
                <span className="min-w-0 flex-1 truncate">{t(item.labelKey)}</span>
                {badge && <span className="shrink-0 rounded-full bg-pastel-pink px-2 text-xs font-extrabold leading-5 text-ink">{badge}</span>}
              </Link>
              {item.key === 'servers' && <ServerLinks pathname={pathname} />}
            </div>
          )
        })}
      </nav>

      <div className="space-y-2 border-t border-pastel-blue/25 px-3 py-3 dark:border-dream-border">
        <div className="flex items-center gap-1 text-xs font-bold text-gray-600 dark:text-gray-300">
          <Link href="/support" className="flex min-h-9 flex-1 items-center justify-center gap-1.5 rounded-xl hover:bg-pastel-pink/20 dark:hover:bg-dream-border/40">
            <Heart size={14} className="text-pink-500 dark:text-dream-neon-pink" aria-hidden="true" />
            {t('nav.support')}
          </Link>
          <button type="button" onClick={() => setAboutOpen(true)} className="flex min-h-9 flex-1 items-center justify-center gap-1.5 rounded-xl hover:bg-pastel-blue/20 dark:hover:bg-dream-border/40">
            <Info size={14} aria-hidden="true" />
            {t('nav.about')}
          </button>
        </div>
        <div className="flex items-center gap-1">
          <Link href="/settings" title={t('settings_hub.group_personal')} className="flex min-w-0 flex-1 items-center gap-3 rounded-2xl px-2 py-1.5 transition-colors hover:bg-pastel-blue/20 dark:hover:bg-dream-border/40">
            <span aria-hidden="true" className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-pastel-blue to-pastel-pink text-sm font-extrabold text-ink">
              {name.charAt(0) || '?'}
            </span>
            <span className="min-w-0">
              <span className="block truncate text-sm font-bold text-gray-800 dark:text-white">{name}</span>
              <span className="block text-xs text-gray-500 dark:text-gray-300">{isAdmin ? t('users.role_admin') : t('users.role_user')}</span>
            </span>
          </Link>
          <button
            type="button"
            onClick={() => void logout()}
            title={t('nav.logout')}
            aria-label={t('nav.logout')}
            className="flex min-h-11 min-w-11 shrink-0 items-center justify-center rounded-2xl text-gray-500 transition-colors hover:bg-red-50 hover:text-red-600 dark:text-gray-300 dark:hover:bg-red-900/30 dark:hover:text-red-300"
          >
            <LogOut size={18} aria-hidden="true" />
          </button>
        </div>
        <div className="flex justify-center">
          <AppVersionBadge variant="sidebar" />
        </div>
      </div>
      <AboutAppModal open={aboutOpen} onClose={() => setAboutOpen(false)} />
    </aside>
  )
}
