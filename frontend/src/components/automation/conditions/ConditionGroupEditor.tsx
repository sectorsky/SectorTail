'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Condition group editor managing logical operators (AND/OR/NOT) and nested condition trees.
 * JA: 論理演算子（AND/OR/NOT）および入れ子構造の条件ツリーを編集する条件グループエディター。
 */

import { Plus, FolderPlus, Sparkles, Trash2 } from 'lucide-react'
import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
import {
  newConditionGroup,
  newConditionLeaf,
  newRecentEventLeaf,
  type ConditionGroup,
  type ConditionNode,
  type AutomationDefinitions,
  type AutomationProfileLite,
} from '@/lib/automation'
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
      empty: () => newConditionLeaf({ operator: 'eq', value: 0, ...target }),
      running: () => newConditionLeaf({ category: 'server_state', kind: 'status', operator: 'eq', value: 'running', ...target }),
      night: () => newConditionLeaf({ category: 'time', kind: 'between', operator: 'between', value: '22:00', value2: '06:00' }),
      high_mem: () => newConditionLeaf({ category: 'host', kind: 'ram_percent', operator: 'ge', value: 85 }),
      low_tps: () => newConditionLeaf({ category: 'mc_perf', kind: 'tps', operator: 'lt', value: 15, ...target }),
      recent_event: () => newRecentEventLeaf('player.join', target),
    }[preset]()
    onChange({ ...group, children: [...group.children, leaf] })
  }

  return (
    <div
      className="rounded-2xl border-2 border-dashed border-pastel-pink/40 bg-white/40 p-3 dark:border-dream-border dark:bg-dream-bg/40"
      style={{ marginLeft: depth ? 12 : 0 }}
    >
      <div className="mb-2 flex flex-wrap items-center gap-2">
        <span className="text-xs font-bold text-gray-500 dark:text-gray-300">
          {t('automation.group_label')}
        </span>
        <select
          value={group.op}
          onChange={(e) => onChange({ ...group, op: e.target.value === 'or' ? 'or' : 'and' })}
          className="rounded-xl border border-pastel-blue/30 bg-white px-2 py-1 text-xs dark:border-dream-border dark:bg-dream-surface dark:text-white"
        >
          <option value="and">{t('automation.op_and')}</option>
          <option value="or">{t('automation.op_or')}</option>
        </select>
        <Tooltip text={t('automation.cond_op_tip')} />
        <label className="flex items-center gap-1 text-xs text-gray-500 dark:text-gray-300">
          <input
            type="checkbox"
            checked={!!group.negate}
            onChange={(e) => onChange({ ...group, negate: e.target.checked })}
            className="h-4 w-4 accent-pink-500"
          />
          <span>{t('automation.negate_group')}</span>
          <Tooltip text={t('automation.cond_negate_tip')} />
        </label>
        <button
          type="button"
          onClick={addLeaf}
          className="ml-auto flex items-center gap-1 rounded-xl bg-pastel-blue/20 px-2 py-1 text-xs font-bold text-gray-700 hover:bg-pastel-blue/40 dark:bg-dream-surface dark:text-white"
        >
          <Plus size={12} /> {t('automation.add_condition')}
        </button>
        <button
          type="button"
          onClick={addGroup}
          className="flex items-center gap-1 rounded-xl bg-pastel-pink/20 px-2 py-1 text-xs font-bold text-gray-700 hover:bg-pastel-pink/40 dark:bg-dream-surface dark:text-white"
        >
          <FolderPlus size={12} /> {t('automation.add_group')}
        </button>
        {onRemove && depth > 0 && (
          <button
            type="button"
            onClick={onRemove}
            className="rounded-xl px-2 py-1 text-red-400 hover:bg-red-50 dark:hover:bg-red-500/10"
            title={t('common.delete')}
          >
            <Trash2 size={14} />
          </button>
        )}
      </div>
      <div className="mb-2 flex flex-wrap items-center gap-1.5">
        <span className="inline-flex items-center gap-1 text-[10.5px] font-bold text-gray-500 dark:text-gray-400">
          <Sparkles size={11} className="text-pastel-pink dark:text-dream-neon-pink" />
          {t('automation.condition_presets.label')}
        </span>
        {CONDITION_PRESETS.map(([id, key]) => (
          <button
            key={id}
            type="button"
            onClick={() => addPreset(id)}
            className="rounded-xl border border-pastel-blue/35 bg-white px-2 py-0.5 text-[10.5px] font-bold text-gray-700 hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200"
          >
            {t(key)}
          </button>
        ))}
      </div>
      {group.children.length === 0 && (
        <p className="text-xs text-gray-400">{t('automation.no_conditions_yet')}</p>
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
    </div>
  )
}
