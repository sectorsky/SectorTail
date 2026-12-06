'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Isolated modal rendering side-effect-free evaluation results for a saved or draft alert rule.
 * JA: 保存済みまたは下書きのアラートルールの無副作用ドライラン評価結果を表示する診断モーダル。
 */

import { useCallback, useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import { AlertTriangle, CheckCircle2, FlaskConical, Play, X } from 'lucide-react'
import toast from 'react-hot-toast'

import LoadingSpinner from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'
import { alertApi } from '@/lib/api'
import { extractErrorMessage, translateI18nText, translateKeySafe } from '@/lib/utils'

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

/**
 * EN: Execute alert rule dry-run and display per-server firing status without persisting DB changes.
 * JA: DB 変更・通知を行わずにアラートルールの各サーバー評価結果一覧を表示するドライランモーダル。
 */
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

  if (!open) return null

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-[60] flex items-center justify-center bg-black/40 p-4 backdrop-blur-sm"
      onClick={(e) => e.target === e.currentTarget && onClose()}
    >
      <motion.div
        initial={{ scale: 0.9, y: 20 }}
        animate={{ scale: 1, y: 0 }}
        exit={{ scale: 0.9, y: 20 }}
        transition={{ type: 'spring', damping: 26, stiffness: 310 }}
        className="card-puffy relative flex max-h-[88vh] w-full max-w-3xl flex-col p-6"
      >
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div className="min-w-0">
            <h2 className="flex items-center gap-2 text-lg font-black text-gray-800 dark:text-white">
              <FlaskConical size={18} className="text-violet-500 dark:text-dream-neon-purple" />
              <span className="truncate">
                {t('alerts.dry_run_title')} {ruleName ? `— ${ruleName}` : ''}
              </span>
            </h2>
            <p className="mt-0.5 text-xs text-gray-500 dark:text-gray-400">
              {t('alerts.dry_run_zero_side_effects')}
            </p>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={running}
              onClick={() => void runDryRun()}
              className="btn-puffy-violet inline-flex items-center gap-1.5 rounded-2xl px-3.5 py-1.5 text-xs font-black text-white shadow-btn disabled:opacity-50"
            >
              <Play size={13} /> {t('alerts.dry_run_rerun')}
            </button>
            <button
              type="button"
              onClick={onClose}
              aria-label={t('common.close')}
              className="rounded-2xl p-2 text-gray-400 hover:bg-white/70 dark:hover:bg-dream-surface"
            >
              <X size={18} />
            </button>
          </div>
        </div>

        <div className="flex-1 space-y-3 overflow-y-auto pr-1">
          {running ? (
            <LoadingSpinner className="py-12" />
          ) : results.length === 0 ? (
            <div className="rounded-2xl border-2 border-dashed border-pastel-blue/30 py-10 text-center text-sm font-bold text-gray-400 dark:border-dream-border">
              {t('common.empty')}
            </div>
          ) : (
            <>
              <div className="rounded-2xl bg-pastel-blue/10 px-4 py-2 text-xs font-bold text-gray-700 dark:bg-dream-bg/60 dark:text-gray-200">
                {t('alerts.dry_run_summary', { fired: wouldFireCount, total: results.length })}
              </div>
              {results.map((row) => (
                <div
                  key={row.server_id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-pastel-blue/25 bg-white/80 p-3.5 dark:border-dream-border dark:bg-dream-bg/60"
                >
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-black text-gray-800 dark:text-white">
                      {row.server_name}
                    </p>
                    <p className="text-xs text-gray-500 dark:text-gray-400">
                      {t('alerts.value')}: {row.current_value ?? '—'} · {t('alerts.threshold')}: {row.operator} {row.threshold} ·{' '}
                      {t('alerts.dry_run_samples', { count: row.sample_count })} ({row.reason ? translateI18nText(row.reason, t) : translateKeySafe(t, `alerts.eval_${row.eval_status}`, row.eval_status)})
                    </p>
                  </div>
                  <span
                    className={`inline-flex items-center gap-1 rounded-full px-3 py-1 text-xs font-black ${
                      row.would_fire
                        ? 'bg-rose-100 text-rose-700 dark:bg-rose-500/20 dark:text-rose-300'
                        : 'bg-emerald-100 text-emerald-700 dark:bg-emerald-500/20 dark:text-emerald-300'
                    }`}
                  >
                    {row.would_fire ? <AlertTriangle size={12} /> : <CheckCircle2 size={12} />}
                    {row.would_fire ? t('alerts.dry_run_would_fire') : t('alerts.dry_run_ok')}
                  </span>
                </div>
              ))}
            </>
          )}
        </div>
      </motion.div>
    </motion.div>
  )
}
