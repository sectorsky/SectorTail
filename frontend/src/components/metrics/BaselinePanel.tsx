'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Historical baseline comparison panel calculating metric deltas against previous days, weeks, months, or change events.
 * JA: 前日、前週、前月、および変更イベント前後の指標差分と増減率を比較するベースライン比較パネル。
 */

import { useEffect, useState } from 'react'
import { metricsApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import type { BaselineCompare } from '@/types'

const BASELINES = ['prev_day', 'prev_week', 'prev_month', 'event'] as const
const METRICS = ['cpu_percent', 'memory_mb', 'player_count', 'tps', 'mspt'] as const

interface EventOption {
  id: string
  event_type: string
  label: string
  occurred_at: string
}

export default function BaselinePanel({
  serverId,
  rangeParams,
}: {
  serverId: string
  rangeParams: Record<string, string | number>
}) {
  const { t } = useI18n()
  const { formatDateTZ } = useAppSettings()
  const [baseline, setBaseline] = useState<(typeof BASELINES)[number]>('prev_day')
  const [metric, setMetric] = useState<(typeof METRICS)[number]>('cpu_percent')
  const [events, setEvents] = useState<EventOption[]>([])
  const [eventId, setEventId] = useState('')
  const [data, setData] = useState<BaselineCompare | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let cancelled = false
    metricsApi
      .getEvents(serverId, { hours: 24 * 366, limit: 100 })
      .then((r) => {
        if (cancelled) return
        const real: EventOption[] = (r.data?.events || []).filter(
          (e: EventOption) => e?.id && !String(e.id).startsWith('audit-'),
        )
        setEvents(real)
        setEventId((prev) => (prev && real.some((e) => e.id === prev) ? prev : real[0]?.id || ''))
      })
      .catch(() => {
        if (!cancelled) setEvents([])
      })
    return () => {
      cancelled = true
    }
  }, [serverId])

  const rangeKey = JSON.stringify(rangeParams)

  useEffect(() => {
    if (baseline === 'event' && !eventId) {
      setData(null)
      setFailed(false)
      return
    }
    let cancelled = false
    setFailed(false)
    const params: Record<string, string | number> = { ...rangeParams, baseline, metric }
    if (baseline === 'event') params.event_id = eventId
    metricsApi
      .baseline(serverId, params)
      .then((r) => {
        if (!cancelled) setData(r.data)
      })
      .catch(() => {
        if (!cancelled) {
          setData(null)
          setFailed(true)
        }
      })
    return () => {
      cancelled = true
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [serverId, baseline, metric, eventId, rangeKey])

  const fmt = (v: number | null | undefined) => (v == null ? t('analytics.baseline_na') : String(v))

  return (
    <div className="card-puffy min-w-0 p-4 space-y-3">
      <h3 className="font-bold text-sm text-gray-700 dark:text-white">{t('analytics.baseline_title')}</h3>
      <div className="flex flex-wrap gap-2 text-xs">
        <select
          value={baseline}
          onChange={(e) => setBaseline(e.target.value as (typeof BASELINES)[number])}
          className="px-2 py-1.5 rounded-lg border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-bold"
        >
          {BASELINES.map((b) => (
            <option key={b} value={b}>{t(`analytics.baseline_${b}`)}</option>
          ))}
        </select>
        <select
          value={metric}
          onChange={(e) => setMetric(e.target.value as (typeof METRICS)[number])}
          className="px-2 py-1.5 rounded-lg border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-bold"
        >
          {METRICS.map((m) => (
            <option key={m} value={m}>{t(`analytics.hm_field_${m}`)}</option>
          ))}
        </select>
        {baseline === 'event' && (
          <select
            value={eventId}
            onChange={(e) => setEventId(e.target.value)}
            disabled={events.length === 0}
            className="px-2 py-1.5 rounded-lg border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-bold max-w-full disabled:opacity-50"
          >
            {events.length === 0 ? (
              <option value="">{t('analytics.baseline_no_events')}</option>
            ) : (
              events.map((ev) => (
                <option key={ev.id} value={ev.id}>
                  {`${formatDateTZ(ev.occurred_at)} — ${ev.label || ev.event_type}`}
                </option>
              ))
            )}
          </select>
        )}
      </div>
      {failed && <p className="text-xs text-red-500 font-semibold">{t('analytics.error_generic')}</p>}
      {data && data.status === 'insufficient_data' && (
        <p className="text-xs text-amber-500 font-semibold">{t('analytics.baseline_insufficient')}</p>
      )}
      {data && data.status === 'ok' && (
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="text-left text-gray-400">
                <th className="py-1 pr-2 whitespace-nowrap">{t('analytics.baseline_current')}</th>
                <th className="py-1 pr-2 whitespace-nowrap">{t('analytics.baseline_window')}</th>
                <th className="py-1 pr-2 whitespace-nowrap">{t('analytics.baseline_diff')}</th>
                <th className="py-1 whitespace-nowrap">{t('analytics.baseline_pct')}</th>
              </tr>
            </thead>
            <tbody className="font-semibold text-gray-700 dark:text-gray-200">
              <tr>
                <td className="py-1 pr-2 whitespace-nowrap">{fmt(data.current.avg)} ({data.current.measured_count})</td>
                <td className="py-1 pr-2 whitespace-nowrap">{fmt(data.baseline_window.avg)} ({data.baseline_window.measured_count})</td>
                <td className="py-1 pr-2 whitespace-nowrap">{fmt(data.diff)}</td>
                <td className="py-1 whitespace-nowrap">{data.pct_change == null ? t('analytics.baseline_na') : `${data.pct_change}%`}</td>
              </tr>
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
