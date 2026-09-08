'use client'
import type { MetricsSummaryResponse } from '@/types'
import { formatDuration } from '@/lib/metricsFormat'

/**
 * [今回追加: 監査 Phase1 / ダッシュボード改修1, 6, 12] KPI カード群。
 *
 * - 各指標の平均/最小/最大/p95/最新値 + 実測数/欠測数をカード表示する。
 *   null は「未計測」(0 ではない) として表示する。
 * - サンプル数・欠測数・欠測率・最終収集時刻・データ粒度の品質カードと、
 *   サンプル間隔ベースの稼働率カードを含む。
 * - 画面幅が狭い場合も grid の折り返しで横にはみ出さない。
 */

interface Props {
  summary: MetricsSummaryResponse
  t: (key: string, params?: Record<string, string | number>) => string
  fmtTime: (iso: string | null) => string
  /** 表示する指標 (フィールド名, タイトルキー, フォーマッタ) */
  fields: Array<{ key: string; titleKey: string; format: (v: number | null) => string }>
}

export default function KpiCards({ summary, t, fmtTime, fields }: Props) {
  const dq = summary.data_quality
  const up = summary.uptime
  const notMeasured = t('analytics.not_measured')

  return (
    <div className="space-y-4">
      <h2 className="font-black text-gray-800 dark:text-white">{t('analytics.section_kpi')}</h2>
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
              <div className="mb-2 truncate text-xs font-black text-gray-500 dark:text-gray-300">
                {t(titleKey)}
              </div>
              <div className="grid grid-cols-3 gap-2">
                {stat('kpi_avg', agg.avg)}
                {stat('kpi_min', agg.min)}
                {stat('kpi_max', agg.max)}
                {stat('kpi_p95', agg.p95)}
                {stat('kpi_latest', agg.latest)}
                <div className="min-w-0">
                  <div className="text-[11px] font-semibold text-gray-400">{t('analytics.dq_missing')}</div>
                  {/* [TSK-03] サンプル件数であることが分かるよう単位 (件/samples) を付与し、
                      tooltip に実測/欠測の意味の補足 (dq_measured_help) を表示する */}
                  <div className="truncate text-sm font-black text-gray-800 dark:text-white" title={t('analytics.dq_measured_help')}>
                    {agg.missing_count} {t('analytics.dq_samples_unit')}
                  </div>
                </div>
              </div>
              {/* [TSK-03] 実測/欠測は i18n 更新済みキーで単位 (件/samples) 付き表示となり、
                  さらに tooltip と小字注記で「サンプル件数」である旨の補足を併記する */}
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
          <div className="mb-2 truncate text-xs font-black text-gray-500 dark:text-gray-300">
            {t('analytics.dq_title')}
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
          <div className="mb-2 truncate text-xs font-black text-gray-500 dark:text-gray-300">
            {t('analytics.uptime_title')}
          </div>
          {up.availability_percent == null ? (
            <div className="text-sm font-semibold text-amber-500">
              {t('analytics.uptime_unavailable', {
                reason: t(`analytics.uptime_reason_${up.unavailable_reason ?? 'insufficient_data'}`),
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
