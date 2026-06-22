/**
 * スケジューラ「タスク」タブ拡張 第1回 — 共通メタ編集 UI。
 *
 * 1 タスクごとの共通項目を編集する:
 *   - 有効/無効
 *   - 失敗時継続可否
 *   - 再試行回数 / 再試行間隔 (秒)
 *   - タイムアウト (秒) — 0 = 無制限
 *   - ラベル (任意)
 *
 * 並び順 (drag/move) と削除は親側 (TaskItemEditor) が担当する。
 * Tooltip は既存の @/components/Tooltip を流用する (新規実装しない)。
 */
'use client'
import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
import type { SchedulerTaskItem } from '@/lib/scheduler/taskTypes'

interface Props {
  task: SchedulerTaskItem
  onChange: (patch: Partial<SchedulerTaskItem>) => void
}

const INPUT_CLS =
  'w-full min-w-0 rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-sm text-gray-700 outline-none focus:border-pastel-blue dark:border-dream-border dark:bg-dream-surface dark:text-white'

export default function TaskCommonMetaEditor({ task, onChange }: Props) {
  const { t } = useI18n()

  return (
    <div className="rounded-2xl border border-pastel-blue/20 bg-white/50 p-3 dark:border-dream-border dark:bg-dream-bg/40">
      <div className="mb-2 flex items-center gap-1 text-[11px] font-black uppercase text-gray-500 dark:text-gray-300">
        <span>{t('scheduler.task_common_meta')}</span>
        <Tooltip text={t('scheduler.task_common_meta_tip')} />
      </div>

      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
        <label className="flex items-center gap-2 rounded-2xl border border-pastel-blue/30 bg-white/70 px-3 py-2 text-xs font-bold text-gray-700 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200">
          <input
            type="checkbox"
            checked={!!task.enabled}
            onChange={(e) => onChange({ enabled: e.target.checked })}
            className="h-4 w-4 accent-pink-500"
          />
          <span>{t('scheduler.task_enabled')}</span>
          <Tooltip text={t('scheduler.task_enabled_tip')} />
        </label>

        <label className="flex items-center gap-2 rounded-2xl border border-pastel-blue/30 bg-white/70 px-3 py-2 text-xs font-bold text-gray-700 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200">
          <input
            type="checkbox"
            checked={!!task.continue_on_failure}
            onChange={(e) => onChange({ continue_on_failure: e.target.checked })}
            className="h-4 w-4 accent-pink-500"
          />
          <span>{t('scheduler.task_continue_on_failure')}</span>
          <Tooltip text={t('scheduler.task_continue_on_failure_tip')} />
        </label>

        <div className="min-w-0">
          <label className="mb-1 flex items-center gap-1 text-[11px] font-bold text-gray-500 dark:text-gray-300">
            {t('scheduler.task_label_field')}
            <Tooltip text={t('scheduler.task_label_field_tip')} />
          </label>
          <input
            type="text"
            value={task.label ?? ''}
            onChange={(e) => onChange({ label: e.target.value })}
            className={INPUT_CLS}
            placeholder={t('scheduler.task_label_placeholder')}
          />
        </div>

        <div className="min-w-0">
          <label className="mb-1 flex items-center gap-1 text-[11px] font-bold text-gray-500 dark:text-gray-300">
            {t('scheduler.task_retry_count')}
            <Tooltip text={t('scheduler.task_retry_count_tip')} />
          </label>
          <input
            type="number"
            min={0}
            value={task.retry_count}
            onChange={(e) => onChange({ retry_count: Math.max(0, Number(e.target.value) || 0) })}
            className={INPUT_CLS}
          />
        </div>

        <div className="min-w-0">
          <label className="mb-1 flex items-center gap-1 text-[11px] font-bold text-gray-500 dark:text-gray-300">
            {t('scheduler.task_retry_interval_seconds')}
            <Tooltip text={t('scheduler.task_retry_interval_seconds_tip')} />
          </label>
          <input
            type="number"
            min={0}
            value={task.retry_interval_seconds}
            onChange={(e) =>
              onChange({ retry_interval_seconds: Math.max(0, Number(e.target.value) || 0) })
            }
            className={INPUT_CLS}
          />
        </div>

        <div className="min-w-0">
          <label className="mb-1 flex items-center gap-1 text-[11px] font-bold text-gray-500 dark:text-gray-300">
            {t('scheduler.task_timeout_seconds')}
            <Tooltip text={t('scheduler.task_timeout_seconds_tip')} />
          </label>
          <input
            type="number"
            min={0}
            value={task.timeout_seconds}
            onChange={(e) =>
              onChange({ timeout_seconds: Math.max(0, Number(e.target.value) || 0) })
            }
            className={INPUT_CLS}
            placeholder={t('scheduler.task_timeout_placeholder')}
          />
        </div>
      </div>
    </div>
  )
}
