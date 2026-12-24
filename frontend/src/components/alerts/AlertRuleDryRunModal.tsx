'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Isolated modal rendering side-effect-free evaluation results for a saved or draft alert rule.
 * JA: 保存済みまたは下書きのアラートルールの無副作用ドライラン評価結果を表示する診断モーダル。
 */

import { useCallback, useEffect, useState } from 'react'
import { RotateCw } from 'lucide-react'
import toast from 'react-hot-toast'

import LoadingSpinner from '@/components/LoadingSpinner'
import Dialog from '@/components/ui/Dialog'
import { useI18n } from '@/contexts/I18nContext'
import { alertApi } from '@/lib/api'
import { cn, extractErrorMessage, translateI18nText, translateKeySafe } from '@/lib/utils'

interface DryRunResultRow {
  server_id: string
  server_name: string
  eval_status: string
  would_fire: boolean
  current_value: number | null
  threshold: number
  operator: string
  sample_count: number
  reason: string
}

interface AlertRuleDryRunModalProps {
  open: boolean
  ruleId?: string | null
  ruleName?: string
  draftPayload?: Record<string, any> | null
  onClose: () => void
}

export default function AlertRuleDryRunModal({
  open,
  ruleId,
  ruleName,
  draftPayload,
  onClose,
}: AlertRuleDryRunModalProps) {
  const { t } = useI18n()
  const [running, setRunning] = useState(false)
  const [results, setResults] = useState<DryRunResultRow[]>([])
  const [wouldFireCount, setWouldFireCount] = useState(0)

  const runDryRun = useCallback(async () => {
    if (!open || (!ruleId && !draftPayload)) return
    setRunning(true)
    try {
      const res = ruleId
        ? await alertApi.dryRunRule(ruleId)
        : await alertApi.dryRunDraft(draftPayload!)
      const rows = Array.isArray(res.data?.results) ? (res.data.results as DryRunResultRow[]) : []
      setResults(rows)
      setWouldFireCount(Number(res.data?.would_fire_count ?? rows.filter((r) => r.would_fire).length))
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('alerts.dry_run_error'), t))
    } finally {
      setRunning(false)
    }
  }, [open, ruleId, draftPayload, t])

  useEffect(() => {
    void runDryRun()
  }, [runDryRun])

  const reasonOf = (row: DryRunResultRow) =>
    row.reason?.startsWith('i18n:') ? translateI18nText(row.reason, t) : translateKeySafe(t, `alerts.eval_${row.reason || row.eval_status}`, row.reason || row.eval_status)

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title={t('alerts.dry_run_title')}
      eyebrow={ruleName && <p className="text-sm font-bold text-gray-600 dark:text-gray-300">{ruleName}</p>}
      description={t('alerts.dry_run_zero_side_effects')}
      footer={
        <button type="button" disabled={running} onClick={() => void runDryRun()} className="btn-plain ml-auto inline-flex min-h-11 items-center gap-2 px-5 text-sm disabled:opacity-50">
          <RotateCw size={16} aria-hidden="true" /> {t('alerts.dry_run_rerun')}
        </button>
      }
    >
      {running ? (
        <LoadingSpinner className="py-10" />
      ) : results.length === 0 ? (
        <p className="py-8 text-center text-sm text-gray-600 dark:text-gray-300">{t('alerts.dry_run_no_servers')}</p>
      ) : (
        <div className="space-y-3">
          <p role="status" className="text-base font-bold text-gray-800 dark:text-white">
            {wouldFireCount > 0 ? t('alerts.dry_run_summary', { fired: wouldFireCount, total: results.length }) : t('alerts.dry_run_summary_none')}
          </p>
          <ul className="space-y-2">
            {results.map((row) => (
              <li key={row.server_id} className="flex flex-wrap items-center gap-x-3 gap-y-1.5 rounded-2xl border border-pastel-blue/40 px-4 py-3 dark:border-dream-border">
                <div className="min-w-0 flex-1 basis-48">
                  <p className="break-words text-sm font-bold text-gray-800 dark:text-white">{row.server_name}</p>
                  <p className="text-sm text-gray-600 dark:text-gray-300">
                    {t('alerts.dry_run_value', { value: row.current_value ?? '—', threshold: row.threshold })}
                  </p>
                  <p className="text-xs text-gray-500 dark:text-gray-400">
                    {reasonOf(row)} ({t('alerts.dry_run_samples', { count: row.sample_count })})
                  </p>
                </div>
                <span className={cn('rounded-full px-3 py-1 text-xs font-bold', row.would_fire ? 'bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-300' : 'bg-green-100 text-green-800 dark:bg-green-900/40 dark:text-green-300')}>
                  {row.would_fire ? t('alerts.dry_run_would_fire') : t('alerts.dry_run_ok')}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </Dialog>
  )
}
