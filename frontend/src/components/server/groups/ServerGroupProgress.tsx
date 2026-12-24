'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: How far the latest operation of a group got. While it runs, it can be cancelled; when it ended early, the notice
 *     says which server is the reason and lets the user continue from there.
 * JA: グループの最新の操作の進み具合。実行中は中止でき、途中で終わった場合は原因のサーバーを示して、続きから始められる。
 */
import { useState } from 'react'
import { AlertTriangle, Check, CircleSlash, Clock, Loader2, Play, X, type LucideIcon } from 'lucide-react'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'
import { serverGroupApi, type ServerGroup, type ServerGroupRun, type ServerGroupServerState } from '@/lib/api/serverGroups'
import { cn, extractErrorMessage, translateKeySafe } from '@/lib/utils'
import type { MinecraftServer } from '@/types'

interface ServerGroupProgressProps {
  group: ServerGroup
  run: ServerGroupRun
  servers: MinecraftServer[]
  onChanged: () => void
  onClose: () => void
}

const SPINNER = 'shrink-0 animate-spin text-blue-600 dark:text-dream-neon-blue'
const MOVING: ServerGroupServerState[] = ['busy', 'stopping', 'starting', 'preparing']
const MARK: Partial<Record<ServerGroupServerState, [LucideIcon, string]>> = {
  pending: [Clock, 'text-gray-500 dark:text-gray-300'],
  stopped: [Clock, 'text-gray-500 dark:text-gray-300'],
  done: [Check, 'text-green-700 dark:text-green-300'],
  skipped: [Check, 'text-green-700 dark:text-green-300'],
  failed: [AlertTriangle, 'text-red-600 dark:text-red-300'],
  not_run: [CircleSlash, 'text-gray-500 dark:text-gray-300'],
}
/** EN: The same state reads differently for a stop. JA: 停止では、同じ状態を別の言葉で表す。 */
const stateText = (run: ServerGroupRun, state: ServerGroupServerState) => {
  if (run.action !== 'stop') return state
  return state === 'done' ? 'stopped' : state === 'skipped' ? 'already_stopped' : state === 'not_run' ? 'not_stopped' : state
}

const BUTTON = 'inline-flex min-h-11 items-center gap-2 px-4 text-sm'

export default function ServerGroupProgress({ group, run, servers, onChanged, onClose }: ServerGroupProgressProps) {
  const { t } = useI18n()
  const [sending, setSending] = useState(false)

  const working = run.status === 'running'

  const nameOf = (id: string) => {
    const server = servers.find((item) => item.id === id)
    return server?.display_name || server?.name || ''
  }
  const reasonOf = (code: string) => translateKeySafe(t, `server_groups.reason.${code}`, '')
    || translateKeySafe(t, `api.world_reset.start.${code.replace('world_reset_start_', '')}`, '')
    || translateKeySafe(t, `automation.task_result_msg.${code}`, '') || t('server_groups.reason.unexpected')
  const send = async (action: 'cancel' | 'resume') => {
    setSending(true)
    try {
      await serverGroupApi.operate(group.id, action)
    } catch (err) {
      toast.error(extractErrorMessage(err, t('common.error'), t))
    } finally {
      setSending(false)
      onChanged()
    }
  }

  const headline = working
    ? t(run.cancelling ? 'server_groups.cancelling' : `server_groups.${run.action}_running`)
    : t(run.status === 'cancelled' ? 'server_groups.was_cancelled' : `server_groups.${run.action}_failed`)

  return (
    <div role="status" className={cn('space-y-3 rounded-3xl border p-4', working ? 'border-line bg-white dark:bg-dream-surface' : 'border-amber-300 bg-amber-50 dark:border-amber-500/60 dark:bg-amber-900/30')}>
      <div className="flex flex-wrap items-center gap-3">
        <div className="flex min-w-0 flex-1 basis-52 items-center gap-2.5 text-sm font-extrabold text-gray-800 dark:text-white">
          {working ? <Loader2 size={20} aria-hidden="true" className={SPINNER} /> : <AlertTriangle size={18} aria-hidden="true" className="shrink-0 text-amber-600 dark:text-amber-300" />}
          {headline}
        </div>
        {working && run.can_cancel && (
          <button type="button" disabled={sending || run.cancelling} onClick={() => void send('cancel')} className={`btn-plain ${BUTTON}`}>{t('server_groups.cancel')}</button>
        )}
        {!working && run.can_resume && (
          <button type="button" disabled={sending} onClick={() => void send('resume')} className={`btn-puffy btn-puffy-green ${BUTTON}`}>
            <Play size={16} aria-hidden="true" /> {t('server_groups.resume')}
          </button>
        )}
        {!working && (
          <button type="button" onClick={onClose} aria-label={t('common.close')} className="inline-flex min-h-11 min-w-11 items-center justify-center rounded-2xl text-gray-700 hover:bg-amber-100 dark:text-gray-100 dark:hover:bg-amber-900/40">
            <X size={18} aria-hidden="true" />
          </button>
        )}
      </div>
      <ol className="space-y-1.5">
        {run.servers.map((server) => {
          const [Icon, tone] = MARK[server.state] ?? [Clock, '']
          return (
            <li key={server.id} className="flex items-start gap-2.5 text-sm">
              <span className="mt-0.5 inline-flex w-5 shrink-0 justify-center">
                {MOVING.includes(server.state) ? <Loader2 size={17} aria-hidden="true" className={SPINNER} /> : <Icon size={17} aria-hidden="true" className={tone} />}
              </span>
              <span className="min-w-0 break-words text-gray-700 dark:text-gray-200">
                <span className="font-bold text-gray-800 dark:text-white">{nameOf(server.id)}</span>
                {t('server_groups.name_separator')}
                {server.state === 'failed' ? reasonOf(server.reason) : t(`server_groups.state.${stateText(run, server.state)}`)}
              </span>
            </li>
          )
        })}
      </ol>
    </div>
  )
}
