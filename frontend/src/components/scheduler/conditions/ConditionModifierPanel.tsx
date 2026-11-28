'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Time modifier panel configuring duration, cooldown, occurrence counts, and edge detection.
 * JA: 継続秒数、クールダウン、発生回数、および状態変化エッジを設定する時間修飾子パネル。
 */

import Tooltip from '@/components/Tooltip'
import type { ConditionLeaf, SchedulerDefinitions } from '@/lib/scheduler'
import NumberDraftInput from '../NumberDraftInput'

interface Props {
  leaf: ConditionLeaf
  defs: SchedulerDefinitions
  onChange: (patch: Partial<ConditionLeaf>) => void
  t: (key: string) => string
  inputCls: string
}

export default function ConditionModifierPanel({ leaf, defs, onChange, t, inputCls }: Props) {
  return (
    <div className="mt-2 grid gap-2 rounded-2xl bg-pastel-blue/10 p-2 text-xs dark:bg-dream-bg/40 sm:grid-cols-2 md:grid-cols-3">
      <label className="flex min-w-0 items-center gap-1">
        <span className="text-gray-500">{t('scheduler.duration_seconds')}</span>
        <Tooltip text={t('scheduler.duration_seconds_help')} />
        <NumberDraftInput
          value={leaf.duration_seconds}
          onChange={(n) => onChange({ duration_seconds: n })}
          min={0}
          className={`${inputCls} ml-auto w-20`}
          ariaLabel={t('scheduler.duration_seconds')}
        />
      </label>
      <label className="flex min-w-0 items-center gap-1">
        <span className="text-gray-500">{t('scheduler.debounce_seconds')}</span>
        <Tooltip text={t('scheduler.debounce_seconds_help')} />
        <NumberDraftInput
          value={leaf.debounce_seconds}
          onChange={(n) => onChange({ debounce_seconds: n })}
          min={0}
          className={`${inputCls} ml-auto w-20`}
          ariaLabel={t('scheduler.debounce_seconds')}
        />
      </label>
      <label className="flex min-w-0 items-center gap-1">
        <span className="text-gray-500">{t('scheduler.within_seconds')}</span>
        <Tooltip text={t('scheduler.within_seconds_help')} />
        <NumberDraftInput
          value={leaf.within_seconds}
          onChange={(n) => onChange({ within_seconds: n })}
          min={0}
          className={`${inputCls} ml-auto w-20`}
          ariaLabel={t('scheduler.within_seconds')}
        />
      </label>
      <label className="flex min-w-0 items-center gap-1">
        <span className="text-gray-500">{t('scheduler.cooldown_seconds')}</span>
        <Tooltip text={t('scheduler.cooldown_seconds_help')} />
        <NumberDraftInput
          value={leaf.cooldown_seconds}
          onChange={(n) => onChange({ cooldown_seconds: n })}
          min={0}
          className={`${inputCls} ml-auto w-20`}
          ariaLabel={t('scheduler.cooldown_seconds')}
        />
      </label>
      <label className="flex min-w-0 items-center gap-1">
        <span className="text-gray-500">{t('scheduler.occurrences')}</span>
        <Tooltip text={t('scheduler.occurrences_help')} />
        <NumberDraftInput
          value={leaf.occurrences}
          onChange={(n) => onChange({ occurrences: n })}
          min={0}
          className={`${inputCls} ml-auto w-20`}
          ariaLabel={t('scheduler.occurrences')}
        />
      </label>
      <label className="flex min-w-0 items-center gap-1">
        <span className="text-gray-500">{t('scheduler.occurrences_window')}</span>
        <Tooltip text={t('scheduler.occurrences_window_help')} />
        <NumberDraftInput
          value={leaf.occurrences_window_seconds}
          onChange={(n) => onChange({ occurrences_window_seconds: n })}
          min={0}
          className={`${inputCls} ml-auto w-20`}
          ariaLabel={t('scheduler.occurrences_window')}
        />
      </label>
      <label className="flex min-w-0 items-center gap-1">
        <span className="text-gray-500">{t('scheduler.edge_label')}</span>
        <Tooltip text={t('scheduler.edge_help')} />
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
    </div>
  )
}
