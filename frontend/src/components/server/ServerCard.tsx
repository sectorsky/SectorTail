'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: One server in the list: its state, who is playing, and the one action it needs. The rest is in the menu.
 * JA: 一覧に並べる 1 台のサーバー。状態と参加人数、いま必要な操作を 1 つだけ示し、ほかの操作はメニューにまとめる。
 */
import Link from 'next/link'
import { Ban, Copy, Download, FileCheck2, Settings, Terminal, Trash2, Users } from 'lucide-react'
import { PuffySpinnerVisual } from '@/components/LoadingSpinner'
import ServerIcon from '@/components/server/ServerIcon'
import ServerPowerControls, { ServerPowerDialogs, useServerPower } from '@/components/server/workspace/ServerPowerControls'
import type { ActionMenuItem } from '@/components/ui/ActionMenu'
import StatusPill from '@/components/ui/StatusPill'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import type { BgTask } from '@/hooks/useTaskPoller'
import { PERM } from '@/lib/permissions'
import { isProxyServerType } from '@/lib/serverTypes'
import { cn } from '@/lib/utils'
import type { MinecraftServer } from '@/types'

interface Props {
  server: MinecraftServer
  tasks?: BgTask[]
  selected?: boolean
  onToggleSelect?: () => void
  onTagClick?: (tag: string) => void
  onClone?: () => void
  onRefresh: () => void
  onDelete?: () => void
}

const NOTICE = 'flex flex-wrap items-center justify-between gap-2.5 rounded-2xl bg-amber-50 px-4 py-2.5 text-sm font-bold text-amber-800 dark:bg-amber-900/20 dark:text-amber-200'
const NOTICE_BUTTON = 'btn-plain inline-flex min-h-10 items-center gap-1.5 px-3.5 text-sm'
const PHASES: Record<string, string> = { install: 'tasks.phase_installing', import: 'tasks.phase_extracting', download: 'tasks.phase_downloading' }

export default function ServerCard({ server, tasks = [], selected = false, onToggleSelect, onTagClick, onClone, onRefresh, onDelete }: Props) {
  const { t } = useI18n()
  const { hasPermission, hasServerPermission } = useAuth()
  const power = useServerPower(server, onRefresh, tasks)
  const { actions, setupTask } = power
  const can = (permission: string) => hasServerPermission(permission, server.id)
  const canSetUp = can(PERM.SERVER_UPDATE) || hasPermission(PERM.SERVER_CREATE)
  const name = server.display_name || server.name
  const href = `/servers/${server.id}`
  const lost = server.status === 'lost'
  const cancellable = setupTask && setupTask.type !== 'import' && canSetUp
  const cancelling = setupTask?.status === 'cancelling' || actions.actionLoading === 'cancel_download'
  const tags = server.tags || []
  const players = server.online_players ?? null

  const extraItems: ActionMenuItem[] = [
    { key: 'console', label: t('server_tabs.console'), icon: Terminal, href: `${href}/console`, hidden: !can(PERM.CONSOLE_READ) },
    { key: 'settings', label: t('server_tabs.settings'), icon: Settings, href: `${href}/settings`, hidden: !can(PERM.SERVER_SETTINGS_READ) },
    { key: 'clone', label: t('servers.clone_btn'), icon: Copy, onSelect: () => onClone?.(), hidden: !onClone || lost || !hasPermission(PERM.SERVER_CREATE) },
    { key: 'delete', label: t('servers.delete_modal_title'), icon: Trash2, danger: true, onSelect: () => onDelete?.(), hidden: !onDelete || !can(PERM.SERVER_DELETE) },
  ]

  return (
    <article className={cn('card-puffy flex h-full flex-col gap-4 p-5', selected && 'ring-3 ring-blue-400 dark:ring-dream-neon-blue')}>
      <div className="flex items-start gap-3.5">
        {onToggleSelect && (
          <input
            type="checkbox"
            checked={selected}
            onChange={onToggleSelect}
            aria-label={t('servers.select_server', { name })}
            className="mt-4 h-5 w-5 shrink-0 cursor-pointer"
          />
        )}
        <Link href={href} className="group flex min-w-0 flex-1 items-start gap-3.5 rounded-2xl">
          <ServerIcon server={server} size={56} className="shrink-0 rounded-2xl" />
          <span className="min-w-0 flex-1 space-y-1.5">
            <span className="block break-words text-lg font-black leading-snug text-gray-800 group-hover:underline dark:text-white">{name}</span>
            <span className="flex flex-wrap items-center gap-x-3 gap-y-1">
              <StatusPill status={server.status} />
              {server.status === 'running' && players !== null && (
                <span className="inline-flex items-center gap-1.5 text-sm font-bold text-gray-700 dark:text-gray-200">
                  <Users size={16} aria-hidden="true" /> {t('servers.card_players', { count: players })}
                </span>
              )}
            </span>
            <span className="block text-sm text-gray-600 dark:text-gray-300">
              {[t(`server.type.${server.server_type}`), server.server_type === 'bedrock' ? server.bedrock_version : server.mc_version].filter(Boolean).join(' ')}
              {t('ui.list_separator')}
              {t('servers.card_port', { port: server.port })}
            </span>
          </span>
        </Link>
      </div>

      {lost && <p className={NOTICE}>{t('servers.ghost_warning')}</p>}
      {!server.eula_accepted && !lost && !isProxyServerType(server.server_type) && (
        <div className={NOTICE}>
          <span>{t('servers.card_eula')}</span>
          {can(PERM.SERVER_UPDATE) && (
            <button type="button" onClick={() => actions.setConfirmEula(true)} className={NOTICE_BUTTON}>
              <FileCheck2 size={16} aria-hidden="true" /> {t('servers.accept_eula_quick')}
            </button>
          )}
        </div>
      )}
      {!server.jar_ready && server.status === 'stopped' && !setupTask && (
        <div className={NOTICE}>
          <span>{t('servers.card_files_missing')}</span>
          {canSetUp && (
            <button type="button" disabled={actions.actionLoading !== null} onClick={() => void actions.executeRetryDownload()} className={NOTICE_BUTTON}>
              <Download size={16} aria-hidden="true" /> {t('servers.retry_download')}
            </button>
          )}
        </div>
      )}
      {setupTask && (
        <div role="status" className="flex flex-wrap items-center justify-between gap-2.5 rounded-2xl bg-pastel-blue/20 px-4 py-2.5 text-sm font-bold text-gray-700 dark:bg-dream-bg/60 dark:text-gray-100">
          <span className="inline-flex items-center gap-2"><PuffySpinnerVisual sizeClass="w-4 h-4" /> {t(PHASES[setupTask.type])}</span>
          {cancellable && (
            <button type="button" disabled={cancelling} onClick={() => void actions.executeCancelDownload()} className={NOTICE_BUTTON}>
              <Ban size={16} aria-hidden="true" /> {t(cancelling ? 'servers.cancelling_download' : 'servers.cancel_download')}
            </button>
          )}
        </div>
      )}

      <div className="mt-auto flex flex-wrap items-center justify-between gap-3">
        <div className="flex min-w-0 flex-wrap gap-1.5">
          {tags.slice(0, 3).map((tag) => (
            <button key={tag} type="button" onClick={() => onTagClick?.(tag)} className="min-h-8 rounded-full border border-pastel-blue/50 bg-pastel-blue/15 px-3 text-sm font-bold text-gray-700 hover:bg-pastel-blue/35 dark:border-dream-border dark:bg-dream-bg/70 dark:text-gray-200">
              #{tag}
            </button>
          ))}
          {tags.length > 3 && <span className="self-center text-sm font-bold text-gray-500 dark:text-gray-300">+{tags.length - 3}</span>}
        </div>
        <ServerPowerControls power={power} extraItems={extraItems} />
      </div>
      <ServerPowerDialogs power={power} />
    </article>
  )
}
