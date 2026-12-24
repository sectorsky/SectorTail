'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Chooses an exact period. Times are entered in the display time zone.
 * JA: 期間を細かく指定する。時刻は、表示に使うタイムゾーンで入力する。
 */
import { useState } from 'react'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import { useI18n } from '@/contexts/I18nContext'
import { wallTimeToUtcIso } from '@/lib/datetimeTz'

const MAX_RANGE_MS = 366 * 86400 * 1000
const FUTURE_SKEW_MS = 5 * 60 * 1000

interface Props {
  timezone: string
  applied: { startIso: string; endIso: string } | null
  onApply: (range: { startIso: string; endIso: string }) => void
  onClear: () => void
}

export default function CustomRangeForm({ timezone, applied, onApply, onClear }: Props) {
  const { t } = useI18n()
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
    <div className="space-y-4">
      <h3 className="text-base font-extrabold text-gray-800 dark:text-white">{t('analytics.custom_title')}</h3>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={t('analytics.custom_start')}>
          <input type="datetime-local" value={start} onChange={(event) => setStart(event.target.value)} className={INPUT_CLASS} />
        </Field>
        <Field label={t('analytics.custom_end')}>
          <input type="datetime-local" value={end} onChange={(event) => setEnd(event.target.value)} className={INPUT_CLASS} />
        </Field>
      </div>
      {error && <p role="alert" className="text-sm font-bold text-red-600 dark:text-red-300">{error}</p>}
      <div className="flex flex-wrap gap-2.5">
        <button type="button" onClick={apply} className="btn-puffy min-h-11 px-5 text-sm">{t('analytics.custom_apply')}</button>
        {applied && (
          <button type="button" onClick={() => { setError(''); setStart(''); setEnd(''); onClear() }} className="btn-plain min-h-11 px-5 text-sm">{t('analytics.custom_clear')}</button>
        )}
      </div>
    </div>
  )
}
