'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: List of the places a backup is stored in, for choosing where to restore from.
 * JA: バックアップがある保存先の一覧。どこから元に戻すかを選ぶ。
 */
import { Cloud, HardDrive, RefreshCw } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { sourceLabel, sourceState, type SourceState } from '@/lib/restoreSource'
import { cn } from '@/lib/utils'
import type { RestoreSource } from '@/types'

const TONES: Record<SourceState['tone'], string> = {
  ok: 'text-emerald-700 dark:text-emerald-300',
  wait: 'text-gray-600 dark:text-gray-300',
  warn: 'text-amber-700 dark:text-amber-300',
  bad: 'text-red-600 dark:text-red-300',
}

function SourceBody({ source, state }: { source: RestoreSource; state: SourceState }) {
  const { t } = useI18n()
  const label = sourceLabel(source, t)
  const Icon = source.kind === 'local' ? HardDrive : Cloud
  const name = source.kind !== 'local' && source.destination_name !== label ? source.destination_name : ''
  return (
    <>
      <Icon size={22} aria-hidden="true" className="shrink-0 text-blue-500 dark:text-dream-neon-blue" />
      <span className="min-w-0 flex-1">
        <span className="block text-base font-extrabold text-gray-800 dark:text-white">{label}</span>
        <span className="block break-all text-sm text-gray-600 dark:text-gray-300">
          {[name, source.remote_path || source.remote_root || source.remote_filename].filter(Boolean).join(t('ui.list_separator'))}
        </span>
      </span>
      <span className={cn('shrink-0 text-sm font-bold', TONES[state.tone])}>{t(state.labelKey)}</span>
    </>
  )
}

interface Props {
  sources: RestoreSource[]
  checking: boolean
  onRecheck: () => void
  onChoose: (source: RestoreSource) => void
}

export default function RestoreSourceList({ sources, checking, onRecheck, onChoose }: Props) {
  const { t } = useI18n()
  const rows = sources.map((source, index) => ({ key: `${source.storage_type}:${source.destination_id || ''}:${index}`, source, state: sourceState(source, checking) }))
  const usable = rows.filter((row) => !row.state.blocked)
  const blocked = rows.filter((row) => row.state.blocked)

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2 text-sm text-gray-600 dark:text-gray-300">
        <span aria-live="polite">{checking ? t('backup.source_checking_summary') : t('backup.source_count', { count: sources.length })}</span>
        <button type="button" onClick={onRecheck} disabled={checking} className="inline-flex min-h-11 items-center gap-2 font-bold text-blue-600 hover:underline disabled:opacity-50 dark:text-dream-neon-blue">
          <RefreshCw size={16} aria-hidden="true" className={checking ? 'animate-spin' : undefined} /> {t('backup.source_recheck')}
        </button>
      </div>
      {usable.length === 0 && !checking && (
        <p className="rounded-3xl bg-amber-50 p-4 text-sm font-semibold text-amber-800 dark:bg-amber-500/10 dark:text-amber-200">{t('backup.source_no_available')}</p>
      )}
      <ul className="space-y-2.5">
        {usable.map(({ key, source, state }) => (
          <li key={key}>
            <button
              type="button"
              disabled={!state.selectable}
              onClick={() => onChoose(source)}
              className="flex w-full flex-wrap items-center gap-3 rounded-3xl border-2 border-pastel-blue/50 bg-white p-4 text-left hover:bg-pastel-blue/10 disabled:cursor-not-allowed disabled:opacity-60 dark:border-dream-border dark:bg-dream-surface/60 dark:hover:bg-dream-border/40"
            >
              <SourceBody source={source} state={state} />
            </button>
          </li>
        ))}
      </ul>
      {blocked.length > 0 && (
        <section className="space-y-2.5 border-t border-pastel-blue/40 pt-3 dark:border-dream-border">
          <h3 className="text-sm font-bold text-gray-600 dark:text-gray-300">{t('backup.source_blocked_section')}</h3>
          <ul className="space-y-2.5">
            {blocked.map(({ key, source, state }) => (
              <li key={key} className="flex flex-wrap items-center gap-3 rounded-3xl bg-gray-100/80 p-4 opacity-75 dark:bg-dream-bg/60"><SourceBody source={source} state={state} /></li>
            ))}
          </ul>
        </section>
      )}
    </div>
  )
}
