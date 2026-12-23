'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Slide-over modal displaying persisted automation execution history records and per-task result details.
 * JA: 永続化されたオートメーション実行履歴レコードおよびタスク単位の成否・エラー詳細を確認する履歴ドロワーコンポーネント。
 */

import { useCallback, useEffect, useRef, useState } from 'react'
import { motion } from 'framer-motion'
import { AlertCircle, CheckCircle2, ChevronDown, ChevronRight, Clock, History, RefreshCw, X, XCircle } from 'lucide-react'
import toast from 'react-hot-toast'

import LoadingSpinner from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { automationApi } from '@/lib/api'
import { formatAutomationTaskMessage } from '@/lib/automation'
import { extractErrorMessage, formatDate, langToBcp47 } from '@/lib/utils'
import type { AutomationExecutionLog } from '@/types'

interface AutomationExecutionHistoryDrawerProps {
  open: boolean
  profileId?: string | null
  profileName?: string
  serverId?: string
  onClose: () => void
}

interface ParsedTaskResult {
  task_type?: string
  ok?: boolean
  skipped?: boolean
  message?: string
  detail?: Record<string, any>
}

function parseTaskResults(raw?: string): ParsedTaskResult[] {
  if (!raw) return []
  try {
    const parsed = JSON.parse(raw)
    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
}

/**
 * EN: Render persisted execution history table with status badges, duration, and expandable per-task error diagnostics.
 * JA: ステータスバッジ、所要時間、および展開可能なタスク単位エラー詳細を備えた永続実行履歴モーダルを描画する。
 */
export default function AutomationExecutionHistoryDrawer({
  open,
  profileId,
  profileName,
  serverId,
  onClose,
}: AutomationExecutionHistoryDrawerProps) {
  const { t, lang } = useI18n()
  const { timezone } = useAppSettings()
  const locale = langToBcp47(lang)
  const [logs, setLogs] = useState<AutomationExecutionLog[]>([])
  const [loading, setLoading] = useState(false)
  const [expandedIds, setExpandedIds] = useState<Record<number, boolean>>({})
  const tRef = useRef(t)
  useEffect(() => {
    tRef.current = t
  }, [t])

  const load = useCallback(async () => {
    if (!open) return
    setLoading(true)
    try {
      const res = profileId
        ? await automationApi.automationExecutions(profileId, 50)
        : await automationApi.executions({ server_id: serverId, limit: 50 })
      setLogs(Array.isArray(res.data) ? (res.data as AutomationExecutionLog[]) : [])
    } catch (e: any) {
      toast.error(extractErrorMessage(e, tRef.current('automation.history.load_error'), tRef.current))
    } finally {
      setLoading(false)
    }
  }, [open, profileId, serverId])

  useEffect(() => {
    void load()
  }, [load])

  if (!open) return null

  const toggleExpand = (id: number) => {
    setExpandedIds((cur) => ({ ...cur, [id]: !cur[id] }))
  }

  const statusTone = (status: string) => {
    if (status === 'success') {
      return 'bg-emerald-100 text-emerald-700 dark:bg-emerald-500/20 dark:text-emerald-300'
    }
    if (status === 'partial' || status === 'skipped') {
      return 'bg-amber-100 text-amber-700 dark:bg-amber-500/20 dark:text-amber-300'
    }
    return 'bg-rose-100 text-rose-700 dark:bg-rose-500/20 dark:text-rose-300'
  }

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4 backdrop-blur-sm"
      onClick={(e) => e.target === e.currentTarget && onClose()}
    >
      <motion.div
        initial={{ scale: 0.9, y: 20 }}
        animate={{ scale: 1, y: 0 }}
        exit={{ scale: 0.9, y: 20 }}
        transition={{ type: 'spring', damping: 26, stiffness: 310 }}
        className="card-puffy relative flex max-h-[88vh] w-full max-w-3xl flex-col p-6"
      >
        <div className="mb-4 flex items-center justify-between gap-3">
          <div className="min-w-0">
            <h2 className="flex items-center gap-2 text-lg font-black text-gray-800 dark:text-white">
              <History size={18} className="text-pastel-blue dark:text-dream-neon-blue" />
              <span className="truncate">
                {profileName
                  ? t('automation.history.title_profile', { name: profileName })
                  : t('automation.history.title')}
              </span>
            </h2>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => void load()}
              disabled={loading}
              className="inline-flex items-center gap-1 rounded-2xl border border-pastel-blue/40 bg-white/80 px-3 py-1.5 text-xs font-bold text-gray-700 transition hover:bg-pastel-blue/15 disabled:opacity-50 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200"
            >
              <RefreshCw size={13} className={loading ? 'animate-spin' : ''} />
              <span>{t('common.refresh')}</span>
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

        <div className="flex-1 space-y-2.5 overflow-y-auto pr-1">
          {loading ? (
            <LoadingSpinner className="py-12" />
          ) : logs.length === 0 ? (
            <div className="rounded-2xl border-2 border-dashed border-pastel-blue/30 py-12 text-center text-sm font-bold text-gray-400 dark:border-dream-border">
              {t('automation.history.empty')}
            </div>
          ) : (
            logs.map((entry) => {
              const ok = entry.status === 'success'
              const skipped = entry.status === 'skipped'
              const taskResults = parseTaskResults(entry.task_results_json)
              const hasDetails = taskResults.length > 0
              const isExpanded = expandedIds[entry.id] ?? (!ok && hasDetails)

              return (
                <div
                  key={entry.id}
                  className="rounded-2xl border border-pastel-blue/25 bg-white/80 p-3.5 shadow-xs dark:border-dream-border dark:bg-dream-bg/60"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex min-w-0 items-center gap-2">
                      <span
                        className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-black ${statusTone(entry.status)}`}
                      >
                        {ok ? (
                          <CheckCircle2 size={12} />
                        ) : skipped ? (
                          <AlertCircle size={12} />
                        ) : (
                          <XCircle size={12} />
                        )}
                        {skipped ? t('automation.history.status_skipped') : entry.status}
                      </span>
                      <span className="truncate text-xs font-black text-gray-800 dark:text-white">
                        {entry.profile_name}
                      </span>
                      <span className="rounded-xl bg-pastel-blue/15 px-2 py-0.5 text-[10px] font-bold text-gray-600 dark:bg-dream-surface dark:text-gray-300">
                        {entry.run_mode} / {entry.trigger_type}
                      </span>
                    </div>
                    <div className="flex items-center gap-2 text-[11px] font-semibold text-gray-500 dark:text-gray-400">
                      <span className="inline-flex items-center gap-1">
                        <Clock size={12} />
                        {entry.duration_ms} ms
                      </span>
                      <span>{formatDate(entry.started_at, timezone, locale)}</span>
                    </div>
                  </div>
                  {entry.summary && (
                    <p className="mt-1.5 text-xs text-gray-600 dark:text-gray-300">
                      {formatAutomationTaskMessage(t, entry.summary) || entry.summary}
                    </p>
                  )}
                  {hasDetails && (
                    <div className="mt-2">
                      <button
                        type="button"
                        onClick={() => toggleExpand(entry.id)}
                        className="inline-flex items-center gap-1 rounded-xl px-2 py-0.5 text-[11px] font-bold text-gray-500 transition hover:bg-pastel-blue/15 dark:text-gray-300 dark:hover:bg-dream-surface"
                      >
                        {isExpanded ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
                        <span>{t('automation.history.task_results_toggle', { count: taskResults.length })}</span>
                      </button>
                      {isExpanded && (
                        <ul className="mt-1.5 space-y-1.5 rounded-2xl bg-pastel-blue/10 p-2.5 dark:bg-dream-surface/60">
                          {taskResults.map((item, idx) => {
                            const formatted = formatAutomationTaskMessage(t, item.message, item.detail || null)
                            return (
                              <li
                                key={idx}
                                className="flex flex-wrap items-center justify-between gap-2 text-[11px]"
                              >
                                <div className="flex min-w-0 items-center gap-1.5">
                                  {item.ok ? (
                                    <CheckCircle2 size={12} className="shrink-0 text-emerald-500" />
                                  ) : item.skipped ? (
                                    <AlertCircle size={12} className="shrink-0 text-amber-500" />
                                  ) : (
                                    <XCircle size={12} className="shrink-0 text-rose-500" />
                                  )}
                                  {item.task_type && (
                                    <span className="rounded-lg bg-white/80 px-1.5 py-0.5 font-mono text-[10px] font-bold text-gray-700 dark:bg-dream-bg dark:text-gray-200">
                                      {item.task_type}
                                    </span>
                                  )}
                                  <span className="break-words text-gray-700 dark:text-gray-200">
                                    {formatted || (item.ok ? t('common.success') : t('common.error'))}
                                  </span>
                                </div>
                                {typeof item.detail?.status_code === 'number' && (
                                  <span className="rounded-lg bg-white/80 px-1.5 py-0.5 font-mono text-[10px] text-gray-500 dark:bg-dream-bg dark:text-gray-400">
                                    {t('automation.history.http_status', { status: item.detail.status_code })}
                                  </span>
                                )}
                              </li>
                            )
                          })}
                        </ul>
                      )}
                    </div>
                  )}
                </div>
              )
            })
          )}
        </div>
      </motion.div>
    </motion.div>
  )
}
