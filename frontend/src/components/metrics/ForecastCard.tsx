'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Predictive capacity forecast card estimating disk, memory, player trends, and days until user threshold.
 * JA: 線形回帰による容量・プレイヤー推移予測と任意閾値までの到達予測日数を算出・表示する容量予測カード。
 */

import { useEffect, useState } from 'react'
import { metricsApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import { translateI18nText, translateKeySafe } from '@/lib/utils'
import type { Forecast } from '@/types'

const METRICS = ['disk_free_mb', 'disk_used_percent', 'world_size_mb', 'memory_mb', 'player_count'] as const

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

  return (
    <div className="card-puffy min-w-0 p-4 space-y-3">
      <h3 className="font-bold text-sm text-gray-700 dark:text-white">{t('analytics.forecast_title')}</h3>
      <div className="flex flex-wrap gap-2 text-xs">
        <select
          value={metric}
          onChange={(e) => setMetric(e.target.value as (typeof METRICS)[number])}
          className="px-2 py-1.5 rounded-lg border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-bold"
        >
          {METRICS.map((m) => <option key={m} value={m}>{t(`analytics.hm_field_${m}`)}</option>)}
        </select>
        <select
          value={days}
          onChange={(e) => setDays(Number(e.target.value))}
          aria-label={t('analytics.forecast_horizon')}
          className="px-2 py-1.5 rounded-lg border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-bold"
        >
          {[7, 30, 60, 90].map((d) => <option key={d} value={d}>{d}d</option>)}
        </select>
        <select
          value={historyDays}
          onChange={(e) => setHistoryDays(Number(e.target.value))}
          aria-label={t('analytics.forecast_history_days')}
          className="px-2 py-1.5 rounded-lg border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-bold"
        >
          {[7, 14, 30, 90, 180].map((h) => (
            <option key={h} value={h}>{t('analytics.forecast_history_option', { days: h })}</option>
          ))}
        </select>
        <input
          type="number"
          step="any"
          value={thresholdInput}
          onChange={(e) => setThresholdInput(e.target.value)}
          placeholder={t('analytics.forecast_threshold_placeholder')}
          className="w-40 px-2 py-1.5 rounded-lg border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-bold"
        />
      </div>
      {failed && <p className="text-xs text-red-500 font-semibold">{t('analytics.error_generic')}</p>}
      {data && data.status !== 'ok' && (
        <p className="text-xs text-amber-500 font-semibold">{statusText}{data.reason ? ` (${translateI18nText(data.reason, t)})` : ''}</p>
      )}
      {data?.status === 'ok' && data.prediction && (
        <div className="text-xs space-y-1 font-semibold text-gray-700 dark:text-gray-200">
          <p>
            {t('analytics.forecast_prediction', { days })}: {data.prediction.value}{' '}
            ({t('analytics.forecast_ci_range', { lower: data.prediction.lower, upper: data.prediction.upper })})
          </p>
          <p className="text-gray-400">
            {t('analytics.forecast_method')}: {data.method} / {t('analytics.forecast_window')}: {data.window_days}d /{' '}
            {t('analytics.forecast_points')}: {data.points} / R²={data.r2}
            {data.slope_per_day != null ? ` / ${t('analytics.forecast_slope')}: ${data.slope_per_day}/d` : ''}
            {data.rmse != null ? ` / RMSE=${data.rmse}` : ''}
          </p>
          {data.threshold != null && (
            <p className="rounded-xl bg-pastel-blue/15 dark:bg-dream-surface/70 px-3 py-1.5 text-gray-700 dark:text-gray-200">
              {data.days_until_threshold != null
                ? t('analytics.forecast_days_until', { threshold: data.threshold, days: data.days_until_threshold })
                : t('analytics.forecast_threshold_unreachable', {
                    threshold: data.threshold,
                    reason: translateI18nText(data.threshold_reason || data.threshold_status || '-', t),
                  })}
            </p>
          )}
        </div>
      )}
    </div>
  )
}
