'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: One graph of the last hour as a card of its own, so it can be placed anywhere on the server overview.
 * JA: 直近 1 時間のグラフ 1 枚を、サーバーの「概要」の好きな場所に置ける独立したカードとして表示する。
 */
import LoadingSpinner from '@/components/LoadingSpinner'
import JavaWorldFigure, { type JavaWorldMetric } from '@/components/metrics/JavaWorldFigure'
import MetricChart from '@/components/metrics/MetricChart'
import { useI18n } from '@/contexts/I18nContext'
import type { useServerDetail } from '@/hooks/useServerDetail'
import { formatEpochInTz } from '@/lib/datetimeTz'
import type { MetricUnit } from '@/lib/metricsFormat'
import type { OverviewCardId } from '@/lib/overviewLayout'

const HEIGHT = 150
const LOAD: Partial<Record<OverviewCardId, { key: 'tps' | 'player_count' | 'cpu_percent' | 'memory_mb'; labelKey: string; unit: MetricUnit }>> = {
  tps: { key: 'tps', labelKey: 'analytics.tps', unit: 'tps' },
  players: { key: 'player_count', labelKey: 'analytics.players', unit: 'count' },
  cpu: { key: 'cpu_percent', labelKey: 'analytics.cpu', unit: 'percent' },
  memory: { key: 'memory_mb', labelKey: 'analytics.memory', unit: 'mb' },
}
const JAVA: Partial<Record<OverviewCardId, JavaWorldMetric>> = {
  java_memory: 'jvm_heap_used_mb',
  java_cleanup: 'gc_time_ms',
  tile_entities: 'tile_entity_count',
  chunks: 'loaded_chunks_count',
}

export const isMetricCard = (id: OverviewCardId): boolean => id in LOAD || id in JAVA

/** EN: Why no graph can be drawn at all, or an empty string. JA: グラフをまったく描けない理由。描ける場合は空文字。 */
export function metricsMessageKey(detail: Pick<ReturnType<typeof useServerDetail>, 'metricsErrorKey' | 'metrics'>): string {
  if (detail.metricsErrorKey) return detail.metricsErrorKey === 'forbidden' ? 'server_detail.metrics_forbidden' : 'server_detail.metrics_error'
  return detail.metrics.length === 0 ? 'server_detail.metrics_empty' : ''
}

export default function OverviewMetricCard({ id, detail }: { id: OverviewCardId; detail: ReturnType<typeof useServerDetail> }) {
  const { t } = useI18n()
  const { metrics, metricsLoading, timezone, locale } = detail
  const formatTime = (epoch: number) => formatEpochInTz(epoch, timezone, locale, false)
  const message = metricsMessageKey(detail)
  const java = JAVA[id]
  if (java && !metricsLoading && !message) return <JavaWorldFigure metric={java} data={metrics} caps={detail.metricsCaps} formatTime={formatTime} />

  const load = LOAD[id]
  const notSupported = id === 'tps' && metrics.at(-1)?.tps_status === 'not_supported'
  return (
    <figure className="min-w-0 rounded-3xl border border-line bg-white p-4 dark:bg-dream-surface">
      <figcaption className="mb-2 text-sm font-bold text-gray-800 dark:text-white">
        {t(load ? load.labelKey : `overview.card_${id}`)}
        <span className="ml-2 font-medium text-gray-600 dark:text-gray-300">{t('server_detail.metrics_title')}</span>
      </figcaption>
      {metricsLoading ? (
        <LoadingSpinner size="sm" className="py-8" />
      ) : message || !load ? (
        <p className="py-6 text-sm text-gray-600 dark:text-gray-300">{t(message)}</p>
      ) : metrics.some((row) => row[load.key] != null) ? (
        <MetricChart title={t(load.labelKey)} data={metrics} dataKey={load.key} unit={load.unit} height={HEIGHT} formatTime={formatTime} notMeasuredLabel={t('analytics.not_measured')} syncId="server-overview" />
      ) : (
        <p className="py-6 text-sm text-gray-600 dark:text-gray-300">{t(notSupported ? 'server_detail.metrics_not_supported' : 'analytics.not_measured')}</p>
      )}
    </figure>
  )
}
