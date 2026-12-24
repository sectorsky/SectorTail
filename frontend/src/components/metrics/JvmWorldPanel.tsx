'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Java memory, cleanup time, and world load. Explains what is needed when a value cannot be measured.
 * JA: Java のメモリ、掃除にかかった時間、ワールドの負荷を示す。計測できない場合は、必要なものを説明する。
 */
import type { ReactNode } from 'react'
import MetricChart from '@/components/metrics/MetricChart'
import type { MetricPoint } from '@/components/metrics/MetricChartGrid'
import { useI18n } from '@/contexts/I18nContext'
import { formatMb, formatMs, type MetricUnit } from '@/lib/metricsFormat'
import { translateKeySafe } from '@/lib/utils'
import type { MetricCapability, MetricsCapabilities } from '@/types'

interface Props {
  data: MetricPoint[]
  caps: MetricsCapabilities | null
  formatTime: (epoch: number) => string
}

const HEIGHT = 160
const PANELS: { key: 'jvm_heap_used_mb' | 'gc_time_ms' | 'tile_entity_count' | 'loaded_chunks_count'; labelKey: string; unit: MetricUnit; capability: string }[] = [
  { key: 'jvm_heap_used_mb', labelKey: 'analytics.jvm_heap_used', unit: 'mb', capability: 'jvm_heap' },
  { key: 'gc_time_ms', labelKey: 'analytics.jvm_gc_title', unit: 'ms', capability: 'jvm_heap' },
  { key: 'tile_entity_count', labelKey: 'analytics.tile_entities', unit: 'count', capability: 'tile_entity_count' },
  { key: 'loaded_chunks_count', labelKey: 'analytics.loaded_chunks', unit: 'count', capability: 'tile_entity_count' },
]

export default function JvmWorldPanel({ data, caps, formatTime }: Props) {
  const { t } = useI18n()
  const latest = data[data.length - 1]
  const reasonOf = (capability?: MetricCapability): string => {
    if (!capability || capability.supported) return t('analytics.not_measured')
    const reason = capability.reason ? translateKeySafe(t, `analytics.cap_reason_${capability.reason}`, capability.reason) : t('analytics.not_supported')
    return capability.note ? `${reason} (${translateKeySafe(t, `analytics.cap_note_${capability.note}`, capability.note)})` : reason
  }
  const noteOf = (key: string): ReactNode => {
    if (key === 'jvm_heap_used_mb' && latest?.jvm_heap_max_mb != null) return t('analytics.jvm_heap_limit', { value: formatMb(latest.jvm_heap_max_mb) })
    if (key === 'loaded_chunks_count' && latest?.world_load_time_ms != null) return t('analytics.world_load_time_latest', { value: formatMs(latest.world_load_time_ms) })
    return null
  }

  return (
    <section className="space-y-3">
      <h3 className="text-base font-extrabold text-gray-800 dark:text-white">{t('analytics.section_jvm_world')}</h3>
      <div className="grid gap-4 xl:grid-cols-2">
        {PANELS.map(({ key, labelKey, unit, capability }) => {
          const measured = data.some((row) => row[key] != null)
          return (
            <figure key={key} className="min-w-0 rounded-3xl border border-pastel-blue/40 bg-white p-4 dark:border-dream-border dark:bg-dream-surface">
              <figcaption className="mb-2 text-sm font-bold text-gray-800 dark:text-white">
                {t(labelKey)}
                {noteOf(key) && <span className="ml-2 font-normal text-gray-600 dark:text-gray-300">{noteOf(key)}</span>}
              </figcaption>
              {measured
                ? <MetricChart title={t(labelKey)} data={data} dataKey={key} unit={unit} height={HEIGHT} formatTime={formatTime} notMeasuredLabel={t('analytics.not_measured')} syncId="jvm" />
                : <p className="px-2 py-6 text-sm text-gray-600 dark:text-gray-300">{reasonOf(caps?.metrics?.[capability] as MetricCapability | undefined)}</p>}
            </figure>
          )
        })}
      </div>
    </section>
  )
}
