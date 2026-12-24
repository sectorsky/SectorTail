'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: One graph about Java or the world. Explains what is needed when the value cannot be measured.
 * JA: Java またはワールドについてのグラフ 1 枚。計測できない場合は、必要なものを説明する。
 */
import MetricChart from '@/components/metrics/MetricChart'
import type { MetricPoint } from '@/components/metrics/MetricChartGrid'
import { useI18n } from '@/contexts/I18nContext'
import { formatMb, formatMs, type MetricUnit } from '@/lib/metricsFormat'
import { translateKeySafe } from '@/lib/utils'
import type { MetricCapability, MetricsCapabilities } from '@/types'

const HEIGHT = 160
const FIGURES = {
  jvm_heap_used_mb: { labelKey: 'analytics.jvm_heap_used', unit: 'mb', capability: 'jvm_heap' },
  gc_time_ms: { labelKey: 'analytics.jvm_gc_title', unit: 'ms', capability: 'jvm_heap' },
  tile_entity_count: { labelKey: 'analytics.tile_entities', unit: 'count', capability: 'tile_entity_count' },
  loaded_chunks_count: { labelKey: 'analytics.loaded_chunks', unit: 'count', capability: 'tile_entity_count' },
} as const satisfies Record<string, { labelKey: string; unit: MetricUnit; capability: string }>

export type JavaWorldMetric = keyof typeof FIGURES
export const JAVA_WORLD_METRICS = Object.keys(FIGURES) as JavaWorldMetric[]

interface Props {
  metric: JavaWorldMetric
  data: MetricPoint[]
  caps: MetricsCapabilities | null
  formatTime: (epoch: number) => string
}

export default function JavaWorldFigure({ metric, data, caps, formatTime }: Props) {
  const { t } = useI18n()
  const { labelKey, unit, capability } = FIGURES[metric]
  const latest = data[data.length - 1]
  const reason = (): string => {
    const found = caps?.metrics?.[capability] as MetricCapability | undefined
    if (!found || found.supported) return t('analytics.not_measured')
    const text = found.reason ? translateKeySafe(t, `analytics.cap_reason_${found.reason}`, found.reason) : t('analytics.not_supported')
    return found.note ? `${text} (${translateKeySafe(t, `analytics.cap_note_${found.note}`, found.note)})` : text
  }
  const note = metric === 'jvm_heap_used_mb' && latest?.jvm_heap_max_mb != null
    ? t('analytics.jvm_heap_limit', { value: formatMb(latest.jvm_heap_max_mb) })
    : metric === 'loaded_chunks_count' && latest?.world_load_time_ms != null
      ? t('analytics.world_load_time_latest', { value: formatMs(latest.world_load_time_ms) })
      : null

  return (
    <figure className="min-w-0 rounded-3xl border border-line bg-white p-4 dark:bg-dream-surface">
      <figcaption className="mb-2 text-sm font-bold text-gray-800 dark:text-white">
        {t(labelKey)}
        {note && <span className="ml-2 font-medium text-gray-600 dark:text-gray-300">{note}</span>}
      </figcaption>
      {data.some((row) => row[metric] != null)
        ? <MetricChart title={t(labelKey)} data={data} dataKey={metric} unit={unit} height={HEIGHT} formatTime={formatTime} notMeasuredLabel={t('analytics.not_measured')} syncId="jvm" />
        : <p className="px-2 py-6 text-sm text-gray-600 dark:text-gray-300">{reason()}</p>}
    </figure>
  )
}
