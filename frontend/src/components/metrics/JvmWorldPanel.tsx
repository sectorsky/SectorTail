'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Java memory, cleanup time, and world load, together on the analytics page.
 * JA: Java のメモリ、掃除にかかった時間、ワールドの負荷を、分析画面にまとめて示す。
 */
import JavaWorldFigure, { JAVA_WORLD_METRICS } from '@/components/metrics/JavaWorldFigure'
import type { MetricPoint } from '@/components/metrics/MetricChartGrid'
import { useI18n } from '@/contexts/I18nContext'
import type { MetricsCapabilities } from '@/types'

interface Props {
  data: MetricPoint[]
  caps: MetricsCapabilities | null
  formatTime: (epoch: number) => string
}

export default function JvmWorldPanel({ data, caps, formatTime }: Props) {
  const { t } = useI18n()
  return (
    <section className="space-y-3">
      <h3 className="text-base font-extrabold text-gray-800 dark:text-white">{t('analytics.section_jvm_world')}</h3>
      <div className="grid gap-4 xl:grid-cols-2">
        {JAVA_WORLD_METRICS.map((metric) => <JavaWorldFigure key={metric} metric={metric} data={data} caps={caps} formatTime={formatTime} />)}
      </div>
    </section>
  )
}
