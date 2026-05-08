/**
 * ConditionLeaf の時間修飾子 (継続秒 / 以内秒 / クールダウン秒 /
 * 発生回数 / 集計窓 / 状態変化エッジ) のパネル UI。
 *
 * ConditionRow の「修飾子」ボタンを開くと表示される。
 */
'use client'
import Tooltip from '@/components/Tooltip'
import type { ConditionLeaf, SchedulerDefinitions } from '@/lib/scheduler'

interface Props {
  leaf: ConditionLeaf
  defs: SchedulerDefinitions
  onChange: (patch: Partial<ConditionLeaf>) => void
  t: (key: string) => string
  inputCls: string
}

export default function ConditionModifierPanel({ leaf, defs, onChange, t, inputCls }: Props) {
  return (
    <div className="mt-2 grid gap-2 rounded-2xl bg-pastel-blue/10 p-2 text-xs dark:bg-dream-bg/40 sm:grid-cols-2 md:grid-cols-3">
      <label className="flex min-w-0 items-center gap-1">
        <span className="text-gray-500">{t('scheduler.duration_seconds')}</span>
        <Tooltip text={t('scheduler.duration_seconds_help')} />
        <input
          type="number"
          min={0}
          value={leaf.duration_seconds || 0}
          onChange={(e) => onChange({ duration_seconds: Number(e.target.value) })}
          className={`${inputCls} ml-auto w-20`}
        />
      </label>
      <label className="flex min-w-0 items-center gap-1">
        <span className="text-gray-500">{t('scheduler.within_seconds')}</span>
        <Tooltip text={t('scheduler.within_seconds_help')} />
        <input
          type="number"
          min={0}
          value={leaf.within_seconds || 0}
          onChange={(e) => onChange({ within_seconds: Number(e.target.value) })}
          className={`${inputCls} ml-auto w-20`}
        />
      </label>
      <label className="flex min-w-0 items-center gap-1">
        <span className="text-gray-500">{t('scheduler.cooldown_seconds')}</span>
        <Tooltip text={t('scheduler.cooldown_seconds_help')} />
        <input
          type="number"
          min={0}
          value={leaf.cooldown_seconds || 0}
          onChange={(e) => onChange({ cooldown_seconds: Number(e.target.value) })}
          className={`${inputCls} ml-auto w-20`}
        />
      </label>
      <label className="flex min-w-0 items-center gap-1">
        <span className="text-gray-500">{t('scheduler.occurrences')}</span>
        <Tooltip text={t('scheduler.occurrences_help')} />
        <input
          type="number"
          min={0}
          value={leaf.occurrences || 0}
          onChange={(e) => onChange({ occurrences: Number(e.target.value) })}
          className={`${inputCls} ml-auto w-20`}
        />
      </label>
      <label className="flex min-w-0 items-center gap-1">
        <span className="text-gray-500">{t('scheduler.occurrences_window')}</span>
        <Tooltip text={t('scheduler.occurrences_window_help')} />
        <input
          type="number"
          min={0}
          value={leaf.occurrences_window_seconds || 0}
          onChange={(e) =>
            onChange({ occurrences_window_seconds: Number(e.target.value) })
          }
          className={`${inputCls} ml-auto w-20`}
        />
      </label>
      <label className="flex min-w-0 items-center gap-1">
        <span className="text-gray-500">{t('scheduler.edge_label')}</span>
        <Tooltip text={t('scheduler.edge_help')} />
        <select
          value={leaf.edge || ''}
          onChange={(e) => onChange({ edge: e.target.value })}
          className={`${inputCls} ml-auto`}
        >
          {defs.edges.map((e) => (
            <option key={e.id} value={e.id}>
              {t(e.label_key)}
            </option>
          ))}
        </select>
      </label>
    </div>
  )
}
