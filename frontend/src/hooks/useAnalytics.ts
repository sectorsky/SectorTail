'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: State of the analytics page: what is shown, kept in the URL so a view can be shared, and the records behind it.
 * JA: 分析画面の状態。表示内容は URL にも残し、同じ表示を共有できるようにする。表示に必要な記録の取得も行う。
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import type { ChartEvent } from '@/components/metrics/MetricChart'
import type { MetricPoint } from '@/components/metrics/MetricChartGrid'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { metricsApi, serverApi, type MetricsQueryParams } from '@/lib/api'
import { AGGREGATE_FIELDS, getEffectiveGranularity, mapAggregateBucketsToPoints, type GranularityMode } from '@/lib/metricsGranularity'
import { extractErrorMessage } from '@/lib/utils'
import type { Heatmap, HeatmapField, Metric, MetricsCapabilities, MetricsResponse, MetricsSummaryResponse, PlayerAnalysis, ServerSummaryItem } from '@/types'

export const ANALYTICS_TABS = ['overview', 'player_unique_repeat', 'time', 'compare', 'tools'] as const
export type AnalyticsTab = (typeof ANALYTICS_TABS)[number]
export type AnalyticsView = 'idle' | 'loading' | 'ready' | 'empty' | 'error'
export interface CustomRange {
  startIso: string
  endIso: string
}

export const PERIOD_HOURS = [1, 24, 168, 720]
const REFRESH_SECONDS = [0, 10, 30, 60]
const GRANULARITIES: GranularityMode[] = ['auto', 'raw', '5m', '1h', '1d']
const DEFAULT_SERIES = ['tps', 'player_count', 'cpu_percent', 'memory_mb', 'mspt']
const DAY_MS = 86_400_000

const seriesMap = (keys: string[]): Record<string, boolean> => Object.fromEntries(keys.map((key) => [key, true]))
const resultOf = <T,>(settled: PromiseSettledResult<{ data: T } | null>): T | null =>
  settled.status === 'fulfilled' && settled.value ? settled.value.data : null

export function useAnalytics() {
  const { t } = useI18n()
  const { timezone } = useAppSettings()
  const [servers, setServers] = useState<{ id: string; name: string; display_name?: string }[]>([])
  const [serverId, setServerId] = useState('')
  const [tab, setTab] = useState<AnalyticsTab>('overview')
  const [hours, setHours] = useState(24)
  const [customRange, setCustomRange] = useState<CustomRange | null>(null)
  const [granularity, setGranularity] = useState<GranularityMode>('auto')
  const [heatmapField, setHeatmapField] = useState<HeatmapField>('player_count')
  const [refreshSec, setRefreshSec] = useState(30)
  const [visible, setVisible] = useState<Record<string, boolean>>(() => seriesMap(DEFAULT_SERIES))

  const [metrics, setMetrics] = useState<MetricPoint[]>([])
  const [summary, setSummary] = useState<MetricsSummaryResponse | null>(null)
  const [capabilities, setCapabilities] = useState<MetricsCapabilities | null>(null)
  const [playerAnalysis, setPlayerAnalysis] = useState<PlayerAnalysis | null>(null)
  const [heatmap, setHeatmap] = useState<Heatmap | null>(null)
  const [events, setEvents] = useState<ChartEvent[]>([])
  const [serverSummaries, setServerSummaries] = useState<ServerSummaryItem[]>([])
  const [view, setView] = useState<AnalyticsView>('idle')
  const [errorMessage, setErrorMessage] = useState('')
  const [updating, setUpdating] = useState(false)
  const [paused, setPaused] = useState(false)
  const [lastUpdatedAt, setLastUpdatedAt] = useState<number | null>(null)
  const requestId = useRef(0)
  const wantedServer = useRef<string | null>(null)
  const [urlRead, setUrlRead] = useState(false)

  useEffect(() => {
    const query = new URLSearchParams(window.location.search)
    const number = (key: string) => (query.get(key) ? Number(query.get(key)) : null)
    wantedServer.current = query.get('server')
    const urlTab = query.get('tab') as AnalyticsTab | null
    if (urlTab && ANALYTICS_TABS.includes(urlTab)) setTab(urlTab)
    const start = query.get('start')
    const end = query.get('end')
    const urlHours = number('hours')
    if (start && end) setCustomRange({ startIso: start, endIso: end })
    else if (urlHours && PERIOD_HOURS.includes(urlHours)) setHours(urlHours)
    const urlGranularity = query.get('gran') as GranularityMode | null
    if (urlGranularity && GRANULARITIES.includes(urlGranularity)) setGranularity(urlGranularity)
    if (query.get('hm')) setHeatmapField(query.get('hm') as HeatmapField)
    const urlRefresh = number('rsec')
    if (urlRefresh !== null && REFRESH_SECONDS.includes(urlRefresh)) setRefreshSec(urlRefresh)
    if (query.get('series')) setVisible(seriesMap(query.get('series')!.split(',')))
    setUrlRead(true)
  }, [])

  useEffect(() => {
    if (!urlRead) return
    const query = new URLSearchParams()
    if (serverId) query.set('server', serverId)
    if (tab !== 'overview') query.set('tab', tab)
    if (customRange) {
      query.set('start', customRange.startIso)
      query.set('end', customRange.endIso)
    } else {
      query.set('hours', String(hours))
    }
    if (granularity !== 'auto') query.set('gran', granularity)
    query.set('hm', heatmapField)
    query.set('rsec', String(refreshSec))
    const shown = Object.keys(visible).filter((key) => visible[key]).join(',')
    if (shown) query.set('series', shown)
    const next = `${window.location.pathname}?${query.toString()}`
    // EN: An unnecessary rewrite would cancel a page change that is still loading.
    // JA: 必要のない書き換えは、読み込み中の画面移動を取り消してしまう。
    if (next !== `${window.location.pathname}${window.location.search}`) window.history.replaceState(null, '', next)
  }, [urlRead, serverId, tab, hours, customRange, granularity, heatmapField, refreshSec, visible])

  useEffect(() => {
    serverApi.list().then(({ data }) => {
      setServers(data)
      const initial = data.find((item: { id: string }) => item.id === wantedServer.current)?.id ?? data[0]?.id
      if (initial) setServerId((current) => current || initial)
      else setView('empty')
    }).catch((err) => {
      setView('error')
      setErrorMessage(extractErrorMessage(err, t('servers.load_error'), t))
    })
    metricsApi.serverSummary().then(({ data }) => setServerSummaries(data)).catch(() => setServerSummaries([]))
  }, [t])

  const showDate = customRange ? Date.parse(customRange.endIso) - Date.parse(customRange.startIso) > DAY_MS : hours > 24
  const effectiveGranularity = getEffectiveGranularity(granularity, hours, customRange)
  const rangeParams = useMemo(
    (): Record<string, string | number> => (customRange ? { start: customRange.startIso, end: customRange.endIso } : { hours }),
    [customRange, hours],
  )

  // EN: Only the records the open tab needs are requested, and an answer that arrives late is ignored.
  // JA: 開いているタブに必要な記録だけを取得し、遅れて届いた古い応答は捨てる。
  const load = useCallback(async (silent = false) => {
    if (!serverId) return
    const id = ++requestId.current
    if (!silent) {
      setView('loading')
      setErrorMessage('')
    }
    setUpdating(true)
    const needPlayers = tab === 'player_unique_repeat' || tab === 'overview'
    const raw = effectiveGranularity === 'raw'
    const [seriesResult, summaryResult, capabilitiesResult, playersResult, heatmapResult, eventsResult] = await Promise.allSettled([
      raw
        ? metricsApi.get(serverId, { ...rangeParams, limit: 5000 } as MetricsQueryParams)
        : metricsApi.aggregate(serverId, { granularity: effectiveGranularity, fields: AGGREGATE_FIELDS.join(','), tz: timezone, ...rangeParams }),
      metricsApi.summary(serverId, rangeParams),
      metricsApi.capabilities(serverId),
      needPlayers ? metricsApi.playerAnalysis(serverId, rangeParams) : Promise.resolve(null),
      tab === 'time' ? metricsApi.heatmap(serverId, { ...rangeParams, metric: heatmapField, tz: timezone }) : Promise.resolve(null),
      tab === 'overview' ? metricsApi.getEvents(serverId, rangeParams) : Promise.resolve(null),
    ])
    if (requestId.current !== id) return

    if (seriesResult.status === 'fulfilled') {
      const points: MetricPoint[] = raw
        ? ((seriesResult.value.data as MetricsResponse).metrics || []).map((metric: Metric) => ({ ...metric, epoch: Date.parse(metric.sampled_at || metric.timestamp) }))
        : mapAggregateBucketsToPoints(seriesResult.value.data?.buckets || [])
      setMetrics(points)
      setView(points.length === 0 ? 'empty' : 'ready')
    } else {
      const status = (seriesResult.reason as { response?: { status?: number } })?.response?.status
      setMetrics([])
      setView('error')
      setErrorMessage(status === 403 ? t('analytics.error_permission') : extractErrorMessage(seriesResult.reason, t('analytics.error_generic'), t))
    }
    setSummary(resultOf<MetricsSummaryResponse>(summaryResult))
    setCapabilities(resultOf<MetricsCapabilities>(capabilitiesResult))
    if (needPlayers) setPlayerAnalysis(resultOf<PlayerAnalysis>(playersResult))
    if (tab === 'time') setHeatmap(resultOf<Heatmap>(heatmapResult))
    if (tab === 'overview') {
      const list = resultOf<{ events?: { occurred_at: string; event_type: string; label?: string }[] }>(eventsResult)?.events ?? []
      setEvents(list
        .map((event) => ({ epoch: Date.parse(event.occurred_at), type: event.event_type, label: event.label || '' }))
        .filter((event) => Number.isFinite(event.epoch)))
    }
    setUpdating(false)
    setLastUpdatedAt(Date.now())
  }, [serverId, tab, rangeParams, heatmapField, effectiveGranularity, timezone, t])

  const shownServer = useRef('')
  useEffect(() => {
    // EN: Changing a tab or period keeps the page in place; only another server starts from a blank page.
    // JA: タブや期間を変えたときは表示を保ち、別のサーバーを選んだときだけ、まっさらな状態から読み込む。
    const silent = shownServer.current === serverId && serverId !== ''
    shownServer.current = serverId
    void load(silent)
  }, [load, serverId])

  useEffect(() => {
    const update = () => setPaused(document.hidden)
    document.addEventListener('visibilitychange', update)
    update()
    return () => document.removeEventListener('visibilitychange', update)
  }, [])

  useEffect(() => {
    if (refreshSec <= 0 || paused || !serverId) return
    const timer = window.setInterval(() => void load(true), refreshSec * 1000)
    return () => window.clearInterval(timer)
  }, [load, paused, refreshSec, serverId])

  /** EN: What a saved view stores. JA: 保存した表示に含める内容。 */
  const currentConfig = () => ({
    server_ids: serverId ? [serverId] : [],
    hours,
    ...(customRange ? { start: customRange.startIso, end: customRange.endIso } : {}),
    series: Object.keys(visible).filter((key) => visible[key]),
    timezone,
    heatmap_field: heatmapField,
    refresh_seconds: refreshSec,
  })

  const applyConfig = (config: Record<string, any>) => {
    const savedServer = Array.isArray(config.server_ids) ? config.server_ids[0] : undefined
    if (savedServer) setServerId(String(savedServer))
    if (config.start && config.end) setCustomRange({ startIso: String(config.start), endIso: String(config.end) })
    else if (config.hours) {
      setCustomRange(null)
      setHours(Number(config.hours))
    }
    if (Array.isArray(config.series)) setVisible(seriesMap(config.series.map(String)))
    if (config.heatmap_field) setHeatmapField(String(config.heatmap_field) as HeatmapField)
    if (config.refresh_seconds != null) setRefreshSec(Number(config.refresh_seconds))
  }

  return {
    servers, serverId, setServerId, tab, setTab, hours, setHours, customRange, setCustomRange, granularity, setGranularity,
    effectiveGranularity, heatmapField, setHeatmapField, refreshSec, setRefreshSec, visible,
    toggleSeries: (key: string) => setVisible((current) => ({ ...current, [key]: !current[key] })),
    metrics, summary, capabilities, playerAnalysis, heatmap, events, serverSummaries, view, errorMessage,
    updating, paused, lastUpdatedAt, showDate, rangeParams, timezone, reload: () => load(true), currentConfig, applyConfig,
  }
}

export type AnalyticsState = ReturnType<typeof useAnalytics>
