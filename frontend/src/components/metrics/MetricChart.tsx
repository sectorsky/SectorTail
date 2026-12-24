'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: One measurement over time on its own scale. Charts given the same syncId point at the same moment together.
 * JA: 1 つの項目の推移を、専用の目盛りで描くグラフ。同じ syncId を渡したグラフは、同じ時刻を同時に指す。
 */
import { useState } from 'react'
import { Area, Brush, CartesianGrid, ComposedChart, Line, ReferenceArea, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { useAppSettings } from '@/contexts/SettingsContext'
import { EVENT_COLORS, CHART_TEXT_COLOR } from '@/lib/chartColors'
import { timeTicks } from '@/lib/chartTicks'
import { utcOffsetMinutes } from '@/lib/datetimeTz'
import { formatAxisValue, formatByUnit, type MetricUnit } from '@/lib/metricsFormat'

export interface ChartEvent {
  epoch: number
  type: string
  label: string
}

export interface ChartZoom {
  left: number
  right: number
}

export interface ChartRow {
  epoch: number
}

interface MetricChartProps {
  title: string
  data: ChartRow[]
  dataKey: string
  unit: MetricUnit
  height: number
  formatTime: (epoch: number) => string
  notMeasuredLabel: string
  syncId?: string
  zoom?: ChartZoom | null
  onZoom?: (zoom: ChartZoom) => void
  events?: ChartEvent[]
  eventLabel?: (type: string) => string
  /** EN: Draws the usual range from _upper, _lower and _sma. JA: _upper・_lower・_sma から、ふだんの範囲を描く。 */
  bands?: { range: string; average: string }
  showBrush?: boolean
}

const MAX_EVENTS = 50
const AXIS_TICK = { fontSize: 12, fill: 'var(--color-gray-400)' }
const FIXED_DOMAINS: Partial<Record<MetricUnit, [number, number]>> = { percent: [0, 100], tps: [0, 20] }

const epochOf = (event: unknown): number | null => {
  const label = Number((event as { activeLabel?: number | string } | null)?.activeLabel)
  return Number.isFinite(label) && label > 0 ? label : null
}

export default function MetricChart({
  title, data, dataKey, unit, height, formatTime, notMeasuredLabel, syncId, zoom, onZoom, events = [], eventLabel, bands, showBrush = false,
}: MetricChartProps) {
  const { timezone } = useAppSettings()
  const [drag, setDrag] = useState<{ from: number; to: number } | null>(null)
  const start = zoom?.left ?? data[0]?.epoch ?? 0
  const end = zoom?.right ?? data[data.length - 1]?.epoch ?? 0
  const near = Math.max((end - start) / 80, 60_000)

  const finishDrag = () => {
    if (drag && drag.from !== drag.to) onZoom?.({ left: Math.min(drag.from, drag.to), right: Math.max(drag.from, drag.to) })
    setDrag(null)
  }

  return (
    <ResponsiveContainer width="100%" height={height}>
      <ComposedChart
        data={data}
        syncId={syncId}
        syncMethod="value"
        margin={{ top: 6, right: 8, bottom: 0, left: 0 }}
        onMouseDown={onZoom && ((event) => { const at = epochOf(event); if (at) setDrag({ from: at, to: at }) })}
        onMouseMove={onZoom && ((event) => { const at = epochOf(event); if (at) setDrag((current) => current && { ...current, to: at }) })}
        onMouseUp={onZoom && finishDrag}
        onMouseLeave={onZoom && (() => setDrag(null))}
      >
        <CartesianGrid vertical={false} stroke="var(--chart-grid)" />
        <XAxis
          dataKey="epoch"
          type="number"
          domain={[start, end]}
          allowDataOverflow
          ticks={timeTicks(start, end, utcOffsetMinutes(timezone, new Date(end || 0)))}
          tickFormatter={(value) => formatTime(Number(value))}
          tick={AXIS_TICK}
          tickLine={false}
          axisLine={{ stroke: 'var(--chart-grid)' }}
          minTickGap={24}
        />
        <YAxis domain={FIXED_DOMAINS[unit] ?? [0, 'auto']} allowDataOverflow={Boolean(FIXED_DOMAINS[unit])} tickFormatter={(value) => formatAxisValue(Number(value), unit)} tick={AXIS_TICK} tickLine={false} axisLine={false} width={56} tickCount={4} allowDecimals={unit !== 'count'} />
        <Tooltip
          cursor={{ stroke: 'var(--color-gray-400)', strokeWidth: 1 }}
          isAnimationActive={false}
          content={({ active, payload, label }) => {
            const row = payload?.[0]?.payload as (ChartRow & Record<string, number | null | undefined>) | undefined
            if (!active || !row) return null
            const value = row[dataKey]
            const at = Number(label)
            const nearby = events.filter((event) => Math.abs(event.epoch - at) <= near)
            return (
              <div className="card-puffy space-y-0.5 rounded-2xl px-3.5 py-2.5 text-xs">
                <p className="text-gray-600 dark:text-gray-300">{formatTime(at)}</p>
                <p className="text-sm font-bold text-gray-800 dark:text-white">{value == null ? notMeasuredLabel : formatByUnit(value, unit)}</p>
                {bands && row._lower != null && row._upper != null && (
                  <p className="text-gray-600 dark:text-gray-300">{bands.range}: {formatByUnit(row._lower, unit)} – {formatByUnit(row._upper, unit)}</p>
                )}
                {nearby.map((event, index) => (
                  <p key={`${event.type}-${index}`} className="text-gray-700 dark:text-gray-200">{eventLabel?.(event.type) ?? event.type}{event.label && `: ${event.label}`}</p>
                ))}
              </div>
            )
          }}
        />
        {bands && (
          <>
            <Area dataKey={(row) => (row._lower != null && row._upper != null ? [row._lower, row._upper] : null)} name={bands.range} stroke="none" fill="var(--chart-line)" fillOpacity={0.22} isAnimationActive={false} activeDot={false} />
            <Line dataKey="_sma" name={bands.average} stroke="var(--color-gray-400)" strokeWidth={1.5} strokeDasharray="4 4" dot={false} activeDot={false} isAnimationActive={false} />
          </>
        )}
        <Line dataKey={dataKey} name={title} type="monotone" stroke="var(--chart-line)" strokeWidth={2} dot={false} activeDot={{ r: 4 }} connectNulls={false} isAnimationActive={false} />
        {events.slice(0, MAX_EVENTS).map((event, index) => (
          <ReferenceLine key={`${event.type}-${event.epoch}-${index}`} x={event.epoch} stroke={EVENT_COLORS[event.type] || CHART_TEXT_COLOR} strokeDasharray="3 3" />
        ))}
        {drag && drag.from !== drag.to && <ReferenceArea x1={drag.from} x2={drag.to} fill="var(--chart-line)" fillOpacity={0.15} />}
        {showBrush && <Brush dataKey="epoch" height={26} tickFormatter={(value) => formatTime(Number(value))} stroke="var(--chart-line)" fill="transparent" />}
      </ComposedChart>
    </ResponsiveContainer>
  )
}
