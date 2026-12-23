'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Cron field editor managing wildcard, single, multiple, range, and interval specifications.
 * JA: 毎回、単一値、複数選択、範囲指定、および間隔指定を編集する Cron フィールドエディター。
 */

import { useMemo } from 'react'
import { useI18n } from '@/contexts/I18nContext'
import type { CronFieldSpec } from '@/lib/automation'
import NumberDraftInput from '../NumberDraftInput'

interface Props {
  fieldKey: 'second' | 'minute' | 'hour' | 'day' | 'month' | 'weekday' | 'year'
  spec: CronFieldSpec
  onChange: (next: CronFieldSpec) => void
}

const FIELD_RANGE: Record<string, [number, number]> = {
  second: [0, 59],
  minute: [0, 59],
  hour: [0, 23],
  day: [1, 31],
  month: [1, 12],
  weekday: [0, 6],
  year: [2024, 2099],
}

const WEEKDAY_KEYS = ['sun', 'mon', 'tue', 'wed', 'thu', 'fri', 'sat']
const MONTH_KEYS = [
  'jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec',
]

const INPUT_CLS =
  'rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-sm text-gray-700 outline-none focus:border-pastel-blue dark:border-dream-border dark:bg-dream-surface dark:text-white'
const PILL_CLS =
  'rounded-xl border border-pastel-blue/30 px-3 py-1.5 text-xs font-bold text-gray-600 transition hover:bg-pastel-blue/20 dark:border-dream-border dark:text-gray-300'
const PILL_ACTIVE_CLS =
  'border-pastel-pink bg-pastel-pink/30 text-gray-800 dark:bg-dream-bg dark:text-white'

export default function CronFieldEditor({ fieldKey, spec, onChange }: Props) {
  const { t } = useI18n()
  const [lo, hi] = FIELD_RANGE[fieldKey]
  const items = useMemo(() => Array.from({ length: hi - lo + 1 }, (_, i) => lo + i), [lo, hi])

  const labelOf = (n: number): string => {
    if (fieldKey === 'weekday') return t(`automation.weekday.${WEEKDAY_KEYS[n]}`)
    if (fieldKey === 'month') return t(`automation.month.${MONTH_KEYS[n - 1]}`)
    return String(n)
  }

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap gap-1.5">
        {(['any', 'single', 'list', 'range', 'step'] as const).map((m) => (
          <button
            key={m}
            type="button"
            onClick={() => onChange(initialFor(m, lo, hi))}
            className={`${PILL_CLS} ${spec.mode === m ? PILL_ACTIVE_CLS : ''}`}
          >
            {t(`automation.cron_mode.${m}`)}
          </button>
        ))}
      </div>

      {spec.mode === 'single' && (
        <select
          value={spec.value ?? lo}
          onChange={(e) => onChange({ mode: 'single', value: Number(e.target.value) })}
          className={INPUT_CLS}
        >
          {items.map((n) => (
            <option key={n} value={n}>
              {labelOf(n)}
            </option>
          ))}
        </select>
      )}

      {spec.mode === 'list' && (
        <div className="flex flex-wrap gap-1.5">
          {items.map((n) => {
            const checked = (spec.values ?? []).includes(n)
            return (
              <button
                key={n}
                type="button"
                onClick={() => {
                  const cur = new Set(spec.values ?? [])
                  if (checked) cur.delete(n)
                  else cur.add(n)
                  onChange({ mode: 'list', values: Array.from(cur).sort((a, b) => a - b) })
                }}
                className={`${PILL_CLS} ${checked ? PILL_ACTIVE_CLS : ''}`}
              >
                {labelOf(n)}
              </button>
            )
          })}
        </div>
      )}

      {spec.mode === 'range' && (
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={spec.start ?? lo}
            onChange={(e) => onChange({ ...spec, mode: 'range', start: Number(e.target.value) })}
            className={INPUT_CLS}
          >
            {items.map((n) => (
              <option key={n} value={n}>
                {labelOf(n)}
              </option>
            ))}
          </select>
          <span className="text-xs text-gray-400">{t('automation.cron_mode.range_to')}</span>
          <select
            value={spec.end ?? hi}
            onChange={(e) => onChange({ ...spec, mode: 'range', end: Number(e.target.value) })}
            className={INPUT_CLS}
          >
            {items.map((n) => (
              <option key={n} value={n}>
                {labelOf(n)}
              </option>
            ))}
          </select>
        </div>
      )}

      {spec.mode === 'step' && (
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs text-gray-500">{t('automation.cron_mode.step_from')}</span>
          {/* EN: Allow temporary empty draft text via `NumberDraftInput` and propagate only valid numeric values to `spec`.
              JA: `NumberDraftInput` で編集中の一時空欄を許容し、数値確定時のみ親 `spec` へ反映する。 */}
          <NumberDraftInput
            value={spec.start}
            onChange={(n) => onChange({ ...spec, mode: 'step', start: n })}
            min={lo}
            max={hi}
            className={`${INPUT_CLS} w-20`}
            placeholder={String(lo)}
          />
          <span className="text-xs text-gray-500">{t('automation.cron_mode.step_every')}</span>
          <NumberDraftInput
            value={spec.step}
            onChange={(n) => onChange({ ...spec, mode: 'step', step: n })}
            min={1}
            max={hi}
            className={`${INPUT_CLS} w-20`}
            placeholder="1"
          />
        </div>
      )}
    </div>
  )
}

function initialFor(mode: CronFieldSpec['mode'], lo: number, hi: number): CronFieldSpec {
  if (mode === 'any') return { mode: 'any' }
  if (mode === 'single') return { mode: 'single', value: lo }
  if (mode === 'list') return { mode: 'list', values: [lo] }
  if (mode === 'range') return { mode: 'range', start: lo, end: hi }
  if (mode === 'step') return { mode: 'step', start: lo, step: 1 }
  return { mode: 'any' }
}
