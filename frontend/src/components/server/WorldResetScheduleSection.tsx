'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shows the reserved or running automated world reset, upcoming ones, and recent results.
 * JA: 予約中・実行中の自動ワールドリセット、今後の予定、最近の結果を表示するセクション。
 */

import { CalendarClock, CalendarPlus, RotateCw, X } from 'lucide-react'
import Link from 'next/link'
import { useState } from 'react'

import ConfirmActionModal from '@/components/ConfirmActionModal'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { useWorldResetOverview } from '@/hooks/useWorldResetOverview'
import { formatDate, langToBcp47, translateI18nText } from '@/lib/utils'

interface Props {
  serverId: string | number
  canWrite: boolean
}

const HISTORY_ROWS = 3
const STATUS_TONE: Record<string, string> = {
  succeeded: 'bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400',
  failed: 'bg-red-100 text-red-600 dark:bg-red-900/30 dark:text-red-400',
  cancelled: 'bg-gray-100 text-gray-500 dark:bg-dream-surface dark:text-gray-400',
}

export default function WorldResetScheduleSection({ serverId, canWrite }: Props) {
  const { t, lang } = useI18n()
  const { timezone } = useAppSettings()
  const { overview, loading, cancelling, cancelReservation } = useWorldResetOverview(serverId)
  const [confirming, setConfirming] = useState(false)
  const date = (value: string) => formatDate(value, timezone, langToBcp47(lang))
  const summary = (item: { mode: string; timing: string }) => t(`automation.desc.task_world_reset_${item.mode}_${item.timing}`)
  const active = overview?.active
  const planned = overview?.planned ?? []
  const history = overview?.history.slice(0, HISTORY_ROWS) ?? []

  return (
    <section className="space-y-3 rounded-2xl border border-pastel-blue/20 bg-pastel-blue/5 p-4 dark:border-dream-border/50 dark:bg-dream-surface/30">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0">
          <h3 className="flex items-center gap-2 text-sm font-bold text-gray-800 dark:text-white">
            <CalendarClock size={18} className="shrink-0 text-pastel-blue dark:text-dream-neon-blue" />
            {t('world_manager.auto_reset_title')}
          </h3>
          <p className="mt-1 text-xs leading-relaxed text-gray-500 dark:text-gray-400">{t('world_manager.auto_reset_desc')}</p>
        </div>
        {canWrite && (
          <Link
            href={`/servers/${serverId}/automation?create=world_reset`}
            className="btn-puffy inline-flex shrink-0 items-center gap-1.5 self-start px-3 py-1.5 text-xs font-bold text-gray-700 dark:text-white"
          >
            <CalendarPlus size={14} /> {t('world_manager.auto_reset_setup')}
          </Link>
        )}
      </div>

      {loading ? (
        <LoadingSpinner className="py-3" />
      ) : (
        <>
          {active && (
            <div className="flex flex-col gap-2 rounded-2xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-700 sm:flex-row sm:items-center sm:justify-between dark:border-amber-500/30 dark:bg-amber-500/10 dark:text-amber-200">
              <div className="min-w-0 space-y-0.5">
                <p className="flex items-center gap-1.5 font-bold">
                  {active.status === 'running' && <RotateCw size={13} className="shrink-0 animate-spin" />}
                  {t(active.status === 'running' ? 'world_manager.auto_reset_running' : 'world_manager.auto_reset_reserved')}
                </p>
                {active.automation_name && (
                  <p className="break-words">{t('world_manager.auto_reset_reserved_by', { name: active.automation_name })}</p>
                )}
                {active.error && (
                  <p>{t('world_manager.auto_reset_last_error', { reason: translateI18nText(active.error, t) })}</p>
                )}
              </div>
              {active.status === 'pending' && canWrite && (
                <button
                  type="button"
                  disabled={cancelling}
                  onClick={() => setConfirming(true)}
                  className="btn-puffy-pink inline-flex shrink-0 items-center gap-1 self-start rounded-2xl px-3 py-1.5 font-bold text-gray-700 disabled:cursor-not-allowed disabled:opacity-50 sm:self-auto"
                >
                  <X size={13} /> {t('world_manager.auto_reset_cancel')}
                </button>
              )}
            </div>
          )}

          {planned.length === 0 && !active && (
            <p className="text-xs text-gray-400 dark:text-gray-500">{t('world_manager.auto_reset_none')}</p>
          )}
          {planned.map((item) => (
            <Link
              key={item.automation_id}
              href={item.is_global ? '/admin/automation' : `/servers/${serverId}/automation`}
              className="block rounded-2xl border border-pastel-blue/20 bg-white px-3 py-2 text-xs transition hover:border-pastel-blue dark:border-dream-border/50 dark:bg-dream-surface/40 dark:hover:border-dream-neon-blue"
            >
              <span className="block break-words font-bold text-gray-800 dark:text-white">{item.automation_name}</span>
              <span className="block text-gray-500 dark:text-gray-400">
                {summary(item)} ·{' '}
                {item.next_run
                  ? t('world_manager.auto_reset_next', { date: date(item.next_run) })
                  : t('world_manager.auto_reset_no_schedule')}
              </span>
            </Link>
          ))}

          {history.length > 0 && (
            <div className="space-y-1.5">
              <h4 className="text-[11px] font-bold text-gray-500 dark:text-gray-400">{t('world_manager.auto_reset_history')}</h4>
              <ul className="space-y-1.5">
                {history.map((job) => (
                  <li key={job.id} className="flex flex-wrap items-center gap-x-2 gap-y-1 text-[11px] text-gray-500 dark:text-gray-400">
                    <span className={`rounded-full px-2 py-0.5 font-bold ${STATUS_TONE[job.status] ?? STATUS_TONE.cancelled}`}>
                      {t(`world_manager.auto_reset_status_${job.status}`)}
                    </span>
                    <span>{date(job.finished_at ?? job.created_at)}</span>
                    <span className="min-w-0 break-words">
                      {job.error ? translateI18nText(job.error, t) : t(`automation.enum.mode.${job.mode}`)}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </>
      )}

      <ConfirmActionModal
        open={confirming}
        tone="warning"
        title={t('world_manager.auto_reset_cancel')}
        description={t('world_manager.auto_reset_cancel_confirm')}
        confirmLabel={t('world_manager.auto_reset_cancel')}
        loading={cancelling}
        onCancel={() => setConfirming(false)}
        onConfirm={async () => { await cancelReservation(); setConfirming(false) }}
      />
    </section>
  )
}
