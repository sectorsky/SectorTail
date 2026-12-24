'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Height-aligned common task metadata controls rendered inside the task editor accordion without double borders.
 * JA: タスク編集アコーディオン内で二重枠なし・高さ揃えで描画するタスク共通メタ設定コントロール。
 */

import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
import type { AutomationTaskItem } from '@/lib/automation/taskTypes'

import NumberDraftInput from '../NumberDraftInput'

interface Props {
  task: AutomationTaskItem
  onChange: (patch: Partial<AutomationTaskItem>) => void
}

const INPUT_CLS =
  'w-full min-w-0 rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-sm text-gray-700 outline-none focus:border-pastel-blue dark:border-dream-border dark:bg-dream-surface dark:text-white'

export default function TaskCommonMetaEditor({ task, onChange }: Props) {
  const { t } = useI18n()
  // EN: The server ignores retry and timeout for world resets, so the inputs are not offered.
  // JA: ワールドリセットの再試行とタイムアウトはサーバー側で無効になるため、入力欄を表示しない。
  const allowsRetry = task.task_type !== 'world_reset'

  return (
    <div className="space-y-2.5">
      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
        <label className="flex min-w-0 items-center gap-2 rounded-2xl border border-pastel-blue/30 bg-white/70 px-3 py-2 text-xs font-bold text-gray-700 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200">
          <input
            type="checkbox"
            checked={!!task.enabled}
            onChange={(e) => onChange({ enabled: e.target.checked })}
            className="h-4 w-4 shrink-0 accent-pink-500"
          />
          <span className="truncate">{t('automation.task_enabled')}</span>
          <span className="ml-auto shrink-0">
            <Tooltip text={t('automation.task_enabled_tip')} />
          </span>
        </label>

        <label className="flex min-w-0 items-center gap-2 rounded-2xl border border-pastel-blue/30 bg-white/70 px-3 py-2 text-xs font-bold text-gray-700 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200">
          <input
            type="checkbox"
            checked={!!task.continue_on_failure}
            onChange={(e) => onChange({ continue_on_failure: e.target.checked })}
            className="h-4 w-4 shrink-0 accent-pink-500"
          />
          <span className="truncate">{t('automation.task_continue_on_failure')}</span>
          <span className="ml-auto shrink-0">
            <Tooltip text={t('automation.task_continue_on_failure_tip')} />
          </span>
        </label>
      </div>

      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-4">
        <div className="min-w-0">
          <label className="mb-1 flex min-h-4 items-center gap-1 text-[11px] font-bold text-gray-500 dark:text-gray-300">
            <span className="truncate">{t('automation.task_label_field')}</span>
            <Tooltip text={t('automation.task_label_field_tip')} />
          </label>
          <input
            type="text"
            value={task.label ?? ''}
            onChange={(e) => onChange({ label: e.target.value })}
            className={INPUT_CLS}
            placeholder={t('automation.task_label_placeholder')}
          />
        </div>

        {allowsRetry && (<>
        <div className="min-w-0">
          <label className="mb-1 flex min-h-4 items-center gap-1 text-[11px] font-bold text-gray-500 dark:text-gray-300">
            <span className="truncate">{t('automation.task_retry_count')}</span>
            <Tooltip text={t('automation.task_retry_count_tip')} />
          </label>
          <NumberDraftInput
            value={task.retry_count}
            onChange={(n) => onChange({ retry_count: n })}
            min={0}
            className={INPUT_CLS}
            placeholder="0"
            ariaLabel={t('automation.task_retry_count')}
          />
        </div>

        <div className="min-w-0">
          <label className="mb-1 flex min-h-4 items-center gap-1 text-[11px] font-bold text-gray-500 dark:text-gray-300">
            <span className="truncate">{t('automation.task_retry_interval_seconds')}</span>
            <Tooltip text={t('automation.task_retry_interval_seconds_tip')} />
          </label>
          <NumberDraftInput
            value={task.retry_interval_seconds}
            onChange={(n) => onChange({ retry_interval_seconds: n })}
            min={0}
            className={INPUT_CLS}
            placeholder="0"
            ariaLabel={t('automation.task_retry_interval_seconds')}
          />
        </div>

        <div className="min-w-0">
          <label className="mb-1 flex min-h-4 items-center gap-1 text-[11px] font-bold text-gray-500 dark:text-gray-300">
            <span className="truncate">{t('automation.task_timeout_seconds')}</span>
            <Tooltip text={t('automation.task_timeout_seconds_tip')} />
          </label>
          <NumberDraftInput
            value={task.timeout_seconds}
            onChange={(n) => onChange({ timeout_seconds: n })}
            min={0}
            className={INPUT_CLS}
            placeholder={t('automation.task_timeout_placeholder')}
            ariaLabel={t('automation.task_timeout_seconds')}
          />
        </div>
        </>)}
      </div>
    </div>
  )
}
