'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Time modifier panel configuring duration, cooldown, occurrence counts, and edge detection.
 * JA: 継続秒数、クールダウン、発生回数、および状態変化エッジを設定する時間修飾子パネル。
 */

import Field from '@/components/ui/Field'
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
    <div className="grid gap-4 sm:grid-cols-2">
      <Field label={t('automation.duration_seconds')} hint={t('automation.duration_seconds_help')}>
        <NumberDraftInput value={leaf.duration_seconds} onChange={(n) => onChange({ duration_seconds: n })} min={0} className={inputCls} ariaLabel={t('automation.duration_seconds')} />
      </Field>
      <Field label={t('automation.debounce_seconds')} hint={t('automation.debounce_seconds_help')}>
        <NumberDraftInput value={leaf.debounce_seconds} onChange={(n) => onChange({ debounce_seconds: n })} min={0} className={inputCls} ariaLabel={t('automation.debounce_seconds')} />
      </Field>
      {allowEdge && (
        <Field label={t('automation.edge_label')} hint={t('automation.edge_help')}>
          <select value={leaf.edge || ''} onChange={(e) => onChange({ edge: e.target.value })} className={inputCls}>
            {defs.edges.map((e) => <option key={e.id} value={e.id}>{t(e.label_key)}</option>)}
          </select>
        </Field>
      )}
    </div>
  )
}
