'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Compares the chosen period with an earlier one, or with the time before a recorded change.
 * JA: 選んだ期間を、前の期間や、記録した変更の前と比べる。
 */
import { useEffect, useState } from 'react'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import SectionCard from '@/components/ui/SectionCard'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { metricsApi } from '@/lib/api'
import { formatByUnit, type MetricUnit } from '@/lib/metricsFormat'
import type { BaselineCompare } from '@/types'

const UNITS: Record<string, MetricUnit> = { cpu_percent: 'percent', memory_mb: 'mb', player_count: 'count', tps: 'tps', mspt: 'ms' }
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

  const show = (value: number | null | undefined) => (value == null ? t('analytics.baseline_na') : metric === 'player_count' ? String(value) : formatByUnit(value, UNITS[metric]))
  const change = data?.pct_change

  return (
    <SectionCard title={t('analytics.baseline_title')} description={t('analytics.baseline_desc')}>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <Field label={t('analytics.compare_metric')}>
          <select value={metric} onChange={(event) => setMetric(event.target.value as (typeof METRICS)[number])} className={INPUT_CLASS}>
            {METRICS.map((key) => <option key={key} value={key}>{t(`analytics.hm_field_${key}`)}</option>)}
          </select>
        </Field>
        <Field label={t('analytics.baseline_against')}>
          <select value={baseline} onChange={(event) => setBaseline(event.target.value as (typeof BASELINES)[number])} className={INPUT_CLASS}>
            {BASELINES.map((key) => <option key={key} value={key}>{t(`analytics.baseline_${key}`)}</option>)}
          </select>
        </Field>
        {baseline === 'event' && (
          <Field label={t('analytics.baseline_which_event')}>
            <select value={eventId} onChange={(event) => setEventId(event.target.value)} disabled={events.length === 0} className={INPUT_CLASS}>
              {events.length === 0
                ? <option value="">{t('analytics.baseline_no_events')}</option>
                : events.map((event) => <option key={event.id} value={event.id}>{`${formatDateTZ(event.occurred_at)} ${event.label || event.event_type}`}</option>)}
            </select>
          </Field>
        )}
      </div>
      {failed && <p role="alert" className="text-sm font-bold text-red-600 dark:text-red-300">{t('analytics.error_generic')}</p>}
      {data?.status === 'insufficient_data' && <p className="text-sm text-gray-600 dark:text-gray-300">{t('analytics.baseline_insufficient')}</p>}
      {data?.status === 'ok' && (
        <div role="status" className="space-y-1">
          <p className="text-lg font-bold text-gray-800 dark:text-white">
            {change == null ? t('analytics.baseline_na') : t(change > 0 ? 'analytics.baseline_up' : change < 0 ? 'analytics.baseline_down' : 'analytics.baseline_same', { value: Math.abs(change) })}
          </p>
          <p className="text-sm text-gray-600 dark:text-gray-300">
            {t('analytics.baseline_detail', { current: show(data.current.avg), currentCount: data.current.measured_count, before: show(data.baseline_window.avg), beforeCount: data.baseline_window.measured_count })}
          </p>
        </div>
      )}
    </SectionCard>
  )
}
