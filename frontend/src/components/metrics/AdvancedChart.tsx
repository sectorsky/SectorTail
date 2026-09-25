'use client'
import { useMemo, useState } from 'react'
import {
  Brush, CartesianGrid, Legend, Line, LineChart, ReferenceArea, ReferenceLine,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { DESIGN_HEX } from '@/lib/designTokens'
import { formatByUnit, type MetricUnit } from '@/lib/metricsFormat'
import { calculateBollingerBands, extractAnomalyEvents } from '@/lib/metricsAnomaly'
import type { Metric } from '@/types'

/**
 * [第3回追加: 改修5, 6, 9] 高機能共通チャート。
 *
 * - 改修5: ドラッグ範囲選択ズーム (ReferenceArea) / ブラシ / データ点詳細
 *   (Tooltip)。ズームリセット・ブラシ切替はボタンなのでキーボード操作可能。
 *   系列は色 + 破線パターン + 凡例名で識別し、色だけに依存しない。
 * - 改修6: 系列の表示・非表示 (aria-pressed 付きトグルボタン)、
 *   単位別の軸分離 (percent は左軸 0〜100、tps は 0〜20、その他は右軸)、
 *   グラフ高さの変更が可能。CPU% / MB / 人数 / TPS / MSPT を
 *   誤った同一軸で比較しない設計。
 * - 改修9: connectNulls={false} で欠測区間を線接続しない (欠測が視覚的に
 *   空白として示される)。X 軸は実測エポック (number) のため時間比例。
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

/** [第4回追加: 監査 Phase2 / 改修6] グラフ上のイベントマーカー。 */
export interface ChartEvent {
  epoch: number
  type: string
  label: string
}

/** イベント種別 → マーカー色 (色だけに依存せず破線 + ツールチップでも識別)。 */
const EVENT_COLORS: Record<string, string> = {
  'server.start': '#4CAF7D', /* design-allow: 固定色 */ 'server.stop': '#9E9E9E', /* design-allow: 固定色 */ 'server.restart': '#5C7CFF', /* design-allow: 固定色 */
  'server.crash': '#E5484D', /* design-allow: 固定色 */ 'backup.start': '#85C1FF', /* design-allow: 固定色 */ 'backup.success': '#63B995', /* design-allow: 固定色 */
  'backup.failed': '#E5484D', /* design-allow: 固定色 */ 'restore.start': '#C58FFF', /* design-allow: 固定色 */ 'restore.success': '#C58FFF', /* design-allow: 固定色 */
  'restore.failed': '#E5484D', /* design-allow: 固定色 */ 'scheduler.execute': '#FFB020', /* design-allow: 固定色 */ audit: '#B0BEC5', /* design-allow: 固定色 */
  // [F-30] 統計的異常検知マーカー色 (ゆめかわネオントークン準拠)
  anomaly_zscore: '#FF85A1', /* design-allow: トークン */ anomaly_spike: '#FFE085', /* design-allow: トークン */ anomaly_burst_missing: '#C085FF', /* design-allow: トークン */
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
  /** [第4回追加: 改修6] イベントマーカー (省略可) */
  events?: ChartEvent[]
  /** イベント種別の表示名を返す i18n ラベラー (省略時は type をそのまま表示) */
  eventLabel?: (type: string) => string
}

/** 単位 → Y 軸グループ。単位の異なる指標を同一軸に載せないための写像。 */
function axisOf(unit: MetricUnit): string {
  if (unit === 'percent') return 'percent'
  if (unit === 'tps') return 'tps'
  if (unit === 'ms') return 'ms' // MSPT / tick lag は専用軸 (改修6)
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
  // [F-30] 統計帯域 (ボリンジャーバンド) および 異常検知マーカーのトグル
  const [showBands, setShowBands] = useState(false)
  const [showAnomalies, setShowAnomalies] = useState(false)

  const active = series.filter(s => visible[s.key as string])
  const primaryMetricKey = (active[0]?.key as string) || 'cpu_percent'
  const primaryUnit = active[0]?.unit || 'percent'

  const bandsMap = useMemo(() => {
    if (!showBands && !showAnomalies) return null
    return calculateBollingerBands(data, primaryMetricKey)
  }, [showBands, showAnomalies, data, primaryMetricKey])

  const chartData = useMemo(() => {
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
  }, [data, showBands, bandsMap])

  const allEvents = useMemo(() => {
    if (!showAnomalies || !bandsMap) return events
    const detected = extractAnomalyEvents(data, primaryMetricKey, bandsMap, t('analytics.anomaly_detected'))
    return [...events, ...detected]
  }, [events, showAnomalies, data, primaryMetricKey, bandsMap, t])

  const groups = useMemo(() => {
    const g = new Set<string>()
    active.forEach(s => g.add(axisOf(s.unit)))
    return g
  }, [active])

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
          {/* [F-30] 統計帯域・異常検知マーカートグル */}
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
          {/* 改修6: グラフ高さ */}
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

      {/* 改修6: 系列の表示・非表示 (キーボード操作可能なトグルボタン) */}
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
            {/* [F-30] ボリンジャーバンド帯域描画 */}
            {showBands && (
              <>
                <Line
                  yAxisId={axisOf(primaryUnit)}
                  type="monotone"
                  dataKey="_upper"
                  name={`${t('analytics.anomaly_bands_toggle')} (Upper)`}
                  stroke="#85c1ff" /* design-allow: トークン */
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
                  stroke="#85c1ff" /* design-allow: トークン */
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
                  stroke="#cdb4db" /* design-allow: トークン */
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
            {/* [第4回追加: 改修6 / F-30 異常検知マーカー] */}
            {allEvents.slice(0, 50).map((e, i) => (
              <ReferenceLine
                key={`${e.type}-${e.epoch}-${i}`}
                x={e.epoch}
                yAxisId={active.length > 0 ? axisOf(active[0].unit) : 'value'}
                stroke={EVENT_COLORS[e.type] || '#B0BEC5' /* design-allow: 固定色 */}
                strokeDasharray="2 2"
                label={{
                  value: eventLabel ? eventLabel(e.type) : e.type,
                  position: 'top',
                  fontSize: 9,
                  fill: EVENT_COLORS[e.type] || '#B0BEC5' /* design-allow: 固定色 */,
                }}
              />
            ))}
            {showBrush && (
              <Brush dataKey="epoch" height={22} tickFormatter={v => formatTime(Number(v))} stroke={DESIGN_HEX.pastelBlue} />
            )}
          </LineChart>
        </ResponsiveContainer>
      )}
      {/* [第4回追加: 改修6 / F-30 異常検知マーカー凡例] */}
      {allEvents.length > 0 && (
        <div className="mt-2 flex flex-wrap gap-2" role="group" aria-label={t('analytics.event_markers')}>
          {Array.from(new Set(allEvents.map(e => e.type))).map(type => (
            <span key={type} className="flex items-center gap-1 rounded-full border border-gray-200 px-2 py-0.5 text-[10px] font-bold text-gray-500 dark:border-dream-border dark:text-gray-300">
              <span aria-hidden className="inline-block h-2 w-4 rounded-full" style={{ backgroundColor: EVENT_COLORS[type] || '#B0BEC5' /* design-allow: 固定色 */ }} />
              {eventLabel ? eventLabel(type) : type}
            </span>
          ))}
        </div>
      )}
      <p className="mt-2 text-[11px] font-semibold text-gray-400">{t('analytics.zoom_hint')}</p>
    </div>
  )
}
