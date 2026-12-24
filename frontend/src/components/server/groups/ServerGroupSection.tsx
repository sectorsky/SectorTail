'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Frame around the cards of one server group: its name, how it is doing as a whole, and what can be done with it.
 * JA: サーバーグループのカードを囲む枠。名前、全体の状態、グループに対する操作を示す。
 */
import type { ReactNode } from 'react'
import { Boxes, Pencil, Ungroup } from 'lucide-react'
import ActionMenu from '@/components/ui/ActionMenu'
import { useI18n } from '@/contexts/I18nContext'
import type { ServerGroup } from '@/lib/api/serverGroups'
import type { MinecraftServer } from '@/types'

interface ServerGroupSectionProps {
  name: string
  servers: MinecraftServer[]
  /** EN: Undefined until loaded. JA: 読み込むまでは undefined。 */
  group: ServerGroup | undefined
  onEdit: () => void
  onUngroup: () => void
  children: ReactNode
}

export default function ServerGroupSection({ name, servers, group, onEdit, onUngroup, children }: ServerGroupSectionProps) {
  const { t } = useI18n()
  const running = servers.filter((server) => server.status === 'running')
  const players = running.reduce((sum, server) => sum + (server.online_players ?? 0), 0)
  const summary = [
    t('server_groups.running', { running: running.length, total: servers.length }),
    players > 0 && t('servers.card_players', { count: players }),
    group?.has_hidden_servers && t('server_groups.has_hidden'),
  ].filter(Boolean).join(t('ui.list_separator'))

  return (
    <section aria-label={name} className="col-span-full space-y-4 rounded-4xl surface-inset p-3 sm:p-4">
      <header className="flex flex-wrap items-center gap-3 px-1.5 pt-1">
        <Boxes size={22} aria-hidden="true" className="shrink-0 text-blue-600 dark:text-dream-neon-blue" />
        <div className="min-w-0 flex-1 basis-48">
          <h2 className="break-words text-lg font-extrabold leading-snug text-gray-800 dark:text-white">{name}</h2>
          <p className="text-sm text-gray-600 dark:text-gray-300">{summary}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <ActionMenu
            label={t('server_groups.menu', { name })}
            items={[
              { key: 'edit', label: t('server_groups.edit'), icon: Pencil, onSelect: onEdit, hidden: !group?.can_edit },
              { key: 'ungroup', label: t('server_groups.ungroup'), icon: Ungroup, onSelect: onUngroup, hidden: !group?.can_edit },
            ]}
          />
        </div>
      </header>
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 2xl:grid-cols-3">{children}</div>
    </section>
  )
}
