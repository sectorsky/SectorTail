'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: The chosen measurements side by side, one small chart each. Pointing or zooming in one applies to all of them.
 * JA: 選んだ項目を、小さなグラフで 1 つずつ並べる。どれか 1 つで時刻を指したり拡大したりすると、すべてに反映される。
 */
import { useState } from 'react'
import { ZoomOut } from 'lucide-react'
import MetricChart, { type ChartEvent, type ChartZoom } from '@/components/metrics/MetricChart'
import AdvancedSection from '@/components/ui/AdvancedSection'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import { useChartAnomalies, type AnomalySensitivity } from '@/hooks/useChartAnomalies'
import { EVENT_COLORS, CHART_TEXT_COLOR } from '@/lib/chartColors'
import type { MetricUnit } from '@/lib/metricsFormat'
import type { Metric } from '@/types'

export interface MetricPoint extends Metric {
  epoch: number
}

export interface SeriesDef {
  key: keyof Metric
  unit: MetricUnit
  name: string
}

interface MetricChartGridProps {
  data: MetricPoint[]
  series: SeriesDef[]
  visible: Record<string, boolean>
  onToggle: (key: string) => void
  formatTime: (epoch: number) => string
  events: ChartEvent[]
  serverId: string
  rangeParams: Record<string, string | number>
}

const HEIGHTS = { small: 130, medium: 180, large: 280 } as const
const SYNC_ID = 'analytics'

interface PanelProps extends Pick<MetricChartGridProps, 'data' | 'formatTime' | 'events' | 'serverId' | 'rangeParams'> {
  def: SeriesDef
  height: number
  zoom: ChartZoom | null
  onZoom: (zoom: ChartZoom) => void
  showBands: boolean
  showAnomalies: boolean
  sensitivity: AnomalySensitivity
  showBrush: boolean
}

function ChartPanel({ def, data, events, serverId, rangeParams, showBands, showAnomalies, sensitivity, ...chart }: PanelProps) {
  const { t } = useI18n()
  const { chartData, allEvents } = useChartAnomalies({
    serverId, data, primaryMetricKey: def.key, rangeParams, showBands, showAnomalies, sensitivity, baseEvents: events, anomalyLabel: t('analytics.anomaly_detected'),
  })
  const measured = data.some((row) => row[def.key] != null)
  return (
    <figure className="min-w-0 rounded-3xl border border-pastel-blue/40 p-4 dark:border-dream-border">
      <figcaption className="mb-2 text-sm font-bold text-gray-800 dark:text-white">{def.name}</figcaption>
      {measured ? (
        <MetricChart
          {...chart}
          title={def.name}
          data={chartData}
          dataKey={def.key}
          unit={def.unit}
          syncId={SYNC_ID}
          events={allEvents}
          eventLabel={(type) => t(`analytics.ev_${type.replace(/\./g, '_')}`)}
          notMeasuredLabel={t('analytics.not_measured')}
          bands={showBands ? { range: t('analytics.usual_range'), average: t('analytics.usual_average') } : undefined}
        />
      ) : (
        <p style={{ height: chart.height }} className="flex items-center justify-center text-sm text-gray-600 dark:text-gray-300">{t('analytics.not_measured')}</p>
      )}
    </figure>
  )
}

export default function MetricChartGrid({ data, series, visible, onToggle, formatTime, events, serverId, rangeParams }: MetricChartGridProps) {
  const { t } = useI18n()
  const [zoom, setZoom] = useState<ChartZoom | null>(null)
  const [size, setSize] = useState<keyof typeof HEIGHTS>('medium')
  const [showBrush, setShowBrush] = useState(false)
  const [showBands, setShowBands] = useState(false)
  const [showAnomalies, setShowAnomalies] = useState(false)
  const [sensitivity, setSensitivity] = useState<AnomalySensitivity>('medium')
  const active = series.filter((item) => visible[item.key])
  const eventTypes = [...new Set(events.map((event) => event.type))]

  return (
    <section aria-label={t('analytics.section_charts')} className="card-puffy space-y-4 p-5 sm:p-6">
      <div className="flex min-h-10 flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-black text-gray-800 dark:text-white">{t('analytics.section_charts')}</h2>
          <p className="hidden text-sm text-gray-600 dark:text-gray-300 md:block">{t('analytics.zoom_hint')}</p>
        </div>
        {zoom && (
          <button type="button" onClick={() => setZoom(null)} className="btn-plain inline-flex min-h-10 items-center gap-2 px-4 text-sm">
            <ZoomOut size={16} aria-hidden="true" /> {t('analytics.zoom_reset')}
          </button>
        )}
      </div>

      {active.length === 0 ? (
        <p className="py-10 text-center text-sm text-gray-600 dark:text-gray-300">{t('analytics.no_series_selected')}</p>
      ) : (
        <div className="grid gap-4 xl:grid-cols-2">
          {active.map((def, index) => (
            <ChartPanel
              key={def.key}
              def={def}
              data={data}
              events={events}
              serverId={serverId}
              rangeParams={rangeParams}
              formatTime={formatTime}
              height={HEIGHTS[size]}
              zoom={zoom}
              onZoom={setZoom}
              showBands={showBands}
              showAnomalies={showAnomalies}
              sensitivity={sensitivity}
              showBrush={showBrush && index === active.length - 1}
            />
          ))}
        </div>
      )}

      {eventTypes.length > 0 && (
        <ul aria-label={t('analytics.event_markers')} className="flex flex-wrap gap-x-4 gap-y-1.5 text-xs text-gray-600 dark:text-gray-300">
          {eventTypes.map((type) => (
            <li key={type} className="flex items-center gap-1.5">
              <span aria-hidden="true" className="inline-block h-3.5 w-0 border-l-2 border-dashed" style={{ borderColor: EVENT_COLORS[type] || CHART_TEXT_COLOR }} />
              {t(`analytics.ev_${type.replace(/\./g, '_')}`)}
            </li>
          ))}
        </ul>
      )}

      <AdvancedSection title={t('analytics.chart_options')} contents={[t('analytics.series_visibility'), t('analytics.height_label'), t('analytics.anomaly_bands_toggle'), t('analytics.anomaly_markers_toggle')]}>
        <fieldset>
          <legend className="mb-2 text-sm font-bold text-gray-700 dark:text-gray-100">{t('analytics.series_visibility')}</legend>
          <div className="grid gap-x-5 gap-y-2 sm:grid-cols-2 lg:grid-cols-4">
            {series.map((item) => (
              <label key={item.key} className="flex min-h-9 cursor-pointer items-center gap-2.5 text-sm text-gray-700 dark:text-gray-200">
                <input type="checkbox" checked={Boolean(visible[item.key])} onChange={() => onToggle(item.key)} className="h-5 w-5 shrink-0 accent-blue-500" />
                {item.name}
              </label>
            ))}
          </div>
        </fieldset>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t('analytics.height_label')}>
            <select value={size} onChange={(event) => setSize(event.target.value as keyof typeof HEIGHTS)} className={INPUT_CLASS}>
              <option value="small">{t('analytics.height_s')}</option>
              <option value="medium">{t('analytics.height_m')}</option>
              <option value="large">{t('analytics.height_l')}</option>
            </select>
          </Field>
          <Field label={t('analytics.anomaly_sensitivity')}>
            <select value={sensitivity} disabled={!showBands && !showAnomalies} onChange={(event) => setSensitivity(event.target.value as AnomalySensitivity)} className={INPUT_CLASS}>
              <option value="low">{t('analytics.sensitivity_low')}</option>
              <option value="medium">{t('analytics.sensitivity_medium')}</option>
              <option value="high">{t('analytics.sensitivity_high')}</option>
            </select>
          </Field>
        </div>
        <Switch checked={showBands} onChange={setShowBands} label={t('analytics.anomaly_bands_toggle')} description={t('analytics.anomaly_bands_hint')} />
        <Switch checked={showAnomalies} onChange={setShowAnomalies} label={t('analytics.anomaly_markers_toggle')} description={t('analytics.anomaly_markers_hint')} />
        <Switch checked={showBrush} onChange={setShowBrush} label={t('analytics.brush_toggle')} description={t('analytics.brush_hint')} />
      </AdvancedSection>
    </section>
  )
}
