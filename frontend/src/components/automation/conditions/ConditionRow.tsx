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
import { INPUT_CLASS as INPUT_CLS } from '@/components/ui/Field'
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

  const description = tOrEmpty(t, isEvent ? '' : kindDef?.description_key)

  return (
    <div className="space-y-3 rounded-3xl bg-pastel-blue/15 p-3.5 dark:bg-dream-bg/60">
      <div className="flex items-start gap-2">
        <div className="grid min-w-0 flex-1 gap-2.5 sm:grid-cols-2">
          <select value={leaf.category} onChange={(e) => changeCategory(e.target.value)} aria-label={t('automation.condition_category')} title={tOrEmpty(t, categoryDef?.description_key)} className={INPUT_CLS}>
            {defs.condition_categories.map((c) => <option key={c.id} value={c.id}>{t(c.label_key)}</option>)}
          </select>
          {!isEvent && (
            <>
              <select value={leaf.kind} onChange={(e) => changeKind(e.target.value)} aria-label={t('automation.condition_kind')} className={INPUT_CLS}>
                {kinds.map((k) => <option key={k.id} value={k.id}>{t(k.label_key)}</option>)}
              </select>
              {!isTimeRange && !isTaskRef && (
                <select value={leaf.operator} onChange={(e) => update({ operator: e.target.value })} aria-label={t('automation.condition_operator')} title={tOrEmpty(t, `automation.op_desc.${leaf.operator}`)} className={INPUT_CLS}>
                  {operators.map((o) => <option key={o.id} value={o.id}>{t(o.label_key)}</option>)}
                </select>
              )}
              <div className="flex min-w-0 flex-wrap items-center gap-2 text-sm text-gray-700 dark:text-gray-200">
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
              </div>
            </>
          )}
        </div>
        <button type="button" onClick={onRemove} title={t('common.delete')} aria-label={t('common.delete')} className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl text-red-600 hover:bg-red-50 dark:text-red-300 dark:hover:bg-red-500/10">
          <Trash2 size={18} aria-hidden="true" />
        </button>
      </div>
      {description && <p className="text-sm text-gray-600 dark:text-gray-300">{description}{example && ` ${example}`}</p>}

      {isEvent && (
        <RecentEventFields leaf={leaf} defs={defs} eventDef={eventDef} automations={automationProfiles} inputCls={INPUT_CLS} onChange={update} />
      )}
      {needsServer && (
        <div className="max-w-sm">
          <ServerPicker value={leaf.target_server_id} servers={servers} required={!isEvent || eventDef?.scope === 'server'} inputCls={INPUT_CLS} onChange={(id) => update({ target_server_id: id })} />
        </div>
      )}

      {!isEvent && (
        <div className="flex flex-wrap items-center gap-x-5 gap-y-1">
          <label className="flex min-h-10 cursor-pointer items-center gap-2 text-sm font-semibold text-gray-700 dark:text-gray-200">
            <input type="checkbox" checked={leaf.negate} onChange={(e) => update({ negate: e.target.checked })} className="h-5 w-5 shrink-0 accent-pink-500" />
            {t('automation.negate')}
            <Tooltip text={t('automation.negate_help')} ariaLabel={t('automation.tooltip_aria_negate')} />
          </label>
          {!isTimeRange && (
            <button type="button" onClick={() => setShowAdv((v) => !v)} aria-expanded={showAdv} className="inline-flex min-h-10 items-center gap-1.5 text-sm font-bold text-blue-600 hover:underline dark:text-dream-neon-blue">
              {showAdv ? <ChevronDown size={17} aria-hidden="true" /> : <ChevronRight size={17} aria-hidden="true" />} {t('automation.modifier_toggle')}
            </button>
          )}
        </div>
      )}
      {showAdv && !isEvent && !isTimeRange && (
        <ConditionModifierPanel leaf={leaf} defs={defs} allowEdge={allowEdge} onChange={update} t={t} inputCls={INPUT_CLS} />
      )}
    </div>
  )
}
