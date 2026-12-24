'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Frame shared by every page of one server. The name, state, main action, and tabs stay in place while moving
 *     between pages.
 * JA: 1 台のサーバーの全画面で共有する枠。画面を移動しても、名前・状態・主な操作・タブを同じ場所に保つ。
 */
import { useSyncExternalStore, type ReactNode } from 'react'
import { usePathname } from 'next/navigation'
import { Users } from 'lucide-react'
import LoadingSpinner from '@/components/LoadingSpinner'
import AppShell from '@/components/layout/AppShell'
import { findActiveServerTab, serverHref, visibleServerTabs } from '@/components/layout/navConfig'
import ServerIcon from '@/components/server/ServerIcon'
import { ServerPageActionsProvider } from '@/components/server/workspace/ServerPageActions'
import ServerPageNav from '@/components/server/workspace/ServerPageNav'
import ServerPowerControls, { ServerPowerDialogs, useServerPower } from '@/components/server/workspace/ServerPowerControls'
import type { ActionMenuItem } from '@/components/ui/ActionMenu'
import StatusPill, { StatusDot } from '@/components/ui/StatusPill'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { useServerWorkspace } from '@/hooks/useServerWorkspace'
import { useTaskPoller } from '@/hooks/useTaskPoller'
import { getServerIconRevision, subscribeServerList } from '@/lib/serverListStore'
import type { MinecraftServer, ServerStatusInfo } from '@/types'

interface ServerFrameProps {
  server: MinecraftServer
  live: ServerStatusInfo | null
  onRefresh: () => void
  /** EN: Entries that the open page adds to the menu. JA: 開いている画面がメニューに加える項目。 */
  pageActions: ActionMenuItem[]
  children: ReactNode
}

function ServerFrame({ server, live, onRefresh, pageActions, children }: ServerFrameProps) {
  const { t } = useI18n()
  const pathname = usePathname()
  const { hasPermission, hasServerPermission } = useAuth()
  const { tasks } = useTaskPoller()
  const power = useServerPower(server, onRefresh, tasks)
  const iconRevision = useSyncExternalStore(subscribeServerList, () => getServerIconRevision(server.id), () => 0)
  const name = server.display_name || server.name
  const tabs = visibleServerTabs(server.id, server.server_type, hasPermission, hasServerPermission)
  const online = live?.online_players
  const playerCount = online == null ? null : live?.max_players ? `${online} / ${live.max_players}` : String(online)
  const players = playerCount && (
    <span className="inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap text-sm font-bold text-gray-600 dark:text-gray-200">
      <Users size={16} aria-hidden="true" />
      {t('server_tabs.players_online', { count: playerCount })}
    </span>
  )

  return (
    <AppShell
      back={{ href: '/servers', label: t('nav.servers') }}
      offset="11rem"
      headerLeading={
        <div className="flex min-w-0 items-center gap-2.5">
          <ServerIcon server={server} size={36} refreshKey={iconRevision} className="shrink-0 rounded-xl" />
          <h1 className="min-w-0 truncate text-lg font-extrabold text-gray-800 dark:text-white lg:text-xl">{name}</h1>
          <StatusDot status={server.status} className="sm:hidden" />
          <StatusPill status={server.status} className="hidden sm:inline-flex" />
          <span className="hidden xl:inline-flex">{players}</span>
        </div>
      }
      headerActions={<ServerPowerControls power={power} extraItems={pageActions} />}
      tabs={
        <ServerPageNav
          label={t('server_tabs.label', { name })}
          active={findActiveServerTab(pathname, server.id)}
          items={tabs.map((tab) => ({ key: tab.key, href: serverHref(server.id, tab.suffix), label: t(tab.labelKey), compactLabel: tab.compactLabelKey && t(tab.compactLabelKey), icon: tab.icon }))}
        />
      }
    >
      {/* EN: Phones have no room for the controls in the top bar. JA: スマホでは上部バーに操作ボタンが入らないため、本文の先頭に置く。 */}
      <div className="mb-4 flex items-center justify-between gap-2 sm:hidden">
        <div className="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1">
          <StatusPill status={server.status} />
          {players}
        </div>
        <ServerPowerControls power={power} extraItems={pageActions} />
      </div>
      {children}
      <ServerPowerDialogs power={power} />
    </AppShell>
  )
}

export default function ServerWorkspaceLayout({ serverId, children }: { serverId: string; children: ReactNode }) {
  const { t } = useI18n()
  const { user } = useAuth()
  const { server, settled, live, refresh } = useServerWorkspace(serverId)
  if (!server) {
    // EN: Rendering the page before the frame is known would mount it twice and repeat all of its requests.
    // JA: 枠が決まる前に中身を表示すると、画面が 2 回作られ、すべての通信が繰り返される。
    const waiting = Boolean(user) && !settled
    return (
      <AppShell title="" back={{ href: '/servers', label: t('nav.servers') }}>
        {waiting ? <LoadingSpinner size="lg" className="py-24" /> : children}
      </AppShell>
    )
  }
  return (
    <ServerPageActionsProvider key={server.id}>
      {(pageActions) => (
        <ServerFrame server={server} live={live} onRefresh={refresh} pageActions={pageActions}>
          {children}
        </ServerFrame>
      )}
    </ServerPageActionsProvider>
  )
}
