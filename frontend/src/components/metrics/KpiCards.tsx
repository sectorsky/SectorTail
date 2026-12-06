'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Key Performance Indicators (KPI) card grid displaying averages, extrema, and percentiles.
 * JA: 平均値、最小・最大値、および 95 パーセンタイル値を要約表示する主要業績指標 (KPI) カードグリッド。
 */

import type { MetricsSummaryResponse } from '@/types'
import { formatDuration } from '@/lib/metricsFormat'
import { translateKeySafe } from '@/lib/utils'
import { YumekawaIcon } from '@/components/icons/YumekawaIcon'
import { MetricFieldIcon } from '@/components/icons/semanticIcons'

/**
 * EN: KPI cards presenting metric aggregates, data quality indicators, and probe uptime.
 * JA: 指標集計値、データ品質評価、およびプローブ稼働率を提示する主要業績指標カード群。
 */

interface Props {
  summary: MetricsSummaryResponse
  t: (key: string, params?: Record<string, string | number>) => string
  fmtTime: (iso: string | null) => string
  /**
   * EN: Configured metric fields to render with title keys and custom value formatters.
   * JA: タイトルキーおよびカスタムフォーマッタを備えた表示対象指標の定義配列。
   */
  fields: Array<{ key: string; titleKey: string; format: (v: number | null) => string }>
}

export default function KpiCards({ summary, t, fmtTime, fields }: Props) {
  const dq = summary.data_quality
  const up = summary.uptime
  const notMeasured = t('analytics.not_measured')

  return (
    <div className="space-y-4">
      <h2 className="font-black text-gray-800 dark:text-white flex items-center gap-2">
        <YumekawaIcon name="chart" tone="blue" size={18} />
        <span>{t('analytics.section_kpi')}</span>
      </h2>
      {/* 指標別 KPI カード */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4">
        {fields.map(({ key, titleKey, format }) => {
          const agg = summary.aggregates[key]
          if (!agg) return null
          const stat = (labelKey: string, value: number | null) => (
            <div key={labelKey} className="min-w-0">
              <div className="text-[11px] font-semibold text-gray-400">{t(`analytics.${labelKey}`)}</div>
              <div className="truncate text-sm font-black text-gray-800 dark:text-white">
                {value == null ? notMeasured : format(value)}
              </div>
            </div>
          )
          return (
            <div key={key} className="card-puffy p-4 min-w-0">
              <div className="mb-2 flex items-center gap-1.5 truncate text-xs font-black text-gray-500 dark:text-gray-300">
                <MetricFieldIcon i18nKey={titleKey} size={14} />
                <span className="truncate">{t(titleKey)}</span>
              </div>
              <div className="grid grid-cols-3 gap-2">
                {stat('kpi_avg', agg.avg)}
                {stat('kpi_min', agg.min)}
                {stat('kpi_max', agg.max)}
                {stat('kpi_p95', agg.p95)}
                {stat('kpi_latest', agg.latest)}
                <div className="min-w-0">
                  <div className="text-[11px] font-semibold text-gray-400">{t('analytics.dq_missing')}</div>
                  {/* EN: Missing sample count with descriptive tooltip. JA: 欠測サンプル件数および説明ツールチップ。 */}
                  <div className="truncate text-sm font-black text-gray-800 dark:text-white" title={t('analytics.dq_measured_help')}>
                    {agg.missing_count} {t('analytics.dq_samples_unit')}
                  </div>
                </div>
              </div>
              {/* EN: Measured and missing sample breakdown note. JA: 実測・欠測サンプル件数の内訳注記。 */}
              <div className="mt-1 text-[11px] font-semibold text-gray-400" title={t('analytics.dq_measured_help')}>
                {t('analytics.dq_measured', { measured: agg.measured_count, missing: agg.missing_count })}
              </div>
              <div className="mt-0.5 text-[10px] font-semibold text-gray-400/80">
                {t('analytics.dq_measured_help')}
              </div>
            </div>
          )
        })}

        {/* データ品質カード */}
        <div className="card-puffy p-4 min-w-0">
          <div className="mb-2 flex items-center gap-1.5 truncate text-xs font-black text-gray-500 dark:text-gray-300">
            <MetricFieldIcon i18nKey="analytics.dq_title" size={14} />
            <span className="truncate">{t('analytics.dq_title')}</span>
          </div>
          <div className="space-y-1 text-sm font-semibold text-gray-700 dark:text-gray-200">
            <div className="flex justify-between gap-2"><span>{t('analytics.dq_samples')}</span><span>{dq.total}</span></div>
            <div className="flex justify-between gap-2"><span>{t('analytics.dq_missing')}</span><span>{dq.missing_samples}</span></div>
            <div className="flex justify-between gap-2">
              <span>{t('analytics.dq_missing_rate')}</span>
              <span>{dq.missing_rate == null ? '—' : `${(dq.missing_rate * 100).toFixed(1)}%`}</span>
            </div>
            <div className="flex justify-between gap-2">
              <span>{t('analytics.dq_last_collected')}</span>
              <span className="truncate">{fmtTime(dq.last_collected_at)}</span>
            </div>
            <div className="flex justify-between gap-2">
              <span>{t('analytics.dq_granularity')}</span>
              <span>{t('analytics.dq_granularity_raw')}</span>
            </div>
          </div>
          {dq.truncated && (
            <div className="mt-1 text-[11px] font-semibold text-amber-500">{t('analytics.dq_truncated')}</div>
          )}
        </div>

        {/* 稼働率カード (サンプル間隔ベース) */}
        <div className="card-puffy p-4 min-w-0">
          <div className="mb-2 flex items-center gap-1.5 truncate text-xs font-black text-gray-500 dark:text-gray-300">
            <MetricFieldIcon i18nKey="analytics.uptime_title" size={14} />
            <span className="truncate">{t('analytics.uptime_title')}</span>
          </div>
          {up.availability_percent == null ? (
            <div className="text-sm font-semibold text-amber-500">
              {t('analytics.uptime_unavailable', {
                reason: translateKeySafe(
                  t,
                  `analytics.uptime_reason_${up.unavailable_reason ?? 'insufficient_data'}`,
                  up.unavailable_reason || t('analytics.uptime_reason_insufficient_data'),
                ),
              })}
            </div>
          ) : (
            <div className="mb-1 text-2xl font-black text-gray-800 dark:text-white">
              {up.availability_percent.toFixed(2)}%
              <span className="ml-2 text-xs font-semibold text-gray-400">{t('analytics.uptime_availability')}</span>
            </div>
          )}
          <div className="space-y-1 text-sm font-semibold text-gray-700 dark:text-gray-200">
            <div className="flex justify-between gap-2"><span>{t('analytics.uptime_running')}</span><span>{formatDuration(up.running_seconds, t)}</span></div>
            <div className="flex justify-between gap-2"><span>{t('analytics.uptime_stopped')}</span><span>{formatDuration(up.stopped_seconds, t)}</span></div>
            <div className="flex justify-between gap-2"><span>{t('analytics.uptime_error')}</span><span>{formatDuration(up.error_seconds, t)}</span></div>
            <div className="flex justify-between gap-2"><span>{t('analytics.uptime_unreachable')}</span><span>{formatDuration(up.unreachable_seconds, t)}</span></div>
            {up.unobserved_seconds > 0 && (
              <div className="flex justify-between gap-2"><span>{t('analytics.uptime_unobserved')}</span><span>{formatDuration(up.unobserved_seconds, t)}</span></div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
