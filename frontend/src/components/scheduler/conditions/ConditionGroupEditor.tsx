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
  newId,
  type ConditionGroup,
  type ConditionLeaf,
  type ConditionNode,
  type SchedulerDefinitions,
} from '@/lib/scheduler'
import ConditionRow from './ConditionRow'

interface Props {
  group: ConditionGroup
  defs: SchedulerDefinitions
  schedulerProfiles?: { id: string; name: string }[]
  servers?: { id: string; name: string; display_name?: string }[]
  serverId?: string
  onChange: (next: ConditionGroup) => void
  onRemove?: () => void
  depth?: number
}

export default function ConditionGroupEditor({
  group,
  defs,
  schedulerProfiles,
  servers,
  serverId,
  onChange,
  onRemove,
  depth = 0,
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
    onChange({ ...group, children: [...group.children, newConditionLeaf()] })
  }
  const addGroup = () => {
    onChange({ ...group, children: [...group.children, newConditionGroup('and')] })
  }
  const addPreset = (preset: 'empty' | 'high_mem' | 'low_tps') => {
    const targetSrv = !serverId && servers?.[0]?.id ? { target_server_id: servers[0].id } : {}
    const leaf: ConditionLeaf =
      preset === 'empty'
        ? { id: newId('c'), type: 'leaf', category: 'player', kind: 'count', operator: 'eq', value: 0, ...targetSrv }
        : preset === 'high_mem'
          ? { id: newId('c'), type: 'leaf', category: 'host', kind: 'ram_percent', operator: 'ge', value: 85 }
          : { id: newId('c'), type: 'leaf', category: 'mc_perf', kind: 'tps', operator: 'lt', value: 15, ...targetSrv }
    onChange({ ...group, children: [...group.children, leaf] })
  }

  return (
    <div
      className="rounded-2xl border-2 border-dashed border-pastel-pink/40 bg-white/40 p-3 dark:border-dream-border dark:bg-dream-bg/40"
      style={{ marginLeft: depth ? 12 : 0 }}
    >
      <div className="mb-2 flex flex-wrap items-center gap-2">
        <span className="text-xs font-bold text-gray-500 dark:text-gray-300">
          {t('scheduler.group_label')}
        </span>
        <select
          value={group.op}
          onChange={(e) => onChange({ ...group, op: e.target.value === 'or' ? 'or' : 'and' })}
          className="rounded-xl border border-pastel-blue/30 bg-white px-2 py-1 text-xs dark:border-dream-border dark:bg-dream-surface dark:text-white"
        >
          <option value="and">{t('scheduler.op_and')}</option>
          <option value="or">{t('scheduler.op_or')}</option>
        </select>
        <Tooltip text={t('scheduler.cond_op_tip')} />
        <label className="flex items-center gap-1 text-xs text-gray-500 dark:text-gray-300">
          <input
            type="checkbox"
            checked={!!group.negate}
            onChange={(e) => onChange({ ...group, negate: e.target.checked })}
            className="h-4 w-4 accent-pink-500"
          />
          <span>{t('scheduler.negate_group')}</span>
          <Tooltip text={t('scheduler.cond_negate_tip')} />
        </label>
        <button
          type="button"
          onClick={addLeaf}
          className="ml-auto flex items-center gap-1 rounded-xl bg-pastel-blue/20 px-2 py-1 text-xs font-bold text-gray-700 hover:bg-pastel-blue/40 dark:bg-dream-surface dark:text-white"
        >
          <Plus size={12} /> {t('scheduler.add_condition')}
        </button>
        <button
          type="button"
          onClick={addGroup}
          className="flex items-center gap-1 rounded-xl bg-pastel-pink/20 px-2 py-1 text-xs font-bold text-gray-700 hover:bg-pastel-pink/40 dark:bg-dream-surface dark:text-white"
        >
          <FolderPlus size={12} /> {t('scheduler.add_group')}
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
          {t('scheduler.condition_presets.label')}
        </span>
        {([
          ['empty', 'scheduler.condition_presets.server_empty'],
          ['high_mem', 'scheduler.condition_presets.memory_high'],
          ['low_tps', 'scheduler.condition_presets.tps_low'],
        ] as const).map(([id, key]) => (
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
        <p className="text-xs text-gray-400">{t('scheduler.no_conditions_yet')}</p>
      )}
      <div className="space-y-2">
        {group.children.map((child, idx) => {
          if ((child as any).type === 'group') {
            return (
              <ConditionGroupEditor
                key={(child as ConditionGroup).id}
                defs={defs}
                schedulerProfiles={schedulerProfiles}
                servers={servers}
                serverId={serverId}
                group={child as ConditionGroup}
                depth={depth + 1}
                onChange={(next) => updateChild(idx, next)}
                onRemove={() => removeChild(idx)}
              />
            )
          }
          return (
            <ConditionRow
              key={(child as ConditionLeaf).id}
              leaf={child as ConditionLeaf}
              defs={defs}
              schedulerProfiles={schedulerProfiles}
              servers={servers}
              serverId={serverId}
              onChange={(next) => updateChild(idx, next)}
              onRemove={() => removeChild(idx)}
            />
          )
        })}
      </div>
    </div>
  )
}
