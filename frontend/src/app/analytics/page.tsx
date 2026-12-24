'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Analytics: how a server has been doing, who played, when it is busy, how servers compare, and tools for export.
 * JA: 分析画面。サーバーの調子、遊んだ人、混む時間、サーバー同士の比較、書き出しなどの道具を、タブで切り替える。
 */
import { useCallback } from 'react'
import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import AnalyticsControls from '@/components/metrics/AnalyticsControls'
import AnalyticsOverview from '@/components/metrics/AnalyticsOverview'
import BaselinePanel from '@/components/metrics/BaselinePanel'
import ChangeEventForm from '@/components/metrics/ChangeEventForm'
import ComparePanel from '@/components/metrics/ComparePanel'
import ExportPanel from '@/components/metrics/ExportPanel'
import ForecastCard from '@/components/metrics/ForecastCard'
import MetricsHeatmap from '@/components/metrics/MetricsHeatmap'
import PlayerUniqueRepeatPanel from '@/components/metrics/PlayerUniqueRepeatPanel'
import EmptyState from '@/components/ui/EmptyState'
import SectionNav from '@/components/ui/SectionNav'
import { useI18n } from '@/contexts/I18nContext'
import { ANALYTICS_TABS, useAnalytics, type AnalyticsTab } from '@/hooks/useAnalytics'
import { formatEpochInTz } from '@/lib/datetimeTz'
import { langToBcp47 } from '@/lib/utils'

export default function AnalyticsPage() {
  const { t, lang } = useI18n()
  const state = useAnalytics()
  const { tab, view, serverId, timezone, showDate, rangeParams, servers } = state
  const locale = langToBcp47(lang)
  const formatEpoch = useCallback((epoch: number) => formatEpochInTz(epoch, timezone, locale, showDate), [timezone, locale, showDate])
  const formatIso = useCallback((iso: string | null) => (iso ? formatEpoch(Date.parse(iso)) : '—'), [formatEpoch])
  // EN: The player tab explains itself even without records. JA: プレイヤーのタブは、記録がなくても説明を表示する。
  const showContent = view === 'ready' || (view === 'empty' && Boolean(serverId) && tab !== 'overview' && tab !== 'time')

  return (
    <AppLayout requiredPermission="menu.metrics.read" title={t('analytics.title')} maxWidth="wide">
      <div className="space-y-5">
        <AnalyticsControls state={state} formatIso={formatIso} />
        <SectionNav
          fit="small"
          label={t('analytics.title')}
          active={tab}
          onSelect={(key) => state.setTab(key as AnalyticsTab)}
          items={ANALYTICS_TABS.map((key) => ({ key, label: t(`analytics.tab_${key}`) }))}
        />

        {(view === 'loading' || view === 'idle') && <LoadingSpinner className="py-16" />}
        {view === 'error' && <p role="alert" className="card-puffy px-6 py-10 text-center text-sm font-bold text-red-600 dark:text-red-300">{state.errorMessage}</p>}
        {view === 'empty' && !showContent && <EmptyState title={t('analytics.empty_title')} description={t('analytics.empty_desc')} />}

        {showContent && tab === 'overview' && <AnalyticsOverview state={state} formatEpoch={formatEpoch} formatIso={formatIso} />}
        {showContent && tab === 'player_unique_repeat' && <PlayerUniqueRepeatPanel serverId={serverId} data={state.playerAnalysis} timezone={timezone} onReload={state.reload} formatIso={formatIso} />}
        {showContent && tab === 'time' && (
          <MetricsHeatmap data={state.heatmap} field={state.heatmapField} onChangeField={state.setHeatmapField} timezone={timezone} truncated={state.summary?.data_quality.truncated ?? false} />
        )}
        {showContent && tab === 'compare' && (
          <div className="space-y-5">
            <ComparePanel servers={servers} rangeParams={rangeParams} formatTime={formatEpoch} />
            <BaselinePanel serverId={serverId} rangeParams={rangeParams} />
          </div>
        )}
        {showContent && tab === 'tools' && (
          <div className="grid grid-cols-1 items-start gap-5 xl:grid-cols-2">
            <ExportPanel serverId={serverId} rangeParams={rangeParams} timezone={timezone} />
            <ForecastCard serverId={serverId} />
            <ChangeEventForm serverId={serverId} onCreated={state.reload} />
          </div>
        )}
      </div>
    </AppLayout>
  )
}
