'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Frame around the cards of one server group: its name, how it is doing as a whole, one button for all of its
 *     servers, and the progress of the latest operation.
 * JA: サーバーグループのカードを囲む枠。名前、全体の状態、全サーバーをまとめて動かすボタン、最新の操作の進み具合を示す。
 */
import { useState, type ReactNode } from 'react'
import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { Boxes, Pencil, Ungroup, Workflow } from 'lucide-react'
import ServerGroupPower from '@/components/server/groups/ServerGroupPower'
import ServerGroupProgress from '@/components/server/groups/ServerGroupProgress'
import { useI18n } from '@/contexts/I18nContext'
import type { ServerGroup } from '@/lib/api/serverGroups'
import { isProxyServerType } from '@/lib/serverTypes'
import type { MinecraftServer } from '@/types'

interface ServerGroupSectionProps {
  name: string
  servers: MinecraftServer[]
  /** EN: Undefined until loaded. JA: 読み込むまでは undefined。 */
  group: ServerGroup | undefined
  onChanged: () => void
  onEdit: () => void
  onUngroup: () => void
  children: ReactNode
}

const CLOSED_KEY = 'sector-tail-closed-group-run:'

export default function ServerGroupSection({ name, servers, group, onChanged, onEdit, onUngroup, children }: ServerGroupSectionProps) {
  const { t } = useI18n()
  const running = servers.filter((server) => server.status === 'running')
  // EN: People behind a proxy are already counted on the server they play on.
  // JA: プロキシを通る人は、遊んでいるサーバー側ですでに数えている。
  const games = servers.some((server) => !isProxyServerType(server.server_type))
  const players = running.filter((server) => !games || !isProxyServerType(server.server_type)).reduce((sum, server) => sum + (server.online_players ?? 0), 0)
  const [closed, setClosed] = useState<string | null>(null)
  const pathname = usePathname()
  const href = `/server-groups/${group?.id}`
  const run = group?.run ?? null
  const working = run?.status === 'running'
  // EN: A result stays until it is closed or the next operation begins, and nothing is said about a success.
  // JA: 結果は、閉じるか次の操作を始めるまで表示する。成功したときは表示しない。
  const unseen = group && run && run.status !== 'success' && run.id !== (closed ?? window.localStorage.getItem(CLOSED_KEY + group.id)) ? run : null
  const close = () => {
    if (!group || !run) return
    window.localStorage.setItem(CLOSED_KEY + group.id, run.id)
    setClosed(run.id)
  }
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
          <h2 className="break-words text-lg font-extrabold leading-snug text-gray-800 dark:text-white">
            {group && pathname !== href ? <Link href={href} className="hover:underline">{name}</Link> : name}
          </h2>
          <p className="text-sm text-gray-600 dark:text-gray-300">{summary}</p>
        </div>
        {group && (
          <ServerGroupPower
            group={group}
            servers={servers}
            resuming={Boolean(unseen?.can_resume)}
            onChanged={onChanged}
            extraItems={[
              { key: 'automation', label: t('server_groups.automations'), icon: Workflow, href: `${href}/automation`, hidden: !group.automations || pathname === href },
              { key: 'edit', label: t('server_groups.edit'), icon: Pencil, onSelect: onEdit, hidden: !group.can_edit, disabled: working },
              { key: 'ungroup', label: t('server_groups.ungroup'), icon: Ungroup, onSelect: onUngroup, hidden: !group.can_edit, disabled: working },
            ]}
          />
        )}
      </header>
      {group && unseen && <ServerGroupProgress group={group} run={unseen} servers={servers} onChanged={onChanged} onClose={close} />}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 2xl:grid-cols-3">{children}</div>
    </section>
  )
}
