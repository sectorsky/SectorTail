'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Editor row for one condition: a state check, or whether an event occurred recently.
 * JA: 条件 1 件の編集行。状態チェック、または直近のイベント発生有無を設定する。
 */

import { ChevronDown, ChevronRight, Trash2 } from 'lucide-react'
import { useMemo, useState } from 'react'

import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
import {
  newConditionLeaf,
  newRecentEventLeaf,
  RECENT_EVENT_CATEGORY,
  type AutomationDefinitions,
  type AutomationProfileLite,
  type ConditionKindDef,
  type ConditionLeaf,
} from '@/lib/automation'
import ServerPicker, { type ServerOption } from '../trigger/ServerPicker'
import ConditionModifierPanel from './ConditionModifierPanel'
import ConditionValueInput from './ConditionValueInput'
import RecentEventFields from './RecentEventFields'

interface Props {
  leaf: ConditionLeaf
  defs: AutomationDefinitions
  automationProfiles?: AutomationProfileLite[]
  servers?: ServerOption[]
  serverId?: string
  allowEdge?: boolean
  onChange: (next: ConditionLeaf) => void
  onRemove: () => void
}

const INPUT_CLS =
  'rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-1.5 text-xs text-gray-700 outline-none focus:border-pastel-blue dark:border-dream-border dark:bg-dream-surface dark:text-white disabled:opacity-50 disabled:cursor-not-allowed min-w-0 max-w-full'

const NUMERIC_OPERATORS = ['eq', 'ne', 'ge', 'le', 'gt', 'lt', 'between', 'not_between']
const CHOICE_OPERATORS = ['eq', 'ne']

function initialValue(kind?: ConditionKindDef): Pick<ConditionLeaf, 'value' | 'value2'> {
  if (kind?.value_type === 'enum') return { value: kind.value_choices?.[0] ?? '', value2: null }
  if (kind?.value_type === 'bool') return { value: true, value2: null }
  if (kind?.value_type === 'time_range') return { value: '22:00', value2: '06:00' }
  return { value: '', value2: null }
}

function tOrEmpty(t: (k: string) => string, key?: string): string {
  if (!key) return ''
  const v = t(key)
  return v && v !== key ? v : ''
}

export default function ConditionRow({
  leaf,
  defs,
  automationProfiles = [],
  servers = [],
  serverId,
  allowEdge = false,
  onChange,
  onRemove,
}: Props) {
  const { t } = useI18n()
  const [showAdv, setShowAdv] = useState(Boolean(leaf.duration_seconds || leaf.debounce_seconds || leaf.edge))
  const isEvent = leaf.category === RECENT_EVENT_CATEGORY
  const kinds = useMemo(() => defs.condition_kinds.filter((k) => k.category === leaf.category), [defs, leaf.category])
  const kindDef = kinds.find((k) => k.id === leaf.kind)
  const eventDef = isEvent ? defs.events.find((e) => e.id === leaf.kind) : undefined
  const categoryDef = defs.condition_categories.find((c) => c.id === leaf.category)
  const valueType = kindDef?.value_type ?? 'string'
  const isTimeRange = valueType === 'time_range'
  const isTaskRef = valueType === 'task_ref' || valueType === 'task_ref_list'
  const needsServer = !serverId && (isEvent ? eventDef?.scope === 'server' || eventDef?.scope === 'any' : Boolean(kindDef?.server_scoped))
  const update = (patch: Partial<ConditionLeaf>) => onChange({ ...leaf, ...patch })

  const changeCategory = (category: string) => {
    const keep = { id: leaf.id, negate: leaf.negate, target_server_id: leaf.target_server_id }
    if (category === RECENT_EVENT_CATEGORY) {
      onChange(newRecentEventLeaf('player.join', keep))
      return
    }
    const first = defs.condition_kinds.find((k) => k.category === category)
    onChange(newConditionLeaf({ ...keep, category, kind: first?.id ?? '', operator: first?.default_op ?? 'eq', ...initialValue(first) }))
  }

  const changeKind = (id: string) => {
    const next = kinds.find((k) => k.id === id)
    update({ kind: id, operator: next?.default_op ?? leaf.operator, ...initialValue(next) })
  }

  const operators = defs.operators.filter((o) => {
    // EN: Keep a stored operator selectable even when the editor would not normally offer it.
    // JA: 通常は選択肢に出さない演算子でも、保存済みであれば選択状態を維持する。
    if (o.id === leaf.operator) return true
    if (valueType === 'number' || valueType === 'percent') return NUMERIC_OPERATORS.includes(o.id)
    if (valueType === 'enum' || valueType === 'bool') return CHOICE_OPERATORS.includes(o.id)
    return true
  })
  const example = tOrEmpty(t, kindDef?.example_key)

  return (
    <div className="rounded-2xl border border-pastel-blue/30 bg-white/70 p-2.5 sm:p-3 dark:border-dream-border dark:bg-dream-bg/60">
      <div className="grid grid-cols-1 gap-2 sm:flex sm:flex-wrap sm:items-center">
        <div className="flex min-w-0 items-center gap-1">
          <select value={leaf.category} onChange={(e) => changeCategory(e.target.value)} aria-label={t('automation.condition_category')} className={`${INPUT_CLS} flex-1 sm:flex-none`}>
            {defs.condition_categories.map((c) => (
              <option key={c.id} value={c.id}>{t(c.label_key)}</option>
            ))}
          </select>
          <Tooltip text={tOrEmpty(t, categoryDef?.description_key)} ariaLabel={t('automation.tooltip_aria_category')} />
        </div>

        {!isEvent && (
          <>
            <div className="flex min-w-0 items-center gap-1">
              <select value={leaf.kind} onChange={(e) => changeKind(e.target.value)} aria-label={t('automation.condition_kind')} className={`${INPUT_CLS} flex-1 sm:flex-none`}>
                {kinds.map((k) => (
                  <option key={k.id} value={k.id}>{t(k.label_key)}</option>
                ))}
              </select>
              <Tooltip text={tOrEmpty(t, kindDef?.description_key) || t(kindDef?.label_key ?? '')} example={example} ariaLabel={t('automation.tooltip_aria_trigger')} />
            </div>
            {!isTimeRange && !isTaskRef && (
              <div className="flex min-w-0 items-center gap-1">
                <select value={leaf.operator} onChange={(e) => update({ operator: e.target.value })} aria-label={t('automation.condition_operator')} className={`${INPUT_CLS} flex-1 sm:flex-none`}>
                  {operators.map((o) => (
                    <option key={o.id} value={o.id}>{t(o.label_key)}</option>
                  ))}
                </select>
                <Tooltip text={tOrEmpty(t, `automation.op_desc.${leaf.operator}`) || t(`automation.op.${leaf.operator}`)} ariaLabel={t('automation.tooltip_aria_operator')} />
              </div>
            )}
            <ConditionValueInput
              leaf={leaf}
              kindDef={kindDef}
              automationProfiles={automationProfiles}
              onChange={update}
              t={t}
              inputCls={INPUT_CLS}
              placeholder={tOrEmpty(t, kindDef?.placeholder_key) || t('automation.value_placeholder')}
              example={example}
            />
          </>
        )}

        <div className="flex flex-wrap items-center gap-2 sm:ml-auto">
          {!isEvent && (
            <label className="flex items-center gap-1 text-xs text-gray-500 dark:text-gray-300">
              <input type="checkbox" checked={leaf.negate} onChange={(e) => update({ negate: e.target.checked })} className="h-4 w-4 accent-pink-500" />
              {t('automation.negate')}
              <Tooltip text={t('automation.negate_help')} ariaLabel={t('automation.tooltip_aria_negate')} />
            </label>
          )}
          {!isEvent && !isTimeRange && (
            <button
              type="button"
              onClick={() => setShowAdv((v) => !v)}
              aria-expanded={showAdv}
              className="inline-flex items-center gap-1 rounded-xl bg-pastel-blue/15 px-2 py-1 text-xs font-bold text-gray-600 hover:bg-pastel-blue/30 dark:bg-dream-surface dark:text-gray-300"
            >
              {showAdv ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
              {t('automation.modifier_toggle')}
            </button>
          )}
          <button
            type="button"
            onClick={onRemove}
            className="ml-auto rounded-xl px-2 py-1 text-red-400 hover:bg-red-50 sm:ml-0 dark:hover:bg-red-500/10"
            title={t('common.delete')}
            aria-label={t('common.delete')}
          >
            <Trash2 size={14} />
          </button>
        </div>
      </div>

      {isEvent && (
        <RecentEventFields leaf={leaf} defs={defs} eventDef={eventDef} automations={automationProfiles} inputCls={INPUT_CLS} onChange={update} />
      )}

      {needsServer && (
        <div className="mt-2 max-w-sm border-t border-pastel-blue/20 pt-2 dark:border-dream-border">
          <ServerPicker
            value={leaf.target_server_id}
            servers={servers}
            required={!isEvent || eventDef?.scope === 'server'}
            inputCls={INPUT_CLS}
            onChange={(id) => update({ target_server_id: id })}
          />
        </div>
      )}

      {showAdv && !isEvent && !isTimeRange && (
        <ConditionModifierPanel leaf={leaf} defs={defs} allowEdge={allowEdge} onChange={update} t={t} inputCls={INPUT_CLS} />
      )}
    </div>
  )
}
