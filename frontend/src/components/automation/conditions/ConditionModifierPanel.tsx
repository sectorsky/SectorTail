'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Time modifier panel configuring duration, cooldown, occurrence counts, and edge detection.
 * JA: 継続秒数、クールダウン、発生回数、および状態変化エッジを設定する時間修飾子パネル。
 */

import Tooltip from '@/components/Tooltip'
import type { ConditionLeaf, AutomationDefinitions } from '@/lib/automation'
import NumberDraftInput from '../NumberDraftInput'

interface Props {
  leaf: ConditionLeaf
  defs: AutomationDefinitions
  /**
   * EN: Transitions are observable only while a trigger polls, not in one-shot If checks.
   * JA: 変化の検出はトリガーの定期評価中にのみ可能で、単発の If 判定では行えない。
   */
  allowEdge: boolean
  onChange: (patch: Partial<ConditionLeaf>) => void
  t: (key: string) => string
  inputCls: string
}

export default function ConditionModifierPanel({ leaf, defs, allowEdge, onChange, t, inputCls }: Props) {
  return (
    <div className="mt-2 grid gap-2 rounded-2xl bg-pastel-blue/10 p-2 text-xs dark:bg-dream-bg/40 sm:grid-cols-2 md:grid-cols-3">
      <label className="flex min-w-0 items-center gap-1">
        <span className="text-gray-500">{t('automation.duration_seconds')}</span>
        <Tooltip text={t('automation.duration_seconds_help')} />
        <NumberDraftInput
          value={leaf.duration_seconds}
          onChange={(n) => onChange({ duration_seconds: n })}
          min={0}
          className={`${inputCls} ml-auto w-20`}
          ariaLabel={t('automation.duration_seconds')}
        />
      </label>
      <label className="flex min-w-0 items-center gap-1">
        <span className="text-gray-500">{t('automation.debounce_seconds')}</span>
        <Tooltip text={t('automation.debounce_seconds_help')} />
        <NumberDraftInput
          value={leaf.debounce_seconds}
          onChange={(n) => onChange({ debounce_seconds: n })}
          min={0}
          className={`${inputCls} ml-auto w-20`}
          ariaLabel={t('automation.debounce_seconds')}
        />
      </label>
      {allowEdge && (
        <label className="flex min-w-0 items-center gap-1">
          <span className="text-gray-500">{t('automation.edge_label')}</span>
          <Tooltip text={t('automation.edge_help')} />
          <select
            value={leaf.edge || ''}
            onChange={(e) => onChange({ edge: e.target.value })}
            className={`${inputCls} ml-auto`}
          >
            {defs.edges.map((e) => (
              <option key={e.id} value={e.id}>
                {t(e.label_key)}
              </option>
            ))}
          </select>
        </label>
      )}
    </div>
  )
}
