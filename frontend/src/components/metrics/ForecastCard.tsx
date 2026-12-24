'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Estimates where a slowly changing value, such as free disk space, is heading.
 * JA: ディスクの空きなど、ゆっくり変わる値がこの先どうなりそうかを見積もる。
 */
import { useEffect, useState } from 'react'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import SectionCard from '@/components/ui/SectionCard'
import { useI18n } from '@/contexts/I18nContext'
import { metricsApi } from '@/lib/api'
import { formatByUnit, type MetricUnit } from '@/lib/metricsFormat'
import { translateI18nText, translateKeySafe } from '@/lib/utils'
import type { Forecast } from '@/types'

const METRICS = ['disk_free_mb', 'disk_used_percent', 'world_size_mb', 'memory_mb', 'player_count'] as const
const UNITS: Record<(typeof METRICS)[number], MetricUnit> = { disk_free_mb: 'mb', disk_used_percent: 'percent', world_size_mb: 'mb', memory_mb: 'mb', player_count: 'count' }

export default function ForecastCard({ serverId }: { serverId: string }) {
  const { t } = useI18n()
  const [metric, setMetric] = useState<(typeof METRICS)[number]>('disk_free_mb')
  const [days, setDays] = useState(30)
  const [historyDays, setHistoryDays] = useState(30)
  const [thresholdInput, setThresholdInput] = useState('')
  const [data, setData] = useState<Forecast | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let cancelled = false
    setFailed(false)
    const params: Record<string, string | number> = { metric, days, history_days: historyDays }
    const parsedTh = Number(thresholdInput.trim())
    if (thresholdInput.trim() && Number.isFinite(parsedTh)) {
      params.threshold = parsedTh
    }
    metricsApi
      .forecast(serverId, params)
      .then((r) => {
        if (!cancelled) setData(r.data)
      })
      .catch(() => {
        if (!cancelled) {
          setData(null)
          setFailed(true)
        }
      })
    return () => {
      cancelled = true
    }
  }, [serverId, metric, days, historyDays, thresholdInput])

  const statusText = data && data.status !== 'ok'
    ? translateKeySafe(t, `analytics.forecast_status_${data.status}`, t('analytics.forecast_status_unknown'))
    : ''

  const show = (value: number | null | undefined) => formatByUnit(value, UNITS[metric]) || '—'
  const dayOptions = (values: number[]) => values.map((value) => <option key={value} value={value}>{t('analytics.days', { count: value })}</option>)

  return (
    <SectionCard title={t('analytics.forecast_title')} description={t('analytics.forecast_desc')}>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={t('analytics.compare_metric')}>
          <select value={metric} onChange={(event) => setMetric(event.target.value as (typeof METRICS)[number])} className={INPUT_CLASS}>
            {METRICS.map((key) => <option key={key} value={key}>{t(`analytics.hm_field_${key}`)}</option>)}
          </select>
        </Field>
        <Field label={t('analytics.forecast_horizon')}>
          <select value={days} onChange={(event) => setDays(Number(event.target.value))} className={INPUT_CLASS}>{dayOptions([7, 30, 60, 90])}</select>
        </Field>
        <Field label={t('analytics.forecast_history_days')}>
          <select value={historyDays} onChange={(event) => setHistoryDays(Number(event.target.value))} className={INPUT_CLASS}>{dayOptions([7, 14, 30, 90, 180])}</select>
        </Field>
        <Field label={t('analytics.forecast_threshold_label')}>
          <input type="number" step="any" value={thresholdInput} onChange={(event) => setThresholdInput(event.target.value)} placeholder={t('analytics.optional')} className={INPUT_CLASS} />
        </Field>
      </div>
      <div role="status" className="space-y-1.5">
        {failed && <p className="text-sm font-bold text-red-600 dark:text-red-300">{t('analytics.error_generic')}</p>}
        {data && data.status !== 'ok' && <p className="text-sm text-gray-600 dark:text-gray-300">{statusText}{data.reason?.startsWith('i18n:') ? ` (${translateI18nText(data.reason, t)})` : ''}</p>}
        {data?.status === 'ok' && data.prediction && (
          <>
            <p className="text-lg font-bold text-gray-800 dark:text-white">{t('analytics.forecast_prediction', { days, value: show(data.prediction.value) })}</p>
            <p className="text-sm text-gray-700 dark:text-gray-200">{t('analytics.forecast_ci_range', { lower: show(data.prediction.lower), upper: show(data.prediction.upper) })}</p>
            {data.threshold != null && (
              <p className="text-sm font-bold text-gray-800 dark:text-white">
                {data.days_until_threshold != null
                  ? t('analytics.forecast_days_until', { threshold: show(data.threshold), days: data.days_until_threshold })
                  : t('analytics.forecast_threshold_unreachable', { threshold: show(data.threshold), reason: translateI18nText(data.threshold_reason || data.threshold_status || '-', t) })}
              </p>
            )}
            <p className="text-xs text-gray-600 dark:text-gray-300">
              {[
                `${t('analytics.forecast_method')}: ${data.method}`,
                `${t('analytics.forecast_window')}: ${t('analytics.days', { count: data.window_days ?? 0 })}`,
                `${t('analytics.forecast_points')}: ${data.points}`,
                `R²=${data.r2}`,
                data.slope_per_day != null && `${t('analytics.forecast_slope')}: ${data.slope_per_day}`,
                data.rmse != null && `RMSE=${data.rmse}`,
              ].filter(Boolean).join(' / ')}
            </p>
          </>
        )}
      </div>
    </SectionCard>
  )
}
