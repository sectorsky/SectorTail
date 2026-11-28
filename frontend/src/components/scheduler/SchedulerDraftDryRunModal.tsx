'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Isolated modal executing a side-effect-free dry-run against unsaved draft scheduler configuration.
 * JA: 未保存のスケジューラプロファイル下書きに対して完全無副作用のドライラン診断を実行するモーダル。
 */

import { useCallback, useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import { FlaskConical, Play, X } from 'lucide-react'
import toast from 'react-hot-toast'

import LoadingSpinner from '@/components/LoadingSpinner'
import SchedulerDryRunTracePanel from '@/components/scheduler/SchedulerDryRunTracePanel'
import { useI18n } from '@/contexts/I18nContext'
import { schedulerApi, type SchedulerDryRunResponse } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'

interface SchedulerDraftDryRunModalProps {
  open: boolean
  serverId?: string
  draftPayload: {
    name: string
    trigger_type: string
    trigger_config: string
    tasks: string
    is_enabled: boolean
  }
  onClose: () => void
}

/**
 * EN: Render side-effect-free draft simulation modal reusing SchedulerDryRunTracePanel.
 * JA: SchedulerDryRunTracePanel を再利用して未保存ドラフト設定を診断表示するモーダルを描画する。
 */
export default function SchedulerDraftDryRunModal({
  open,
  serverId,
  draftPayload,
  onClose,
}: SchedulerDraftDryRunModalProps) {
  const { t } = useI18n()
  const [bypassConditions, setBypassConditions] = useState(false)
  const [running, setRunning] = useState(false)
  const [trace, setTrace] = useState<SchedulerDryRunResponse | null>(null)

  const runSimulation = useCallback(async () => {
    setRunning(true)
    try {
      const res = await schedulerApi.dryRunDraft({
        name: draftPayload.name || t('scheduler.draft_dry_run_default_name'),
        server_id: serverId ?? null,
        trigger_type: draftPayload.trigger_type,
        trigger_config: draftPayload.trigger_config,
        tasks: draftPayload.tasks,
        is_enabled: draftPayload.is_enabled,
        dry_run: {
          bypass_conditions: bypassConditions,
        },
      })
      setTrace(res.data)
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('scheduler.test_console.run_error'), t))
    } finally {
      setRunning(false)
    }
  }, [draftPayload, serverId, bypassConditions, t])

  useEffect(() => {
    if (open) {
      void runSimulation()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open])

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
        className="card-puffy relative flex max-h-[88vh] w-full max-w-4xl flex-col p-6"
      >
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <h2 className="flex items-center gap-2 text-lg font-black text-gray-800 dark:text-white">
            <FlaskConical size={18} className="text-violet-500 dark:text-dream-neon-purple" />
            <span>{t('scheduler.draft_dry_run_title')}</span>
          </h2>
          <div className="flex flex-wrap items-center gap-2">
            <label className="flex cursor-pointer items-center gap-1.5 rounded-2xl border border-pastel-blue/30 bg-white/80 px-3 py-1.5 text-xs font-bold text-gray-700 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200">
              <input
                type="checkbox"
                checked={bypassConditions}
                onChange={(e) => setBypassConditions(e.target.checked)}
                className="h-3.5 w-3.5 accent-pink-500"
              />
              <span>{t('scheduler.test_console.bypass_conditions')}</span>
            </label>
            <button
              type="button"
              onClick={() => void runSimulation()}
              disabled={running}
              className="btn-puffy-violet inline-flex items-center gap-1.5 rounded-2xl px-3.5 py-1.5 text-xs font-black text-white shadow-btn disabled:opacity-50"
            >
              <Play size={13} />
              <span>{t('scheduler.draft_dry_run_rerun')}</span>
            </button>
            <button
              type="button"
              onClick={onClose}
              aria-label={t('common.close')}
              className="rounded-2xl p-2 text-gray-400 transition hover:bg-white/70 dark:hover:bg-dream-surface"
            >
              <X size={18} />
            </button>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto pr-1">
          {running ? <LoadingSpinner className="py-12" /> : <SchedulerDryRunTracePanel trace={trace} />}
        </div>
      </motion.div>
    </motion.div>
  )
}
