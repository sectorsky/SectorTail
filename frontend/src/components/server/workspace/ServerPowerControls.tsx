'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: The one action a server needs right now (start, stop, or wait), with every other action in a menu.
 * JA: サーバーにいま必要な操作（起動・停止・待機）を 1 つだけ表示し、ほかの操作はメニューにまとめる。
 */
import { BarChart3, Map as MapIcon, Play, RotateCcw, Square, Zap } from 'lucide-react'
import { PuffySpinnerVisual } from '@/components/LoadingSpinner'
import ServerCardModals from '@/components/server/ServerCardModals'
import { useServerCardActions } from '@/components/server/useServerCardActions'
import ActionMenu, { type ActionMenuItem } from '@/components/ui/ActionMenu'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import type { BgTask } from '@/hooks/useTaskPoller'
import { PERM } from '@/lib/permissions'
import { isProxyServerType } from '@/lib/serverTypes'
import { cn } from '@/lib/utils'
import type { MinecraftServer } from '@/types'

const SETUP_TASKS = ['download', 'install', 'import']

function safeMapUrl(raw: string | undefined): string | undefined {
  try {
    const url = new URL((raw || '').trim())
    return url.protocol === 'http:' || url.protocol === 'https:' ? url.href : undefined
  } catch {
    return undefined
  }
}

/**
 * EN: Explain why a stopped server cannot start yet, or return an empty string when it can.
 * JA: 停止中のサーバーをまだ起動できない理由を返す。起動できる場合は空文字を返す。
 */
function startBlockedReason(server: MinecraftServer, preparing: boolean, t: (key: string) => string): string {
  if (preparing) return t('server_detail.start_disabled_task')
  if (!isProxyServerType(server.server_type) && !server.eula_accepted) return t('server_detail.start_disabled_eula')
  return server.jar_ready ? '' : t('server_detail.start_disabled_jar')
}

/**
 * EN: Lifecycle state of one server. Held once per page and drawn wherever the layout has room for the buttons.
 * JA: 1 台のサーバーの電源操作の状態。画面ごとに 1 つだけ持ち、ボタンはレイアウト上の置き場所に応じて描画する。
 */
export function useServerPower(server: MinecraftServer, onRefresh: () => void, tasks: BgTask[]) {
  const actions = useServerCardActions(server, onRefresh)
  const setupTask = tasks.find((task) => task.server_id === server.id && ['running', 'cancelling'].includes(task.status) && SETUP_TASKS.includes(task.type))
  return { server, actions, setupTask, preparing: Boolean(setupTask) }
}

type ServerPower = ReturnType<typeof useServerPower>

interface ServerPowerControlsProps {
  power: ServerPower
  /** EN: More entries for the menu, such as clone and delete in the server list, or those of the open page. JA: 一覧の複製・削除や、開いている画面の操作など、メニューに加える項目。 */
  extraItems?: ActionMenuItem[]
}

export default function ServerPowerControls({ power, extraItems = [] }: ServerPowerControlsProps) {
  const { server, actions, preparing } = power
  const { t } = useI18n()
  const { hasPermission, hasServerPermission } = useAuth()
  const can = (permission: string) => hasServerPermission(permission, server.id)

  const busy = actions.actionLoading !== null
  const running = server.status === 'running'
  const stopped = server.status === 'stopped' || server.status === 'crashed'
  const moving = server.status === 'starting' || server.status === 'stopping'
  const blocked = stopped ? startBlockedReason(server, preparing, t) : ''

  const items: ActionMenuItem[] = [
    { key: 'restart', label: t('server.action.restart'), icon: RotateCcw, onSelect: () => void actions.requestStopOrRestart('restart'), hidden: !running || !can(PERM.LIFECYCLE_RESTART), disabled: busy },
    { key: 'map', label: t('server_detail.link_map'), icon: MapIcon, href: safeMapUrl(server.dynmap_url), external: true, hidden: !safeMapUrl(server.dynmap_url) },
    { key: 'analytics', label: t('server_tabs.open_analytics'), icon: BarChart3, href: `/analytics?server=${encodeURIComponent(server.id)}`, hidden: !hasPermission(PERM.MENU_METRICS_READ) },
    ...extraItems,
    { key: 'kill', label: t('server.action.force_kill'), icon: Zap, danger: true, onSelect: () => actions.setConfirmKill(true), hidden: !(running || moving) || !can(PERM.LIFECYCLE_FORCE_STOP), disabled: actions.actionLoading === 'force_kill' },
  ]

  const spinner = <PuffySpinnerVisual sizeClass="w-4 h-4" />
  const mainClass = 'inline-flex min-h-11 items-center justify-center gap-2 whitespace-nowrap px-5 py-2 text-sm'

  return (
    <div className="flex shrink-0 items-center gap-2">
      {stopped && can(PERM.LIFECYCLE_START) && (
        <button type="button" disabled={busy || Boolean(blocked)} title={blocked || undefined} onClick={() => void actions.requestStart()} className={cn('btn-puffy btn-puffy-green', mainClass)}>
          {actions.actionLoading === 'start' ? spinner : <Play size={16} aria-hidden="true" />}
          {t('server.action.start')}
        </button>
      )}
      {running && can(PERM.LIFECYCLE_STOP) && (
        <button type="button" disabled={busy} onClick={() => void actions.requestStopOrRestart('stop')} className={cn('btn-puffy btn-puffy-pink', mainClass)}>
          {busy ? spinner : <Square size={15} aria-hidden="true" />}
          {t('server.action.stop')}
        </button>
      )}
      {moving && (
        <span role="status" className="inline-flex min-h-11 items-center gap-2 px-2 text-sm font-bold text-gray-600 dark:text-gray-200">
          {spinner}
          {t(`server.status.${server.status}`)}
        </span>
      )}
      <ActionMenu items={items} />
    </div>
  )
}

export function ServerPowerDialogs({ power }: { power: ServerPower }) {
  const { server, actions } = power
  const { t } = useI18n()
  return (
    <ServerCardModals
      server={server}
      actionLoading={actions.actionLoading}
      confirmKill={actions.confirmKill}
      confirmEula={actions.confirmEula}
      confirmStart={actions.confirmStart}
      confirmPower={actions.confirmPower}
      t={t}
      onCancelKill={() => actions.setConfirmKill(false)}
      onConfirmKill={actions.executeForceKill}
      onCancelEula={() => actions.setConfirmEula(false)}
      onConfirmEula={actions.executeAcceptEula}
      onCancelStart={() => actions.setConfirmStart(false)}
      onConfirmStart={async () => {
        actions.setConfirmStart(false)
        await actions.runLifecycle('start')
      }}
      onCancelPower={() => actions.setConfirmPower(null)}
      onConfirmPower={async () => {
        const pending = actions.confirmPower
        actions.setConfirmPower(null)
        if (pending) await actions.runLifecycle(pending.action)
      }}
    />
  )
}
