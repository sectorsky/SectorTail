'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: The period in one sentence and four numbers. KpiDetails lists every figure behind them in a table.
 * JA: 期間のまとめを 1 文と 4 つの数字で示す。KpiDetails は、その元になる数値をすべて表で示す。
 */
import { useI18n } from '@/contexts/I18nContext'
import { formatByUnit, formatDuration, type MetricUnit } from '@/lib/metricsFormat'
import { LOAD_LEVEL_TEXT, serverLoadLevel } from '@/lib/serverLoad'
import { cn, translateKeySafe } from '@/lib/utils'
import type { MetricsSummaryResponse, PlayerAnalysis } from '@/types'

const DETAIL_FIELDS: [key: string, labelKey: string, unit: MetricUnit][] = [
  ['tps', 'analytics.tps', 'tps'],
  ['mspt', 'analytics.mspt', 'ms'],
  ['player_count', 'analytics.players', 'count'],
  ['cpu_percent', 'analytics.cpu', 'percent'],
  ['memory_mb', 'analytics.memory', 'mb'],
]
const ALMOST_ALWAYS = 99
const MOSTLY = 60

export default function KpiCards({ summary, players }: { summary: MetricsSummaryResponse; players: PlayerAnalysis | null }) {
  const { t } = useI18n()
  const { aggregates, uptime } = summary
  const value = (key: string, stat: 'avg' | 'max', unit: MetricUnit) => {
    const number = aggregates[key]?.[stat]
    return number == null ? null : formatByUnit(number, unit)
  }
  const level = serverLoadLevel(aggregates.tps?.avg, aggregates.mspt?.avg)
  const running = uptime.availability_percent
  const peak = players?.peak_concurrent ?? aggregates.player_count?.max ?? null

  const sentences = [
    running == null
      ? null
      : t(running >= ALMOST_ALWAYS ? 'analytics.sum_always' : running >= MOSTLY ? 'analytics.sum_mostly' : 'analytics.sum_partly', { duration: formatDuration(uptime.running_seconds, t) }),
    level && t(`analytics.sum_load_${level}`),
    peak == null ? null : peak > 0 ? t('analytics.sum_players', { count: Math.round(peak) }) : t('analytics.sum_nobody'),
  ].filter(Boolean)

  const tiles = [
    { key: 'load', label: t('load.title'), main: level ? t(`load.${level}`) : t('analytics.not_measured'), tone: level ? LOAD_LEVEL_TEXT[level] : '', sub: value('tps', 'avg', 'tps') && t('analytics.average_of', { value: `TPS ${value('tps', 'avg', 'tps')}` }) },
    { key: 'players', label: t('analytics.pa_peak'), main: peak == null ? t('analytics.not_measured') : t('analytics.people', { count: Math.round(peak) }), sub: players?.avg_concurrent != null && t('analytics.average_of', { value: t('analytics.people', { count: players.avg_concurrent }) }) },
    { key: 'cpu', label: t('analytics.cpu'), main: value('cpu_percent', 'avg', 'percent') ?? t('analytics.not_measured'), sub: value('cpu_percent', 'max', 'percent') && t('analytics.highest_of', { value: value('cpu_percent', 'max', 'percent')! }) },
    { key: 'memory', label: t('analytics.memory'), main: value('memory_mb', 'avg', 'mb') ?? t('analytics.not_measured'), sub: value('memory_mb', 'max', 'mb') && t('analytics.highest_of', { value: value('memory_mb', 'max', 'mb')! }) },
  ]

  return (
    <section aria-label={t('analytics.section_kpi')} className="space-y-4">
      {sentences.length > 0 && <p className="text-lg font-bold leading-relaxed text-gray-800 dark:text-white">{sentences.join(t('analytics.sentence_gap'))}</p>}
      <dl className="grid grid-cols-2 gap-3 xl:grid-cols-4">
        {tiles.map((tile) => (
          <div key={tile.key} className="card-puffy min-w-0 px-4 py-4 sm:px-5">
            <dt className="text-xs font-bold text-gray-600 dark:text-gray-300">{tile.label}</dt>
            <dd className={cn('mt-1 text-2xl font-black text-gray-800 dark:text-white', tile.tone)}>{tile.main}</dd>
            {tile.sub && <dd className="mt-0.5 text-xs text-gray-600 dark:text-gray-300">{tile.sub}</dd>}
          </div>
        ))}
      </dl>
    </section>
  )
}

const CELL = 'px-3 py-2 text-right tabular-nums'

export function KpiDetails({ summary, formatIso }: { summary: MetricsSummaryResponse; formatIso: (iso: string | null) => string }) {
  const { t } = useI18n()
  const { aggregates, uptime, data_quality: quality } = summary
  const facts = (title: string, rows: [string, string][]) => (
    <div className="min-w-0">
      <h3 className="mb-2 text-base font-extrabold text-gray-800 dark:text-white">{title}</h3>
      <dl className="space-y-1.5 text-sm">
        {rows.map(([label, text]) => (
          <div key={label} className="flex justify-between gap-4">
            <dt className="text-gray-600 dark:text-gray-300">{label}</dt>
            <dd className="text-right font-semibold tabular-nums text-gray-800 dark:text-white">{text}</dd>
          </div>
        ))}
      </dl>
    </div>
  )
  const reason = uptime.unavailable_reason ?? 'insufficient_data'

  return (
    <div className="space-y-6">
      <div>
        <h3 className="mb-2 text-base font-extrabold text-gray-800 dark:text-white">{t('analytics.details_numbers')}</h3>
        <div className="custom-scrollbar overflow-x-auto rounded-2xl border border-pastel-blue/40 bg-white dark:border-dream-border dark:bg-dream-surface">
          <table className="w-full min-w-[36rem] text-sm text-gray-800 dark:text-gray-100">
            <thead>
              <tr className="border-b border-pastel-blue/40 text-xs text-gray-600 dark:border-dream-border dark:text-gray-300">
                <th scope="col" className="px-3 py-2 text-left font-bold">{t('analytics.missing_col_metric')}</th>
                {(['avg', 'min', 'max', 'p95', 'latest'] as const).map((stat) => (
                  <th key={stat} scope="col" title={stat === 'p95' ? t('analytics.kpi_p95_hint') : undefined} className={`${CELL} font-bold`}>{t(`analytics.kpi_${stat}`)}</th>
                ))}
                <th scope="col" className={`${CELL} font-bold`}>{t('analytics.missing_col_measured')}</th>
                <th scope="col" className={`${CELL} font-bold`}>{t('analytics.missing_col_missing')}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-pastel-blue/25 dark:divide-dream-border">
              {DETAIL_FIELDS.filter(([key]) => aggregates[key]).map(([key, labelKey, unit]) => (
                <tr key={key}>
                  <th scope="row" className="px-3 py-2 text-left font-bold">{t(labelKey)}</th>
                  {(['avg', 'min', 'max', 'p95', 'latest'] as const).map((stat) => (
                    <td key={stat} className={CELL}>{aggregates[key][stat] == null ? '—' : formatByUnit(aggregates[key][stat], unit)}</td>
                  ))}
                  <td className={CELL}>{aggregates[key].measured_count}</td>
                  <td className={CELL}>{aggregates[key].missing_count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      <div className="grid gap-6 md:grid-cols-2">
        {facts(t('analytics.uptime_title'), [
          [t('analytics.uptime_availability'), uptime.availability_percent == null
            ? t('analytics.uptime_unavailable', { reason: translateKeySafe(t, `analytics.uptime_reason_${reason}`, reason) })
            : `${uptime.availability_percent.toFixed(2)}%`],
          [t('analytics.uptime_running'), formatDuration(uptime.running_seconds, t)],
          [t('analytics.uptime_stopped'), formatDuration(uptime.stopped_seconds, t)],
          [t('analytics.uptime_error'), formatDuration(uptime.error_seconds, t)],
          [t('analytics.uptime_unreachable'), formatDuration(uptime.unreachable_seconds, t)],
          [t('analytics.uptime_unobserved'), formatDuration(uptime.unobserved_seconds, t)],
        ])}
        {facts(t('analytics.dq_title'), [
          [t('analytics.dq_samples'), String(quality.total)],
          [t('analytics.dq_missing'), String(quality.missing_samples)],
          [t('analytics.dq_missing_rate'), quality.missing_rate == null ? '—' : `${(quality.missing_rate * 100).toFixed(1)}%`],
          [t('analytics.dq_last_collected'), formatIso(quality.last_collected_at)],
          [t('analytics.dq_granularity'), t('analytics.dq_granularity_raw')],
        ])}
      </div>
      {quality.truncated && <p className="text-sm font-bold text-amber-800 dark:text-dream-neon-yellow">{t('analytics.dq_truncated')}</p>}
    </div>
  )
}
