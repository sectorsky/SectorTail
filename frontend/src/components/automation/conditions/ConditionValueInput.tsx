'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Condition value input switching between boolean, enum, numeric, percent, and string editors.
 * JA: 真偽値、列挙型、数値、百分率、および文字列入力を切り替える条件値入力コンポーネント。
 */

import Tooltip from '@/components/Tooltip'
import type { ConditionKindDef, ConditionLeaf } from '@/lib/automation'

interface Props {
  leaf: ConditionLeaf
  kindDef?: ConditionKindDef
  automationProfiles?: { id: string; name: string }[]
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

function splitRefs(value: unknown): string[] {
  if (Array.isArray(value)) return value.map((v) => String(v).trim()).filter(Boolean)
  if (typeof value === 'string') return value.split(/[\s,]+/).map((v) => v.trim()).filter(Boolean)
  return []
}

export default function ConditionValueInput({
  leaf,
  kindDef,
  automationProfiles = [],
  onChange,
  t,
  inputCls,
  placeholder,
  example,
}: Props) {
  const valueType = (kindDef?.value_type as string) || 'string'
  const isBool = valueType === 'bool'
  const isEnum = valueType === 'enum' && !['one_of', 'none_of'].includes(leaf.operator)
  const isNumeric = valueType === 'number' || valueType === 'percent'
  const isTimeRange = valueType === 'time_range'
  const isTaskRef = valueType === 'task_ref'
  const isTaskRefList = valueType === 'task_ref_list'
  const unit = kindDef?.unit || (valueType === 'percent' ? '%' : '')
  const choices = kindDef?.value_choices ?? []

  return (
    <div className="flex min-w-0 flex-1 basis-32 items-center gap-1">
      {isBool && (
        <select
          value={String(leaf.value ?? 'true')}
          onChange={(e) => onChange({ value: e.target.value === 'true' })}
          className={`${inputCls} w-full flex-1`}
        >
          <option value="true">{t('automation.value.bool_true')}</option>
          <option value="false">{t('automation.value.bool_false')}</option>
        </select>
      )}
      {isTimeRange && (
        <>
          <input type="time" value={String(leaf.value ?? '')} onChange={(e) => onChange({ value: e.target.value })} aria-label={t('automation.time_range.start')} className={`${inputCls} flex-1`} />
          <span className="shrink-0 text-sm text-gray-600 dark:text-gray-300">–</span>
          <input type="time" value={String(leaf.value2 ?? '')} onChange={(e) => onChange({ value2: e.target.value })} aria-label={t('automation.time_range.end')} className={`${inputCls} flex-1`} />
        </>
      )}
      {isEnum && (
        <select
          value={String(leaf.value ?? '')}
          onChange={(e) => onChange({ value: e.target.value })}
          className={`${inputCls} w-full flex-1`}
        >
          {choices.map((c) => (
            <option key={c} value={c}>
              {tOrEmpty(t, `automation.value.${leaf.category}.${leaf.kind}.${c}`) || c}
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
          {unit && <span className="shrink-0 text-sm font-bold text-gray-400">{unit}</span>}
        </>
      )}
      {isTaskRef && (
        automationProfiles.length > 0 ? (
          <select
            value={String(leaf.value ?? '')}
            onChange={(e) => onChange({ value: e.target.value })}
            className={`${inputCls} w-full flex-1`}
          >
            <option value="">{tOrEmpty(t, kindDef?.placeholder_key) || t('automation.task_ref_placeholder')}</option>
            {automationProfiles.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} ({p.id})
              </option>
            ))}
            {leaf.value && !automationProfiles.some((p) => p.id === String(leaf.value)) && (
              <option value={String(leaf.value)}>{String(leaf.value)}</option>
            )}
          </select>
        ) : (
          <input
            value={leaf.value ?? ''}
            onChange={(e) => onChange({ value: e.target.value })}
            placeholder={
              tOrEmpty(t, kindDef?.placeholder_key) || t('automation.task_ref_placeholder')
            }
            className={`${inputCls} w-full flex-1`}
          />
        )
      )}
      {isTaskRefList && (
        <div className="w-full flex-1 space-y-1.5">
          {automationProfiles.length > 0 && (
            <div className="flex flex-wrap gap-1">
              {automationProfiles.map((p) => {
                const selectedIds = splitRefs(leaf.value)
                const active = selectedIds.includes(p.id)
                return (
                  <button
                    key={p.id}
                    type="button"
                    onClick={() => {
                      const next = active
                        ? selectedIds.filter((id) => id !== p.id)
                        : [...selectedIds, p.id]
                      onChange({ value: next.join(', ') })
                    }}
                    className={`rounded-xl border min-h-9 px-3 py-1 text-sm font-bold transition ${
                      active
                        ? 'border-pastel-purple bg-pastel-purple/25 text-purple-800 dark:border-dream-neon-purple dark:bg-dream-neon-purple/25 dark:text-white'
                        : 'border-pastel-blue/30 bg-white text-gray-600 hover:bg-pastel-blue/10 dark:border-dream-border dark:bg-dream-surface dark:text-gray-300'
                    }`}
                  >
                    {p.name}
                  </button>
                )
              })}
            </div>
          )}
          <input
            value={Array.isArray(leaf.value) ? leaf.value.join(', ') : (leaf.value ?? '')}
            onChange={(e) => onChange({ value: e.target.value })}
            placeholder={
              tOrEmpty(t, kindDef?.placeholder_key) || t('automation.task_ref_list_placeholder')
            }
            className={`${inputCls} w-full`}
          />
        </div>
      )}
      {!isBool && !isTimeRange && !isEnum && !isNumeric && !isTaskRef && !isTaskRefList && (
        <input
          value={Array.isArray(leaf.value) ? leaf.value.join(', ') : (leaf.value ?? '')}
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
          placeholder={t('automation.value2_placeholder')}
          className={`${inputCls} w-20 shrink-0`}
        />
      )}
      {example && <Tooltip text={example} ariaLabel={t('automation.tooltip_aria_value')} />}
    </div>
  )
}
