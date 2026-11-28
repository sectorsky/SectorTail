'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Scheduler preview panel displaying natural language schedule descriptions and next run timestamps.
 * JA: スケジュールの自然言語による要約および次回実行予定時刻を表示するプレビューパネル。
 */

import { useEffect, useState } from 'react'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { schedulerApi } from '@/lib/api'
import {
  describeConditions,
  describeExecution,
  describeSchedule,
  formatIsoForDisplay,
  resolveEffectiveTimezone,
  serializeProfileConfig,
  type NormalizedProfileConfig,
  type SchedulerDefinitions,
} from '@/lib/scheduler'

interface Props {
  config: NormalizedProfileConfig
  serverId?: string
  servers?: Array<{ id?: string; name?: string; display_name?: string }>
  definitions?: SchedulerDefinitions | null
  /**
   * EN: True for global admin view; false for single-server scheduler.
   * JA: グローバル管理者画面の場合は true、個別サーバー単位画面の場合は false。
   */
  isAdminMode?: boolean
}

export default function SchedulerPreviewPanel({ config, serverId, servers, definitions, isAdminMode = true }: Props) {
  const { t } = useI18n()
  const { timezone: globalTz } = useAppSettings()
  const [nextRuns, setNextRuns] = useState<string[]>([])
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    const run = async () => {
      try {
        const res = await schedulerApi.preview({
          trigger_type: 'composite',
          trigger_config: serializeProfileConfig(config),
          server_id: serverId || null,
          count: 5,
        })
        if (!cancelled) {
          setNextRuns(res.data.next_runs || [])
          setError(null)
        }
      } catch {
        if (!cancelled) setError('preview_failed')
      }
    }
    void run()
    return () => {
      cancelled = true
    }
  }, [config, serverId])

  // EN: Pass `globalTimezone` so one-shot schedules format wall-clock time in the target timezone.
  // JA: once の日時文を対象 TZ の壁時計で表示するため `globalTimezone` を渡す。
  const scheduleText = describeSchedule(t, config.schedule, { globalTimezone: globalTz })
  const condText = describeConditions(t, config.conditions, definitions || undefined, servers)
  // EN: Omit `includeServerTags` lines when scoping to an individual server.
  // JA: サーバー単位設定時は include/exclude tags の要約行を抑制する。
  const execTexts = describeExecution(t, config.execution, { includeServerTags: isAdminMode })

  return (
    <div className="space-y-2 rounded-2xl bg-gradient-to-br from-pastel-pink/10 via-white to-pastel-blue/10 p-3 dark:from-dream-bg dark:via-dream-surface dark:to-dream-bg">
      <div>
        <div className="text-xs font-bold text-gray-500">{t('scheduler.preview.schedule')}</div>
        <p className="break-words text-sm text-gray-700 dark:text-gray-200">{scheduleText}</p>
      </div>
      <div>
        <div className="text-xs font-bold text-gray-500">{t('scheduler.preview.conditions')}</div>
        <p className="break-words text-sm text-gray-700 dark:text-gray-200">{condText}</p>
      </div>
      {execTexts.length > 0 && (
        <div>
          <div className="text-xs font-bold text-gray-500">{t('scheduler.preview.execution')}</div>
          <ul className="list-disc pl-4 text-sm text-gray-700 dark:text-gray-200">
            {execTexts.map((line, i) => (
              <li key={i} className="break-words">
                {line}
              </li>
            ))}
          </ul>
        </div>
      )}
      <div>
        <div className="text-xs font-bold text-gray-500">{t('scheduler.next_runs')}</div>
        {error ? (
          <p className="text-xs text-red-400">{t('scheduler.preview.error')}</p>
        ) : nextRuns.length === 0 ? (
          <p className="text-xs text-gray-400">{t('scheduler.next_runs_empty')}</p>
        ) : (
          <ul className="space-y-1 text-xs text-gray-600 dark:text-gray-300">
            {nextRuns.map((iso) => {
              // [日時ズレ修正] backend は UTC ISO を返すため、UI 側で対象 TZ の壁時計に整形して表示する。
              const tz = resolveEffectiveTimezone(config.schedule.timezone, globalTz)
              return (
                <li key={iso} className="break-all font-mono">
                  {formatIsoForDisplay(iso, tz)}
                </li>
              )
            })}
          </ul>
        )}
      </div>
    </div>
  )
}
