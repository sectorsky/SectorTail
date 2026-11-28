'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Form for specifying custom analytical date-time ranges converted from local wall-clock time to UTC.
 * JA: ローカル壁時計時刻から UTC へ変換してカスタム集計期間を指定するフォームコンポーネント。
 */

import { useState } from 'react'
import { wallTimeToUtcIso } from '@/lib/datetimeTz'

/**
 * EN: Form component for specifying custom date-time ranges converted to UTC ISO strings.
 * JA: タイムゾーン壁時計時刻から UTC ISO 文字列へ相互変換するカスタム集計期間入力フォーム。
 */

const MAX_RANGE_MS = 366 * 86400 * 1000
const FUTURE_SKEW_MS = 5 * 60 * 1000

interface Props {
  timezone: string
  applied: { startIso: string; endIso: string } | null
  onApply: (range: { startIso: string; endIso: string }) => void
  onClear: () => void
  t: (key: string, params?: Record<string, string | number>) => string
}

export default function CustomRangeForm({ timezone, applied, onApply, onClear, t }: Props) {
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')
  const [error, setError] = useState<string>('')

  const apply = () => {
    if (!start || !end) {
      setError(t('analytics.custom_required'))
      return
    }
    const startIso = wallTimeToUtcIso(start, timezone)
    const endIso = wallTimeToUtcIso(end, timezone)
    if (!startIso || !endIso) {
      setError(t('analytics.custom_required'))
      return
    }
    const s = Date.parse(startIso)
    const e = Date.parse(endIso)
    if (e <= s) {
      setError(t('analytics.custom_invalid_range'))
      return
    }
    if (e - s > MAX_RANGE_MS) {
      setError(t('analytics.custom_range_too_long', { max: 366 }))
      return
    }
    if (s - Date.now() > FUTURE_SKEW_MS) {
      setError(t('analytics.custom_future_range'))
      return
    }
    setError('')
    onApply({ startIso, endIso })
  }

  return (
    <div className="flex flex-wrap items-end gap-2">
      <label className="text-[11px] font-semibold text-gray-400">
        {t('analytics.custom_start')}
        <input
          type="datetime-local"
          value={start}
          onChange={e => setStart(e.target.value)}
          className="ml-1 rounded-lg border border-pastel-blue/40 px-2 py-1 text-xs dark:bg-dream-surface dark:text-white"
        />
      </label>
      <label className="text-[11px] font-semibold text-gray-400">
        {t('analytics.custom_end')}
        <input
          type="datetime-local"
          value={end}
          onChange={e => setEnd(e.target.value)}
          className="ml-1 rounded-lg border border-pastel-blue/40 px-2 py-1 text-xs dark:bg-dream-surface dark:text-white"
        />
      </label>
      <button
        type="button"
        onClick={apply}
        className="rounded-xl bg-pastel-blue px-3 py-1.5 text-xs font-bold text-gray-700 shadow-btn"
      >
        {t('analytics.custom_apply')}
      </button>
      {applied && (
        <button
          type="button"
          onClick={() => { setError(''); setStart(''); setEnd(''); onClear() }}
          className="rounded-xl bg-white px-3 py-1.5 text-xs font-bold text-gray-500 dark:bg-dream-surface"
        >
          {t('analytics.custom_clear')}
        </button>
      )}
      {applied && (
        <span className="text-[11px] font-semibold text-pastel-blue">{t('analytics.custom_active')}</span>
      )}
      {error && <span className="text-[11px] font-bold text-red-500">{error}</span>}
    </div>
  )
}
