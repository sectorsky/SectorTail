'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Confirmation modal for immediate scheduler profile execution with optional trigger condition bypass.
 * JA: トリガー条件スキップ設定付きのスケジューラプロファイル即時手動実行確認モーダル。
 */

import { useEffect, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { AlertCircle, X, Zap } from 'lucide-react'

import LoadingSpinner from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'
import { countConditionLeaves, migrateTriggerConfig } from '@/lib/scheduler'

export interface SchedulerRunNowModalProps {
  profile: any | null
  loading?: boolean
  onConfirm: (options: { bypassConditions: boolean }) => void | Promise<void>
  onCancel: () => void
}

/**
 * EN: Prompt operator confirmation before running a scheduler profile immediately, offering condition bypass when conditional.
 * JA: スケジューラプロファイルの即時実行前に確認ダイアログを表示し、条件付きプロファイルでは条件スキップを選択可能にする。
 */
export default function SchedulerRunNowModal({
  profile,
  loading = false,
  onConfirm,
  onCancel,
}: SchedulerRunNowModalProps) {
  const { t } = useI18n()
  const open = Boolean(profile)
  const conditionCount = profile
    ? countConditionLeaves(
        migrateTriggerConfig(profile.trigger_type, profile.trigger_config, profile.server_id).conditions,
      )
    : 0
  const hasConditions = conditionCount > 0
  const [bypassConditions, setBypassConditions] = useState<boolean>(true)

  useEffect(() => {
    if (open) {
      // EN: Default condition bypass ON so manual test clicks run even when trigger event occurred earlier.
      // JA: 参加イベント等が発生前でも手動実行で即動作確認できるよう、条件付きプロファイルでは既定 ON で開く。
      setBypassConditions(true)
    }
  }, [open, profile?.id])

  useEffect(() => {
    if (!open) return
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !loading) onCancel()
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [open, loading, onCancel])

  return (
    <AnimatePresence>
      {open && profile && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4 backdrop-blur-sm"
          onClick={() => {
            if (!loading) onCancel()
          }}
          role="dialog"
          aria-modal="true"
          aria-labelledby="scheduler-run-now-modal-title"
        >
          <motion.div
            initial={{ opacity: 0, scale: 0.9, y: 20 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.9, y: 20 }}
            transition={{ type: 'spring', damping: 26, stiffness: 310 }}
            className="card-puffy w-full max-w-md space-y-4 p-6"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-start justify-between gap-3">
              <div className="flex min-w-0 items-center gap-3">
                <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl border border-amber-200/70 bg-amber-100/90 text-amber-600 dark:border-amber-700/40 dark:bg-amber-900/40 dark:text-amber-300">
                  <AlertCircle size={20} />
                </div>
                <h3
                  id="scheduler-run-now-modal-title"
                  className="break-words text-base font-bold leading-snug text-gray-800 dark:text-white"
                >
                  {t('scheduler.run_now')}
                </h3>
              </div>
              <button
                type="button"
                onClick={onCancel}
                disabled={loading}
                aria-label={t('common.cancel')}
                className="text-gray-400 transition-colors hover:text-gray-600 disabled:opacity-50 dark:hover:text-gray-200"
              >
                <X size={18} />
              </button>
            </div>

            <p className="whitespace-pre-line text-sm leading-relaxed text-gray-600 dark:text-gray-300">
              {t('scheduler.run_now_confirm', { name: profile.name })}
            </p>

            {hasConditions && (
              <label className="flex cursor-pointer items-start gap-2.5 rounded-2xl border border-amber-300/60 bg-amber-50/70 p-3 text-xs text-gray-700 dark:border-amber-500/30 dark:bg-amber-500/10 dark:text-gray-200">
                <input
                  type="checkbox"
                  checked={bypassConditions}
                  onChange={(e) => setBypassConditions(e.target.checked)}
                  disabled={loading}
                  className="mt-0.5 h-4 w-4 shrink-0 accent-pink-500"
                />
                <span className="space-y-1">
                  <span className="block font-bold">{t('scheduler.run_now_bypass_label')}</span>
                  <span className="block text-[11px] text-gray-500 dark:text-gray-400">
                    {t('scheduler.run_now_bypass_hint')}
                  </span>
                </span>
              </label>
            )}

            <div className="flex items-center justify-end gap-2.5 pt-1">
              <button
                type="button"
                onClick={onCancel}
                disabled={loading}
                className="rounded-2xl border border-pastel-blue/40 bg-white/80 px-4 py-2.5 text-sm font-bold text-gray-600 transition-colors hover:bg-pastel-blue/20 disabled:opacity-50 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200 dark:hover:bg-dream-bg"
              >
                {t('common.cancel')}
              </button>
              <button
                type="button"
                onClick={() => void onConfirm({ bypassConditions: hasConditions ? bypassConditions : false })}
                disabled={loading}
                className="btn-puffy-violet flex items-center gap-2 rounded-2xl px-5 py-2.5 text-sm font-bold text-white shadow-btn transition-all disabled:cursor-not-allowed disabled:opacity-50"
              >
                {loading ? <LoadingSpinner size="sm" hideText /> : <Zap size={14} />}
                <span>{t('scheduler.run_now')}</span>
              </button>
            </div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  )
}
