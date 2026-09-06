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
 *
 * [今回修正 — 数値欄の値削除許容]
 *  ・retry_count / retry_interval_seconds / timeout_seconds は旧実装で
 *      onChange={e => onChange({ x: Math.max(0, Number(e.target.value) || 0) })}
 *    のパターンになっており、空欄入力時に Number('') = 0 が即時に
 *    親 task state へ流れ込み、結果 0 に巻き戻る UX バグがあった。
 *  ・共通 NumberDraftInput に置換し、編集中は空欄を保持できるようにする。
 *    数値として解釈できたときだけ task[key] に number として反映する。
 *  ・「0 = 再試行なし / タイムアウト無制限」の意味は維持。
 *  ・保存時の最終チェック (必須項目があれば) は SchedulerProfileModal の
 *    submit ハンドラ側で行う方針 (= 入力中の空値は許容)。
 */
'use client'
import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
import type { SchedulerTaskItem } from '@/lib/scheduler/taskTypes'
import NumberDraftInput from '../NumberDraftInput'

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
          {/*
            [今回修正] 旧 Math.max(0, Number(...) || 0) から NumberDraftInput に置換。
            空欄を保持しつつ、有効数値だけ親に反映。
          */}
          <NumberDraftInput
            value={task.retry_count}
            onChange={(n) => onChange({ retry_count: n })}
            min={0}
            className={INPUT_CLS}
            placeholder="0"
            ariaLabel={t('scheduler.task_retry_count')}
          />
        </div>

        <div className="min-w-0">
          <label className="mb-1 flex items-center gap-1 text-[11px] font-bold text-gray-500 dark:text-gray-300">
            {t('scheduler.task_retry_interval_seconds')}
            <Tooltip text={t('scheduler.task_retry_interval_seconds_tip')} />
          </label>
          <NumberDraftInput
            value={task.retry_interval_seconds}
            onChange={(n) => onChange({ retry_interval_seconds: n })}
            min={0}
            className={INPUT_CLS}
            placeholder="0"
            ariaLabel={t('scheduler.task_retry_interval_seconds')}
          />
        </div>

        <div className="min-w-0">
          <label className="mb-1 flex items-center gap-1 text-[11px] font-bold text-gray-500 dark:text-gray-300">
            {t('scheduler.task_timeout_seconds')}
            <Tooltip text={t('scheduler.task_timeout_seconds_tip')} />
          </label>
          <NumberDraftInput
            value={task.timeout_seconds}
            onChange={(n) => onChange({ timeout_seconds: n })}
            min={0}
            className={INPUT_CLS}
            placeholder={t('scheduler.task_timeout_placeholder')}
            ariaLabel={t('scheduler.task_timeout_seconds')}
          />
        </div>
      </div>
    </div>
  )
}
