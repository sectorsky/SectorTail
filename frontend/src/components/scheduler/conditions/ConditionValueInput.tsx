'use client'

/**
 * EN: Condition value input switching between boolean, enum, numeric, percent, and string editors.
 * JA: 真偽値、列挙型、数値、百分率、および文字列入力を切り替える条件値入力コンポーネント。
 */

import Tooltip from '@/components/Tooltip'
import type { ConditionKindDef, ConditionLeaf } from '@/lib/scheduler'

interface Props {
  leaf: ConditionLeaf
  kindDef?: ConditionKindDef
  onChange: (patch: Partial<ConditionLeaf>) => void
  t: (key: string) => string
  inputCls: string
  placeholder: string
  example: string
}

function tOrEmpty(t: (k: string) => string, key?: string): string {
  if (!key) return ''
  const v = t(key)
  return v && v !== key ? v : ''
}

export default function ConditionValueInput({
  leaf,
  kindDef,
  onChange,
  t,
  inputCls,
  placeholder,
  example,
}: Props) {
  const valueType = (kindDef?.value_type as string) || 'string'
  const isBool = valueType === 'bool'
  const isEnum = valueType === 'enum'
  const isNumeric = valueType === 'number' || valueType === 'percent'
  const isTaskRef = valueType === 'task_ref'
  const isTaskRefList = valueType === 'task_ref_list'
  const unit = kindDef?.unit || (valueType === 'percent' ? '%' : '')
  const choices = kindDef?.value_choices ?? []

  return (
    <div className="flex min-w-0 flex-1 basis-32 items-center gap-1">
      {isBool && (
        <select
          value={String(leaf.value ?? 'true')}
          onChange={(e) => onChange({ value: e.target.value })}
          className={`${inputCls} w-full flex-1`}
        >
          <option value="true">{t('scheduler.value.bool_true')}</option>
          <option value="false">{t('scheduler.value.bool_false')}</option>
        </select>
      )}
      {isEnum && (
        <select
          value={String(leaf.value ?? '')}
          onChange={(e) => onChange({ value: e.target.value })}
          className={`${inputCls} w-full flex-1`}
        >
          {choices.map((c) => (
            <option key={c} value={c}>
              {tOrEmpty(t, `scheduler.value.${leaf.category}.${leaf.kind}.${c}`) || c}
            </option>
          ))}
        </select>
      )}
      {isNumeric && (
        <>
          <input
            type="number"
            value={leaf.value ?? ''}
            onChange={(e) => onChange({ value: e.target.value })}
            placeholder={placeholder}
            className={`${inputCls} w-full flex-1`}
          />
          {unit && <span className="shrink-0 text-xs font-bold text-gray-400">{unit}</span>}
        </>
      )}
      {isTaskRef && (
        <input
          value={leaf.value ?? ''}
          onChange={(e) => onChange({ value: e.target.value })}
          placeholder={
            tOrEmpty(t, kindDef?.placeholder_key) || t('scheduler.task_ref_placeholder')
          }
          className={`${inputCls} w-full flex-1`}
        />
      )}
      {isTaskRefList && (
        <input
          value={leaf.value ?? ''}
          onChange={(e) => onChange({ value: e.target.value })}
          placeholder={
            tOrEmpty(t, kindDef?.placeholder_key) || t('scheduler.task_ref_list_placeholder')
          }
          className={`${inputCls} w-full flex-1`}
        />
      )}
      {!isBool && !isEnum && !isNumeric && !isTaskRef && !isTaskRefList && (
        <input
          value={leaf.value ?? ''}
          onChange={(e) => onChange({ value: e.target.value })}
          placeholder={placeholder}
          className={`${inputCls} w-full flex-1`}
        />
      )}
      {(leaf.operator === 'between' || leaf.operator === 'not_between') && isNumeric && (
        <input
          type="number"
          value={leaf.value2 ?? ''}
          onChange={(e) => onChange({ value2: e.target.value })}
          placeholder={t('scheduler.value2_placeholder')}
          className={`${inputCls} w-20 shrink-0`}
        />
      )}
      {example && <Tooltip text={example} ariaLabel={t('scheduler.tooltip_aria_value')} />}
    </div>
  )
}
