'use client'

/**
 * EN: Server instance overview page (/servers/[id]) displaying real-time metrics, status, MOTD, and lifecycle controls.
 * JA: リアルタイムメトリクス、稼働状態、MOTDプレビュー、およびライフサイクル制御を提供するサーバー詳細画面 (/servers/[id])。
 */

import { useCallback, useEffect, useState } from 'react'
import { useParams } from 'next/navigation'
import Link from 'next/link'
import { AnimatePresence, motion } from 'framer-motion'
import { ArrowLeft, Calendar, Check, CheckSquare, Clock, Cpu, Download, MemoryStick, MessageSquare, Network, Play, RefreshCw, RotateCcw, Square, Users, Zap } from 'lucide-react'
import toast from 'react-hot-toast'
import { YumekawaIcon } from '@/components/icons/YumekawaIcon'

import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import MotdPreview from '@/components/server/MotdPreview'
import RestoreModal from '@/components/backup/RestoreModal'
import ServerBackupQuickPanel from '@/components/server/ServerBackupQuickPanel'
import ServerMetricsPanel from '@/components/server/ServerMetricsPanel'
// EN: JVM heap and Minecraft world metrics panel component.
// JA: JVMヒープおよびMinecraftワールド高度メトリクスパネルコンポーネント。
import JvmWorldPanel from '@/components/metrics/JvmWorldPanel'
import ReportButton from '@/components/metrics/ReportButton'
import ServerQuickLinks from '@/components/server/ServerQuickLinks'
import { useI18n } from '@/contexts/I18nContext'
// EN: Authentication context for evaluating server-scoped lifecycle permissions.
// JA: サーバー単位のライフサイクル権限を判定するための認証コンテキスト。
import { useAuth } from '@/contexts/AuthContext'
import { PERM } from '@/lib/permissions'
import { useAppSettings } from '@/contexts/SettingsContext'
import api, { backupApi, metricsApi, serverApi } from '@/lib/api'
import { logger } from '@/lib/logger'
import { refreshNotificationsNow } from '@/lib/notificationStore'
import { cn, extractErrorMessage, langToBcp47, SERVER_TYPE_COLORS } from '@/lib/utils'
import { getCategoryByServerType, isProxyServerType } from '@/lib/serverTypes'
import { Backup, MinecraftServer, ServerStatusInfo } from '@/types'
// EN: Standardized server icon component displaying custom icon or edition fallback.
// JA: カスタムアイコンまたはエディション別SVGを表示するサーバーアイコン共通コンポーネント。
import ServerIcon from '@/components/server/ServerIcon'

/**
 * EN: Format ISO timestamp to localized hour:minute time label.
 * JA: ISO日時文字列をロケールに応じた時:分ラベルにフォーマットする。
 */
function toTzLabel(iso: string, tz: string, locale: string): string {
  if (!iso) return ''
  try {
    return new Intl.DateTimeFormat(locale, { timeZone: tz, hour: '2-digit', minute: '2-digit' }).format(new Date(iso))
  } catch {
    return iso.slice(11, 16)
  }
}

/**
 * EN: Parse JVM memory configuration strings (e.g. "2G", "1024M") into megabytes.
 * JA: JVMメモリ設定文字列（例: "2G", "1024M"）をMB数値に換算する。
 */
function parseJvmMemoryToMb(raw: string | number | null | undefined): number | null {
  if (raw == null) return null
  if (typeof raw === 'number') return Number.isFinite(raw) ? raw : null
  const s = String(raw).trim()
  if (!s) return null
  const m = s.match(/^(\d+(?:\.\d+)?)\s*([kKmMgGtT])?[bB]?$/)
  if (!m) return null
  const num = parseFloat(m[1])
  const unit = (m[2] || '').toLowerCase()
  switch (unit) {
    case 'k': return num / 1024
    case 'g': return num * 1024
    case 't': return num * 1024 * 1024
    case 'm':
    case '':  return unit === '' ? num / (1024 * 1024) : num // 無単位はバイトとみなす
    default:  return num
  }
}

/**
 * EN: Format megabyte values into readable value and unit object (MB or GB).
 * JA: メガバイト数値を可読性の高い値と単位（MBまたはGB）のオブジェクトに整形する。
 */
function formatMemoryValue(mb: number | null): { value: string; unit: 'MB' | 'GB' } {
  if (mb == null || !Number.isFinite(mb)) return { value: '—', unit: 'MB' }
  if (mb >= 1024) {
    const gb = mb / 1024
    // 整数 GB のときは小数を出さない ("2 GB" / "1.5 GB")。
    const value = Number.isInteger(gb) ? String(gb) : gb.toFixed(1)
    return { value, unit: 'GB' }
  }
  return { value: String(Math.round(mb)), unit: 'MB' }
}

/**
 * EN: Format ISO timestamp into full date and time string with seconds for tooltips.
 * JA: ツールチップ表示用にISO日時を年月日および時分秒を含む完全な日時にフォーマットする。
 */
function toFullDateTimeLabel(iso: string, tz: string, locale: string): string {
  if (!iso) return ''
  try {
    return new Intl.DateTimeFormat(locale, {
      timeZone: tz, year: 'numeric', month: '2-digit', day: '2-digit',
      hour: '2-digit', minute: '2-digit', second: '2-digit',
    }).format(new Date(iso))
  } catch {
    return iso
  }
}

/**
 * EN: Split last started ISO timestamp into localized date and time parts for multiline card display.
 * JA: カード表示の改行レイアウト用に最終起動日時をロケール対応の日付部と時刻部に分割する。
 */
function splitLastStartedLabel(
  iso: string,
  tz: string,
  locale: string,
  t: (key: string, params?: Record<string, string | number>) => string,
): { date: string; time: string } {
  if (!iso) return { date: '', time: '' }
  try {
    const parts = new Intl.DateTimeFormat(locale, {
      timeZone: tz,
      year: 'numeric', month: '2-digit', day: '2-digit',
      hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false,
    }).formatToParts(new Date(iso))
    const get = (type: string) => parts.find((p) => p.type === type)?.value ?? ''
    const year = get('year')
    const month = get('month')
    const day = get('day')
    const hour = get('hour')
    const minute = get('minute')
    const second = get('second')
    // 年は常に含める (要件②)。i18n テンプレートは last_started_date_full を必ず使用。
    const dateStr = t('server_detail.last_started_date_full', { year, month, day })
    // 時刻は時分秒 (要件②)。i18n キーは last_started_time_with_sec を使用する。
    const timeStr = t('server_detail.last_started_time_with_sec', { hour, minute, second })
    return { date: dateStr, time: timeStr }
  } catch {
    return { date: iso.slice(0, 10), time: iso.slice(11, 19) }
  }
}

/**
 * EN: Format uptime seconds into concise localized string with up to two largest time units.
 * JA: 連続稼働秒数を最大2単位までのローカライズされた稼働時間文字列にフォーマットする。
 */
function formatUptime(
  totalSeconds: number,
  t: (key: string, params?: Record<string, string | number>) => string,
): string {
  const units: { seconds: number; key: string }[] = [
    { seconds: 86400, key: 'server_detail.uptime_unit_day' },
    { seconds: 3600, key: 'server_detail.uptime_unit_hour' },
    { seconds: 60, key: 'server_detail.uptime_unit_minute' },
    { seconds: 1, key: 'server_detail.uptime_unit_second' },
  ]
  const parts: string[] = []
  let rest = Math.max(0, Math.floor(totalSeconds))
  for (const unit of units) {
    if (parts.length >= 2) break
    const value = Math.floor(rest / unit.seconds)
    if (value > 0 || (parts.length === 0 && unit.seconds === 1)) {
      parts.push(t('server_detail.uptime_part', { value, unit: t(unit.key) }))
      rest -= value * unit.seconds
    }
  }
  return parts.join(' ')
}

// EN: Dynamic polling intervals: fast poll during transitions and normal poll during steady state.
// JA: 動的ポーリング間隔: 状態遷移中は短周期、安定稼働中は通常周期。
const FAST_POLL_MS = 2500
const NORMAL_POLL_MS = 10000

const STATUS_COLORS: Record<string, string> = {
  running: 'text-green-500',
  stopped: 'text-gray-400',
  starting: 'text-yellow-500',
  stopping: 'text-orange-500',
  crashed: 'text-red-500',
  lost: 'text-orange-400',
}

/**
 * EN: Server detail overview page component.
 * JA: サーバー詳細概要ページコンポーネント。
 */
export default function ServerDetailPage() {
  // EN: Retrieve current language and convert to BCP-47 locale format.
  // JA: 現在の言語を取得しBCP-47ロケール形式に変換。
  const { t, lang } = useI18n()
  const locale = langToBcp47(lang)
  const { settings } = useAppSettings()
  const params = useParams()
  const serverId = params.id as string
  const tz = settings.timezone || 'Asia/Tokyo'

  const [server, setServer] = useState<MinecraftServer | null>(null)
  const [metrics, setMetrics] = useState<(import('@/types').Metric & { time: string })[]>([])
  // EN: Metrics loading, error, and permission state flags.
  // JA: メトリクスの読込中・エラー・権限状態フラグ。
  const [metricsLoading, setMetricsLoading] = useState(true)
  const [metricsErrorKey, setMetricsErrorKey] = useState<string | null>(null)
  // EN: Metrics capabilities for JVM and world telemetry.
  // JA: JVMおよびワールドテレメトリの計測能力情報。
  const [metricsCaps, setMetricsCaps] = useState<import('@/types').MetricsCapabilities | null>(null)
  const [backups, setBackups] = useState<Backup[]>([])
  const [loadingServer, setLoadingServer] = useState(true)
  const [loadingBackups, setLoadingBackups] = useState(true)
  const [eulaChecked, setEulaChecked] = useState(false)
  const [eulaAccepting, setEulaAccepting] = useState(false)
  const [creatingBackup, setCreatingBackup] = useState(false)
  const [restoreTarget, setRestoreTarget] = useState<Backup | null>(null)
  const [downloading, setDownloading] = useState(false)
  const [runningTasks, setRunningTasks] = useState<any[]>([])
  // EN: Real-time server telemetry status from /status polling.
  // JA: /status ポーリングによるリアルタイムサーバーステータス情報。
  const [liveStatus, setLiveStatus] = useState<ServerStatusInfo | null>(null)
  // EN: Local second tick for smooth continuous uptime interpolation.
  // JA: 連続稼働時間の滑らかな秒単位更新のためのローカルタイマーTick。
  const [nowTick, setNowTick] = useState(() => Date.now())
  // EN: Pending lifecycle action state for disabling buttons and showing spinners.
  // JA: 二重送信防止とスピナー表示のための実行中ライフサイクルアクション。
  const [actionLoading, setActionLoading] = useState<null | 'start' | 'stop' | 'restart' | 'force_kill'>(null)

  // EN: Evaluate server-scoped permissions early to comply with React Rules of Hooks.
  // JA: ReactのHooks規則を遵守し早期リターンより前でサーバー権限フックを呼び出す。
  const { hasServerPermission } = useAuth()

  const loadServer = useCallback(async (silent = false) => {
    try {
      const res = await serverApi.get(serverId)
      setServer(res.data)
    } catch {
      if (!silent) toast.error(t('server_detail.fetch_error'))
    } finally {
      setLoadingServer(false)
    }
  }, [serverId, t])

  // EN: Fetch last hour metrics matching dashboard duration constraints.
  // JA: ダッシュボードと同一の期間制約に従い直近1時間のメトリクスを取得。
  const loadMetrics = useCallback(async (silent = false) => {
    if (!silent) setMetricsLoading(true)
    try {
      const res = await metricsApi.get(serverId, 1)
      setMetrics(res.data.metrics.map((item: import('@/types').Metric) => ({ ...item, time: toTzLabel(item.sampled_at || item.timestamp, tz, locale) })))
      setMetricsErrorKey(null)
      // EN: Capabilities fetch runs opportunistically without blocking main view.
      // JA: 計測能力情報の取得はメイン描画をブロックせず非同期で実行。
      metricsApi.capabilities(serverId).then(r => setMetricsCaps(r.data)).catch(() => setMetricsCaps(null))
    } catch (err) {
      const status = (err as { response?: { status?: number } })?.response?.status
      setMetricsErrorKey(status === 403 ? 'forbidden' : 'error')
    } finally {
      setMetricsLoading(false)
    }
  }, [serverId, tz, locale])

  const loadBackups = useCallback(async () => {
    try {
      const res = await backupApi.list(serverId)
      setBackups(res.data.backups ?? [])
    } catch {
    } finally {
      setLoadingBackups(false)
    }
  }, [serverId])

  // EN: Fetch server real-time telemetry including CPU, memory, and uptime.
  // JA: CPU使用率、メモリ、稼働時間を含むリアルタイムテレメトリを取得。
  const loadLiveStatus = useCallback(async () => {
    try {
      const res = await serverApi.getStatus(serverId)
      // EN: Record fetch timestamp for local second-level uptime interpolation.
      // JA: 稼働時間の秒単位補間のため取得時刻を記録して保持。
      setLiveStatus({ ...res.data, fetchedAt: Date.now() })
    } catch {}
  }, [serverId])

  useEffect(() => {
    const pollTasks = async () => {
      try {
        const res = await api.get('/tasks/')
        const tasks: any[] = res.data.tasks ?? []
        setRunningTasks(tasks.filter((item) => item.server_id === serverId && item.status === 'running' && ['download', 'install'].includes(item.type)))
      } catch {}
    }
    pollTasks()
    const timer = setInterval(pollTasks, 2000)
    return () => clearInterval(timer)
  }, [serverId])

  // EN: Calculate dynamic poll interval based on lifecycle activity.
  // JA: ライフサイクル状態遷移とアクション実行状態に基づく動的ポーリング間隔の計算。
  const pollInterval = actionLoading !== null || server?.status === 'starting' || server?.status === 'stopping'
    ? FAST_POLL_MS
    : NORMAL_POLL_MS

  useEffect(() => {
    loadServer(false)
    loadMetrics()
    loadBackups()
    loadLiveStatus()
    const timer = setInterval(() => {
      loadServer(true)
      loadMetrics(true)
      // EN: Poll live telemetry in sync with server status updates.
      // JA: サーバーステータス更新に合わせてリアルタイムテレメトリをポーリング。
      loadLiveStatus()
    }, pollInterval)
    return () => clearInterval(timer)
  }, [loadBackups, loadLiveStatus, loadMetrics, loadServer, pollInterval])

  // 連続稼働時間を 1 秒単位で更新するための秒ティック。
  // /status ポーリング (10 秒間隔・サーバー負荷対策) とは独立に、
  // 取得済みの uptime_seconds をクライアント側で補間して毎秒再描画する。
  // 停止中は表示が変わらないため setState 自体をスキップする。
  useEffect(() => {
    const tick = setInterval(() => {
      if (liveStatus?.status === 'running') setNowTick(Date.now())
    }, 1000)
    return () => clearInterval(tick)
  }, [liveStatus?.status])

  const handleAcceptEula = async () => {
    if (!eulaChecked) return toast.error(t('server_detail.eula_check_error'))
    setEulaAccepting(true)
    try {
      await serverApi.acceptEula(serverId)
      toast.success(t('server_detail.eula_success'))
      loadServer(false)
    } catch (error: any) {
      toast.error(extractErrorMessage(error, t('server_detail.eula_error'), t))
    } finally {
      setEulaAccepting(false)
    }
  }

  const handleDownloadJar = async () => {
    setDownloading(true)
    try {
      await serverApi.downloadJar(serverId)
      toast.success(server?.server_type === 'bedrock' ? t('server_detail.dl_success_bedrock') : t('server_detail.dl_success_java'))
      setTimeout(() => loadServer(false), 3000)
    } catch (error: any) {
      toast.error(extractErrorMessage(error, t('server_detail.dl_error'), t))
    } finally {
      setDownloading(false)
    }
  }

  // EN: Apply immediate loading spinner and optimistic `starting`/`stopping` state transitions;
  //   on error, roll back to the prior polled status (`prevStatus`) so force-kill controls remain available.
  // JA: 実行直後にローディング状態と楽観的ステータス (`starting`/`stopping`) へ遷移し、
  //   失敗時は直前ステータス (`prevStatus`) に戻して強制終了ボタンが失われないようにする。
  const serverAction = async (fn: () => Promise<any>, message: string, kind: 'start' | 'stop' | 'restart') => {
    // EN: Optimistic target state: start -> starting, stop/restart -> stopping.
    // JA: 楽観的遷移: start -> starting、stop/restart -> stopping。
    const optimisticStatus = kind === 'start' ? 'starting' : 'stopping'
    // EN: Snapshot the current status for rollback on request failure.
    // JA: 失敗時ロールバック用に遷移前ステータスを保持する。
    const prevStatus = server?.status ?? 'stopped'
    setActionLoading(kind)
    setServer((prev) => (prev ? { ...prev, status: optimisticStatus } : null))
    try {
      await fn()
      toast.success(message)
      // 成功直後に即時 1 回再取得し、続けて短周期ポーリングへ入る。
      loadServer(false)
      loadLiveStatus()
      setTimeout(() => { loadServer(false); loadLiveStatus() }, 1500)
    } catch (error: any) {
      toast.error(extractErrorMessage(error, t('server_detail.action_error'), t))
      // EN: Restore the pre-action polled status instead of forcing `stopped`.
      // JA: 遷移前の実ステータスへ復元する。
      setServer((prev) => (prev ? { ...prev, status: prevStatus } : null))
      loadLiveStatus()
    } finally {
      setActionLoading(null)
    }
  }

  // 強制停止 (SIGKILL 相当) ハンドラ。
  //   通常の停止 (stop コマンド送信) が何らかの理由で失敗した際の救出手段。
  //   ワールド保存等を待たずにプロセスを即時 kill するため、実行前に
  //   データ損失の可能性を伝える確認ダイアログ (i18n) を挟む。
  const handleForceKill = async () => {
    if (!confirm(t('server_detail.force_kill_confirm'))) return
    // 強制終了も actionLoading で二重送信を防ぎ、スピナーを表示する
    setActionLoading('force_kill')
    try {
      await serverApi.forceKill(serverId)
      toast.success(t('server_detail.force_kill_success'))
      loadServer(false)
      setTimeout(() => loadServer(false), 1500)
      loadLiveStatus()
    } catch (error: any) {
      toast.error(extractErrorMessage(error, t('server_detail.force_kill_error'), t))
    } finally {
      setActionLoading(null)
    }
  }

  const openRestoreModal = useCallback(async (backup: Backup) => {
    try {
      const res = await backupApi.list(serverId, { checkExistence: true })
      const found = (res.data?.backups || []).find(
        (b: Backup) => (backup.id && b.id === backup.id) || b.path === backup.path,
      )
      if (found) {
        setRestoreTarget(found)
        return
      }
    } catch (err) {
      logger.warn('[server_detail] enrich existence before restore failed', err)
    }
    setRestoreTarget(backup)
  }, [serverId])

  const handleRestore = async (params: {
    path: string
    options: any
    source: any
    profile_id?: string
  }) => {
    await backupApi.restore(serverId, params.path, params.options, {
      profile_id: params.profile_id,
      source: params.source,
    })
    toast.success(t('server_detail.restore_success'))
    setRestoreTarget(null)
    window.dispatchEvent(new CustomEvent('task-started'))
    refreshNotificationsNow()
  }

  if (loadingServer) return <AppLayout requiredPermission="server.read" title=""><LoadingSpinner className="py-16" /></AppLayout>
  if (!server) return <AppLayout requiredPermission="server.read" title={t('server_detail.title')}><div className="card-puffy p-10 text-center text-gray-400">{t('server_detail.not_found')}</div></AppLayout>

  // EN: Evaluate server lifecycle permissions per server instance.
  // JA: サーバーインスタンスごとのライフサイクル操作権限を評価。
  const canStart = hasServerPermission(PERM.LIFECYCLE_START, serverId)
  const canStop = hasServerPermission(PERM.LIFECYCLE_STOP, serverId)
  const canRestart = hasServerPermission(PERM.LIFECYCLE_RESTART, serverId)
  const canForceKill = hasServerPermission(PERM.LIFECYCLE_FORCE_STOP, serverId)
  const isRunning = server.status === 'running'
  const isStopped = ['stopped', 'crashed'].includes(server.status)
  // EN: Separate starting and stopping states to control valid emergency actions.
  // JA: 起動中・停止中を独立した状態として扱い適切な救出アクションを制御。
  const isStarting = server.status === 'starting'
  const isStopping = server.status === 'stopping'
  const isBedrock = server.server_type === 'bedrock'
  const isProxy = isProxyServerType(server.server_type)

  // EN: Compute interpolated uptime seconds since last status fetch.
  // JA: ステータス取得時からの経過秒数を加算した補間稼働秒数の算出。
  const uptimeNow = (() => {
    if (!liveStatus || liveStatus.status !== 'running') return 0
    const base = liveStatus.uptime_seconds ?? 0
    const fetchedAt = liveStatus.fetchedAt ?? 0
    if (!fetchedAt) return base
    return base + Math.max(0, Math.floor((nowTick - fetchedAt) / 1000))
  })()

  // EN: Format port numbers displaying IPv4 and IPv6 where applicable.
  // JA: Java版・統合版それぞれの仕様に応じたポート番号（IPv4/IPv6）の表示フォーマット。
  const portV4 = server.port
  const portV6 = server.port_secondary ?? server.port + 1

  // EN: Split last started timestamp into date and time for multiline layout.
  // JA: 狭幅表示での見切れを防ぐため最終起動日時を日付と時刻に分割。
  const lastStartedIso = liveStatus?.last_started_at ?? server.last_started_at ?? ''
  const lastStartedSplit = splitLastStartedLabel(lastStartedIso, tz, locale, t)
  const lastStartedTooltip = lastStartedIso ? toFullDateTimeLabel(lastStartedIso, tz, locale) : ''

  // EN: High-level overview cards: CPU, memory, port, players, uptime, and last started.
  // JA: 上部概要カード群: CPU、メモリ、ポート、参加者数、稼働時間、最終起動日時。
  const infoItems: { icon: InfoIconName; label: string; value: string; subValue?: string; tooltip?: string; sameSizeSub?: boolean }[] = [
    // 1. CPU
    {
      icon: 'cpu',
      label: t('server_detail.cpu_usage'),
      value: t('server_detail.cpu_value', { value: (liveStatus?.cpu ?? 0).toFixed(1) }),
    },
    // 2. Memory
    {
      icon: 'memory',
      label: t('server_detail.memory_usage'),
      value: (() => {
        const currentMb = liveStatus ? liveStatus.memory_mb : null
        const maxMb = parseJvmMemoryToMb(server.max_memory)
        const cur = formatMemoryValue(currentMb)
        const max = formatMemoryValue(maxMb)
        return t('server_detail.memory_usage_value_v2', {
          current: t('server_detail.memory_value_with_unit', { value: cur.value, unit: cur.unit }),
          max: t('server_detail.memory_value_with_unit', { value: max.value, unit: max.unit }),
        })
      })(),
    },
    // 3. Port
    {
      icon: 'port',
      label: t('server_detail.port'),
      value: String(portV4),
      // 統合版のみ IPv4 / IPv6 の内訳を補足行として表示する。
      subValue: isBedrock
        ? t('server_detail.port_v4_v6', { v4: portV4, v6: portV6 })
        : undefined,
    },
    // 4. Players
    {
      icon: 'players',
      label: t('server_detail.players'),
      value: liveStatus && liveStatus.status === 'running' && liveStatus.online_players != null
        ? t('server_detail.players_value', { online: liveStatus.online_players, max: liveStatus.max_players ?? '—' })
        : t('server_detail.players_unknown', { max: liveStatus?.max_players ?? '—' }),
    },
    // 5. Uptime
    {
      icon: 'uptime',
      label: t('server_detail.uptime'),
      value: liveStatus && liveStatus.status === 'running'
        ? formatUptime(uptimeNow, t)
        : t('server_detail.uptime_none'),
    },
    // 6. Last Started
    {
      icon: 'calendar',
      label: t('server_detail.last_started_at'),
      value: lastStartedIso ? lastStartedSplit.date : t('server_detail.last_started_never'),
      subValue: lastStartedIso ? lastStartedSplit.time : undefined,
      tooltip: lastStartedTooltip || undefined,
      sameSizeSub: true,
    },
  ]

  // EN: Decode stored MOTD into formatted text preview for Java and Bedrock editions.
  // JA: Java版および統合版それぞれの保存形式から表示用テキストへMOTDを復元。
  const rawMotd = server.motd || ''
  const motdDecoded = decodeStoredMotd(rawMotd, isBedrock)
  const motdLabel = isBedrock
    ? t('server_detail.motd_title_bedrock')
    : t('server_detail.motd_title_java')
  const motdPlaceholder = t('server_detail.motd_empty')

  return (
    <AppLayout requiredPermission="server.read" title={server.display_name || server.name}>
      <div className="space-y-6">
        {/* EN: Back to server list navigation link.
            JA: サーバー一覧への戻りリンク。 */}
        <div>
          <Link href="/servers"
            aria-label={t('common.back_to_server_list_hint')}
            title={t('common.back_to_server_list_hint')}>
            <span className="inline-flex cursor-pointer select-none items-center gap-1.5 rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2 text-sm font-bold text-gray-600 shadow-btn transition-all duration-150 hover:-translate-y-0.5 hover:bg-pastel-blue/10 active:translate-y-0 active:shadow-sm dark:border-dream-border dark:bg-dream-surface dark:text-gray-300">
              <ArrowLeft size={15} className="text-blue-400" aria-hidden="true" />
              {t('common.back_to_server_list')}
            </span>
          </Link>
        </div>

        {/* EN: Top header card containing server title, badges, actions, and MOTD.
            JA: サーバー名、バッジ、操作ボタン、MOTDを含む上部ヘッダーカード。 */}
        <div className="card-puffy p-4 sm:p-6">
          {/* EN: Title row with server name, status badges, and action buttons. / JA: サーバー名、バッジ、アクションボタンのタイトル行。 */}
          <div className="flex flex-col justify-between gap-3 sm:gap-4 sm:flex-row sm:items-center">
            <div className="flex min-w-0 items-center gap-3 sm:gap-4">
              {/* EN: Server icon component with responsive sizing. / JA: レスポンシブ対応のサーバーアイコンコンポーネント。 */}
              <ServerIcon server={server} size={56} className="rounded-3xl hidden sm:flex" />
              <ServerIcon server={server} size={48} className="rounded-3xl sm:hidden" />
              <div className="min-w-0">
                <h2 className="truncate text-lg font-black text-gray-800 dark:text-white sm:text-xl">{server.display_name || server.name}</h2>
                <div className="mt-1 flex flex-wrap items-center gap-2">
                  <span className="rounded-full px-2 py-0.5 text-xs font-bold bg-pastel-blue/20 dark:bg-dream-bg text-gray-600 dark:text-gray-300 border border-pastel-blue/30 dark:border-dream-border">
                    {t(`server.category.${server.category || getCategoryByServerType(server.server_type)}`)}
                  </span>
                  <span className={cn('rounded-full px-2 py-0.5 text-xs font-bold', SERVER_TYPE_COLORS[server.server_type])}>
                    {t(`server.type.${server.server_type}`) || server.server_type}
                  </span>
                  <span className="text-xs text-gray-400">{isBedrock ? (server.bedrock_version ? `v${server.bedrock_version}` : t('server_detail.bedrock_latest')) : server.mc_version}</span>
                  <span className={cn('inline-flex items-center gap-1.5 text-xs font-bold', STATUS_COLORS[server.status])}><span className="inline-block w-2 h-2 rounded-full bg-current" aria-hidden="true" />{t(`server.status.${server.status}`) || server.status}</span>
                </div>
              </div>
            </div>
            <div className="flex flex-wrap gap-2 sm:justify-end">
              {/* EN: Lifecycle action buttons: start, stop, restart, and force kill.
                  JA: 起動・停止・再起動・強制停止のライフサイクル操作ボタン群。 */}
              {isStopped && canStart && (
                <ActionButton disabled={!!actionLoading || (!isProxy && !server.eula_accepted) || !server.jar_ready || runningTasks.length > 0} onClick={() => serverAction(() => serverApi.start(serverId), t('server_detail.start_success'), 'start')} tone="green">
                  {actionLoading === 'start' ? <RefreshCw size={12} className="animate-spin" /> : <Play size={12} />} {t('server.action.start')}
                </ActionButton>
              )}
              {isRunning && (canStop || canRestart || canForceKill) && <>
                {canStop && (
                  <ActionButton disabled={!!actionLoading} onClick={() => serverAction(() => serverApi.stop(serverId), t('server_detail.stop_success'), 'stop')} tone="pink">
                    {actionLoading === 'stop' ? <RefreshCw size={12} className="animate-spin" /> : <Square size={12} />} {t('server.action.stop')}
                  </ActionButton>
                )}
                {canRestart && (
                  <ActionButton disabled={!!actionLoading} onClick={() => serverAction(() => serverApi.restart(serverId), t('server_detail.restart_success'), 'restart')} tone="default">
                    {actionLoading === 'restart' ? <RefreshCw size={12} className="animate-spin" /> : <RotateCcw size={12} />} {t('server.action.restart')}
                  </ActionButton>
                )}
                {canForceKill && (
                  <ActionButton disabled={!!actionLoading} onClick={handleForceKill} tone="violet">
                    {actionLoading === 'force_kill' ? <RefreshCw size={12} className="animate-spin" /> : <Zap size={12} />} {t('server.action.force_kill')}
                  </ActionButton>
                )}
              </>}
              {isStarting && <>
                <span className="flex items-center gap-1.5 rounded-2xl bg-gray-100 px-4 py-2 text-sm font-bold text-gray-500 dark:bg-dream-surface" title={t('server_detail.starting_hint')}>
                  <RefreshCw size={14} className="animate-spin" /> {t('server_detail.processing')}
                </span>
                {canForceKill && (
                  <ActionButton disabled={actionLoading === 'force_kill'} onClick={handleForceKill} tone="violet">
                    {actionLoading === 'force_kill' ? <RefreshCw size={12} className="animate-spin" /> : <Zap size={12} />} {t('server.action.force_kill')}
                  </ActionButton>
                )}
              </>}
              {isStopping && <>
                <span className="flex items-center gap-1.5 rounded-2xl bg-gray-100 px-4 py-2 text-sm font-bold text-gray-500 dark:bg-dream-surface"><RefreshCw size={14} className="animate-spin" /> {t('server_detail.processing')}</span>
                {canForceKill && (
                  <ActionButton disabled={actionLoading === 'force_kill'} onClick={handleForceKill} tone="violet">
                    {actionLoading === 'force_kill' ? <RefreshCw size={12} className="animate-spin" /> : <Zap size={12} />} {t('server.action.force_kill')}
                  </ActionButton>
                )}
              </>}
            </div>
          </div>

          {/* EN: MOTD preview area displaying formatted message or empty placeholder.
              JA: フォーマット済みメッセージまたは未設定プレースホルダを表示するMOTDプレビュー領域。 */}
          {!isProxy && (
            <div className="mt-3 sm:mt-4">
              <div className="mb-1.5 flex items-center gap-1.5">
                <MessageSquare size={12} className="text-gray-400 dark:text-gray-500" />
                <span className="text-[11px] font-bold uppercase tracking-wider text-gray-500 dark:text-gray-400">
                  {motdLabel}
                </span>
              </div>
              <MotdPreview
                text={motdDecoded}
                placeholder={motdPlaceholder}
                variant="inline"
              />
            </div>
          )}

          {/* EN: Server information metrics grid.
              JA: サーバー基本情報メトリクスグリッド。 */}
          <div className="mt-4 sm:mt-5">
            {/* EN: Mobile horizontal scrollable cards row and desktop grid.
                JA: モバイル横スクロール行およびデスクトップグリッド表示。 */}
            <div className="sm:hidden -mx-2 overflow-x-auto px-2 pb-1 [scrollbar-width:none] [-ms-overflow-style:none] [&::-webkit-scrollbar]:hidden">
              <div className="flex snap-x snap-mandatory gap-2">
                {infoItems.map(({ icon, label, value, subValue, tooltip, sameSizeSub }) => (
                  <InfoCard
                    key={label}
                    icon={icon}
                    label={label}
                    value={value}
                    subValue={subValue}
                    tooltip={tooltip}
                    sameSizeSub={sameSizeSub}
                    compact
                    className="min-w-[152px] snap-start"
                  />
                ))}
              </div>
            </div>
            <div className="hidden gap-3 sm:grid sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-6">
              {infoItems.map(({ icon, label, value, subValue, tooltip, sameSizeSub }) => (
                <InfoCard key={label} icon={icon} label={label} value={value} subValue={subValue} tooltip={tooltip} sameSizeSub={sameSizeSub} />
              ))}
            </div>
          </div>
        </div>

        {!server.eula_accepted && !isProxy && <div className="card-puffy border-2 border-pink-200 p-6 dark:border-pink-800/40">
          <h3 className="mb-3 flex items-center gap-2 text-lg font-black text-gray-800 dark:text-white"><CheckSquare size={20} className="text-pink-400" />{t('server_detail.eula_title')}</h3>
          <p className="mb-4 text-sm text-gray-500 dark:text-gray-400"><a href="https://aka.ms/MinecraftEULA" target="_blank" rel="noopener noreferrer" className="mx-1 font-semibold text-blue-500 underline">Minecraft EULA</a></p>
          <label className="group mb-4 flex cursor-pointer items-start gap-3"><input type="checkbox" checked={eulaChecked} onChange={(e) => setEulaChecked(e.target.checked)} className="sr-only" /><div className={cn('mt-0.5 flex h-6 w-6 items-center justify-center rounded-lg border-2 shadow-btn', eulaChecked ? 'border-transparent bg-gradient-to-br from-pastel-blue to-pastel-pink' : 'border-gray-300 bg-white group-hover:border-pink-300 dark:border-dream-border dark:bg-dream-surface')}>{eulaChecked && <Check size={14} className="text-white" strokeWidth={3} />}</div><span className="text-sm font-semibold text-gray-700 dark:text-gray-200">{t('server_detail.eula_agree_label')}</span></label>
          <motion.button whileHover={{ scale: eulaChecked ? 1.03 : 1 }} whileTap={{ scale: eulaChecked ? 0.97 : 1 }} disabled={!eulaChecked || eulaAccepting} onClick={handleAcceptEula} className="btn-puffy flex items-center gap-2 px-6 py-2.5 text-sm font-black text-gray-700 disabled:cursor-not-allowed disabled:opacity-40"><CheckSquare size={16} />{eulaAccepting ? t('server_detail.eula_accepting') : t('server_detail.eula_btn')}</motion.button>
        </div>}

        {!server.jar_ready && <div className="card-puffy flex items-center gap-4 border-2 border-yellow-200 p-5 dark:border-yellow-800/40"><div className="flex-1"><p className="flex items-center gap-2 text-sm font-black text-gray-800 dark:text-white"><YumekawaIcon name="package" tone="yellow" size={18} />{isBedrock ? t('server_detail.jar_missing_bedrock') : t('server_detail.jar_missing_java')}</p><p className="mt-0.5 text-xs text-gray-500">{isBedrock ? t('server_detail.jar_desc_bedrock') : t('server_detail.jar_desc_java')}</p></div><motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }} disabled={downloading} onClick={handleDownloadJar} className="btn-puffy flex items-center gap-2 px-4 py-2 text-sm font-bold text-gray-700 disabled:opacity-50"><Download size={14} />{downloading ? t('server_detail.downloading') : t('server_detail.download_btn')}</motion.button></div>}

        {/* EN: Quick navigation links to console, files, backups, and maps.
            JA: コンソール、ファイル、バックアップ、マップへのクイックリンク。 */}
        <ServerQuickLinks serverId={serverId} t={t} dynmapUrl={server.dynmap_url} serverType={server.server_type} />
        <ServerBackupQuickPanel backups={backups} creatingBackup={creatingBackup} loadingBackups={loadingBackups} serverId={serverId} setCreatingBackup={setCreatingBackup} t={t} onRestore={openRestoreModal} />
        <ServerMetricsPanel
          metrics={metrics}
          t={t}
          loading={metricsLoading}
          errorKey={metricsErrorKey}
          actions={!metricsErrorKey ? <ReportButton serverId={serverId} timezone={tz} /> : undefined}
        />
        {/* EN: Advanced JVM heap and world telemetry panel.
            JA: JVMヒープおよびワールド高度テレメトリパネル。 */}
        {!metricsLoading && !metricsErrorKey && metrics.length > 0 && (
          <JvmWorldPanel data={metrics} caps={metricsCaps} t={t} height={180} />
        )}
      </div>
      <AnimatePresence>
        {restoreTarget && (
          <RestoreModal
            serverId={serverId}
            backup={restoreTarget}
            onRestore={handleRestore}
            onClose={() => setRestoreTarget(null)}
          />
        )}
      </AnimatePresence>
    </AppLayout>
  )
}

/**
 * EN: Decode database-stored MOTD format into human-readable text for preview.
 * JA: DB保存形式のMOTD文字列を表示用の人間可読テキストへ復元する。
 */
function decodeStoredMotd(stored: string, isBedrock: boolean): string {
  if (!stored) return ''
  if (isBedrock) {
    // Bedrock: 単一行に正規化 (改行→スペース, 前後空白除去)
    return stored.replace(/\r?\n+/g, ' ').trim()
  }
  let s = stored
  // 保存形式の § (\u00A7 リテラル) と実体 § を § へ畳む
  s = s.replace(/\\u00a7/gi, '\u00A7').replace(/§/g, '\u00A7')
  // リテラル \n を実改行へ
  s = s.replace(/\\n/g, '\n')
  // Java 1.19 以下向けの非 ASCII エスケープを実文字へ復元
  s = s.replace(/\\u([0-9a-fA-F]{4})/g, (_m, hex) =>
    String.fromCharCode(parseInt(hex, 16)),
  )
  return s
}

/**
 * EN: Styled action button for server lifecycle operations.
 * JA: サーバーライフサイクル操作用の共通アクションボタン。
 */
function ActionButton({ children, disabled, onClick, tone }: { children: React.ReactNode, disabled?: boolean, onClick: () => void, tone: 'green' | 'pink' | 'default' | 'violet' }) {
  const toneCls = {
    green: 'btn-puffy btn-puffy-green',
    pink: 'btn-puffy btn-puffy-pink',
    default: 'btn-puffy',
    violet: 'btn-puffy btn-puffy-violet',
  }
  return <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }} disabled={disabled} onClick={onClick} className={cn('flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-bold text-gray-700 disabled:cursor-not-allowed disabled:opacity-50', toneCls[tone])}>{children}</motion.button>
}

// EN: Mapping of icon components used in server telemetry cards.
// JA: サーバーテレメトリカードで使用するアイコンコンポーネントのマッピング。
const INFO_ICONS = {
  cpu: Cpu,
  memory: MemoryStick,
  port: Network,
  players: Users,
  uptime: Clock,
  calendar: Calendar,
} as const
type InfoIconName = keyof typeof INFO_ICONS

/**
 * EN: Telemetry card displaying individual server metrics with icon and label.
 * JA: アイコンとラベルを伴う個別サーバーメトリクス表示カード。
 */
function InfoCard({ icon, label, value, subValue, tooltip, sameSizeSub, compact = false, className }: { icon: InfoIconName, label: string, value: string, subValue?: string, tooltip?: string, sameSizeSub?: boolean, compact?: boolean, className?: string }) {
  const Icon = INFO_ICONS[icon]
  return (
    // EN: Flat info card with dashed border distinguishing read-only metrics from clickable action links.
    // JA: 押下可能なリンクカードと区別するため破線ボーダーとフラット面を採用した読取専用メトリクスカード。
    <div
      className={cn(
        'flex select-text items-center rounded-xl border border-dashed border-pastel-blue/50 bg-white/40 dark:border-dream-border/70 dark:bg-dream-bg/40',
        compact ? 'gap-2.5 px-3 py-2.5' : 'gap-3 px-4 py-3',
        className,
      )}
      title={tooltip}
      aria-label={tooltip || `${label}: ${value}${subValue ? ' ' + subValue : ''}`}
    >
      <div className={cn(
        'flex shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-pastel-blue/70 to-pastel-pink/70 text-gray-700 dark:text-white/90',
        compact ? 'h-9 w-9' : 'h-10 w-10',
      )}>
        <Icon size={compact ? 16 : 18} />
      </div>
      <div className="min-w-0 flex-1 text-left">
        <p className={cn('truncate font-bold text-gray-500 dark:text-gray-400', compact ? 'text-[11px]' : 'text-xs')}>{label}</p>
        <p className={cn('break-words font-black leading-tight text-gray-700 dark:text-white', compact ? 'text-sm' : 'text-base')}>{value}</p>
        {subValue && (
          sameSizeSub
            ? <p className={cn('break-words font-black leading-tight text-gray-700 dark:text-white', compact ? 'text-sm' : 'text-base')}>{subValue}</p>
            : <p className={cn('mt-0.5 break-words font-semibold leading-tight text-gray-500 dark:text-gray-400', compact ? 'text-[11px]' : 'text-xs')}>{subValue}</p>
        )}
      </div>
    </div>
  )
}
