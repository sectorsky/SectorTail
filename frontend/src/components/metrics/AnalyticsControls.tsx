'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Which server and period the analytics page shows. Reports sit beside them; everything else is folded away.
 * JA: 分析画面で見るサーバーと期間を選ぶ。レポートをその横に置き、ほかの設定は折りたたむ。
 */
import { useState } from 'react'
import { SlidersHorizontal } from 'lucide-react'
import AutoRefreshControl from '@/components/metrics/AutoRefreshControl'
import CustomRangeForm from '@/components/metrics/CustomRangeForm'
import MissingDataDetailModal from '@/components/metrics/MissingDataDetailModal'
import ReportButton from '@/components/metrics/ReportButton'
import SavedViewsBar from '@/components/metrics/SavedViewsBar'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import SegmentedTabs from '@/components/ui/SegmentedTabs'
import { useI18n } from '@/contexts/I18nContext'
import { PERIOD_HOURS, type AnalyticsState } from '@/hooks/useAnalytics'
import type { GranularityMode } from '@/lib/metricsGranularity'
import { cn } from '@/lib/utils'

const PERIOD_KEYS: Record<number, string> = { 1: 'analytics.period_1h', 24: 'analytics.period_24h', 168: 'analytics.period_7d', 720: 'analytics.period_30d' }

export default function AnalyticsControls({ state, formatIso }: { state: AnalyticsState; formatIso: (iso: string | null) => string }) {
  const { t } = useI18n()
  const [open, setOpen] = useState(false)
  const [missingOpen, setMissingOpen] = useState(false)
  const { customRange, summary, metrics } = state
  const quality = summary?.data_quality
  const latestSample = metrics.length > 0 ? metrics[metrics.length - 1].sampled_at ?? null : null

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2.5">
        <select value={state.serverId} onChange={(event) => state.setServerId(event.target.value)} aria-label={t('analytics.server')} className={`${INPUT_CLASS} w-full font-bold sm:w-64`}>
          {state.servers.map((server) => <option key={server.id} value={server.id}>{server.display_name || server.name}</option>)}
        </select>
        <SegmentedTabs
          size="small"
          label={t('analytics.period')}
          value={customRange ? '' : String(state.hours)}
          onChange={(value) => { state.setCustomRange(null); state.setHours(Number(value)) }}
          options={PERIOD_HOURS.map((hours) => ({ key: String(hours), label: t(PERIOD_KEYS[hours]) }))}
          className="w-full sm:w-auto"
        />
        <div className="flex flex-1 items-center gap-2.5 sm:justify-end">
          {state.serverId && <ReportButton serverId={state.serverId} timezone={state.timezone} />}
          <button type="button" aria-expanded={open} onClick={() => setOpen((value) => !value)} className={cn('btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm', customRange && 'ring-2 ring-blue-400 dark:ring-dream-neon-blue')}>
            <SlidersHorizontal size={17} aria-hidden="true" /> {t('analytics.controls_toggle')}
          </button>
        </div>
      </div>

      {customRange && (
        <p className="text-sm font-bold text-gray-700 dark:text-gray-200">{t('analytics.custom_active')}: {formatIso(customRange.startIso)} – {formatIso(customRange.endIso)}</p>
      )}

      {open && (
        <div className="card-puffy grid gap-6 p-5 sm:p-6 lg:grid-cols-2">
          <CustomRangeForm timezone={state.timezone} applied={customRange} onApply={state.setCustomRange} onClear={() => state.setCustomRange(null)} />
          <div className="space-y-4">
            <Field label={t('analytics.granularity')} hint={t('analytics.granularity_hint', { value: t(`analytics.granularity_${state.effectiveGranularity}`) })}>
              <select value={state.granularity} onChange={(event) => state.setGranularity(event.target.value as GranularityMode)} className={INPUT_CLASS}>
                {(['auto', 'raw', '5m', '1h', '1d'] as const).map((mode) => <option key={mode} value={mode}>{t(`analytics.granularity_${mode}`)}</option>)}
              </select>
            </Field>
            <AutoRefreshControl
              intervalSec={state.refreshSec}
              onChange={state.setRefreshSec}
              updating={state.updating}
              paused={state.paused}
              lastUpdatedAt={state.lastUpdatedAt}
              latestSampleAt={latestSample}
              formatIso={formatIso}
            />
          </div>
          <SavedViewsBar currentConfig={state.currentConfig} onApply={state.applyConfig} />
          <div className="space-y-2">
            <h3 className="text-base font-extrabold text-gray-800 dark:text-white">{t('analytics.records_title')}</h3>
            <p className="text-sm text-gray-600 dark:text-gray-300">
              {quality ? t('analytics.records_summary', { total: quality.total, missing: quality.missing_samples }) : t('analytics.not_measured')} {t('analytics.records_timezone', { tz: state.timezone })}
            </p>
            {quality && quality.missing_samples > 0 && (
              <button type="button" onClick={() => setMissingOpen(true)} className="btn-plain min-h-10 px-4 text-sm">{t('analytics.missing_detail_btn')}</button>
            )}
          </div>
        </div>
      )}
      <MissingDataDetailModal open={missingOpen} onClose={() => setMissingOpen(false)} metrics={metrics} formatIso={formatIso} />
    </div>
  )
}
