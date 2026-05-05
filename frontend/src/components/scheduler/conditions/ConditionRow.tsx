/**
 * 単一条件 (ConditionLeaf) の編集行 UI。
 * カテゴリ → 条件種別 → 演算子 → 値 → 時間修飾 → 反転 を 1 行で扱う。
 */
'use client'
import { Trash2, ChevronDown, ChevronRight } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useI18n } from '@/contexts/I18nContext'
import type {
  ConditionKindDef,
  ConditionLeaf,
  OperatorDef,
  SchedulerDefinitions,
} from '@/lib/scheduler'

interface Props {
  leaf: ConditionLeaf
  defs: SchedulerDefinitions
  onChange: (next: ConditionLeaf) => void
  onRemove: () => void
}

const INPUT_CLS =
  'rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-1.5 text-xs text-gray-700 outline-none focus:border-pastel-blue dark:border-dream-border dark:bg-dream-surface dark:text-white'

export default function ConditionRow({ leaf, defs, onChange, onRemove }: Props) {
  const { t } = useI18n()
  const [showAdv, setShowAdv] = useState(false)

  const categoryKinds = useMemo<ConditionKindDef[]>(
    () => defs.condition_kinds.filter((k) => k.category === leaf.category),
    [defs, leaf.category],
  )

  const operators = useMemo<OperatorDef[]>(() => defs.operators, [defs])

  const update = (patch: Partial<ConditionLeaf>) => onChange({ ...leaf, ...patch })

  return (
    <div className="rounded-2xl border border-pastel-blue/30 bg-white/70 p-3 dark:border-dream-border dark:bg-dream-bg/60">
      <div className="flex flex-wrap items-center gap-2">
        <select
          value={leaf.category}
          onChange={(e) => {
            const newCat = e.target.value
            const firstKind = defs.condition_kinds.find((k) => k.category === newCat)
            update({
              category: newCat,
              kind: firstKind?.id || '',
              operator: firstKind?.default_op || 'eq',
              value: '',
              value2: '',
            })
          }}
          className={INPUT_CLS}
        >
          {defs.categories.map((c) => (
            <option key={c.id} value={c.id}>
              {t(c.label_key)}
            </option>
          ))}
        </select>

        <select
          value={leaf.kind}
          onChange={(e) => {
            const k = categoryKinds.find((x) => x.id === e.target.value)
            update({ kind: e.target.value, operator: k?.default_op || leaf.operator })
          }}
          className={INPUT_CLS}
        >
          {categoryKinds.map((k) => (
            <option key={k.id} value={k.id}>
              {t(k.label_key)}
            </option>
          ))}
        </select>

        <select
          value={leaf.operator}
          onChange={(e) => update({ operator: e.target.value })}
          className={INPUT_CLS}
        >
          {operators.map((o) => (
            <option key={o.id} value={o.id}>
              {t(o.label_key)}
            </option>
          ))}
        </select>

        <input
          value={leaf.value ?? ''}
          onChange={(e) => update({ value: e.target.value })}
          placeholder={t('scheduler.value_placeholder')}
          className={`${INPUT_CLS} min-w-[120px] flex-1`}
        />
        {leaf.operator === 'between' || leaf.operator === 'not_between' ? (
          <input
            value={leaf.value2 ?? ''}
            onChange={(e) => update({ value2: e.target.value })}
            placeholder={t('scheduler.value2_placeholder')}
            className={`${INPUT_CLS} w-28`}
          />
        ) : null}

        <label className="flex items-center gap-1 text-xs text-gray-500 dark:text-gray-300">
          <input
            type="checkbox"
            checked={!!leaf.negate}
            onChange={(e) => update({ negate: e.target.checked })}
            className="h-4 w-4 accent-pink-500"
          />
          {t('scheduler.negate')}
        </label>

        <button
          type="button"
          onClick={() => setShowAdv((v) => !v)}
          className="rounded-xl bg-pastel-blue/15 px-2 py-1 text-xs font-bold text-gray-600 hover:bg-pastel-blue/30 dark:bg-dream-surface dark:text-gray-300"
        >
          {showAdv ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
          {t('scheduler.modifier_toggle')}
        </button>
        <button
          type="button"
          onClick={onRemove}
          className="rounded-xl px-2 py-1 text-red-400 hover:bg-red-50 dark:hover:bg-red-500/10"
          title={t('common.delete')}
        >
          <Trash2 size={14} />
        </button>
      </div>

      {showAdv && (
        <div className="mt-2 grid gap-2 rounded-2xl bg-pastel-blue/10 p-2 text-xs dark:bg-dream-bg/40 md:grid-cols-3">
          <label className="flex items-center gap-1">
            <span className="text-gray-500">{t('scheduler.duration_seconds')}</span>
            <input
              type="number"
              min={0}
              value={leaf.duration_seconds || 0}
              onChange={(e) => update({ duration_seconds: Number(e.target.value) })}
              className={`${INPUT_CLS} w-20`}
            />
          </label>
          <label className="flex items-center gap-1">
            <span className="text-gray-500">{t('scheduler.within_seconds')}</span>
            <input
              type="number"
              min={0}
              value={leaf.within_seconds || 0}
              onChange={(e) => update({ within_seconds: Number(e.target.value) })}
              className={`${INPUT_CLS} w-20`}
            />
          </label>
          <label className="flex items-center gap-1">
            <span className="text-gray-500">{t('scheduler.cooldown_seconds')}</span>
            <input
              type="number"
              min={0}
              value={leaf.cooldown_seconds || 0}
              onChange={(e) => update({ cooldown_seconds: Number(e.target.value) })}
              className={`${INPUT_CLS} w-20`}
            />
          </label>
          <label className="flex items-center gap-1">
            <span className="text-gray-500">{t('scheduler.occurrences')}</span>
            <input
              type="number"
              min={0}
              value={leaf.occurrences || 0}
              onChange={(e) => update({ occurrences: Number(e.target.value) })}
              className={`${INPUT_CLS} w-20`}
            />
          </label>
          <label className="flex items-center gap-1">
            <span className="text-gray-500">{t('scheduler.occurrences_window')}</span>
            <input
              type="number"
              min={0}
              value={leaf.occurrences_window_seconds || 0}
              onChange={(e) => update({ occurrences_window_seconds: Number(e.target.value) })}
              className={`${INPUT_CLS} w-20`}
            />
          </label>
          <label className="flex items-center gap-1">
            <span className="text-gray-500">{t('scheduler.edge_label')}</span>
            <select
              value={leaf.edge || ''}
              onChange={(e) => update({ edge: e.target.value })}
              className={INPUT_CLS}
            >
              {defs.edges.map((e) => (
                <option key={e.id} value={e.id}>
                  {t(e.label_key)}
                </option>
              ))}
            </select>
          </label>
        </div>
      )}
    </div>
  )
}
