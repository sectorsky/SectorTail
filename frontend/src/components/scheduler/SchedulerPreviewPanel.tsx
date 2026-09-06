/**
 * 設定中のプロファイル全体について、自然文サマリ + 次回実行予定 + 抑制メモを表示するパネル。
 * バックエンド /scheduler/preview を呼び出す。
 *
 * [今回修正]
 *  ・isAdminMode を受け取り、サーバー単位スケジューラの自然文サマリでは
 *    対象/除外サーバータグの行を出力しない (UI と整合)。
 *  ・グローバル版 (isAdminMode=true) では従来どおり出力する。
 */
'use client'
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
  definitions?: SchedulerDefinitions | null
  /** サーバー単位スケジューラでは false。未指定なら従来挙動 (グローバル版扱い)。 */
  isAdminMode?: boolean
}

export default function SchedulerPreviewPanel({ config, serverId, definitions, isAdminMode = true }: Props) {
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

  // [日時ズレ修正] once の自然文を対象 TZ の壁時計で表示するため globalTz を渡す。
  const scheduleText = describeSchedule(t, config.schedule, { globalTimezone: globalTz })
  const condText = describeConditions(t, config.conditions, definitions || undefined)
  // [今回修正] サーバー単位時は include/exclude tags の自然文行を抑制する。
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
