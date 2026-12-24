'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: The servers on the home screen: who is playing, whether they keep up, and one button to start or stop each.
 * JA: ホームに並べるサーバー。だれかが遊んでいるか、快適に動いているかと、起動・停止のボタンを 1 つずつ示す。
 */
import { useState } from 'react'
import Link from 'next/link'
import { AlertTriangle, Boxes, Play, RotateCcw, Server, Square, Terminal, Users, Wrench } from 'lucide-react'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import ActionMenu from '@/components/ui/ActionMenu'
import EmptyState from '@/components/ui/EmptyState'
import SectionCard from '@/components/ui/SectionCard'
import StatusPill from '@/components/ui/StatusPill'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { serverApi } from '@/lib/api'
import { formatMb, formatPercent, formatTps } from '@/lib/metricsFormat'
import { PERM } from '@/lib/permissions'
import { toServerUnits } from '@/lib/serverGroups'
import { LOAD_LEVEL_TEXT, serverLoadLevel } from '@/lib/serverLoad'
import type { DashboardLiveServerItem, DashboardWidgetWidth } from '@/types'

type PowerAction = 'start' | 'stop' | 'restart'

interface LiveServersWidgetProps {
  servers?: DashboardLiveServerItem[]
  busyServerIds: Record<string, boolean>
  widgetWidth?: DashboardWidgetWidth
  onPowerAction: (serverId: string, action: PowerAction) => void
}

const MAIN = 'inline-flex min-h-11 items-center gap-2 px-4 text-sm disabled:opacity-50'

export default function LiveServersWidget({ servers = [], busyServerIds, widgetWidth = 'full', onPowerAction }: LiveServersWidgetProps) {
  const { t } = useI18n()
  const { hasPermission } = useAuth()
  const [confirm, setConfirm] = useState<{ server: DashboardLiveServerItem; action: PowerAction } | null>(null)

  const request = async (server: DashboardLiveServerItem, action: PowerAction) => {
    const needsConfirmation = action === 'start'
      ? Boolean((await serverApi.status(server.id).catch(() => null))?.data?.backup_running)
      : (server.player_count ?? 0) >= 1
    if (needsConfirmation) setConfirm({ server, action })
    else onPowerAction(server.id, action)
  }

  if (servers.length === 0) {
    return (
      <EmptyState
        pose="wave"
        title={t('servers.no_servers')}
        description={t('servers.no_servers_hint')}
        actions={hasPermission(PERM.SERVER_CREATE) && (
          <>
            <Link href="/servers?openCreate=1" className="btn-puffy inline-flex min-h-12 items-center px-6 text-base">{t('servers.create_btn')}</Link>
            <Link href="/servers?openImport=1" className="btn-plain inline-flex min-h-12 items-center px-5 text-sm">{t('servers.import_existing')}</Link>
          </>
        )}
      />
    )
  }

  const actionLabel = confirm ? t(confirm.action === 'start' ? 'server_detail.start_during_backup_confirm' : `server.action.${confirm.action}`) : ''
  const row = (server: DashboardLiveServerItem) => {
    const busy = Boolean(busyServerIds[server.id])
    const running = server.status === 'running'
    const stopped = ['stopped', 'crashed'].includes(server.status) && !server.ghost
    const level = running ? serverLoadLevel(server.tps, server.mspt) : null
    const usage = running ? [
      server.tps != null && `TPS ${formatTps(server.tps)}`,
      server.mspt != null && `MSPT ${server.mspt.toFixed(1)}`,
      server.cpu_percent != null && `CPU ${formatPercent(server.cpu_percent)}`,
      server.memory_mb != null && `${t('dashboard.memory')} ${formatMb(server.memory_mb)}`,
    ].filter(Boolean).join(t('ui.list_separator')) : ''
    return (
      <li key={server.id} className="flex flex-wrap items-center gap-3 rounded-3xl surface-inset p-4">
        <div className="min-w-0 flex-1 basis-56 space-y-1.5">
          <Link href={`/servers/${server.id}`} className="block break-words text-base font-extrabold text-gray-800 hover:underline dark:text-white">{server.display_name || server.name}</Link>
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm font-bold">
            <StatusPill status={server.status} />
            {running && server.player_count != null && (
              <span className="inline-flex items-center gap-1.5 text-gray-700 dark:text-gray-200">
                <Users size={16} aria-hidden="true" /> {t('servers.card_players', { count: server.player_count })}
              </span>
            )}
            {level && <span className={LOAD_LEVEL_TEXT[level]}>{t(`load.${level}`)}</span>}
            {server.maintenance_mode && <span className="inline-flex items-center gap-1 text-amber-700 dark:text-amber-200"><Wrench size={15} aria-hidden="true" /> {t('dashboard.maintenance_badge')}</span>}
            {server.threshold_alerts.length > 0 && (
              <span className="inline-flex items-center gap-1 text-red-600 dark:text-red-300">
                <AlertTriangle size={15} aria-hidden="true" /> {t('dashboard.threshold_warn')} ({server.threshold_alerts.join('/')})
              </span>
            )}
          </div>
          {usage && <p className="text-xs font-medium text-gray-500 dark:text-gray-300">{usage}</p>}
        </div>
        <div className="flex shrink-0 items-center gap-2">
          {stopped && server.can_start && (
            <button type="button" disabled={busy} onClick={() => void request(server, 'start')} className={`btn-puffy btn-puffy-green ${MAIN}`}>
              <Play size={16} aria-hidden="true" /> {t('server.action.start')}
            </button>
          )}
          {running && !server.ghost && server.can_stop && (
            <button type="button" disabled={busy} onClick={() => void request(server, 'stop')} className={`btn-plain ${MAIN}`}>
              <Square size={15} aria-hidden="true" /> {t('server.action.stop')}
            </button>
          )}
          <ActionMenu
            items={[
              { key: 'restart', label: t('server.action.restart'), icon: RotateCcw, onSelect: () => void request(server, 'restart'), hidden: !running || server.ghost || !server.can_restart, disabled: busy },
              { key: 'console', label: t('server_tabs.console'), icon: Terminal, href: `/servers/${server.id}/console`, hidden: server.ghost || !server.can_console },
              { key: 'open', label: t('servers.create.open_server'), icon: Server, href: `/servers/${server.id}` },
            ]}
          />
        </div>
      </li>
    )
  }
  const columns = widgetWidth === 'full' ? 'grid gap-3 xl:grid-cols-2' : 'grid gap-3'

  return (
    <SectionCard
      title={t('dashboard.widget_live_servers')}
      icon={Server}
      actions={<Link href="/servers" className="btn-plain inline-flex min-h-11 items-center px-4 text-sm">{t('dashboard.manage_servers')}</Link>}
    >
      <ul className={columns}>
        {toServerUnits(servers).map((unit) => (unit.group ? (
          <li key={unit.key} className="col-span-full space-y-3 rounded-3xl border border-line p-3">
            <p className="flex items-center gap-2 px-1.5 text-sm font-bold text-gray-700 dark:text-gray-100">
              <Boxes size={18} aria-hidden="true" className="shrink-0 text-blue-600 dark:text-dream-neon-blue" />
              <Link href={`/server-groups/${unit.group.id}`} className="min-w-0 break-words hover:underline">{unit.group.name}</Link>
            </p>
            <ul aria-label={unit.group.name} className={columns}>{unit.servers.map(row)}</ul>
          </li>
        ) : row(unit.servers[0])))}
      </ul>

      <ConfirmActionModal
        open={Boolean(confirm)}
        tone="warning"
        title={confirm?.action === 'start' ? t('server_detail.start_during_backup_title') : actionLabel}
        description={!confirm ? '' : confirm.action === 'start' ? t('server_detail.start_during_backup_desc') : t('server_detail.players_online_power_confirm', {
          name: confirm.server.display_name || confirm.server.name,
          count: confirm.server.player_count ?? 1,
          action: actionLabel,
        })}
        confirmLabel={actionLabel}
        loading={Boolean(confirm && busyServerIds[confirm.server.id])}
        onCancel={() => setConfirm(null)}
        onConfirm={() => {
          if (!confirm) return
          onPowerAction(confirm.server.id, confirm.action)
          setConfirm(null)
        }}
      />
    </SectionCard>
  )
}
