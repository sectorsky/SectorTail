'use client'

/**
 * EN: Standard time-series area chart rendering metric trends with threshold reference lines.
 * JA: 閾値基準線とグラデーション面描画を備えた標準時系列メトリクスチャートコンポーネント。
 */

import { Area, AreaChart, CartesianGrid, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { DESIGN_HEX } from '@/lib/designTokens'
import type { Metric } from '@/types'

/**
 * EN: Dedicated time-series area chart with threshold lines and missing data gap handling.
 * JA: 閾値基準線および欠測ギャップ処理を備えた指標専用時系列エリアチャート。
 */

export interface ChartPoint extends Metric {
  time: string
}

interface Props {
  title: string
  data: ChartPoint[]
  dataKey: keyof Metric
  color: string
  gradientId: string
  height?: number
  domain?: [number, number]
  allowDecimals?: boolean
  valueFormatter: (v: number) => string
  seriesName: string
  notMeasuredLabel: string
  threshold?: { value: number; label: string }
  unmeasuredNote?: string | null
  t: (key: string, params?: Record<string, string | number>) => string
}

export default function MetricsChart({
  title, data, dataKey, color, gradientId, height = 220, domain,
  allowDecimals = true, valueFormatter, seriesName, notMeasuredLabel,
  threshold, unmeasuredNote, t,
}: Props) {
  const hasData = data.some(d => d[dataKey] != null)
  return (
    <div className="card-puffy p-6 min-w-0" role="figure" aria-label={`${t('analytics.chart_aria_prefix')}${title}`}>
      <h2 className="font-black text-gray-800 dark:text-white mb-4 break-words">{title}</h2>
      {!hasData && unmeasuredNote ? (
        <div className="py-10 text-center text-sm text-amber-500 font-semibold">{unmeasuredNote}</div>
      ) : (
        <ResponsiveContainer width="100%" height={height}>
          <AreaChart data={data}>
            <defs>
              <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor={color} stopOpacity={0.6} />
                <stop offset="95%" stopColor={color} stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke={DESIGN_HEX.chartGrid} />
            <XAxis dataKey="time" tick={{ fontSize: 11 }} />
            <YAxis tick={{ fontSize: 11 }} domain={domain} allowDecimals={allowDecimals} />
            <Tooltip
              contentStyle={{ borderRadius: '12px' }}
              formatter={(v) => [
                v == null ? notMeasuredLabel : valueFormatter(Number(v)),
                seriesName,
              ]}
            />
            {/* EN: Reference threshold line (e.g. TPS minimum or latency warning). JA: 閾値基準線（TPS 下限やレイテンシ警戒値など）。 */}
            {threshold && (
              <ReferenceLine
                y={threshold.value}
                stroke={DESIGN_HEX.neonPink}
                strokeDasharray="6 4"
                label={{ value: threshold.label, fontSize: 10, fill: DESIGN_HEX.neonPink }}
              />
            )}
            <Area type="monotone" dataKey={dataKey} name={seriesName} stroke={color} fill={`url(#${gradientId})`} strokeWidth={2} connectNulls={false} />
          </AreaChart>
        </ResponsiveContainer>
      )}
    </div>
  )
}
