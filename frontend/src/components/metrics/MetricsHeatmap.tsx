'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Average by weekday and hour, so the busy times stand out. One color grows stronger with the value.
 * JA: 曜日と時刻ごとの平均。混む時間がひと目で分かるよう、値が大きいほど同じ色を濃くする。
 */
import { useMemo, useState } from 'react'
import SectionCard from '@/components/ui/SectionCard'
import { INPUT_CLASS } from '@/components/ui/Field'
import { useI18n } from '@/contexts/I18nContext'
import { formatByUnit, type MetricUnit } from '@/lib/metricsFormat'
import type { Heatmap, HeatmapField } from '@/types'

interface Props {
  data: Heatmap | null
  field: HeatmapField
  onChangeField: (field: HeatmapField) => void
  timezone: string
  /** EN: The record limit was reached. JA: 記録の件数が上限に達した。 */
  truncated: boolean
}

const WEEKDAYS = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun']
const HOURS = Array.from({ length: 24 }, (_, hour) => hour)
const FIELDS: HeatmapField[] = ['player_count', 'cpu_percent', 'tps', 'mspt', 'tick_lag_ms']
const FAINTEST = 12

const shade = (ratio: number) => `color-mix(in oklab, var(--chart-line) ${Math.round(FAINTEST + (100 - FAINTEST) * ratio)}%, transparent)`

export default function MetricsHeatmap({ data, field, onChangeField, timezone, truncated }: Props) {
  const { t } = useI18n()
  const [active, setActive] = useState<{ day: number; hour: number } | null>(null)
  const unit = (data?.unit || 'count') as MetricUnit
  const grid = useMemo(() => {
    const rows: (number | null)[][] = WEEKDAYS.map(() => Array(24).fill(null))
    for (const cell of data?.cells ?? []) rows[cell.weekday][cell.hour] = cell.avg
    return rows
  }, [data])

  const max = data?.max_value ?? 0
  const read = (day: number, hour: number) => {
    const value = grid[day][hour]
    return t('analytics.heatmap_cell', {
      day: t(`analytics.wd_${WEEKDAYS[day]}`),
      hour,
      value: value == null ? t('analytics.not_measured') : formatByUnit(value, unit),
    })
  }
  // EN: The busiest cell is what most people come for, so it is written out. JA: いちばん知りたい「最も大きいところ」は文字でも示す。
  let top: { day: number; hour: number; value: number } | null = null
  grid.forEach((row, day) => row.forEach((value, hour) => { if (value != null && value > (top?.value ?? 0)) top = { day, hour, value } }))
  const shown = active ?? (top as { day: number; hour: number } | null)

  return (
    <SectionCard
      title={t('analytics.heatmap_title')}
      description={t('analytics.heatmap_tz', { tz: data?.timezone_basis || timezone })}
      actions={
        <select value={field} onChange={(event) => onChangeField(event.target.value as HeatmapField)} aria-label={t('analytics.compare_metric')} className={`${INPUT_CLASS} w-auto`}>
          {FIELDS.map((item) => <option key={item} value={item}>{t(`analytics.hm_field_${item}`)}</option>)}
        </select>
      }
    >
      <p aria-live="polite" className="min-h-6 text-base font-bold text-gray-800 dark:text-white">
        {shown ? (active ? read(shown.day, shown.hour) : t('analytics.heatmap_top', { text: read(shown.day, shown.hour) })) : t('analytics.error_no_data')}
      </p>
      <div className="custom-scrollbar overflow-x-auto">
        <div className="min-w-[36rem]" onMouseLeave={() => setActive(null)}>
          {grid.map((row, day) => (
            <div key={WEEKDAYS[day]} className="flex items-center gap-0.5 py-px">
              <span className="w-9 shrink-0 text-xs font-bold text-gray-600 dark:text-gray-300">{t(`analytics.wd_${WEEKDAYS[day]}`)}</span>
              {row.map((value, hour) => (
                <span
                  key={hour}
                  tabIndex={0}
                  role="img"
                  aria-label={read(day, hour)}
                  onMouseEnter={() => setActive({ day, hour })}
                  onFocus={() => setActive({ day, hour })}
                  onBlur={() => setActive(null)}
                  className="h-7 flex-1 rounded-md border border-pastel-blue/40 hover:border-gray-700 dark:border-dream-border dark:hover:border-white sm:h-8"
                  style={value == null || max <= 0 ? undefined : { backgroundColor: shade(Math.max(0, Math.min(1, value / max))) }}
                />
              ))}
            </div>
          ))}
          <div className="flex pt-1">
            <span className="w-9 shrink-0" />
            {HOURS.map((hour) => <span key={hour} className="flex-1 text-center text-xs tabular-nums text-gray-600 dark:text-gray-300">{hour % 3 === 0 ? hour : ''}</span>)}
          </div>
        </div>
      </div>
      <div className="flex flex-wrap items-center gap-2 text-xs text-gray-600 dark:text-gray-300">
        <span>{t('analytics.heatmap_low')}</span>
        <span aria-hidden="true" className="h-3 w-24 rounded-full" style={{ background: `linear-gradient(to right, ${shade(0)}, ${shade(1)})` }} />
        <span>{t('analytics.heatmap_high')}</span>
        {data && <span className="sm:ml-auto">{t('analytics.dq_measured', { measured: data.measured_count, missing: data.missing_count })}</span>}
      </div>
      {truncated && <p className="text-sm font-bold text-amber-800 dark:text-dream-neon-yellow">{t('analytics.dq_truncated')}</p>}
    </SectionCard>
  )
}
