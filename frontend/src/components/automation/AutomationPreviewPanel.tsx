'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Live summary of the edited automation showing its trigger, conditions, and next scheduled runs.
 * JA: 編集中のオートメーションをトリガー・条件の順に要約し、次回実行予定を表示するパネル。
 */

import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import {
  describeConditions,
  describeExecution,
  describeTrigger,
  formatIsoForDisplay,
  resolveEffectiveTimezone,
  type AutomationDefinition,
  type AutomationDefinitions,
} from '@/lib/automation'

interface Props {
  definition: AutomationDefinition
  definitions: AutomationDefinitions | null
  servers: Array<{ id?: string; name?: string; display_name?: string }>
  nextRuns: string[]
  hasError: boolean
  isAdminMode: boolean
}

export default function AutomationPreviewPanel({ definition, definitions, servers, nextRuns, hasError, isAdminMode }: Props) {
  const { t } = useI18n()
  const { timezone: globalTz } = useAppSettings()
  const { trigger, conditions, execution } = definition
  const defs = definitions ?? undefined
  const visibleServers = isAdminMode ? servers : undefined
  const executionTexts = describeExecution(t, execution, { includeServerTags: isAdminMode })
  const timezone = resolveEffectiveTimezone(trigger.type === 'schedule' ? trigger.timezone : '', globalTz)

  return (
    <div className="space-y-3 rounded-3xl bg-pastel-blue/15 p-4 dark:bg-dream-bg/60">
      <h3 className="text-base font-extrabold text-gray-800 dark:text-white">{t('automation.preview.title')}</h3>
      <section>
        <h4 className="text-sm font-bold text-gray-600 dark:text-gray-300">{t('automation.tab_trigger')}</h4>
        <p className="break-words text-sm font-semibold text-gray-800 dark:text-gray-100">
          {describeTrigger(t, trigger, { globalTimezone: globalTz, defs, servers: visibleServers })}
        </p>
      </section>
      <section>
        <h4 className="text-sm font-bold text-gray-600 dark:text-gray-300">{t('automation.tab_conditions')}</h4>
        <p className="break-words text-sm font-semibold text-gray-800 dark:text-gray-100">{describeConditions(t, conditions, defs, visibleServers)}</p>
      </section>
      {executionTexts.length > 0 && (
        <section>
          <h4 className="text-sm font-bold text-gray-600 dark:text-gray-300">{t('automation.preview.execution')}</h4>
          <ul className="list-disc pl-4 text-sm text-gray-700 dark:text-gray-200">
            {executionTexts.map((line) => (
              <li key={line} className="break-words">{line}</li>
            ))}
          </ul>
        </section>
      )}
      {trigger.type === 'schedule' && trigger.kind !== 'manual' && (
        <section>
          <h4 className="text-sm font-bold text-gray-600 dark:text-gray-300">{t('automation.next_runs')}</h4>
          {hasError ? (
            <p className="text-sm text-red-400">{t('automation.preview.error')}</p>
          ) : nextRuns.length === 0 ? (
            <p className="text-sm text-gray-600 dark:text-gray-300">{t('automation.next_runs_empty')}</p>
          ) : (
            <ul className="space-y-1 text-sm text-gray-600 dark:text-gray-300">
              {nextRuns.map((iso) => (
                <li key={iso} className="break-all font-mono">{formatIsoForDisplay(iso, timezone)}</li>
              ))}
            </ul>
          )}
        </section>
      )}
    </div>
  )
}
