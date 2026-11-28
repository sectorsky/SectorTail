'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Compact time-series metrics panel on server detail view rendering recent resource usage.
 * JA: サーバー詳細画面において直近のリソース使用量を描画するコンパクトな時系列メトリクスパネル。
 */

import type { ReactNode } from 'react'
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { DESIGN_HEX } from '@/lib/designTokens'
import { formatMb, formatPercent, formatTps } from '@/lib/metricsFormat'
import type { Metric } from '@/types'
import { YumekawaIcon } from '@/components/icons/YumekawaIcon'

interface Props {
  metrics: (Metric & { time?: string })[]
  t: (key: string, params?: Record<string, string | number>) => string
  /**
   * EN: Status differentiation: loading, error, or permission denied.
   * JA: 読み込み中、エラー、または権限不足の状態区分表示。
   */
  loading?: boolean
  errorKey?: string | null
  actions?: ReactNode
}

/**
 * EN: Recent 1-hour metrics panel on server detail view separating CPU, TPS, and RAM/player axes.
 * JA: CPU、TPS、およびメモリ/プレイヤー数を独立軸で描画するサーバー詳細用直近1時間メトリクスパネル。
 */
export default function ServerMetricsPanel({ metrics, t, loading = false, errorKey = null, actions }: Props) {
  const hasTps = metrics.some(m => m.tps != null)
  const latest = metrics.length > 0 ? metrics[metrics.length - 1] : null
  const tpsStatus = latest?.tps_status ?? 'not_measured'
  const notMeasured = t('analytics.not_measured')
  return (
    <div className="card-puffy flex h-full flex-col p-5 sm:p-6">
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <h3 className="flex items-center gap-2 font-black text-gray-800 dark:text-white">
          <YumekawaIcon name="chart" tone="blue" size={18} />
          {t('server_detail.metrics_title')}
        </h3>
        {actions}
      </div>
      <p className="mb-3 text-xs text-gray-400 font-semibold">{t('server_detail.metrics_period_note')}</p>
      {loading ? (
        <div className="py-10 text-center text-sm text-gray-400">{t('server_detail.metrics_loading')}</div>
      ) : errorKey === 'forbidden' ? (
        <div className="py-10 text-center text-sm text-red-500 font-semibold">{t('server_detail.metrics_forbidden')}</div>
      ) : errorKey === 'error' ? (
        <div className="py-10 text-center text-sm text-red-500 font-semibold">{t('server_detail.metrics_error')}</div>
      ) : metrics.length === 0 ? (
        <div className="py-10 text-center text-sm text-gray-400">{t('server_detail.metrics_empty')}</div>
      ) : (
        <>
          <div className="h-60 w-full flex-1 lg:h-68">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={metrics}>
                <CartesianGrid strokeDasharray="3 3" stroke={DESIGN_HEX.chartGrid} />
                <XAxis dataKey="time" tick={{ fontSize: 11 }} />
                {/* EN: Separate axes by unit (left=CPU%, right=MB/players, hidden=TPS 0-20). JA: 単位別の軸分離（左=CPU%、右=MB/人数、TPS=専用 0〜20）。 */}
                <YAxis yAxisId="pct" domain={[0, 100]} tick={{ fontSize: 11 }} />
                <YAxis yAxisId="raw" orientation="right" tick={{ fontSize: 11 }} />
                {hasTps && <YAxis yAxisId="tps" orientation="right" domain={[0, 20]} hide />}
                <Tooltip
                  contentStyle={{ borderRadius: '12px', border: `1px solid ${DESIGN_HEX.pastelBlue}` }}
                  formatter={(v, name) => {
                    if (v == null) return [notMeasured, name]
                    const n = Number(v)
                    const key = String(name)
                    if (key === t('server_detail.metrics_cpu')) return [formatPercent(n), name]
                    if (key === t('server_detail.metrics_memory')) return [formatMb(n), name]
                    if (key === t('server_detail.metrics_tps')) return [formatTps(n), name]
                    return [String(n), name]
                  }}
                />
                <Legend />
                <Line yAxisId="pct" type="monotone" dataKey="cpu_percent" name={t('server_detail.metrics_cpu')} stroke={DESIGN_HEX.pastelBlue} strokeWidth={2} dot={false} connectNulls={false} />
                <Line yAxisId="raw" type="monotone" dataKey="memory_mb" name={t('server_detail.metrics_memory')} stroke={DESIGN_HEX.pastelPink} strokeWidth={2} dot={false} connectNulls={false} />
                <Line yAxisId="raw" type="monotone" dataKey="player_count" name={t('server_detail.metrics_players')} stroke={DESIGN_HEX.pastelPurple} strokeWidth={2} dot={false} connectNulls={false} />
                {hasTps && (
                  <Line yAxisId="tps" type="monotone" dataKey="tps" name={t('server_detail.metrics_tps')} stroke={DESIGN_HEX.pastelGreen} strokeWidth={2} dot={false} connectNulls={false} />
                )}
              </LineChart>
            </ResponsiveContainer>
          </div>
          {!hasTps && tpsStatus === 'not_supported' && (
            <p className="mt-2 text-xs text-amber-500 font-semibold">{t('server_detail.metrics_not_supported')}</p>
          )}
        </>
      )}
    </div>
  )
}
