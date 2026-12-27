'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Progress and results reported by the server for one import: the current step, questions, changed names, and errors.
 * JA: 1 件の取り込みについてサーバーが返す、現在の段階・確認事項・名前の変更・エラーの表示。
 */
import { useEffect, useState } from 'react'
import { CheckCircle2 } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { serverApi } from '@/lib/api'
import { formatBytes } from '@/lib/utils'
import { IMPORT_FIELD_CLASS, IMPORT_LABEL_CLASS } from './ImportServerFields'
import { formatRemaining, KEPT_UNTIL_FORMAT } from '../upload/uploadProgress'

export const IMPORT_ERROR_CLASS = 'rounded-xl bg-red-50 px-3 py-2.5 text-sm font-medium text-red-600 dark:bg-red-900/20 dark:text-red-300'

export function SessionProgress({ session }: { session: any }) {
  const { t } = useI18n()
  const percent = Math.max(0, Math.min(100, session.progress?.overall_percent ?? 0))
  const { bytes_per_sec: speed, eta_seconds: eta } = session.progress ?? {}
  return (
    <div className="surface-inset space-y-2 rounded-3xl p-4">
      <div className="flex items-baseline justify-between text-sm font-extrabold text-gray-800 dark:text-white">
        <span role="status">{t(`import.status_${session.status}`)}</span>
        <span className="tabular-nums">{percent}%</span>
      </div>
      <div className="surface-groove h-3 overflow-hidden rounded-full">
        <div className="progress-bar transition-[width] duration-300" style={{ width: `${percent}%` }} />
      </div>
      {speed != null && eta != null && (
        <p className="text-sm font-medium tabular-nums text-gray-600 dark:text-gray-300">
          {t('import.speed_remaining', { speed: formatBytes(Math.round(speed)), time: formatRemaining(eta, t) })}
        </p>
      )}
    </div>
  )
}

/** EN: A question that has to be answered before the import continues. JA: 取り込みを続ける前に答えてもらう質問。 */
export function SessionQuestion({ session, onChooseJar }: { session: any; onChooseJar: (name: string) => void }) {
  const { t } = useI18n()
  const { attention, jar_file: jar } = session.config ?? {}
  if (!attention || session.commit_requested) return null
  const candidates: string[] = attention.params?.candidates ?? []
  return (
    <div className="space-y-3 rounded-2xl border-2 border-amber-300 bg-pastel-yellow/30 p-4 dark:border-dream-neon-yellow/50 dark:bg-dream-neon-yellow/10">
      <p role="alert" className="text-sm font-bold text-gray-800 dark:text-white">{t(attention.i18n_key, attention.params)}</p>
      {candidates.length > 0 && (
        <label className="block">
          <span className={IMPORT_LABEL_CLASS}>{t('import.jar_choice')}</span>
          <select value={jar ?? ''} onChange={(event) => onChooseJar(event.target.value)} className={IMPORT_FIELD_CLASS}>
            <option value="" disabled>{t('import.jar_choice_placeholder')}</option>
            {candidates.map((name) => <option key={name} value={name}>{name}</option>)}
          </select>
        </label>
      )}
    </div>
  )
}

export function SessionNotes({ warnings, sanitized }: { warnings: any[]; sanitized: any[] }) {
  const { t } = useI18n()
  const [open, setOpen] = useState(false)
  if (warnings.length + sanitized.length === 0) return null
  return (
    <div className="surface-inset rounded-2xl p-3 text-sm">
      <button type="button" aria-expanded={open} onClick={() => setOpen(!open)} className="min-h-9 font-bold text-gray-700 dark:text-gray-200">
        {t('import.warnings_title')} ({warnings.length + sanitized.length})
      </button>
      {open && (
        <ul className="custom-scrollbar mt-2 max-h-40 space-y-1 overflow-y-auto text-xs text-gray-600 dark:text-gray-300">
          {sanitized.map((item, index) => <li key={`s${index}`} className="break-all">{t('import.renamed_entry', { from: item.from, to: item.to })}</li>)}
          {warnings.map((item, index) => (
            <li key={`w${index}`} className="break-all">
              {item.code === 'skipped_by_user' ? t('import.skipped_entry', { path: item.path }) : `[${item.code}] ${item.path}`}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

/** EN: Tells how much is kept on the server, and until when. JA: サーバーに残っている量と、その期限を伝える。 */
export function KeptData({ session }: { session: any }) {
  const { t } = useI18n()
  const { formatDateTZ } = useAppSettings()
  if (!session.kept) return null
  return (
    <p className="text-sm text-gray-600 dark:text-gray-300">
      {t('import.kept', { size: formatBytes(session.kept.bytes), date: formatDateTZ(session.kept.until, KEPT_UNTIL_FORMAT) })}
    </p>
  )
}

export function CompletedMessage({ session }: { session: any }) {
  const { t } = useI18n()
  const [port, setPort] = useState<number | null>(session.assigned_port)
  useEffect(() => {
    if (!port && session.server_id) {
      serverApi.get(session.server_id).then((res) => {
        if (res.data?.port) setPort(res.data.port)
      }).catch(() => {})
    }
  }, [port, session.server_id])
  return (
    <div className="flex items-center gap-2 rounded-xl bg-pastel-green/30 px-3 py-2.5 text-sm font-bold text-gray-700 dark:text-gray-200">
      <CheckCircle2 size={16} className="shrink-0 text-green-600 dark:text-dream-neon-green" />
      {t('notif.import_completed', { name: session.display_name || session.target_server_name, port: port ?? '' })}
    </div>
  )
}
