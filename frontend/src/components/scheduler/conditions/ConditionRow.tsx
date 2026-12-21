'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Single condition leaf row editor binding categories, kinds, operators, and target values.
 * JA: カテゴリ、条件種別、演算子、および目標値を設定する単一条件リーフ編集行コンポーネント。
 */

import { Trash2, ChevronDown, ChevronRight } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useI18n } from '@/contexts/I18nContext'
import Tooltip from '@/components/Tooltip'
import {
  SERVER_SCOPED_CONDITION_CATEGORIES,
  type ConditionKindDef,
  type ConditionLeaf,
  type OperatorDef,
  type SchedulerDefinitions,
} from '@/lib/scheduler'
import ConditionValueInput from './ConditionValueInput'
import ConditionModifierPanel from './ConditionModifierPanel'

interface Props {
  leaf: ConditionLeaf
  defs: SchedulerDefinitions
  schedulerProfiles?: { id: string; name: string }[]
  servers?: { id: string; name: string; display_name?: string }[]
  serverId?: string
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

export default function ConditionRow({
  leaf,
  defs,
  schedulerProfiles,
  servers = [],
  serverId,
  onChange,
  onRemove,
}: Props) {
  const { t } = useI18n()
  const [showAdv, setShowAdv] = useState(false)
  const isGlobalScope = !serverId
  const normalizedKind =
    leaf.category === 'player' && leaf.kind === 'online_count' ? 'count' : leaf.kind
  const showTargetServerSelector =
    isGlobalScope && SERVER_SCOPED_CONDITION_CATEGORIES.has(leaf.category)

  const categoryKinds = useMemo<ConditionKindDef[]>(
    () => defs.condition_kinds.filter((k) => k.category === leaf.category),
    [defs, leaf.category],
  )
  const operators = useMemo<OperatorDef[]>(() => defs.operators, [defs])
  const currentKindDef = useMemo<ConditionKindDef | undefined>(
    () => defs.condition_kinds.find((k) => k.category === leaf.category && k.id === normalizedKind),
    [defs, leaf.category, normalizedKind],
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
    <div className="rounded-2xl border border-pastel-blue/30 bg-white/70 p-2.5 sm:p-3 dark:border-dream-border dark:bg-dream-bg/60">
      <div className="grid grid-cols-1 gap-2 sm:flex sm:flex-wrap sm:items-center">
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
                target_server_id: SERVER_SCOPED_CONDITION_CATEGORIES.has(newCat)
                  ? leaf.target_server_id || ''
                  : '',
              })
            }}
            className={`${INPUT_CLS} flex-1 sm:flex-none`}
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
            value={normalizedKind}
            onChange={(e) => onKindChange(e.target.value)}
            className={`${INPUT_CLS} flex-1 sm:flex-none`}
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
              className={`${INPUT_CLS} flex-1 sm:flex-none`}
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
            schedulerProfiles={schedulerProfiles}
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

        {/* 反転 / 詳細 / 削除 */}
        <div className="flex flex-wrap items-center gap-2 sm:ml-auto">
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
            className="inline-flex items-center gap-1 rounded-xl bg-pastel-blue/15 px-2 py-1 text-xs font-bold text-gray-600 hover:bg-pastel-blue/30 dark:bg-dream-surface dark:text-gray-300"
          >
            {showAdv ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
            {t('scheduler.modifier_toggle')}
          </button>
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

      {/* EN: Render target server selector below the category/kind row so switching categories keeps controls visually stable.
          JA: カテゴリ変更時に対象選択欄が上部へ割り込んで入力欄が押し下げられないよう、対象サーバー選択行を下段に配置する。 */}
      {showTargetServerSelector && (
        <div className="mt-2 flex flex-wrap items-center gap-2 border-t border-pastel-blue/20 pt-2 dark:border-dream-border">
          <span className="text-[11px] font-bold text-gray-500 dark:text-gray-300">
            {t('scheduler.cond.target_server_label')}:
          </span>
          <select
            value={leaf.target_server_id || ''}
            onChange={(e) => update({ target_server_id: e.target.value })}
            aria-label={t('scheduler.cond.target_server_label')}
            className={`${INPUT_CLS} ${!leaf.target_server_id ? 'border-amber-400/80 dark:border-amber-500/60' : ''}`}
          >
            <option value="">{t('scheduler.cond.target_server_select')}</option>
            {servers.map((srv) => (
              <option key={srv.id} value={srv.id}>
                {srv.display_name || srv.name}
              </option>
            ))}
            {leaf.target_server_id && !servers.some((srv) => srv.id === leaf.target_server_id) && (
              <option value={leaf.target_server_id}>{leaf.target_server_id}</option>
            )}
          </select>
        </div>
      )}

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
