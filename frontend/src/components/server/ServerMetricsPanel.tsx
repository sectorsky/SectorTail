'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: The last hour of one server, one small chart per measurement.
 * JA: 1 台のサーバーの直近 1 時間を、項目ごとの小さなグラフで示す。
 */
import { useCallback, type ReactNode } from 'react'
import LoadingSpinner from '@/components/LoadingSpinner'
import MetricChart from '@/components/metrics/MetricChart'
import type { MetricPoint } from '@/components/metrics/MetricChartGrid'
import SectionCard from '@/components/ui/SectionCard'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { formatEpochInTz } from '@/lib/datetimeTz'
import type { MetricUnit } from '@/lib/metricsFormat'
import { langToBcp47 } from '@/lib/utils'

interface Props {
  metrics: MetricPoint[]
  loading?: boolean
  errorKey?: string | null
  actions?: ReactNode
}

const HEIGHT = 130
const CHARTS: { key: 'tps' | 'player_count' | 'cpu_percent' | 'memory_mb'; labelKey: string; unit: MetricUnit }[] = [
  { key: 'tps', labelKey: 'analytics.tps', unit: 'tps' },
  { key: 'player_count', labelKey: 'analytics.players', unit: 'count' },
  { key: 'cpu_percent', labelKey: 'analytics.cpu', unit: 'percent' },
  { key: 'memory_mb', labelKey: 'analytics.memory', unit: 'mb' },
]

export default function ServerMetricsPanel({ metrics, loading = false, errorKey = null, actions }: Props) {
  const { t, lang } = useI18n()
  const { timezone } = useAppSettings()
  const locale = langToBcp47(lang)
  const formatTime = useCallback((epoch: number) => formatEpochInTz(epoch, timezone, locale, false), [timezone, locale])
  const tpsStatus = metrics[metrics.length - 1]?.tps_status
  const message = errorKey === 'forbidden'
    ? t('server_detail.metrics_forbidden')
    : errorKey ? t('server_detail.metrics_error') : metrics.length === 0 ? t('server_detail.metrics_empty') : ''

  return (
    <SectionCard title={t('server_detail.metrics_title')} actions={actions}>
      {loading ? (
        <LoadingSpinner className="py-8" />
      ) : message ? (
        <p role={errorKey ? 'alert' : undefined} className={errorKey ? 'py-8 text-center text-sm font-bold text-red-600 dark:text-red-300' : 'py-8 text-center text-sm text-gray-600 dark:text-gray-300'}>{message}</p>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {CHARTS.map(({ key, labelKey, unit }) => (
            <figure key={key} className="min-w-0">
              <figcaption className="mb-1.5 text-sm font-bold text-gray-800 dark:text-white">{t(labelKey)}</figcaption>
              {metrics.some((row) => row[key] != null) ? (
                <MetricChart title={t(labelKey)} data={metrics} dataKey={key} unit={unit} height={HEIGHT} formatTime={formatTime} notMeasuredLabel={t('analytics.not_measured')} syncId="server-overview" />
              ) : (
                <p className="py-6 text-sm text-gray-600 dark:text-gray-300">{key === 'tps' && tpsStatus === 'not_supported' ? t('server_detail.metrics_not_supported') : t('analytics.not_measured')}</p>
              )}
            </figure>
          ))}
        </div>
      )}
    </SectionCard>
  )
}
