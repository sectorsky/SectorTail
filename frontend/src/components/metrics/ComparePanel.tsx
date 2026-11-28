'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Multi-server comparison panel overlaying metrics (TPS, CPU, RAM, players) across servers.
 * JA: 複数サーバーのメトリクス（TPS、CPU、メモリ、プレイヤー数）を重ね合わせて比較するパネル。
 */

import { useEffect, useMemo, useRef, useState } from 'react'
import {
  CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { metricsApi } from '@/lib/api'
import { DESIGN_HEX } from '@/lib/designTokens'
import { formatByUnit, type MetricUnit } from '@/lib/metricsFormat'
import { extractErrorMessage } from '@/lib/utils'
import type { CompareNormalize, MetricsCompareResponse } from '@/types'
import { MetricFieldIcon } from '@/components/icons/semanticIcons'

/**
 * EN: Multi-server metrics comparison panel supporting raw and capacity-normalized line charts.
 * JA: 生値および許容量比での正規化折れ線グラフをサポートする複数サーバーメトリクス比較パネル。
 */

const COLORS = [
  DESIGN_HEX.pastelBlue, DESIGN_HEX.pastelPink, DESIGN_HEX.pastelPurple,
  DESIGN_HEX.pastelGreen, DESIGN_HEX.neonBlue, DESIGN_HEX.neonPink,
  DESIGN_HEX.neonGreen, DESIGN_HEX.neonYellow,
]
const DASHES: (string | undefined)[] = [undefined, '6 3', '2 3', '8 4 2 4', '4 4', '10 4', '3 3', '12 4']

type MetricKey = 'player_count' | 'cpu_percent' | 'memory_mb' | 'tps' | 'mspt'
const METRIC_UNIT: Record<MetricKey, MetricUnit> = {
  player_count: 'count', cpu_percent: 'percent', memory_mb: 'mb', tps: 'tps', mspt: 'ms',
}

interface Props {
  servers: { id: string; name: string; display_name?: string }[]
  rangeParams: Record<string, string | number>
  t: (key: string, params?: Record<string, string | number>) => string
  formatTime: (epoch: number) => string
}

export default function ComparePanel({ servers, rangeParams, t, formatTime }: Props) {
  const [selected, setSelected] = useState<string[]>([])
  const [metric, setMetric] = useState<MetricKey>('player_count')
  const [normalize, setNormalize] = useState<CompareNormalize>('none')
  const [data, setData] = useState<MetricsCompareResponse | null>(null)
  const [state, setState] = useState<'idle' | 'loading' | 'error' | 'empty' | 'ready'>('idle')
  const [errorMessage, setErrorMessage] = useState('')
  const reqId = useRef(0)

  const toggle = (id: string) =>
    setSelected(prev => (prev.includes(id) ? prev.filter(x => x !== id) : [...prev, id].slice(0, 8)))

  useEffect(() => {
    if (selected.length === 0) {
      setState('idle')
      setData(null)
      return
    }
    const id = ++reqId.current
    setState('loading')
    metricsApi.compare({
      server_ids: selected.join(','),
      metric,
      normalize,
      ...rangeParams,
    }).then(r => {
      if (reqId.current !== id) return // EN: Discard stale out-of-order response. JA: 古いレスポンスは破棄する。
      const d: MetricsCompareResponse = r.data
      setData(d)
      setState(d.series.length === 0 ? 'empty' : 'ready')
    }).catch(e => {
      if (reqId.current !== id) return
      setState('error')
      setErrorMessage(extractErrorMessage(e, t('analytics.error_generic'), t))
    })
  }, [selected, metric, normalize, rangeParams, t])

  const { rows, names } = useMemo(() => {
    if (!data) return { rows: [] as Record<string, number>[], names: new Map<string, string>() }
    const names = new Map<string, string>()
    const perServer = new Map<string, Map<number, number>>()
    for (const s of data.series) {
      names.set(s.server_id, s.display_name || s.name)
      const m = new Map<number, number>()
      let maxV = 0
      for (const pt of s.metrics) {
        const epoch = Date.parse(pt.sampled_at || pt.timestamp)
        const raw = (pt as unknown as Record<string, number | null>)[metric]
        if (!Number.isFinite(epoch) || raw == null) continue
        let v = raw
        if (normalize === 'capacity' && metric === 'player_count' && pt.player_max) {
          v = (raw / pt.player_max) * 100
        }
        if (v > maxV) maxV = v
        m.set(epoch, v)
      }
      if (normalize === 'max' || (normalize === 'capacity' && metric !== 'player_count')) {
        if (maxV > 0) for (const [k, v] of m) m.set(k, (v / maxV) * 100)
      }
      perServer.set(s.server_id, m)
    }
    const epochs = new Set<number>()
    perServer.forEach(m => m.forEach((_, e) => epochs.add(e)))
    const rows = [...epochs].sort((a, b) => a - b).map(e => {
      const row: Record<string, number> = { epoch: e }
      perServer.forEach((m, sid) => {
        const v = m.get(e)
        if (v != null) row[sid] = Math.round(v * 100) / 100
      })
      return row
    })
    return { rows, names }
  }, [data, metric, normalize])

  const unit: MetricUnit | 'percent_norm' =
    normalize === 'none' ? METRIC_UNIT[metric] : 'percent_norm'
  const fmtVal = (v: number) =>
    unit === 'percent_norm' ? `${v.toFixed(1)}%` : formatByUnit(v, unit)

  return (
    <div className="card-puffy p-6 min-w-0">
      <h2 className="mb-3 font-black text-gray-800 dark:text-white flex items-center gap-2">
        <MetricFieldIcon i18nKey="analytics.compare_title" size={18} />
        <span>{t('analytics.compare_title')}</span>
      </h2>
      <div className="mb-3 flex flex-wrap items-center gap-3">
        <label className="text-[11px] font-semibold text-gray-400">
          {t('analytics.compare_metric')}
          <select
            value={metric}
            onChange={e => setMetric(e.target.value as MetricKey)}
            className="ml-1 rounded-lg border border-pastel-blue/40 bg-white px-2 py-1 text-xs dark:border-dream-border dark:bg-dream-surface dark:text-white"
          >
            {(['player_count', 'cpu_percent', 'memory_mb', 'tps', 'mspt'] as MetricKey[]).map(k => (
              <option key={k} value={k}>{t(`analytics.hm_field_${k}`)}</option>
            ))}
          </select>
        </label>
        <label className="text-[11px] font-semibold text-gray-400">
          {t('analytics.compare_normalize')}
          <select
            value={normalize}
            onChange={e => setNormalize(e.target.value as CompareNormalize)}
            className="ml-1 rounded-lg border border-pastel-blue/40 bg-white px-2 py-1 text-xs dark:border-dream-border dark:bg-dream-surface dark:text-white"
          >
            <option value="none">{t('analytics.compare_norm_none')}</option>
            <option value="max">{t('analytics.compare_norm_max')}</option>
            <option value="capacity">{t('analytics.compare_norm_capacity')}</option>
          </select>
        </label>
        {data && data.excluded_servers > 0 && (
          <span className="text-[11px] font-semibold text-amber-500">
            {t('analytics.compare_excluded', { count: data.excluded_servers })}
          </span>
        )}
      </div>
      <div className="mb-3 flex flex-wrap gap-2" role="group" aria-label={t('analytics.compare_servers')}>
        {servers.map((s, i) => {
          const on = selected.includes(s.id)
          return (
            <button
              key={s.id}
              type="button"
              aria-pressed={on}
              onClick={() => toggle(s.id)}
              className={`flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-bold ${
                on ? 'border-transparent text-gray-700 dark:text-white' : 'border-gray-300 text-gray-400 opacity-60 dark:border-dream-border'
              }`}
              style={on ? { backgroundColor: `${COLORS[i % COLORS.length]}55` } : undefined}
            >
              <span aria-hidden className="inline-block h-2 w-4 rounded-full" style={{ backgroundColor: COLORS[i % COLORS.length] }} />
              {s.display_name || s.name}
            </button>
          )
        })}
      </div>

      {state === 'idle' && <div className="py-10 text-center text-sm text-gray-400">{t('analytics.compare_select_prompt')}</div>}
      {state === 'loading' && <div className="py-10 text-center text-sm text-gray-500">{t('analytics.loading')}</div>}
      {state === 'error' && <div className="py-10 text-center text-sm font-semibold text-red-500">{errorMessage}</div>}
      {state === 'empty' && <div className="py-10 text-center text-sm text-gray-400">{t('analytics.compare_empty')}</div>}
      {state === 'ready' && (
        <ResponsiveContainer width="100%" height={340}>
          <LineChart data={rows}>
            <CartesianGrid strokeDasharray="3 3" stroke={DESIGN_HEX.chartGrid} />
            <XAxis dataKey="epoch" type="number" domain={['dataMin', 'dataMax']} tick={{ fontSize: 11 }} tickFormatter={v => formatTime(Number(v))} />
            <YAxis tick={{ fontSize: 11 }} {...(unit === 'percent' || unit === 'percent_norm' ? { domain: [0, 100] } : {})} {...(unit === 'tps' ? { domain: [0, 20] } : {})} />
            <Tooltip
              contentStyle={{ borderRadius: '12px' }}
              labelFormatter={v => formatTime(Number(v))}
              formatter={(v, name) => [v == null ? t('analytics.not_measured') : fmtVal(Number(v)), name]}
            />
            <Legend />
            {data!.series.map((s, i) => (
              <Line
                key={s.server_id}
                type="monotone"
                dataKey={s.server_id}
                name={names.get(s.server_id) || s.server_id}
                stroke={COLORS[i % COLORS.length]}
                strokeDasharray={DASHES[i % DASHES.length]}
                strokeWidth={2}
                dot={false}
                connectNulls={false}
                isAnimationActive={false}
              />
            ))}
          </LineChart>
        </ResponsiveContainer>
      )}
    </div>
  )
}
