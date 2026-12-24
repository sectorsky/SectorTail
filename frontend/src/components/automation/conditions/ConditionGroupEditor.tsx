'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Condition group editor managing logical operators (AND/OR/NOT) and nested condition trees.
 * JA: 論理演算子（AND/OR/NOT）および入れ子構造の条件ツリーを編集する条件グループエディター。
 */

import { FolderPlus, Plus, Trash2 } from 'lucide-react'
import Tooltip from '@/components/Tooltip'
import { INPUT_CLASS } from '@/components/ui/Field'
import { useI18n } from '@/contexts/I18nContext'
import {
  GROUP_CATEGORY,
  newConditionGroup,
  newConditionLeaf,
  newRecentEventLeaf,
  type ConditionGroup,
  type ConditionNode,
  type AutomationDefinitions,
  type AutomationProfileLite,
} from '@/lib/automation'
import { cn } from '@/lib/utils'
import type { ServerOption } from '../trigger/ServerPicker'
import ConditionRow from './ConditionRow'

const CONDITION_PRESETS = [
  ['empty', 'automation.condition_presets.server_empty'],
  ['running', 'automation.condition_presets.server_running'],
  ['night', 'automation.condition_presets.night_time'],
  ['high_mem', 'automation.condition_presets.memory_high'],
  ['low_tps', 'automation.condition_presets.tps_low'],
  ['recent_event', 'automation.condition_presets.recent_event'],
] as const

type ConditionPresetId = (typeof CONDITION_PRESETS)[number][0]

interface Props {
  group: ConditionGroup
  defs: AutomationDefinitions
  automationProfiles?: AutomationProfileLite[]
  servers?: ServerOption[]
  serverId?: string
  onChange: (next: ConditionGroup) => void
  onRemove?: () => void
  depth?: number
  allowEdge?: boolean
}

export default function ConditionGroupEditor({
  group,
  defs,
  automationProfiles,
  servers,
  serverId,
  onChange,
  onRemove,
  depth = 0,
  allowEdge = false,
}: Props) {
  const { t } = useI18n()
  const inGroup = defs.condition_categories.some((category) => category.id === GROUP_CATEGORY)

  const updateChild = (idx: number, next: ConditionNode) => {
    const children = group.children.slice()
    children[idx] = next
    onChange({ ...group, children })
  }
  const removeChild = (idx: number) => {
    const children = group.children.filter((_, i) => i !== idx)
    onChange({ ...group, children })
  }
  const addLeaf = () => {
    onChange({ ...group, children: [...group.children, newConditionLeaf(!serverId && servers?.[0]?.id ? { target_server_id: servers[0].id } : {})] })
  }
  const addGroup = () => {
    onChange({ ...group, children: [...group.children, newConditionGroup('and')] })
  }
  const addPreset = (preset: ConditionPresetId) => {
    const target = !serverId && servers?.[0]?.id ? { target_server_id: servers[0].id } : {}
    const leaf = {
      empty: () => newConditionLeaf(inGroup ? { category: GROUP_CATEGORY, kind: 'player_count', operator: 'eq', value: 0 } : { operator: 'eq', value: 0, ...target }),
      running: () => newConditionLeaf({ category: 'server_state', kind: 'status', operator: 'eq', value: 'running', ...target }),
      night: () => newConditionLeaf({ category: 'time', kind: 'between', operator: 'between', value: '22:00', value2: '06:00' }),
      high_mem: () => newConditionLeaf({ category: 'host', kind: 'ram_percent', operator: 'ge', value: 85 }),
      low_tps: () => newConditionLeaf({ category: 'mc_perf', kind: 'tps', operator: 'lt', value: 15, ...target }),
      recent_event: () => newRecentEventLeaf('player.join', target),
    }[preset]()
    onChange({ ...group, children: [...group.children, leaf] })
  }

  return (
    <div className={depth > 0 ? 'space-y-3 rounded-3xl border-2 border-pastel-purple/50 p-3 dark:border-dream-neon-purple/40 sm:p-4' : 'space-y-4'}>
      {(group.children.length > 1 || group.negate || depth > 0) && (
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <label className="flex flex-wrap items-center gap-2 text-sm font-bold text-gray-700 dark:text-gray-100">
            {t('automation.group_match')}
            <select value={group.op} onChange={(e) => onChange({ ...group, op: e.target.value === 'or' ? 'or' : 'and' })} className={cn(INPUT_CLASS, 'w-auto text-sm')}>
              <option value="and">{t('automation.op_and')}</option>
              <option value="or">{t('automation.op_or')}</option>
            </select>
          </label>
          <label className="flex min-h-11 items-center gap-2 text-sm font-bold text-gray-700 dark:text-gray-100">
            <input type="checkbox" checked={!!group.negate} onChange={(e) => onChange({ ...group, negate: e.target.checked })} className="h-5 w-5 shrink-0 accent-pink-500" />
            {t('automation.negate_group')}
            <Tooltip text={t('automation.cond_negate_tip')} />
          </label>
          {onRemove && depth > 0 && (
            <button type="button" onClick={onRemove} aria-label={t('common.delete')} title={t('common.delete')} className="ml-auto flex h-11 w-11 items-center justify-center rounded-2xl text-red-600 hover:bg-red-50 dark:text-red-300 dark:hover:bg-red-500/10">
              <Trash2 size={18} aria-hidden="true" />
            </button>
          )}
        </div>
      )}
      {group.children.length === 0 && (
        <p className="rounded-3xl surface-inset px-4 py-5 text-sm font-medium text-gray-700 dark:text-gray-200">{t('automation.no_conditions_yet')}</p>
      )}
      <div className="space-y-2">
        {group.children.map((child, idx) => {
          if (child.type === 'group') {
            return (
              <ConditionGroupEditor
                key={child.id}
                defs={defs}
                automationProfiles={automationProfiles}
                servers={servers}
                serverId={serverId}
                group={child}
                depth={depth + 1}
                allowEdge={allowEdge}
                onChange={(next) => updateChild(idx, next)}
                onRemove={() => removeChild(idx)}
              />
            )
          }
          return (
            <ConditionRow
              key={child.id}
              leaf={child}
              defs={defs}
              automationProfiles={automationProfiles}
              servers={servers}
              serverId={serverId}
              allowEdge={allowEdge}
              onChange={(next) => updateChild(idx, next)}
              onRemove={() => removeChild(idx)}
            />
          )
        })}
      </div>
      <div className="flex flex-wrap items-center gap-2.5">
        <button type="button" onClick={addLeaf} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm"><Plus size={17} aria-hidden="true" /> {t('automation.add_condition')}</button>
        <button type="button" onClick={addGroup} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm"><FolderPlus size={17} aria-hidden="true" /> {t('automation.add_group')}</button>
      </div>
      {depth === 0 && (
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-sm font-bold text-gray-600 dark:text-gray-300">{t('automation.condition_presets.label')}</span>
          {CONDITION_PRESETS.map(([id, key]) => (
            <button key={id} type="button" onClick={() => addPreset(id)} className="btn-plain min-h-10 px-3.5 text-sm">{t(key)}</button>
          ))}
        </div>
      )}
    </div>
  )
}
