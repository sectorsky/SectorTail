'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Starts, stops, and restarts all servers of a group. One button does what the group needs next.
 * JA: グループの全サーバーを起動・停止・再起動する。いま必要な操作を 1 つのボタンで示す。
 */
import { useState } from 'react'
import { Play, RotateCcw, Square } from 'lucide-react'
import toast from 'react-hot-toast'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import ActionMenu, { type ActionMenuItem } from '@/components/ui/ActionMenu'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { serverGroupApi, type ServerGroup, type ServerGroupAction } from '@/lib/api/serverGroups'
import { PERM } from '@/lib/permissions'
import { extractErrorMessage } from '@/lib/utils'
import type { MinecraftServer } from '@/types'

interface ServerGroupPowerProps {
  group: ServerGroup
  /** EN: Members the user can see. JA: 利用者が見られるメンバー。 */
  servers: MinecraftServer[]
  extraItems: ActionMenuItem[]
  /** EN: The progress notice already offers to continue. JA: 進み具合の欄が、続きからの起動をすでに提示している。 */
  resuming?: boolean
  onChanged: () => void
}

const PERMISSION = { start: PERM.LIFECYCLE_START, stop: PERM.LIFECYCLE_STOP, restart: PERM.LIFECYCLE_RESTART } as const
const MAIN = 'inline-flex min-h-11 items-center gap-2 whitespace-nowrap px-5 text-sm'

export default function ServerGroupPower({ group, servers, extraItems, resuming = false, onChanged }: ServerGroupPowerProps) {
  const { t } = useI18n()
  const { hasServerPermission } = useAuth()
  const [asking, setAsking] = useState<ServerGroupAction | null>(null)
  const [sending, setSending] = useState(false)

  const working = group.run?.status === 'running'
  const allowed = (action: ServerGroupAction) => servers.filter((server) => hasServerPermission(PERMISSION[action], server.id))
  const up = (server: MinecraftServer) => server.status === 'running' || server.status === 'starting'
  const canStart = allowed('start').some((server) => !up(server))
  const canStop = allowed('stop').some(up)
  const canRestart = allowed('restart').some(up)
  const anyUp = servers.some(up)

  const run = async (action: ServerGroupAction) => {
    setSending(true)
    try {
      await serverGroupApi.operate(group.id, action)
    } catch (err) {
      toast.error(extractErrorMessage(err, t('common.error'), t))
    } finally {
      setSending(false)
      setAsking(null)
      onChanged()
    }
  }
  const excluded = (action: ServerGroupAction) => {
    const ids = new Set(allowed(action).map((server) => server.id))
    return servers.filter((server) => !ids.has(server.id))
  }
  // EN: Starting disturbs nobody, so it asks only when some servers will be left out.
  // JA: 起動で困る人はいないため、対象から外れるサーバーがあるときだけ確認する。
  const request = (action: ServerGroupAction) => {
    if (action === 'start' && excluded('start').length === 0 && !group.has_hidden_servers) void run('start')
    else setAsking(action)
  }

  const details = (action: ServerGroupAction) => {
    const targets = allowed(action).filter((server) => (action === 'start' ? !up(server) : up(server)))
    const names = (list: MinecraftServer[]) => list.map((server) => server.display_name || server.name).join(t('ui.list_separator'))
    const players = action === 'start' ? 0 : targets.reduce((sum, server) => sum + (server.online_players ?? 0), 0)
    const left = excluded(action)
    return [
      players > 0 ? t('server_groups.confirm_players', { count: players }) : '',
      t('server_groups.confirm_targets', { names: names(action === 'start' ? targets : [...targets].reverse()) }),
      left.length > 0 ? t('server_groups.confirm_excluded', { names: names(left) }) : '',
      group.has_hidden_servers ? t('server_groups.has_hidden') : '',
    ].filter(Boolean)
  }

  return (
    <div className="flex flex-wrap items-center gap-2.5">
      {!working && canStart && !resuming && (
        <button type="button" disabled={sending} onClick={() => request('start')} className={`btn-puffy btn-puffy-green ${MAIN}`}>
          <Play size={16} aria-hidden="true" /> {t(anyUp ? 'server_groups.start_rest' : 'server_groups.start_all')}
        </button>
      )}
      {!working && !canStart && canStop && (
        <button type="button" disabled={sending} onClick={() => request('stop')} className={`btn-puffy btn-puffy-pink ${MAIN}`}>
          <Square size={15} aria-hidden="true" /> {t('server_groups.stop_all')}
        </button>
      )}
      <ActionMenu
        label={t('server_groups.menu', { name: group.name })}
        items={[
          { key: 'stop', label: t('server_groups.stop_all'), icon: Square, onSelect: () => request('stop'), hidden: !canStop || (!canStart && !resuming), disabled: working || sending },
          { key: 'restart', label: t('server_groups.restart_all'), icon: RotateCcw, onSelect: () => request('restart'), hidden: !canRestart, disabled: working || sending },
          ...extraItems,
        ]}
      />
      <ConfirmActionModal
        open={asking !== null}
        tone="warning"
        title={asking ? t(`server_groups.${asking}_title`, { name: group.name }) : ''}
        description={asking ? t(`server_groups.${asking}_desc`) : ''}
        details={asking ? details(asking) : []}
        confirmLabel={asking ? t(`server.action.${asking}`) : ''}
        loading={sending}
        onCancel={() => setAsking(null)}
        onConfirm={() => { if (asking) void run(asking) }}
      />
    </div>
  )
}
