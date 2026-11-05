'use client'

/**
 * EN: Advanced time-series metrics chart featuring zoom brushes, Bollinger bands, and anomaly markers.
 * JA: 範囲ズーム、ボリンジャーバンド帯域、および異常検知マーカーを備えた高機能時系列メトリクスチャート。
 */

import { useMemo, useState } from 'react'
import {
  Brush, CartesianGrid, Legend, Line, LineChart, ReferenceArea, ReferenceLine,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { DESIGN_HEX } from '@/lib/designTokens'
import { EVENT_COLORS, CHART_PALETTE, CHART_GRID_COLOR, CHART_TEXT_COLOR } from '@/lib/chartColors'
import { formatByUnit, type MetricUnit } from '@/lib/metricsFormat'
import { calculateBollingerBands, extractAnomalyEvents } from '@/lib/metricsAnomaly'
import type { Metric } from '@/types'

/**
 * EN: Advanced metrics chart featuring drag-to-zoom, brush controls, series toggling, and anomaly markers.
 * JA: ドラッグズーム、ブラシ選択、系列表示切替、および異常検知マーカーを備えた高機能メトリクスチャート。
 */

export interface SeriesDef {
  key: keyof Metric
  unit: MetricUnit
  name: string
  color: string
  dashed?: boolean
}

export interface AdvancedPoint extends Metric {
  epoch: number
}

/**
 * EN: Event marker overlaid on the metrics chart.
 * JA: グラフ上に描画されるイベントマーカー定義。
 */
export interface ChartEvent {
  epoch: number
  type: string
  label: string
}



interface Props {
  title: string
  data: AdvancedPoint[]
  series: SeriesDef[]
  visible: Record<string, boolean>
  onToggle: (key: string) => void
  t: (key: string, params?: Record<string, string | number>) => string
  formatTime: (epoch: number) => string
  notMeasuredLabel: string
  /**
   * EN: Optional system change event markers.
   * JA: 任意のシステム変更イベントマーカー一覧。
   */
  events?: ChartEvent[]
  /**
   * EN: Event type display name labeler function.
   * JA: イベント種別の表示名を解決する多言語化ラベラー関数。
   */
  eventLabel?: (type: string) => string
}

/**
 * EN: Mapping of metric units to Y-axis groups preventing incompatible metrics on identical scales.
 * JA: 異なる単位の指標が同一軸上に描画されることを防ぐための単位・Y軸グループマッピング。
 */
function axisOf(unit: MetricUnit): string {
  if (unit === 'percent') return 'percent'
  if (unit === 'tps') return 'tps'
  if (unit === 'ms') return 'ms' // EN: Dedicated axis for millisecond latency metrics. JA: ミリ秒単位の専用軸。
  return 'value'
}

const DASHES = ['', '6 3', '2 3', '8 4 2 4']

export default function AdvancedChart({
  title, data, series, visible, onToggle, t, formatTime, notMeasuredLabel,
  events = [], eventLabel,
}: Props) {
  const [zoom, setZoom] = useState<{ left: number; right: number } | null>(null)
  const [refLeft, setRefLeft] = useState<number | null>(null)
  const [refRight, setRefRight] = useState<number | null>(null)
  const [showBrush, setShowBrush] = useState(false)
  const [height, setHeight] = useState(260)
  // EN: Toggles for Bollinger bands and anomaly detection markers.
  // JA: ボリンジャーバンド帯域および異常検知マーカーの表示切り替え。
  const [showBands, setShowBands] = useState(false)
  const [showAnomalies, setShowAnomalies] = useState(false)

  const active = series.filter(s => visible[s.key as string])
  const primaryMetricKey = (active[0]?.key as string) || 'cpu_percent'
  const primaryUnit = active[0]?.unit || 'percent'

  const bandsMap = (() => {
    if (!showBands && !showAnomalies) return null
    return calculateBollingerBands(data, primaryMetricKey)
  })()

  const chartData = (() => {
    if (!showBands || !bandsMap) return data
    return data.map(pt => {
      const b = bandsMap.get(pt.epoch)
      return {
        ...pt,
        _upper: b?.upper ?? null,
        _lower: b?.lower ?? null,
        _sma: b?.sma ?? null,
      }
    })
  })()

  const allEvents = (() => {
    if (!showAnomalies || !bandsMap) return events
    const detected = extractAnomalyEvents(data, primaryMetricKey, bandsMap, t('analytics.anomaly_detected'))
    return [...events, ...detected]
  })()

  const groups = (() => {
    const g = new Set<string>()
    active.forEach(s => g.add(axisOf(s.unit)))
    return g
  })()

  const domain: [number | string, number | string] = zoom
    ? [zoom.left, zoom.right]
    : ['dataMin', 'dataMax']

  const onUp = () => {
    if (refLeft != null && refRight != null && refLeft !== refRight) {
      const [l, r] = refLeft < refRight ? [refLeft, refRight] : [refRight, refLeft]
      setZoom({ left: l, right: r })
    }
    setRefLeft(null)
    setRefRight(null)
  }

  const label = (e: { activeLabel?: number } | null): number | null =>
    e && typeof e.activeLabel === 'number' ? e.activeLabel : null

  return (
    <div className="card-puffy p-6 min-w-0" role="figure" aria-label={`${t('analytics.chart_aria_prefix')}${title}`}>
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <h2 className="font-black text-gray-800 dark:text-white break-words">{title}</h2>
        <div className="ml-auto flex flex-wrap items-center gap-2">
          {/* EN: Toggles for statistical bands and anomaly markers. JA: 統計帯域および異常検知マーカーの表示トグル。 */}
          <button
            type="button"
            onClick={() => setShowBands(b => !b)}
            aria-pressed={showBands}
            className={`rounded-lg px-2 py-1 text-[11px] font-bold transition-all ${
              showBands ? 'bg-pastel-blue text-gray-800 shadow-btn dark:bg-dream-neon-blue dark:text-gray-900' : 'bg-white text-gray-500 dark:bg-dream-surface dark:text-gray-300'
            }`}
          >
            {t('analytics.anomaly_bands_toggle')}
          </button>
          <button
            type="button"
            onClick={() => setShowAnomalies(a => !a)}
            aria-pressed={showAnomalies}
            className={`rounded-lg px-2 py-1 text-[11px] font-bold transition-all ${
              showAnomalies ? 'bg-pastel-pink text-gray-800 shadow-btn dark:bg-dream-neon-pink dark:text-gray-900' : 'bg-white text-gray-500 dark:bg-dream-surface dark:text-gray-300'
            }`}
          >
            {t('analytics.anomaly_markers_toggle')}
          </button>
          {/* EN: Chart container height. JA: グラフコンテナの高さ設定。 */}
          <label className="text-[11px] font-semibold text-gray-400">
            {t('analytics.height_label')}
            <select
              value={height}
              onChange={e => setHeight(Number(e.target.value))}
              className="ml-1 rounded-lg border border-pastel-blue/40 px-2 py-1 text-[11px] dark:bg-dream-surface dark:text-white"
            >
              <option value={200}>{t('analytics.height_s')}</option>
              <option value={260}>{t('analytics.height_m')}</option>
              <option value={360}>{t('analytics.height_l')}</option>
            </select>
          </label>
          <button
            type="button"
            onClick={() => setShowBrush(b => !b)}
            aria-pressed={showBrush}
            className={`rounded-lg px-2 py-1 text-[11px] font-bold ${showBrush ? 'bg-pastel-blue text-gray-700' : 'bg-white text-gray-500 dark:bg-dream-surface'}`}
          >
            {t('analytics.brush_toggle')}
          </button>
          <button
            type="button"
            onClick={() => setZoom(null)}
            disabled={!zoom}
            className="rounded-lg bg-white px-2 py-1 text-[11px] font-bold text-gray-500 disabled:opacity-40 dark:bg-dream-surface"
          >
            {t('analytics.zoom_reset')}
          </button>
        </div>
      </div>

      {/* EN: Metric series visibility toggle buttons. JA: 系列の表示・非表示を切り替えるトグルボタン群。 */}
      <div className="mb-2 flex flex-wrap gap-2" role="group" aria-label={t('analytics.series_visibility')}>
        {series.map((s, i) => {
          const on = !!visible[s.key as string]
          return (
            <button
              key={s.key as string}
              type="button"
              aria-pressed={on}
              onClick={() => onToggle(s.key as string)}
              className={`flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-bold ${
                on ? 'border-transparent text-gray-700' : 'border-gray-300 text-gray-400 opacity-60 dark:border-dream-border'
              }`}
              style={on ? { backgroundColor: `${s.color}55` } : undefined}
            >
              <span
                aria-hidden
                className="inline-block h-2 w-4 rounded-full"
                style={{
                  backgroundColor: s.color,
                  ...(s.dashed || DASHES[i % DASHES.length]
                    ? { backgroundImage: 'repeating-linear-gradient(90deg, transparent 0 2px, rgba(0,0,0,0.35) 2px 3px)' }
                    : {}),
                }}
              />
              {s.name}
            </button>
          )
        })}
      </div>

      {active.length === 0 ? (
        <div className="py-10 text-center text-sm text-gray-400">{t('analytics.no_series_selected')}</div>
      ) : (
        <ResponsiveContainer width="100%" height={height}>
          <LineChart
            data={chartData}
            onMouseDown={e => setRefLeft(label(e as { activeLabel?: number }))}
            onMouseMove={e => refLeft != null && setRefRight(label(e as { activeLabel?: number }))}
            onMouseUp={onUp}
          >
            <CartesianGrid strokeDasharray="3 3" stroke={DESIGN_HEX.chartGrid} />
            <XAxis
              dataKey="epoch"
              type="number"
              domain={domain}
              tick={{ fontSize: 11 }}
              tickFormatter={v => formatTime(Number(v))}
            />
            {groups.has('percent') && <YAxis yAxisId="percent" orientation="left" domain={[0, 100]} tick={{ fontSize: 11 }} unit="%" />}
            {groups.has('value') && <YAxis yAxisId="value" orientation="right" tick={{ fontSize: 11 }} />}
            {groups.has('tps') && <YAxis yAxisId="tps" orientation="right" domain={[0, 20]} hide />}
            {groups.has('ms') && <YAxis yAxisId="ms" orientation="right" tick={{ fontSize: 11 }} unit="ms" />}
            <Tooltip
              contentStyle={{ borderRadius: '12px' }}
              labelFormatter={v => formatTime(Number(v))}
              formatter={(v, name) => {
                if (v == null) return [notMeasuredLabel, name]
                const def = series.find(s => s.name === name)
                return [formatByUnit(Number(v), def?.unit ?? 'count'), name]
              }}
            />
            <Legend />
            {/* EN: Bollinger band area rendering. JA: ボリンジャーバンド統計帯域の描画。 */}
            {showBands && (
              <>
                <Line
                  yAxisId={axisOf(primaryUnit)}
                  type="monotone"
                  dataKey="_upper"
                  name={`${t('analytics.anomaly_bands_toggle')} (Upper)`}
                  stroke={CHART_PALETTE.cpu.border}
                  strokeWidth={1.5}
                  strokeDasharray="4 4"
                  dot={false}
                  connectNulls={false}
                  isAnimationActive={false}
                />
                <Line
                  yAxisId={axisOf(primaryUnit)}
                  type="monotone"
                  dataKey="_lower"
                  name={`${t('analytics.anomaly_bands_toggle')} (Lower)`}
                  stroke={CHART_PALETTE.cpu.border}
                  strokeWidth={1.5}
                  strokeDasharray="4 4"
                  dot={false}
                  connectNulls={false}
                  isAnimationActive={false}
                />
                <Line
                  yAxisId={axisOf(primaryUnit)}
                  type="monotone"
                  dataKey="_sma"
                  name={`${t('analytics.anomaly_bands_toggle')} (SMA)`}
                  stroke={CHART_PALETTE.memory.border}
                  strokeWidth={1.5}
                  strokeDasharray="2 2"
                  dot={false}
                  connectNulls={false}
                  isAnimationActive={false}
                />
              </>
            )}
            {active.map((s) => (
              <Line
                key={s.key as string}
                yAxisId={axisOf(s.unit)}
                type="monotone"
                dataKey={s.key as string}
                name={s.name}
                stroke={s.color}
                strokeWidth={2}
                strokeDasharray={s.dashed ? '6 3' : undefined}
                dot={false}
                connectNulls={false}
                isAnimationActive={false}
              />
            ))}
            {refLeft != null && refRight != null && (
              <ReferenceArea
                x1={refLeft}
                x2={refRight}
                strokeOpacity={0.3}
                fill={DESIGN_HEX.pastelBlue}
                fillOpacity={0.3}
              />
            )}
            {/* EN: Anomaly detection marker points. JA: 異常検知マーカーポイント。 */}
            {allEvents.slice(0, 50).map((e, i) => (
              <ReferenceLine
                key={`${e.type}-${e.epoch}-${i}`}
                x={e.epoch}
                yAxisId={active.length > 0 ? axisOf(active[0].unit) : 'value'}
                stroke={EVENT_COLORS[e.type] || CHART_TEXT_COLOR}
                strokeDasharray="2 2"
                label={{
                  value: eventLabel ? eventLabel(e.type) : e.type,
                  position: 'top',
                  fontSize: 9,
                  fill: EVENT_COLORS[e.type] || CHART_TEXT_COLOR,
                }}
              />
            ))}
            {showBrush && (
              <Brush dataKey="epoch" height={22} tickFormatter={v => formatTime(Number(v))} stroke={DESIGN_HEX.pastelBlue} />
            )}
          </LineChart>
        </ResponsiveContainer>
      )}
      {/* EN: Anomaly marker legend items. JA: 異常検知マーカーの凡例表示。 */}
      {allEvents.length > 0 && (
        <div className="mt-2 flex flex-wrap gap-2" role="group" aria-label={t('analytics.event_markers')}>
          {Array.from(new Set(allEvents.map(e => e.type))).map(type => (
            <span key={type} className="flex items-center gap-1 rounded-full border border-gray-200 px-2 py-0.5 text-[10px] font-bold text-gray-500 dark:border-dream-border dark:text-gray-300">
              <span aria-hidden className="inline-block h-2 w-4 rounded-full" style={{ backgroundColor: EVENT_COLORS[type] || CHART_TEXT_COLOR }} />
              {eventLabel ? eventLabel(type) : type}
            </span>
          ))}
        </div>
      )}
      <p className="mt-2 text-[11px] font-semibold text-gray-400">{t('analytics.zoom_hint')}</p>
    </div>
  )
}
