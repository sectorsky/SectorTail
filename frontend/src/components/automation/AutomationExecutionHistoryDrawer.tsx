'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Slide-over modal displaying persisted automation execution history records and per-task result details.
 * JA: 永続化されたオートメーション実行履歴レコードおよびタスク単位の成否・エラー詳細を確認する履歴ドロワーコンポーネント。
 */

import { useCallback, useEffect, useRef, useState } from 'react'
import { AlertCircle, CheckCircle2, ChevronDown, ChevronRight, RefreshCw, XCircle } from 'lucide-react'
import toast from 'react-hot-toast'

import LoadingSpinner from '@/components/LoadingSpinner'
import Dialog from '@/components/ui/Dialog'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { automationApi } from '@/lib/api'
import { formatAutomationTaskMessage } from '@/lib/automation'
import { extractErrorMessage, formatDate, langToBcp47, translateKeySafe } from '@/lib/utils'
import type { AutomationExecutionLog } from '@/types'

interface AutomationExecutionHistoryDrawerProps {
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
  }, [profileId, serverId])

  useEffect(() => {
    void load()
  }, [load])

  const toggleExpand = (id: number) => {
    setExpandedIds((cur) => ({ ...cur, [id]: !cur[id] }))
  }

  const statusLabel = (status: string) => translateKeySafe(t, `automation.history.status_${status}`, status)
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
    <Dialog
      open
      onClose={onClose}
      size="lg"
      title={profileName ? t('automation.history.title_profile', { name: profileName }) : t('automation.history.title')}
      footer={(
        <button type="button" onClick={() => void load()} disabled={loading} className="btn-plain inline-flex min-h-12 flex-1 items-center justify-center gap-2 px-5 text-base disabled:opacity-50">
          <RefreshCw size={18} aria-hidden="true" className={loading ? 'animate-spin' : undefined} /> {t('common.refresh')}
        </button>
      )}
    >
        <div className="space-y-2.5">
          {loading ? (
            <LoadingSpinner className="py-12" />
          ) : logs.length === 0 ? (
            <p className="py-12 text-center text-sm font-semibold text-gray-600 dark:text-gray-300">{t('automation.history.empty')}</p>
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
                  className="rounded-3xl bg-pastel-blue/15 p-4 dark:bg-dream-bg/60"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex min-w-0 flex-wrap items-center gap-2">
                      <span
                        className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-black ${statusTone(entry.status)}`}
                      >
                        {ok ? (
                          <CheckCircle2 size={16} />
                        ) : skipped ? (
                          <AlertCircle size={16} />
                        ) : (
                          <XCircle size={16} />
                        )}
                        {statusLabel(entry.status)}
                      </span>
                      <span className="min-w-0 break-words text-base font-extrabold text-gray-800 dark:text-white">
                        {entry.profile_name}
                      </span>
                      <span className="text-sm text-gray-600 dark:text-gray-300">
                        {translateKeySafe(t, `automation.history.mode_${entry.run_mode}`, entry.run_mode)}
                      </span>
                    </div>
                    <div className="flex items-center gap-2 text-sm font-bold text-gray-700 dark:text-gray-100">
                      <span className="font-normal tabular-nums">{t('automation.history.duration', { seconds: (entry.duration_ms / 1000).toFixed(1) })}</span>
                      <span>{formatDate(entry.started_at, timezone, locale)}</span>
                    </div>
                  </div>
                  {entry.summary && (
                    <p className="mt-1.5 text-sm text-gray-600 dark:text-gray-300">
                      {formatAutomationTaskMessage(t, entry.summary) || entry.summary}
                    </p>
                  )}
                  {hasDetails && (
                    <div className="mt-2">
                      <button
                        type="button"
                        onClick={() => toggleExpand(entry.id)}
                        className="inline-flex items-center gap-1 rounded-xl min-h-9 px-2 text-sm font-bold text-gray-700 hover:bg-pastel-blue/20 dark:text-gray-100 dark:hover:bg-dream-surface"
                      >
                        {isExpanded ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
                        <span>{t('automation.history.task_results_toggle', { count: taskResults.length })}</span>
                      </button>
                      {isExpanded && (
                        <ul className="mt-1.5 space-y-1.5 rounded-2xl bg-pastel-blue/10 p-2.5 dark:bg-dream-surface/60">
                          {taskResults.map((item, idx) => {
                            const formatted = formatAutomationTaskMessage(t, item.message, item.detail || null)
                            return (
                              <li
                                key={idx}
                                className="flex flex-wrap items-center justify-between gap-2 text-sm"
                              >
                                <div className="flex min-w-0 items-center gap-1.5">
                                  {item.ok ? (
                                    <CheckCircle2 size={16} className="shrink-0 text-emerald-500" />
                                  ) : item.skipped ? (
                                    <AlertCircle size={16} className="shrink-0 text-amber-500" />
                                  ) : (
                                    <XCircle size={16} className="shrink-0 text-rose-500" />
                                  )}
                                  {item.task_type && (
                                    <span className="rounded-lg bg-white/80 px-1.5 py-0.5 font-mono text-xs font-bold text-gray-700 dark:bg-dream-bg dark:text-gray-200">
                                      {item.task_type}
                                    </span>
                                  )}
                                  <span className="break-words text-gray-700 dark:text-gray-200">
                                    {formatted || (item.ok ? t('common.success') : t('common.error'))}
                                  </span>
                                </div>
                                {typeof item.detail?.status_code === 'number' && (
                                  <span className="rounded-lg bg-white/80 px-1.5 py-0.5 font-mono text-sm text-gray-600 dark:text-gray-300 dark:bg-dream-bg">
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
    </Dialog>
  )
}
