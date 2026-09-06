/**
 * 単一条件 (ConditionLeaf) の編集行 UI。
 * カテゴリ → 条件種別 → 演算子 → 値 → 時間修飾 → 反転 を 1 行で扱う。
 *
 * [今回修正]
 *  ・「実装困難 (implementable=false)」の警告 / ⚠ 表記を完全に削除。
 *    そもそも UI に出してはいけない条件は definitions から削除済み。
 *  ・Tooltip text に \n を埋めず、本文だけを渡す (Tooltip 側で空白整形)。
 *  ・値入力部 / 修飾子セクションをサブコンポーネント
 *    (ConditionValueInput / ConditionModifierPanel) に分割し、可読性を維持。
 *  ・レスポンシブ崩れ防止のため、各セルに min-w-0 + flex-1 を維持。
 */
'use client'
import { Trash2, ChevronDown, ChevronRight } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useI18n } from '@/contexts/I18nContext'
import Tooltip from '@/components/Tooltip'
import type {
  ConditionKindDef,
  ConditionLeaf,
  OperatorDef,
  SchedulerDefinitions,
} from '@/lib/scheduler'
import ConditionValueInput from './ConditionValueInput'
import ConditionModifierPanel from './ConditionModifierPanel'

interface Props {
  leaf: ConditionLeaf
  defs: SchedulerDefinitions
  onChange: (next: ConditionLeaf) => void
  onRemove: () => void
}

const INPUT_CLS =
  'rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-1.5 text-xs text-gray-700 outline-none focus:border-pastel-blue dark:border-dream-border dark:bg-dream-surface dark:text-white disabled:opacity-50 disabled:cursor-not-allowed min-w-0 max-w-full'

function tOrEmpty(t: (k: string) => string, key?: string): string {
  if (!key) return ''
  const v = t(key)
  return v && v !== key ? v : ''
}

export default function ConditionRow({ leaf, defs, onChange, onRemove }: Props) {
  const { t } = useI18n()
  const [showAdv, setShowAdv] = useState(false)

  const categoryKinds = useMemo<ConditionKindDef[]>(
    () => defs.condition_kinds.filter((k) => k.category === leaf.category),
    [defs, leaf.category],
  )
  const operators = useMemo<OperatorDef[]>(() => defs.operators, [defs])
  const currentKindDef = useMemo<ConditionKindDef | undefined>(
    () => defs.condition_kinds.find((k) => k.category === leaf.category && k.id === leaf.kind),
    [defs, leaf.category, leaf.kind],
  )
  const currentCatDef = useMemo(
    () => defs.categories.find((c) => c.id === leaf.category),
    [defs, leaf.category],
  )

  const valueType = (currentKindDef?.value_type as string) || 'string'
  const isEvent = valueType === 'event'
  const isBool = valueType === 'bool'
  const isEnum = valueType === 'enum'
  const isNumeric = valueType === 'number' || valueType === 'percent'

  const update = (patch: Partial<ConditionLeaf>) => onChange({ ...leaf, ...patch })

  const onKindChange = (newKindId: string) => {
    const k = categoryKinds.find((x) => x.id === newKindId)
    if (!k) {
      update({ kind: newKindId })
      return
    }
    const vt = (k.value_type as string) || 'string'
    let nextOp = k.default_op || leaf.operator
    if (vt === 'event') nextOp = 'occurred'
    let nextValue: any = leaf.value
    if (vt === 'event') nextValue = ''
    else if (vt === 'enum') nextValue = (k.value_choices && k.value_choices[0]) || ''
    else if (vt === 'bool') nextValue = 'true'
    update({ kind: newKindId, operator: nextOp, value: nextValue, value2: '' })
  }

  const filteredOperators = useMemo<OperatorDef[]>(() => {
    if (isEvent) return operators.filter((o) => o.id === 'occurred')
    if (isBool || isEnum)
      return operators.filter((o) => ['eq', 'ne', 'one_of', 'none_of'].includes(o.id))
    if (isNumeric)
      return operators.filter((o) =>
        ['eq', 'ne', 'ge', 'le', 'gt', 'lt', 'between', 'not_between'].includes(o.id),
      )
    if (valueType === 'task_ref' || valueType === 'task_ref_list') {
      return operators.filter((o) => ['eq', 'ne', 'one_of', 'none_of'].includes(o.id))
    }
    return operators.filter((o) => o.id !== 'occurred')
  }, [operators, isEvent, isBool, isEnum, isNumeric, valueType])

  const kindLabel = currentKindDef ? t(currentKindDef.label_key) : leaf.kind
  const kindTip = tOrEmpty(t, currentKindDef?.description_key) || kindLabel
  const kindExample = tOrEmpty(t, currentKindDef?.example_key)
  const kindPlaceholder =
    tOrEmpty(t, currentKindDef?.placeholder_key) || t('scheduler.value_placeholder')
  const catTip = tOrEmpty(t, currentCatDef?.description_key)

  return (
    <div className="rounded-2xl border border-pastel-blue/30 bg-white/70 p-3 dark:border-dream-border dark:bg-dream-bg/60">
      <div className="flex flex-wrap items-center gap-2">
        {/* カテゴリ */}
        <div className="flex min-w-0 items-center gap-1">
          <select
            value={leaf.category}
            onChange={(e) => {
              const newCat = e.target.value
              const firstKind = defs.condition_kinds.find((k) => k.category === newCat)
              const vt = (firstKind?.value_type as string) || 'string'
              let nextOp = firstKind?.default_op || 'eq'
              if (vt === 'event') nextOp = 'occurred'
              let nextValue: any = ''
              if (vt === 'enum')
                nextValue = (firstKind?.value_choices && firstKind.value_choices[0]) || ''
              if (vt === 'bool') nextValue = 'true'
              update({
                category: newCat,
                kind: firstKind?.id || '',
                operator: nextOp,
                value: nextValue,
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
          <Tooltip text={catTip} ariaLabel={t('scheduler.tooltip_aria_category')} />
        </div>

        {/* トリガー (条件種別) */}
        <div className="flex min-w-0 items-center gap-1">
          <select
            value={leaf.kind}
            onChange={(e) => onKindChange(e.target.value)}
            className={INPUT_CLS}
          >
            {categoryKinds.map((k) => (
              <option key={k.id} value={k.id}>
                {t(k.label_key)}
              </option>
            ))}
          </select>
          <Tooltip
            text={kindTip}
            example={kindExample}
            ariaLabel={t('scheduler.tooltip_aria_trigger')}
          />
        </div>

        {/* 比較条件 */}
        {!isEvent && (
          <div className="flex min-w-0 items-center gap-1">
            <select
              value={leaf.operator}
              onChange={(e) => update({ operator: e.target.value })}
              className={INPUT_CLS}
            >
              {filteredOperators.map((o) => (
                <option key={o.id} value={o.id}>
                  {t(o.label_key)}
                </option>
              ))}
            </select>
            <Tooltip
              text={
                tOrEmpty(t, `scheduler.op_desc.${leaf.operator}`) ||
                t(`scheduler.op.${leaf.operator}`)
              }
              ariaLabel={t('scheduler.tooltip_aria_operator')}
            />
          </div>
        )}

        {/* 値入力 */}
        {!isEvent && (
          <ConditionValueInput
            leaf={leaf}
            kindDef={currentKindDef}
            onChange={update}
            t={t}
            inputCls={INPUT_CLS}
            placeholder={kindPlaceholder}
            example={kindExample}
          />
        )}

        {isEvent && (
          <span className="text-xs text-gray-400">{t('scheduler.value_event_hint')}</span>
        )}

        {/* 反転 */}
        <label className="flex items-center gap-1 text-xs text-gray-500 dark:text-gray-300">
          <input
            type="checkbox"
            checked={!!leaf.negate}
            onChange={(e) => update({ negate: e.target.checked })}
            className="h-4 w-4 accent-pink-500"
          />
          {t('scheduler.negate')}
          <Tooltip text={t('scheduler.negate_help')} ariaLabel={t('scheduler.tooltip_aria_negate')} />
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
          aria-label={t('common.delete')}
        >
          <Trash2 size={14} />
        </button>
      </div>

      {showAdv && (
        <ConditionModifierPanel
          leaf={leaf}
          defs={defs}
          onChange={update}
          t={t}
          inputCls={INPUT_CLS}
        />
      )}
    </div>
  )
}
