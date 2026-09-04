'use client'
import { Area, AreaChart, CartesianGrid, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { DESIGN_HEX } from '@/lib/designTokens'
import type { Metric } from '@/types'

/**
 * [今回追加: 監査 Phase1 / ダッシュボード改修2, 9, 10] 共通メトリクスチャート。
 *
 * - 指標別・単位別に独立したグラフを描画する (同一軸への混在を禁止)。
 * - valueFormatter 経由で単位付き表示。null は「未計測」とし connectNulls=false で
 *   欠測区間を線接続しない。
 * - threshold を渡すと閾値ライン (ReferenceLine) を凡例付きで表示する (改修2)。
 * - unmeasuredNote を渡すと、実測値が 0 件の場合にグラフの代わりに
 *   「未計測/未対応 + 理由」を表示する (改修10 の状態区別)。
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
            {/* 改修2: 閾値ライン (TPS 下限 / MSPT 警戒値など) */}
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
