'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Overview of a server: a sentence that sums up the period, the main numbers, the charts, and finer figures below.
 * JA: サーバーの概要。期間のまとめを 1 文で示し、主な数字、グラフ、くわしい数値の順に並べる。
 */
import { useMemo } from 'react'
import JvmWorldPanel from '@/components/metrics/JvmWorldPanel'
import KpiCards, { KpiDetails } from '@/components/metrics/KpiCards'
import MetricChartGrid, { type SeriesDef } from '@/components/metrics/MetricChartGrid'
import MetricsSummaryTable from '@/components/metrics/MetricsSummaryTable'
import PlayerAnalyticsCard from '@/components/metrics/PlayerAnalyticsCard'
import AdvancedSection from '@/components/ui/AdvancedSection'
import { useI18n } from '@/contexts/I18nContext'
import type { AnalyticsState } from '@/hooks/useAnalytics'

interface AnalyticsOverviewProps {
  state: AnalyticsState
  formatEpoch: (epoch: number) => string
  formatIso: (iso: string | null) => string
}

export default function AnalyticsOverview({ state, formatEpoch, formatIso }: AnalyticsOverviewProps) {
  const { t } = useI18n()
  const { summary, playerAnalysis, timezone } = state
  const series = useMemo<SeriesDef[]>(() => [
    { key: 'tps', unit: 'tps', name: t('analytics.tps') },
    { key: 'player_count', unit: 'count', name: t('analytics.players') },
    { key: 'cpu_percent', unit: 'percent', name: t('analytics.cpu') },
    { key: 'memory_mb', unit: 'mb', name: t('analytics.memory') },
    { key: 'mspt', unit: 'ms', name: t('analytics.mspt') },
    { key: 'host_cpu_percent', unit: 'percent', name: t('analytics.host_cpu') },
    { key: 'host_memory_percent', unit: 'percent', name: t('analytics.host_memory') },
    { key: 'disk_used_percent', unit: 'percent', name: t('analytics.disk_used') },
  ], [t])

  return (
    <div className="space-y-5">
      {summary && <KpiCards summary={summary} players={playerAnalysis} />}
      <MetricChartGrid
        key={`${state.serverId}-${JSON.stringify(state.rangeParams)}`}
        data={state.metrics}
        series={series}
        visible={state.visible}
        onToggle={state.toggleSeries}
        formatTime={formatEpoch}
        events={state.events}
        serverId={state.serverId}
        rangeParams={state.rangeParams}
      />
      <PlayerAnalyticsCard data={playerAnalysis} timezone={timezone} formatIso={formatIso} />
      {state.serverSummaries.length > 1 && <MetricsSummaryTable items={state.serverSummaries} formatIso={formatIso} onSelect={state.setServerId} />}
      <AdvancedSection title={t('analytics.details_title')} contents={[t('analytics.details_numbers'), t('analytics.uptime_title'), t('analytics.section_jvm_world')]}>
        {summary && <KpiDetails summary={summary} formatIso={formatIso} />}
        <JvmWorldPanel data={state.metrics} caps={state.capabilities} formatTime={formatEpoch} />
      </AdvancedSection>
    </div>
  )
}
