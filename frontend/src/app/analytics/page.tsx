'use client';
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Comprehensive performance analytics page displaying interactive metrics graphs and heatmaps.
 * JA: インタラクティブなメトリクスグラフおよびヒートマップを表示する統合パフォーマンス分析ページ。
 */

import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import { serverApi, metricsApi, type MetricsQueryParams } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { langToBcp47, extractErrorMessage } from '@/lib/utils'
import { DESIGN_HEX } from '@/lib/designTokens'
import { formatCount, formatMb, formatPercent, formatTps } from '@/lib/metricsFormat'
import { formatEpochInTz } from '@/lib/datetimeTz'
import {
  AGGREGATE_FIELDS,
  getEffectiveGranularity,
  mapAggregateBucketsToPoints,
  type GranularityMode,
} from '@/lib/metricsGranularity'
import KpiCards from '@/components/metrics/KpiCards'
import MetricsSummaryTable from '@/components/metrics/MetricsSummaryTable'
import AdvancedChart, { type AdvancedPoint, type ChartEvent, type SeriesDef } from '@/components/metrics/AdvancedChart'
import AutoRefreshControl from '@/components/metrics/AutoRefreshControl'
import CustomRangeForm from '@/components/metrics/CustomRangeForm'
import MetricsHeatmap from '@/components/metrics/MetricsHeatmap'
import PlayerAnalyticsCard from '@/components/metrics/PlayerAnalyticsCard'
import PlayerUniqueRepeatPanel from '@/components/metrics/PlayerUniqueRepeatPanel'
import ComparePanel from '@/components/metrics/ComparePanel'
// EN: Modal showing per-field missing telemetry breakdown. / JA: 欠測バッジの詳細モーダル。
import MissingDataDetailModal from '@/components/metrics/MissingDataDetailModal'
// EN: JVM Heap, GC, Tile Entity, and chunk telemetry display panel.
// JA: JVMヒープ、GC、Tile Entity、チャンク等の高度指標表示パネル。
import JvmWorldPanel from '@/components/metrics/JvmWorldPanel'
import { YumekawaIcon } from '@/components/icons/YumekawaIcon'
// エクスポート / ベースライン /
// 容量予測 / 変更イベント / 保存済みビュー / レポートの統合コンポーネント
import ExportPanel from '@/components/metrics/ExportPanel'
import BaselinePanel from '@/components/metrics/BaselinePanel'
import ForecastCard from '@/components/metrics/ForecastCard'
import ChangeEventForm from '@/components/metrics/ChangeEventForm'
import SavedViewsBar from '@/components/metrics/SavedViewsBar'
import ReportButton from '@/components/metrics/ReportButton'
import { SlidersHorizontal, ChevronDown } from 'lucide-react'
import type {
  Heatmap, HeatmapField, MetricsCapabilities, MetricsResponse,
  MetricsSummaryResponse, PlayerAnalysis, ServerSummaryItem, Metric,
} from '@/types'

/**
 * EN: Advanced performance analytics dashboard page component.
 * JA: 高度なメトリクス分析を提供するパフォーマンス分析ダッシュボードコンポーネント。
 */

type ViewState = 'idle' | 'loading' | 'ready' | 'empty' | 'forbidden' | 'error'
type AnalyticsTab = 'overview' | 'player_unique_repeat' | 'time' | 'compare' | 'tools'

//  5 タブ定義。URL クエリ (tab パラメータ) の検証にも使用する。
const VALID_TABS: AnalyticsTab[] = ['overview', 'player_unique_repeat', 'time', 'compare', 'tools']

const TAB_DEFS: { key: AnalyticsTab; labelKey: string; activeClass: string }[] = [
  { key: 'overview', labelKey: 'analytics.tab_overview', activeClass: 'bg-pastel-blue' },
  { key: 'player_unique_repeat', labelKey: 'analytics.tab_player_unique_repeat', activeClass: 'bg-pastel-purple' },
  { key: 'time', labelKey: 'analytics.tab_time', activeClass: 'bg-pastel-pink' },
  { key: 'compare', labelKey: 'analytics.tab_compare', activeClass: 'bg-pastel-blue' },
  { key: 'tools', labelKey: 'analytics.tab_tools', activeClass: 'bg-pastel-purple' },
]

function formatMetricTime(iso: string, timezone: string, showDate: boolean, locale: string): string {
  if (!iso) return ''
  return formatEpochInTz(Date.parse(iso), timezone, locale, showDate) || iso
}

export default function AnalyticsPage() {
  const { t, lang } = useI18n()
  const locale = langToBcp47(lang)
  const { timezone } = useAppSettings()
  const [servers, setServers] = useState<{ id: string; name: string; display_name?: string }[]>([])
  const [selectedServer, setSelectedServer] = useState<string>('')
  const [activeTab, setActiveTab] = useState<AnalyticsTab>('overview')
  const [metrics, setMetrics] = useState<AdvancedPoint[]>([])
  const [summary, setSummary] = useState<MetricsSummaryResponse | null>(null)
  const [caps, setCaps] = useState<MetricsCapabilities | null>(null)
  const [playerAnalysis, setPlayerAnalysis] = useState<PlayerAnalysis | null>(null)
  const [heatmap, setHeatmap] = useState<Heatmap | null>(null)
  // グラフ上のイベントマーカー
  const [chartEvents, setChartEvents] = useState<ChartEvent[]>([])
  const [hmField, setHmField] = useState<HeatmapField>('player_count')
  const [serverSummaries, setServerSummaries] = useState<ServerSummaryItem[]>([])
  const [hours, setHours] = useState(24)
  const [customRange, setCustomRange] = useState<{ startIso: string; endIso: string } | null>(null)
  const [granularity, setGranularity] = useState<GranularityMode>('auto')
  const [view, setView] = useState<ViewState>('idle')
  const [errorMessage, setErrorMessage] = useState<string>('')
  // 自動更新
  const [refreshSec, setRefreshSec] = useState(30)
  const [updating, setUpdating] = useState(false)
  const [paused, setPaused] = useState(false)
  const [lastUpdatedAt, setLastUpdatedAt] = useState<number | null>(null)
  const reqIdRef = useRef(0)

  //  スティッキーコントロールバーの開閉状態
  // controlsOpen: モバイル幅での拡張操作エリア (カスタム期間/自動更新/レポート)
  // customOpen: カスタム期間フォーム (カスタム期間が適用中なら常時表示)
  // viewsOpen: 保存済みビューの折りたたみ領域
  const [controlsOpen, setControlsOpen] = useState(false)
  const [customOpen, setCustomOpen] = useState(false)
  const [viewsOpen, setViewsOpen] = useState(false)
  //  欠測詳細モーダルの開閉状態
  const [missingOpen, setMissingOpen] = useState(false)

  // 系列の表示状態 (既定は主要 5 系列)
  const [visible, setVisible] = useState<Record<string, boolean>>({
    cpu_percent: true, memory_mb: true, player_count: true, tps: true, mspt: true,
  })

  // ── URL クエリからの初期復元 (マウント時 1 回) ──
  //  tab パラメータは 5 タブ値 (VALID_TABS) を許容する。
  const urlInitRef = useRef<{ server?: string; hours?: number; start?: string; end?: string; gran?: GranularityMode; series?: string; hm?: string; rsec?: number; tab?: AnalyticsTab } | null>(null)
  useEffect(() => {
    if (urlInitRef.current !== null) return
    const q = new URLSearchParams(window.location.search)
    const qGran = q.get('gran')
    const validGran = qGran && ['auto', 'raw', '5m', '1h', '1d'].includes(qGran) ? (qGran as GranularityMode) : undefined
    urlInitRef.current = {
      server: q.get('server') || undefined,
      hours: q.get('hours') ? Number(q.get('hours')) : undefined,
      start: q.get('start') || undefined,
      end: q.get('end') || undefined,
      gran: validGran,
      series: q.get('series') || undefined,
      hm: q.get('hm') || undefined,
      rsec: q.get('rsec') ? Number(q.get('rsec')) : undefined,
      tab: (q.get('tab') as AnalyticsTab) || undefined,
    }
    const u = urlInitRef.current
    if (u.tab && VALID_TABS.includes(u.tab)) setActiveTab(u.tab)
    if (u.start && u.end) setCustomRange({ startIso: u.start, endIso: u.end })
    else if (u.hours && [1, 24, 168, 720].includes(u.hours)) setHours(u.hours)
    if (u.gran) setGranularity(u.gran)
    if (u.hm) setHmField(u.hm as HeatmapField)
    if (u.rsec != null && [0, 10, 30, 60].includes(u.rsec)) setRefreshSec(u.rsec)
    if (u.series) {
      const keys = u.series.split(',')
      setVisible(prev => {
        const next: Record<string, boolean> = {}
        Object.keys(prev).forEach(k => { next[k] = false })
        keys.forEach(k => { next[k] = true })
        return next
      })
    }
  }, [])

  // EN: Reflect state into URL search query params. JA: 状態を URL クエリパラメータへ反映。
  useEffect(() => {
    if (!urlInitRef.current) return
    const q = new URLSearchParams()
    if (selectedServer) q.set('server', selectedServer)
    if (activeTab !== 'overview') q.set('tab', activeTab)
    if (customRange) { q.set('start', customRange.startIso); q.set('end', customRange.endIso) }
    else q.set('hours', String(hours))
    if (granularity !== 'auto') q.set('gran', granularity)
    q.set('hm', hmField)
    q.set('rsec', String(refreshSec))
    const vis = Object.entries(visible).filter(([, v]) => v).map(([k]) => k).join(',')
    if (vis) q.set('series', vis)
    window.history.replaceState(null, '', `${window.location.pathname}?${q.toString()}`)
  }, [selectedServer, activeTab, hours, customRange, granularity, hmField, refreshSec, visible])

  // サーバー一覧 + 全サーバーサマリー (既存維持)
  useEffect(() => {
    serverApi.list().then(r => {
      setServers(r.data)
      const wanted = urlInitRef.current?.server
      const initial = r.data.find((s: { id: string }) => s.id === wanted)?.id ?? r.data[0]?.id
      if (initial) setSelectedServer(initial)
    }).catch((e) => {
      //  サーバー一覧取得の失敗はメトリクス文言 (analytics.error_generic)
      // ではなく一覧文言 (servers.load_error) で表示する。
      // 401 は  のインターセプタがログイン画面へ遷移させるため、
      // ここでの画面内エラーは 403 / 5xx / ネットワークエラーに集中する。
      setView('error')
      setErrorMessage(extractErrorMessage(e, t('servers.load_error'), t))
    })
    metricsApi.serverSummary().then(r => setServerSummaries(r.data)).catch(() => setServerSummaries([]))
  }, [t])

  const showDate = customRange
    ? (Date.parse(customRange.endIso) - Date.parse(customRange.startIso)) > 24 * 3600 * 1000
    : hours > 24

  const effectiveGranularity = getEffectiveGranularity(granularity, hours, customRange)

  const rangeParams: MetricsQueryParams = useMemo(
    () => (customRange ? { start: customRange.startIso, end: customRange.endIso, limit: 5000 } : { hours, limit: 5000 }),
    [customRange, hours],
  )
  const summaryParams = useMemo((): Record<string, string | number> => {
    if (customRange) return { start: customRange.startIso, end: customRange.endIso }
    return { hours }
  }, [customRange, hours])

  // ── メイン取得 (リクエスト ID で古いレスポンスの上書きを防止) ──
  //  タブ別遅延ロード:
  //   常時必要なコア (series / summary / capabilities) とタブ別データ
  //   (playerAnalysis は player_unique_repeat / overview、heatmap は time、
  //    events はチャート系 overview) を分割し、アクティブタブに必要な API のみ呼ぶ。
  //   さらに useCallback の依存から timezone / locale / showDate を除外し、
  //   タイムゾーン・言語の変更では再フェッチせず再レンダーのみに留める
  //   (生データの epoch のみを保持し、表示フォーマットは表示層で解決する)。
  const loadAll = useCallback(async (silent = false) => {
    if (!selectedServer) return
    const id = ++reqIdRef.current
    if (!silent) { setView('loading'); setErrorMessage('') }
    setUpdating(true)

    // アクティブタブに応じて必要な API のみ発火する
    const needPlayer = activeTab === 'player_unique_repeat' || activeTab === 'overview'
    const needHeatmap = activeTab === 'time'
    const needEvents = activeTab === 'overview'

    const seriesPromise =
      effectiveGranularity === 'raw'
        ? metricsApi.get(selectedServer, rangeParams)
        : metricsApi.aggregate(selectedServer, {
            granularity: effectiveGranularity,
            fields: AGGREGATE_FIELDS.join(','),
            tz: timezone,
            ...(customRange ? { start: customRange.startIso, end: customRange.endIso } : { hours }),
          })

    const [seriesRes, summaryRes, capsRes, paRes, hmRes, evRes] = await Promise.allSettled([
      seriesPromise,
      metricsApi.summary(selectedServer, summaryParams),
      metricsApi.capabilities(selectedServer),
      needPlayer ? metricsApi.playerAnalysis(selectedServer, summaryParams) : Promise.resolve(null),
      needHeatmap ? metricsApi.heatmap(selectedServer, { ...summaryParams, metric: hmField, tz: timezone }) : Promise.resolve(null),
      needEvents ? metricsApi.getEvents(selectedServer, summaryParams) : Promise.resolve(null),
    ])
    if (reqIdRef.current !== id) return // 古いレスポンスは破棄
    if (seriesRes.status === 'fulfilled') {
      const points: AdvancedPoint[] =
        effectiveGranularity === 'raw'
          ? ((seriesRes.value.data as MetricsResponse).metrics || []).map((m: Metric) => ({
              ...m,
              epoch: Date.parse(m.sampled_at || m.timestamp),
            }))
          : mapAggregateBucketsToPoints(seriesRes.value.data?.buckets || [])
      setMetrics(points)
      setView(points.length === 0 ? 'empty' : 'ready')
    } else {
      const status = (seriesRes.reason as { response?: { status?: number } })?.response?.status
      if (status === 403) {
        setView('forbidden')
        setErrorMessage(t('analytics.error_permission'))
      } else {
        setView('error')
        setErrorMessage(extractErrorMessage(seriesRes.reason, t('analytics.error_generic'), t))
      }
      setMetrics([])
    }
    setSummary(summaryRes.status === 'fulfilled' ? summaryRes.value.data : null)
    setCaps(capsRes.status === 'fulfilled' ? capsRes.value.data : null)
    // タブ別データは取得した場合のみ state を更新する (未取得時に既存値を消さない)
    if (needPlayer) setPlayerAnalysis(paRes.status === 'fulfilled' && paRes.value ? paRes.value.data : null)
    if (needHeatmap) setHeatmap(hmRes.status === 'fulfilled' && hmRes.value ? hmRes.value.data : null)
    // イベントは UTC ISO (occurred_at) をエポック化し、
    // 軸ラベルと同じ表示タイムゾーンで描画される (AdvancedChart 側で処理)。
    if (needEvents) {
      setChartEvents(
        evRes.status === 'fulfilled' && evRes.value
          ? (evRes.value.data?.events || [])
              .map((e: { occurred_at: string; event_type: string; label?: string }) => ({ epoch: Date.parse(e.occurred_at), type: e.event_type, label: e.label || '' }))
              .filter((e: ChartEvent) => Number.isFinite(e.epoch))
          : [],
      )
    }
    setUpdating(false)
    setLastUpdatedAt(Date.now())
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedServer, hours, customRange, hmField, activeTab, effectiveGranularity, t])

  useEffect(() => { loadAll() }, [loadAll])

  //  タブ切替時に当該タブのデータが未取得なら、そのタブに必要な API のみ
  // 追加取得する (自動更新タイマーは loadAllRef 経由で最新の loadAll を参照するため
  // 切替後の定期更新でも必要なタブデータが継続して更新される)。
  const playerAnalysisRef = useRef<PlayerAnalysis | null>(null)
  const heatmapRef = useRef<Heatmap | null>(null)
  useEffect(() => {
    playerAnalysisRef.current = playerAnalysis
    heatmapRef.current = heatmap
  }, [playerAnalysis, heatmap])
  useEffect(() => {
    if (!selectedServer || view === 'loading') return
    if (activeTab === 'player_unique_repeat' && playerAnalysisRef.current == null) loadAll(true)
    else if (activeTab === 'time') loadAll(true)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeTab, selectedServer, timezone])

  // ── タブ非表示でタイマー停止 ──
  useEffect(() => {
    const onVis = () => setPaused(document.hidden)
    document.addEventListener('visibilitychange', onVis)
    onVis()
    return () => document.removeEventListener('visibilitychange', onVis)
  }, [])

  // ── 自動更新タイマー (間隔設定可能・非表示中は停止) ──
  const loadAllRef = useRef(loadAll)
  useEffect(() => {
    loadAllRef.current = loadAll
  }, [loadAll])
  useEffect(() => {
    if (refreshSec <= 0 || paused || !selectedServer) return
    const timer = setInterval(() => { loadAllRef.current(true) }, refreshSec * 1000)
    return () => clearInterval(timer)
  }, [refreshSec, paused, selectedServer])

  const PERIODS = [
    { label: t('analytics.period_1h'), value: 1 },
    { label: t('analytics.period_24h'), value: 24 },
    { label: t('analytics.period_7d'), value: 168 },
    { label: t('analytics.period_30d'), value: 720 },
  ]

  const missingCount = metrics.filter(m => m.collection_status !== 'ok').length
  const lastSample = metrics.length > 0 ? metrics[metrics.length - 1] : null

  //  表示フォーマットは表示層のメモ化済みコールバックに閉じ込める。
  // timezone / locale / showDate の変更ではここだけが再生成され、
  // loadAll (データ取得) は再生成されないため再フェッチは走らない。
  const fmtTime = useCallback((iso: string | null) =>
    iso ? formatMetricTime(iso, timezone, showDate, locale) : '—', [timezone, showDate, locale])
  const fmtEpoch = useCallback((epoch: number) =>
    formatEpochInTz(epoch, timezone, locale, showDate), [timezone, showDate, locale])
  // イベント種別の i18n ラベラー
  const eventLabel = useCallback((type: string) => t(`analytics.ev_${type.replace(/\./g, '_')}`), [t])
  const fmtHour = (hour: number | null) =>
    hour == null ? t('analytics.not_measured') : `${String(hour).padStart(2, '0')}:00 (UTC)`

  // , 6: AdvancedChart の系列定義 (単位別軸分離・色+破線で識別)
  const seriesDefs = useMemo<SeriesDef[]>(() => [
    { key: 'cpu_percent', unit: 'percent', name: t('analytics.cpu_label_short'), color: DESIGN_HEX.pastelBlue },
    { key: 'memory_mb', unit: 'mb', name: t('analytics.memory'), color: DESIGN_HEX.pastelPink },
    { key: 'player_count', unit: 'count', name: t('analytics.players'), color: DESIGN_HEX.pastelPurple },
    { key: 'tps', unit: 'tps', name: t('analytics.tps_short'), color: DESIGN_HEX.pastelGreen, dashed: true },
    { key: 'mspt', unit: 'ms', name: t('analytics.mspt_short'), color: DESIGN_HEX.neonYellow, dashed: true },
    { key: 'host_cpu_percent', unit: 'percent', name: t('analytics.host_cpu'), color: DESIGN_HEX.neonBlue, dashed: true },
    { key: 'host_memory_percent', unit: 'percent', name: t('analytics.host_memory'), color: DESIGN_HEX.neonPurple, dashed: true },
    { key: 'disk_used_percent', unit: 'percent', name: t('analytics.disk_used'), color: DESIGN_HEX.pastelYellow, dashed: true },
  ], [t])

  const kpiFields = useMemo(() => [
    { key: 'cpu_percent', titleKey: 'analytics.cpu', format: (v: number | null) => formatPercent(v) },
    { key: 'memory_mb', titleKey: 'analytics.memory', format: (v: number | null) => formatMb(v) },
    { key: 'player_count', titleKey: 'analytics.players', format: (v: number | null) => formatCount(v) },
    { key: 'tps', titleKey: 'analytics.tps_short', format: (v: number | null) => formatTps(v) },
  ], [])

  // EN: Render player analytics panel even on empty metrics to display empty-state guidance. / JA: プレイヤー詳細タブはデータ 0 件時でも空状態案内を表示する。
  const showContent = view === 'ready' || (view === 'empty' && activeTab === 'player_unique_repeat')

  return (
    <AppLayout requiredPermission="menu.metrics.read" title={t('analytics.title')} maxWidth="wide">
      <div className="space-y-6">
        {/* EN: Sticky compact controls bar pinned below the top header. / JA: ヘッダー直下に追従固定するコンパクトコントロールバー。 */}
        <div className="sticky top-[56px] lg:top-[64px] z-20 card-puffy px-3 py-2 space-y-2 bg-white/90 dark:bg-dream-surface/90 backdrop-blur shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-2 xl:flex-nowrap">
            {/* 左側: 必須 3 要素 (サーバー・期間・表示条件) */}
            <div className="flex items-center gap-2 flex-wrap">
              {/* サーバー選択 (スリム化) */}
              <select
                value={selectedServer}
                onChange={e => setSelectedServer(e.target.value)}
                className="px-3 py-1.5 text-xs sm:text-sm font-bold rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none"
              >
                {servers.map(s => <option key={s.id} value={s.id}>{s.display_name || s.name}</option>)}
              </select>

              {/* 期間プリセット (一体型ボタングループ) */}
              <div className="flex gap-1 bg-gray-100/80 dark:bg-dream-bg p-1 rounded-xl" role="group" aria-label={t('analytics.title')}>
                {PERIODS.map(({ label, value }) => (
                  <button
                    key={value}
                    onClick={() => { setCustomRange(null); setHours(value) }}
                    aria-pressed={!customRange && hours === value}
                    className={`px-2.5 py-1 rounded-lg text-xs font-bold transition-colors ${
                      !customRange && hours === value
                        ? 'bg-pastel-blue text-gray-700 shadow-btn'
                        : 'text-gray-500 hover:text-gray-700 dark:text-gray-400 dark:hover:text-gray-200'
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>

              {/* EN: Granularity selector (auto / raw / 5m / 1h / 1d). / JA: 集計粒度セレクター。 */}
              <select
                aria-label={t('analytics.granularity')}
                value={granularity}
                onChange={e => setGranularity(e.target.value as GranularityMode)}
                className="px-2.5 py-1.5 text-xs font-bold rounded-xl border-2 border-pastel-blue/40 bg-white dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none"
              >
                <option value="auto">{t('analytics.granularity_auto')}</option>
                <option value="raw">{t('analytics.granularity_raw')}</option>
                <option value="5m">{t('analytics.granularity_5m')}</option>
                <option value="1h">{t('analytics.granularity_1h')}</option>
                <option value="1d">{t('analytics.granularity_1d')}</option>
              </select>

              {/* 表示条件ボタン (全幅共通・動的アクティブクラス・アイコン付き) */}
              <button
                type="button"
                onClick={() => setControlsOpen(prev => !prev)}
                aria-expanded={controlsOpen}
                aria-pressed={controlsOpen}
                className={`px-3 py-1.5 rounded-xl text-xs font-bold transition-colors inline-flex items-center gap-1.5 ${
                  controlsOpen
                    ? 'bg-pastel-blue text-gray-700 dark:text-gray-800 shadow-btn'
                    : 'border border-pastel-blue/20 bg-white text-gray-500 hover:bg-pastel-blue/20 dark:border-dream-border dark:bg-dream-surface dark:text-gray-300'
                }`}
              >
                <SlidersHorizontal size={14} />
                <span>{t('analytics.controls_toggle')}</span>
                {/* 条件適用中インジケーター (カスタム期間適用中など) */}
                {(customRange || viewsOpen) && (
                  <span className="w-1.5 h-1.5 rounded-full bg-pastel-purple" />
                )}
                <ChevronDown
                  size={14}
                  className={`transition-transform duration-200 ${controlsOpen ? 'rotate-180' : ''}`}
                />
              </button>
            </div>

            {/* 右側: 補助情報 (空白スペースの有効活用、中画面以上で表示) */}
            <div className="ml-auto hidden md:flex items-center gap-2.5 text-xs text-gray-400 font-semibold flex-shrink-0">
              <span className="rounded-lg bg-pastel-blue/15 px-2 py-0.5 text-[11px] font-black text-gray-600 dark:bg-dream-surface dark:text-gray-300">
                {t(`analytics.granularity_${effectiveGranularity}`)}
              </span>
              <span className="inline-flex items-center gap-1"><YumekawaIcon name="pin" tone="pink" size={13} /><span>{timezone}</span></span>
              {lastSample && (
                <span>{t('analytics.last_sampled_at', { value: fmtTime(lastSample.sampled_at) })}</span>
              )}
              {missingCount > 0 && (
                <button
                  type="button"
                  onClick={() => setMissingOpen(true)}
                  aria-haspopup="dialog"
                  title={t('analytics.dq_measured_help')}
                  className="text-xs font-semibold text-amber-500 hover:text-amber-600 hover:underline underline-offset-2 cursor-pointer transition-colors inline-flex items-center gap-1"
                >
                  {t('analytics.error_partial_detail', { missing: missingCount, total: metrics.length })}
                  <span className="px-1.5 py-0.5 rounded-md bg-amber-100/80 dark:bg-dream-surface text-[10px] font-black">
                    {t('analytics.missing_detail_btn')}
                  </span>
                </button>
              )}
            </div>
          </div>

          {/* 表示条件・拡張操作エリア (controlsOpen 時に展開) */}
          {controlsOpen && (
            <div className="space-y-3 pt-2 border-t border-pastel-blue/20 dark:border-dream-border">
              {/* モバイル用ステータス表示 (小画面時のみ展開エリア内で表示) */}
              <div className="flex md:hidden flex-wrap items-center gap-2 text-xs text-gray-400 font-semibold">
                <span className="inline-flex items-center gap-1"><YumekawaIcon name="pin" tone="pink" size={13} /><span>{timezone}</span></span>
                {lastSample && (
                  <span>{t('analytics.last_sampled_at', { value: fmtTime(lastSample.sampled_at) })}</span>
                )}
                {missingCount > 0 && (
                  <button
                    type="button"
                    onClick={() => setMissingOpen(true)}
                    aria-haspopup="dialog"
                    title={t('analytics.dq_measured_help')}
                    className="text-xs font-semibold text-amber-500 hover:text-amber-600 hover:underline underline-offset-2 cursor-pointer transition-colors inline-flex items-center gap-1"
                  >
                    {t('analytics.error_partial_detail', { missing: missingCount, total: metrics.length })}
                    <span className="px-1.5 py-0.5 rounded-md bg-amber-100/80 dark:bg-dream-surface text-[10px] font-black">
                      {t('analytics.missing_detail_btn')}
                    </span>
                  </button>
                )}
              </div>

              {/* ツール操作行 */}
              <div className="flex flex-wrap items-center gap-2.5">
                {/* カスタム期間ボタン */}
                <button
                  type="button"
                  onClick={() => setCustomOpen(prev => !prev)}
                  aria-expanded={customOpen || !!customRange}
                  aria-pressed={!!customRange}
                  className={`px-3 py-1.5 rounded-xl text-xs font-bold transition-colors inline-flex items-center gap-1.5 ${
                    (customOpen || customRange)
                      ? 'bg-pastel-blue text-gray-700 shadow-btn'
                      : 'border border-pastel-blue/20 bg-white text-gray-500 hover:bg-pastel-blue/20 dark:border-dream-border dark:bg-dream-surface dark:text-gray-300'
                  }`}
                >
                  {t('analytics.custom_active')}
                  {customRange && (
                    <span className="px-1.5 py-0.5 rounded-md bg-white/70 dark:bg-dream-bg text-[10px] font-black text-pastel-blue">
                      {t('analytics.custom_applied_badge')}
                    </span>
                  )}
                </button>

                {/* 自動更新コントロール */}
                <AutoRefreshControl
                  intervalSec={refreshSec}
                  onChange={setRefreshSec}
                  updating={updating}
                  paused={paused}
                  lastUpdatedAt={lastUpdatedAt}
                  latestSampleAt={lastSample?.sampled_at ?? null}
                  t={t}
                  fmtTime={fmtTime}
                />

                {/* 日次/週次レポート */}
                {selectedServer && <ReportButton serverId={selectedServer} timezone={timezone} />}

                {/* EN: Saved views drawer toggle button. JA: 保存済みビュートグルボタン。 */}
                {selectedServer && (
                  <button
                    type="button"
                    onClick={() => setViewsOpen(prev => !prev)}
                    aria-expanded={viewsOpen}
                    aria-pressed={viewsOpen}
                    className={`px-3 py-1.5 rounded-xl text-xs font-bold transition-colors ${
                      viewsOpen
                        ? 'bg-pastel-purple text-gray-700 shadow-btn'
                        : 'border border-pastel-blue/20 bg-white text-gray-500 hover:bg-pastel-purple/20 dark:border-dream-border dark:bg-dream-surface dark:text-gray-300'
                    }`}
                  >
                    {t('analytics.views_toggle')}
                  </button>
                )}
              </div>

              {/* カスタム期間フォーム */}
              {(customOpen || customRange) && (
                <CustomRangeForm
                  timezone={timezone}
                  applied={customRange}
                  onApply={r => { setCustomRange(r); setCustomOpen(true) }}
                  onClear={() => { setCustomRange(null); setCustomOpen(false) }}
                  t={t}
                />
              )}

              {/* 保存済みビュー */}
              {selectedServer && viewsOpen && (
                <SavedViewsBar
                  currentConfig={() => ({
                    server_ids: selectedServer ? [selectedServer] : [],
                    hours,
                    ...(customRange ? { start: customRange.startIso, end: customRange.endIso } : {}),
                    series: Object.entries(visible).filter(([, v]) => v).map(([k]) => k),
                    timezone,
                    heatmap_field: hmField,
                    refresh_seconds: refreshSec,
                  })}
                  onApply={cfg => {
                    const sid = Array.isArray(cfg.server_ids) ? cfg.server_ids[0] : undefined
                    if (sid) setSelectedServer(String(sid))
                    if (cfg.start && cfg.end) setCustomRange({ startIso: String(cfg.start), endIso: String(cfg.end) })
                    else if (cfg.hours) { setCustomRange(null); setHours(Number(cfg.hours)) }
                    if (Array.isArray(cfg.series)) {
                      const keys = cfg.series.map(String)
                      setVisible(prev => {
                        const next: Record<string, boolean> = {}
                        Object.keys(prev).forEach(k => { next[k] = keys.includes(k) })
                        return next
                      })
                    }
                    if (cfg.heatmap_field) setHmField(String(cfg.heatmap_field) as HeatmapField)
                    if (cfg.refresh_seconds != null) setRefreshSec(Number(cfg.refresh_seconds))
                  }}
                />
              )}
            </div>
          )}
        </div>

        {/* EN: Five-tab navigation bar (Overview / Player Detail / Heatmap / Compare / Tools). / JA: 5 タブナビゲーション（概要 / プレイヤー詳細 / 時間帯分析 / サーバー比較 / 詳細ツール）。 */}
        <div
          role="tablist"
          aria-label={t('analytics.title')}
          className="flex max-w-full gap-2 overflow-x-auto rounded-2xl border border-pastel-blue/30 bg-white/60 p-1.5 shadow-sm dark:border-dream-border dark:bg-dream-surface/60 lg:w-fit"
        >
          {TAB_DEFS.map(({ key, labelKey, activeClass }) => (
            <button
              key={key}
              type="button"
              role="tab"
              aria-selected={activeTab === key}
              onClick={() => setActiveTab(key)}
              className={`px-4 py-2 rounded-xl text-xs sm:text-sm font-black whitespace-nowrap transition-all cursor-pointer ${
                activeTab === key
                  ? `${activeClass} text-gray-800 dark:text-gray-900 shadow-btn`
                  : 'text-gray-500 dark:text-gray-300 hover:text-gray-800 dark:hover:text-white'
              }`}
            >
              {t(labelKey)}
            </button>
          ))}
        </div>

        {view === 'loading' && (
          <div className="card-puffy p-6">
            <LoadingSpinner className="py-10" />
          </div>
        )}
        {view === 'forbidden' && (
          <div className="card-puffy p-6 text-center text-sm text-red-500 font-semibold">{errorMessage}</div>
        )}
        {view === 'error' && (
          <div className="card-puffy p-6 text-center text-sm text-red-500 font-semibold">{errorMessage}</div>
        )}
        {view === 'empty' && activeTab !== 'player_unique_repeat' && (
          <div className="card-puffy p-6 text-center text-sm text-gray-400">{t('analytics.error_no_data')}</div>
        )}

        {/* EN: Render only the active tab content to keep chart updates lightweight. / JA: アクティブタブのみを描画しチャート更新負荷を軽減する。 */}
        {showContent && (
          <>
            {activeTab === 'overview' && (
              <>
                {summary && <KpiCards summary={summary} t={t} fmtTime={fmtTime} fields={kpiFields} />}

                {/* EN: Multi-series telemetry chart supporting zoom, brush, and anomaly overlays. / JA: ズーム・ブラシ・異常検知オーバーレイを備えた共通時系列チャート。 */}
                <AdvancedChart
                  title={t('analytics.section_charts')}
                  data={metrics}
                  series={seriesDefs}
                  visible={visible}
                  onToggle={k => setVisible(prev => ({ ...prev, [k]: !prev[k] }))}
                  t={t}
                  formatTime={fmtEpoch}
                  notMeasuredLabel={t('analytics.not_measured')}
                  events={chartEvents}
                  eventLabel={eventLabel}
                  serverId={selectedServer}
                  rangeParams={summaryParams}
                />

                {/* EN: Advanced JVM Heap, GC, Tile Entity, and chunk telemetry panel.
                    JA: JVMヒープ・GC・Tile Entity・チャンクの高度指標パネル（未計測時は理由表示）。 */}
                <JvmWorldPanel data={metrics} caps={caps} t={t} />

                {/* EN: Player concurrency and session summary card. / JA: プレイヤー分析カード。 */}
                <PlayerAnalyticsCard data={playerAnalysis} t={t} fmtTime={fmtTime} fmtHour={fmtHour} />

                {/* EN: Cross-server telemetry summary table at the bottom of Overview. / JA: 概要タブ下部の全サーバーサマリー一覧。 */}
                {serverSummaries.length > 0 && (
                  <section className="space-y-3">
                    <h2 className="font-black text-gray-800 dark:text-white">{t('analytics.section_all_servers')}</h2>
                    <MetricsSummaryTable items={serverSummaries} t={t} fmtTime={fmtTime} onSelect={setSelectedServer} />
                  </section>
                )}
              </>
            )}

            {activeTab === 'player_unique_repeat' && (
              <PlayerUniqueRepeatPanel
                serverId={selectedServer}
                data={playerAnalysis}
                onReload={() => loadAll(true)}
                t={t}
                fmtTime={fmtTime}
                fmtHour={fmtHour}
              />
            )}

            {activeTab === 'time' && (
              <>
                {/* EN: Day-of-week by hour metric selector for heatmap display. / JA: 曜日×時間帯ヒートマップの指標選択コントロール。 */}
                <div className="flex flex-wrap gap-2" role="group" aria-label={t('analytics.heatmap_title')}>
                  {(['player_count', 'cpu_percent', 'tps', 'mspt', 'tick_lag_ms'] as HeatmapField[]).map(f => (
                    <button
                      key={f}
                      type="button"
                      aria-pressed={hmField === f}
                      onClick={() => setHmField(f)}
                      className={`px-3 py-1.5 rounded-xl text-xs font-bold ${
                        hmField === f ? 'bg-pastel-blue text-gray-700 shadow-btn' : 'border border-pastel-blue/20 bg-white text-gray-500 dark:border-dream-border dark:bg-dream-surface dark:text-gray-300'
                      }`}
                    >
                      {t(`analytics.hm_field_${f}`)}
                    </button>
                  ))}
                </div>
                <MetricsHeatmap data={heatmap} field={hmField} timezone={timezone} t={t} truncated={summary?.data_quality.truncated ?? false} />
              </>
            )}

            {activeTab === 'compare' && (
              <div className="grid grid-cols-1 items-start gap-6 xl:grid-cols-12">
                <div className="min-w-0 xl:col-span-8">
                  <ComparePanel servers={servers} rangeParams={summaryParams} t={t} formatTime={fmtEpoch} />
                </div>
                <div className="min-w-0 xl:col-span-4">
                  <BaselinePanel serverId={selectedServer} rangeParams={summaryParams} />
                </div>
              </div>
            )}

            {activeTab === 'tools' && (
              <div className="grid grid-cols-1 items-start gap-6 xl:grid-cols-2">
                <ForecastCard serverId={selectedServer} />
                <ChangeEventForm serverId={selectedServer} onCreated={() => loadAll(true)} />
                <div className="min-w-0 xl:col-span-2">
                  <ExportPanel serverId={selectedServer} rangeParams={summaryParams} timezone={timezone} />
                </div>
              </div>
            )}
          </>
        )}

        {/* EN: Client-side breakdown modal for missing metric intervals. / JA: 欠測データ内訳モーダル。 */}
        <MissingDataDetailModal
          open={missingOpen}
          onClose={() => setMissingOpen(false)}
          metrics={metrics}
          t={t}
          fmtTime={fmtTime}
        />
      </div>
    </AppLayout>
  )
}
