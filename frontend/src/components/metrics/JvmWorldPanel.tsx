'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: JVM heap memory usage, garbage collection latency, and world loaded chunk metrics panel.
 * JA: JVM ヒープ使用量、ガベージコレクション停止時間、およびロード済みチャンク数を表示するパネル。
 */

import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { DESIGN_HEX } from '@/lib/designTokens'
import { formatCount, formatMb, formatMs } from '@/lib/metricsFormat'
import { langToBcp47, translateKeySafe } from '@/lib/utils'
import type { Metric, MetricsCapabilities } from '@/types'
import { YumekawaIcon } from '@/components/icons/YumekawaIcon'
import { MetricFieldIcon } from '@/components/icons/semanticIcons'

type Cap = { supported: boolean; reason?: string | null; note?: string | null }

interface Props {
  data: (Metric & { time?: string })[]
  caps: MetricsCapabilities | null
  t: (key: string, params?: Record<string, string | number>) => string
  /**
   * EN: Chart height override for compact embedded views.
   * JA: 埋め込み表示時のチャート高さ指定。
   */
  height?: number
}

function withFormattedTime(
  rows: (Metric & { time?: string })[],
  timezone: string,
  locale: string,
): (Metric & { time: string })[] {
  return rows.map((row) => {
    if (row.time) return row as Metric & { time: string }
    let label = ''
    const ts = row.sampled_at || row.timestamp
    if (ts) {
      const dt = new Date(ts)
      if (!Number.isNaN(dt.getTime())) {
        try {
          label = new Intl.DateTimeFormat(locale, {
            timeZone: timezone,
            hour: '2-digit',
            minute: '2-digit',
          }).format(dt)
        } catch {
          label = new Intl.DateTimeFormat(locale, {
            timeZone: 'UTC',
            hour: '2-digit',
            minute: '2-digit',
          }).format(dt)
        }
      }
    }
    return { ...row, time: label }
  })
}

/**
 * EN: JVM heap memory, garbage collection, and world chunk metrics breakdown panel.
 * JA: JVM ヒープメモリ、GC レイテンシ、およびワールドチャンク統計の内訳パネル。
 */
export default function JvmWorldPanel({ data, caps, t, height = 220 }: Props) {
  const { lang } = useI18n()
  const { timezone } = useAppSettings()
  const chartData = withFormattedTime(data, timezone, langToBcp47(lang))
  const capOf = (key: string): Cap | undefined => caps?.metrics?.[key] as Cap | undefined
  const reasonText = (c?: Cap): string => {
    if (!c) return t('analytics.not_measured')
    if (c.supported) return ''
    const base = c.reason ? translateKeySafe(t, `analytics.cap_reason_${c.reason}`, c.reason) : t('analytics.not_supported')
    const note = c.note ? ` (${translateKeySafe(t, `analytics.cap_note_${c.note}`, c.note)})` : ''
    return `${base}${note}`
  }
  const notMeasured = t('analytics.not_measured')
  const latest = data.length > 0 ? data[data.length - 1] : null

  const jvmCap = capOf('jvm_heap')
  const worldCap = capOf('tile_entity_count')
  const hasJvm = data.some(d => d.jvm_heap_used_mb != null || d.jvm_heap_max_mb != null)
  const hasGc = data.some(d => d.gc_time_ms != null)
  const hasWorld = data.some(d => d.tile_entity_count != null || d.loaded_chunks_count != null)

  const noteBox = (text: string) => (
    <div className="py-8 text-center text-sm text-amber-500 font-semibold">
      {t('analytics.integration_unavailable', { reason: text })}
    </div>
  )

  return (
    <div className="space-y-4">
      <h2 className="font-black text-gray-800 dark:text-white flex items-center gap-2">
        <YumekawaIcon name="cpu" tone="purple" size={18} />
        <span>{t('analytics.section_jvm_world')}</span>
      </h2>
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2 xl:grid-cols-3">
        {/* EN: JVM Heap memory usage (MB axis). JA: JVM ヒープメモリ使用量 (MB 軸)。 */}
        <div className="card-puffy p-6 min-w-0" role="figure" aria-label={`${t('analytics.chart_aria_prefix')}${t('analytics.jvm_heap_title')}`}>
          <h3 className="mb-3 font-black text-gray-800 dark:text-white break-words flex items-center gap-2">
            <MetricFieldIcon i18nKey="analytics.jvm_heap_title" size={16} />
            <span>{t('analytics.jvm_heap_title')}</span>
          </h3>
          {jvmCap && !jvmCap.supported ? noteBox(reasonText(jvmCap)) : !hasJvm ? (
            <div className="py-8 text-center text-sm text-gray-400">{notMeasured}</div>
          ) : (
            <ResponsiveContainer width="100%" height={height}>
              <LineChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke={DESIGN_HEX.chartGrid} />
                <XAxis dataKey="time" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} unit="MB" />
                <Tooltip
                  contentStyle={{ borderRadius: '12px' }}
                  formatter={(v) => [v == null ? notMeasured : formatMb(Number(v)), '']}
                />
                <Legend />
                <Line type="monotone" dataKey="jvm_heap_used_mb" name={t('analytics.jvm_heap_used')} stroke={DESIGN_HEX.pastelPurple} strokeWidth={2} dot={false} connectNulls={false} />
                <Line type="monotone" dataKey="jvm_heap_max_mb" name={t('analytics.jvm_heap_max')} stroke={DESIGN_HEX.neonPurple} strokeWidth={2} strokeDasharray="6 4" dot={false} connectNulls={false} />
              </LineChart>
            </ResponsiveContainer>
          )}
        </div>

        {/* EN: Garbage collection pause latency (ms axis). JA: ガベージコレクション停止時間 (ms 軸)。 */}
        <div className="card-puffy p-6 min-w-0" role="figure" aria-label={`${t('analytics.chart_aria_prefix')}${t('analytics.jvm_gc_title')}`}>
          <h3 className="mb-3 font-black text-gray-800 dark:text-white break-words flex items-center gap-2">
            <MetricFieldIcon i18nKey="analytics.jvm_gc_title" size={16} />
            <span>{t('analytics.jvm_gc_title')}</span>
          </h3>
          {jvmCap && !jvmCap.supported ? noteBox(reasonText(jvmCap)) : !hasGc ? (
            <div className="py-8 text-center text-sm text-gray-400">{notMeasured}</div>
          ) : (
            <ResponsiveContainer width="100%" height={height}>
              <LineChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke={DESIGN_HEX.chartGrid} />
                <XAxis dataKey="time" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} unit="ms" />
                <Tooltip
                  contentStyle={{ borderRadius: '12px' }}
                  formatter={(v) => [v == null ? notMeasured : formatMs(Number(v)), t('analytics.gc_time')]}
                />
                <Line type="monotone" dataKey="gc_time_ms" name={t('analytics.gc_time')} stroke={DESIGN_HEX.neonYellow} strokeWidth={2} dot={false} connectNulls={false} />
              </LineChart>
            </ResponsiveContainer>
          )}
        </div>

        {/* EN: Loaded chunk and tile entity count (count axis). JA: ロード済みチャンク数およびタイルエンティティ数 (個数軸)。 */}
        <div className="card-puffy min-w-0 p-6 lg:col-span-2 xl:col-span-1" role="figure" aria-label={`${t('analytics.chart_aria_prefix')}${t('analytics.world_advanced_title')}`}>
          <div className="mb-3 flex items-center justify-between gap-2 flex-wrap">
            <h3 className="flex items-center gap-2 font-black text-gray-800 dark:text-white break-words">
              <MetricFieldIcon i18nKey="analytics.world_advanced_title" size={16} />
              {t('analytics.world_advanced_title')}
            </h3>
            {latest?.world_load_time_ms != null && (
              <span className="text-xs font-semibold text-gray-400">
                {t('analytics.world_load_time_latest', { value: formatMs(latest.world_load_time_ms) })}
              </span>
            )}
          </div>
          {worldCap && !worldCap.supported ? noteBox(reasonText(worldCap)) : !hasWorld ? (
            <div className="py-8 text-center text-sm text-gray-400">{notMeasured}</div>
          ) : (
            <ResponsiveContainer width="100%" height={height}>
              <LineChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke={DESIGN_HEX.chartGrid} />
                <XAxis dataKey="time" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} allowDecimals={false} />
                <Tooltip
                  contentStyle={{ borderRadius: '12px' }}
                  formatter={(v) => [v == null ? notMeasured : formatCount(Number(v)), '']}
                />
                <Legend />
                <Line type="monotone" dataKey="tile_entity_count" name={t('analytics.tile_entities')} stroke={DESIGN_HEX.pastelGreen} strokeWidth={2} dot={false} connectNulls={false} />
                <Line type="monotone" dataKey="loaded_chunks_count" name={t('analytics.loaded_chunks')} stroke={DESIGN_HEX.neonBlue} strokeWidth={2} dot={false} connectNulls={false} />
              </LineChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>
    </div>
  )
}
