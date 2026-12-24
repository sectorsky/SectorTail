'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: One measurement of several servers on a shared scale. A server keeps its color whichever others are chosen.
 * JA: 複数のサーバーの同じ項目を、同じ目盛りで重ねる。ほかの選び方を変えても、サーバーの色は変わらない。
 */
import { useEffect, useMemo, useRef, useState } from 'react'
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import LoadingSpinner from '@/components/LoadingSpinner'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import SectionCard from '@/components/ui/SectionCard'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { metricsApi } from '@/lib/api'
import { timeTicks } from '@/lib/chartTicks'
import { utcOffsetMinutes } from '@/lib/datetimeTz'
import { formatAxisValue, formatByUnit, type MetricUnit } from '@/lib/metricsFormat'
import { cn, extractErrorMessage } from '@/lib/utils'
import type { CompareNormalize, MetricsCompareResponse } from '@/types'

const MAX_SERVERS = 8
type MetricKey = 'player_count' | 'cpu_percent' | 'memory_mb' | 'tps' | 'mspt'
const METRIC_UNIT: Record<MetricKey, MetricUnit> = { player_count: 'count', cpu_percent: 'percent', memory_mb: 'mb', tps: 'tps', mspt: 'ms' }
const AXIS_TICK = { fontSize: 12, fill: 'var(--color-gray-400)' }

interface Props {
  servers: { id: string; name: string; display_name?: string }[]
  rangeParams: Record<string, string | number>
  formatTime: (epoch: number) => string
}

export default function ComparePanel({ servers, rangeParams, formatTime }: Props) {
  const { t } = useI18n()
  const { timezone } = useAppSettings()
  const [selected, setSelected] = useState<string[]>([])
  const [metric, setMetric] = useState<MetricKey>('player_count')
  const [normalize, setNormalize] = useState<CompareNormalize>('none')
  const [data, setData] = useState<MetricsCompareResponse | null>(null)
  const [state, setState] = useState<'idle' | 'loading' | 'error' | 'empty' | 'ready'>('idle')
  const [errorMessage, setErrorMessage] = useState('')
  const reqId = useRef(0)

  const toggle = (id: string) =>
    setSelected(prev => (prev.includes(id) ? prev.filter(x => x !== id) : [...prev, id].slice(0, MAX_SERVERS)))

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
      if (reqId.current !== id) return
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

  const colorOf = (id: string) => `var(--chart-${(Math.max(0, servers.findIndex((server) => server.id === id)) % MAX_SERVERS) + 1})`
  const start = rows[0]?.epoch ?? 0
  const end = rows[rows.length - 1]?.epoch ?? 0
  // EN: Average and peak per server, so the comparison does not depend on telling colors apart.
  // JA: 色の見分けに頼らず比べられるよう、サーバーごとの平均と最大も表で示す。
  const figures = (data?.series ?? []).map(({ server_id: id }) => {
    const values = rows.map((row) => row[id]).filter((value) => value != null)
    return { id, average: values.length ? values.reduce((sum, value) => sum + value, 0) / values.length : null, peak: values.length ? Math.max(...values) : null }
  })

  return (
    <SectionCard title={t('analytics.compare_title')}>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={t('analytics.compare_metric')}>
          <select value={metric} onChange={(event) => setMetric(event.target.value as MetricKey)} className={INPUT_CLASS}>
            {(Object.keys(METRIC_UNIT) as MetricKey[]).map((key) => <option key={key} value={key}>{t(`analytics.hm_field_${key}`)}</option>)}
          </select>
        </Field>
        <Field label={t('analytics.compare_normalize')}>
          <select value={normalize} onChange={(event) => setNormalize(event.target.value as CompareNormalize)} className={INPUT_CLASS}>
            <option value="none">{t('analytics.compare_norm_none')}</option>
            <option value="max">{t('analytics.compare_norm_max')}</option>
            <option value="capacity">{t('analytics.compare_norm_capacity')}</option>
          </select>
        </Field>
      </div>
      <fieldset>
        <legend className="mb-2 text-sm font-bold text-gray-700 dark:text-gray-100">{t('analytics.compare_servers')}</legend>
        <div className="flex flex-wrap gap-2">
          {servers.map((server) => {
            const on = selected.includes(server.id)
            return (
              <label key={server.id} className={cn('inline-flex min-h-10 cursor-pointer items-center gap-2.5 rounded-2xl border-2 px-3.5 text-sm font-bold text-gray-800 dark:text-gray-100', on ? 'border-blue-400 bg-pastel-blue/20 dark:border-dream-neon-blue dark:bg-dream-bg/60' : 'border-pastel-blue/40 dark:border-dream-border')}>
                <input type="checkbox" checked={on} onChange={() => toggle(server.id)} className="h-4.5 w-4.5 accent-blue-500" />
                <span aria-hidden="true" className="h-1 w-4 rounded-full" style={{ backgroundColor: colorOf(server.id) }} />
                {server.display_name || server.name}
              </label>
            )
          })}
        </div>
      </fieldset>
      {data && data.excluded_servers > 0 && <p className="text-sm font-bold text-amber-800 dark:text-dream-neon-yellow">{t('analytics.compare_excluded', { count: data.excluded_servers })}</p>}

      {state === 'idle' && <p className="py-10 text-center text-sm text-gray-600 dark:text-gray-300">{t('analytics.compare_select_prompt')}</p>}
      {state === 'loading' && <LoadingSpinner className="py-10" />}
      {state === 'error' && <p role="alert" className="py-10 text-center text-sm font-bold text-red-600 dark:text-red-300">{errorMessage}</p>}
      {state === 'empty' && <p className="py-10 text-center text-sm text-gray-600 dark:text-gray-300">{t('analytics.compare_empty')}</p>}
      {state === 'ready' && (
        <>
          <ResponsiveContainer width="100%" height={300}>
            <LineChart data={rows} margin={{ top: 6, right: 8, bottom: 0, left: 0 }}>
              <CartesianGrid vertical={false} stroke="var(--chart-grid)" />
              <XAxis dataKey="epoch" type="number" domain={[start, end]} ticks={timeTicks(start, end, utcOffsetMinutes(timezone, new Date(end)))} tickFormatter={(value) => formatTime(Number(value))} tick={AXIS_TICK} tickLine={false} axisLine={{ stroke: 'var(--chart-grid)' }} minTickGap={24} />
              <YAxis domain={unit === 'percent' || unit === 'percent_norm' ? [0, 100] : unit === 'tps' ? [0, 20] : [0, 'auto']} tickFormatter={(value) => formatAxisValue(Number(value), unit === 'percent_norm' ? 'percent' : unit)} tick={AXIS_TICK} tickLine={false} axisLine={false} width={56} tickCount={5} />
              <Tooltip
                cursor={{ stroke: 'var(--color-gray-400)', strokeWidth: 1 }}
                isAnimationActive={false}
                content={({ active, payload, label }) => active && payload?.length ? (
                  <div className="card-puffy space-y-1 rounded-2xl px-3.5 py-2.5 text-xs">
                    <p className="text-gray-600 dark:text-gray-300">{formatTime(Number(label))}</p>
                    {payload.map((entry) => (
                      <p key={String(entry.dataKey)} className="flex items-center gap-2 text-gray-800 dark:text-white">
                        <span aria-hidden="true" className="h-1 w-3.5 rounded-full" style={{ backgroundColor: entry.color }} />
                        <span className="flex-1">{entry.name}</span>
                        <span className="font-bold tabular-nums">{fmtVal(Number(entry.value))}</span>
                      </p>
                    ))}
                  </div>
                ) : null}
              />
              {data!.series.map(({ server_id: id }) => (
                <Line key={id} dataKey={id} name={names.get(id) || id} type="monotone" stroke={colorOf(id)} strokeWidth={2} dot={false} activeDot={{ r: 4 }} connectNulls={false} isAnimationActive={false} />
              ))}
            </LineChart>
          </ResponsiveContainer>
          <table className="w-full text-sm text-gray-800 dark:text-gray-100">
            <thead>
              <tr className="border-b border-pastel-blue/40 text-xs text-gray-600 dark:border-dream-border dark:text-gray-300">
                <th scope="col" className="py-2 text-left font-bold">{t('analytics.summary_server')}</th>
                <th scope="col" className="py-2 text-right font-bold">{t('analytics.kpi_avg')}</th>
                <th scope="col" className="py-2 text-right font-bold">{t('analytics.kpi_max')}</th>
              </tr>
            </thead>
            <tbody>
              {figures.map(({ id, average, peak }) => (
                <tr key={id}>
                  <th scope="row" className="py-1.5 text-left font-bold">
                    <span className="flex items-center gap-2.5"><span aria-hidden="true" className="h-1 w-4 shrink-0 rounded-full" style={{ backgroundColor: colorOf(id) }} />{names.get(id) || id}</span>
                  </th>
                  <td className="py-1.5 text-right tabular-nums">{average == null ? '—' : fmtVal(average)}</td>
                  <td className="py-1.5 text-right tabular-nums">{peak == null ? '—' : fmtVal(peak)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </SectionCard>
  )
}
