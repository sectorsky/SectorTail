'use client'
import { useCallback, useEffect, useState } from 'react'
import { useParams } from 'next/navigation'
import Link from 'next/link'
import { motion } from 'framer-motion'
import { ArrowLeft, Calendar, CheckSquare, Clock, Cpu, Download, MemoryStick, MessageSquare, Network, Play, RefreshCw, RotateCcw, Square, Users, Zap } from 'lucide-react'
import toast from 'react-hot-toast'

import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import MotdPreview from '@/components/server/MotdPreview'
import ServerBackupQuickPanel from '@/components/server/ServerBackupQuickPanel'
import ServerMetricsPanel from '@/components/server/ServerMetricsPanel'
// [第7回追加: 監査 F-14/F-16] JVM / ワールド高度指標パネル
import JvmWorldPanel from '@/components/metrics/JvmWorldPanel'
import ServerQuickLinks from '@/components/server/ServerQuickLinks'
import { useI18n } from '@/contexts/I18nContext'
// [今回追加] サーバーライフサイクル権限に基づくボタン表示制御。
import { useAuth } from '@/contexts/AuthContext'
import { PERM } from '@/lib/permissions'
import { useAppSettings } from '@/contexts/SettingsContext'
import api, { backupApi, metricsApi, serverApi } from '@/lib/api'
import { cn, extractErrorMessage, langToBcp47, SERVER_TYPE_COLORS } from '@/lib/utils'
import { getCategoryByServerType } from '@/lib/serverTypes'
import { Backup, MinecraftServer, ServerStatusInfo } from '@/types'
// [改修①-アイコン] アイコン描画を ServerIcon コンポーネントに集約。
// server-icon.png があればそれを、無ければエディション別 SVG を表示する。
// (一覧画面 ServerCard と同一の見た目に統一する)
import ServerIcon from '@/components/server/ServerIcon'

// [改修 i18n] ハードコードされていた 'ja-JP' ロケールを廃止し、
// 現在の UI 言語 (lang) から日付フォーマット用ロケールを導出する。
function toTzLabel(iso: string, tz: string, locale: string): string {
  if (!iso) return ''
  try {
    return new Intl.DateTimeFormat(locale, { timeZone: tz, hour: '2-digit', minute: '2-digit' }).format(new Date(iso))
  } catch {
    return iso.slice(11, 16)
  }
}

// [改修①] メモリ表記ユーティリティ。
//   バックエンドは `max_memory` を "2G" / "1024M" のような JVM 由来の文字列で保持し、
//   `memory_mb` は数値 (MB) で返す。これまでは両方を MB として並記していたが、
//   実際には設定側 (max_memory) の単位が G / M / K で来る場合があり、
//   例えば「1500MB / 2G」のように「単位が食い違って見える」状態になっていた。
//   本ユーティリティは、現在使用量 (MB) と最大設定値 (JVM 文字列) を、
//   それぞれ独立に「値 + 単位」に整形し、UI では両方にきちんと単位を付与できるようにする。
//   なお値のバイト計算そのものは行わず、あくまで表示単位を統一するための整形処理である。
//
// - parseJvmMemoryToMb: "2G" / "512M" / "1024K" / "1073741824" などを MB に換算。
// - formatMemoryValue: MB 数値を、閾値に応じて MB / GB のどちらか読みやすい単位に整形。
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

// [改修①] 表示単位付き整形。
//   1024 MB 以上のときは GB 表示 (小数第1位まで) に切り替えて桁数を抑える。
//   結果は必ず「値」と「単位」の 2 パーツを返すので、UI 側では i18n テンプレート
//   (server_detail.memory_value_with_unit) から出力単位を明示できる。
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

// [今回追加] 最終起動日時 (⑦) のフル日時フォーマット用。
// toTzLabel と同じ思想で、UI 言語と設定タイムゾーンからフォーマットする。
// tooltip 表示用のフル日時 (年月日 時分秒) を返す。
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

// [改修②] 最終起動日時を「日付」と「時刻」の 2 パーツに分割して返す。
//
// 要件変更点:
//   - 「年」を必ず含める (旧: 現在年と同じ場合は省略 → 新: 常に YYYY 表示)。
//   - 時刻は「時:分:秒」まで表示する (旧: 時:分)。
//   - 日付側と時刻側のフォントサイズを同一で表示するため、行分割自体は維持する
//     (縦長スマホでは 1 行に収まらない場合も自然に折り返せるようにする)。
//   - i18n キー (server_detail.last_started_date_full, last_started_time_with_sec) から
//     フォーマットするため、日本語/英語どちらのロケールでも文言はハードコードしない。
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

// [今回追加] 連続稼働時間 (⑥) のフォーマット用。最大2単位まで表示 (例: "1d 2h" / "3m 40s")。
// 単位は i18n キー (server_detail.uptime_unit_*) から取得し、ハードコードしない。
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

// [TSK-02] 動的ポーリング間隔。
//   遷移期間 (starting/stopping) やアクション直後は短周期 (2.5 秒)、
//   安定時は従来の 10 秒。Termux 上のモバイルブラウザ等でも負荷を考慮し
//   短周期は 2〜3 秒程度に抑える。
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

export default function ServerDetailPage() {
  // [改修 i18n] lang も取り出し、日付フォーマット等のロケール依存処理に使う。
  const { t, lang } = useI18n()
  // 'ja_JP' / 'en_US' 形式を BCP47 ('ja-JP' / 'en-US') に変換する。
  // [今回修正] 3 セグメントコード対応のため共通ユーティリティで変換
  const locale = langToBcp47(lang)
  const { settings } = useAppSettings()
  const params = useParams()
  const serverId = params.id as string
  const tz = settings.timezone || 'Asia/Tokyo'

  const [server, setServer] = useState<MinecraftServer | null>(null)
  const [metrics, setMetrics] = useState<(import('@/types').Metric & { time: string })[]>([])
  // [今回追加: 改修10] メトリクスの読込中/エラー/権限不足を区別する状態
  const [metricsLoading, setMetricsLoading] = useState(true)
  const [metricsErrorKey, setMetricsErrorKey] = useState<string | null>(null)
  // [第7回追加: F-14/F-16] 連携能力情報 (JVM/ワールド高度指標の未計測理由表示用)
  const [metricsCaps, setMetricsCaps] = useState<import('@/types').MetricsCapabilities | null>(null)
  const [backups, setBackups] = useState<Backup[]>([])
  const [loadingServer, setLoadingServer] = useState(true)
  const [loadingBackups, setLoadingBackups] = useState(true)
  const [eulaChecked, setEulaChecked] = useState(false)
  const [eulaAccepting, setEulaAccepting] = useState(false)
  const [creatingBackup, setCreatingBackup] = useState(false)
  const [downloading, setDownloading] = useState(false)
  const [runningTasks, setRunningTasks] = useState<any[]>([])
  // [今回追加] サーバー単位のリアルタイム状態 (④⑤⑥⑦)。
  // 最終起動日時の初期値はサーバー情報 (DB 永続値) から引き継ぎ、
  // その後は /status ポーリングで上書きされる。
  const [liveStatus, setLiveStatus] = useState<ServerStatusInfo | null>(null)
  // [改修①] 秒ティック用の現在時刻 (ms)。連続稼働時間の 1 秒更新に使う。
  const [nowTick, setNowTick] = useState(() => Date.now())
  // [TSK-01] ライフサイクル操作 (起動/停止/再起動/強制終了) の実行中状態。
  //   押下直後にセットしてボタン無効化・スピナー表示を行い、
  //   二重送信と「起動ボタンが押せるように見える」問題を防ぐ
  //   (コンソール画面と同等の体感に統一)。
  const [actionLoading, setActionLoading] = useState<null | 'start' | 'stop' | 'restart' | 'force_kill'>(null)

  // [改修⑦] Hooks 順序違反 (Console Error: change in the order of Hooks) の修正。
  //   旧実装では useAuth() を早期 return (loadingServer / !server) の「後」で
  //   呼んでいたため、初回レンダー (ローディング中) と再レンダー (取得完了後) で
  //   Hook の呼び出し順・個数が変わり React がエラーを検出していた。
  //   Rules of Hooks に従い、コンポーネント最上部 (全ての早期 return より前)
  //   で必ず同じ順序で呼び出す位置へ移動する。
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

  // [今回改修: 改修8, 9, 10] 期間は「直近1時間」で分析画面と同一の API 期間制約に従い、
  // 空 catch を廃止して 403 (権限不足) / その他エラーを区別表示する。
  const loadMetrics = useCallback(async (silent = false) => {
    if (!silent) setMetricsLoading(true)
    try {
      const res = await metricsApi.get(serverId, 1)
      setMetrics(res.data.metrics.map((item: import('@/types').Metric) => ({ ...item, time: toTzLabel(item.sampled_at || item.timestamp, tz, locale) })))
      setMetricsErrorKey(null)
      // [第7回追加] capabilities は失敗しても本体表示を妨げない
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

  // [今回追加] サーバー単位のリアルタイム状態取得。
  // GET /servers/{id}/status が CPU 使用率 / 現在のメモリ使用量 / 連続稼働時間 /
  // 最終起動日時 (DB 永続値) をまとめて返す。取得失敗時は静かにスキップする。
  const loadLiveStatus = useCallback(async () => {
    try {
      const res = await serverApi.getStatus(serverId)
      // [改修①] 取得時刻を添えて保存し、稼働時間の秒単位補間に使う。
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

  // [TSK-02] 動的ポーリング間隔の算出。
  //   遷移期間 (starting/stopping) またはアクション実行直後は FAST_POLL_MS、
  //   安定時は NORMAL_POLL_MS。間隔値を依存配列に含め、
  //   変化時に clearInterval → 再セットで interval を張り替える。
  //   これによりクラッシュ (crashed への遷移) の検知が最大 10 秒 → 2.5 秒に短縮される。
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
      // [今回追加] 現在メモリ / CPU / 稼働時間をリアルタイム更新するため、
      // サーバー情報のポーリングと同じ間隔で /status も取得する。
      loadLiveStatus()
    }, pollInterval)
    return () => clearInterval(timer)
  }, [loadBackups, loadLiveStatus, loadMetrics, loadServer, pollInterval])

  // [改修①] 連続稼働時間を 1 秒単位で更新するための秒ティック。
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

  // [TSK-01] 押下即ローディング + 楽観的ステータス遷移を導入。
  //   従来は API 応答〜 loadServer 完了まで server.status が DB 値 (stopped 等) の
  //   まま変化せず、起動ボタンが活性のまま見える問題があった。
  //   実行前に actionLoading をセットし、status を starting / stopping へ楽観更新
  //   することで、コンソール画面と同じ体感 (スピナー + ボタン無効化) に統一する。
  //   [TSK-01 改修] エラー時のロールバックは 'stopped' 固定を廃止し、
  //   fn 実行前に保持した直前ポーリング結果 (実ステータス) へ復元する。
  //   starting / stopping のまま残り得る場合でも強制終了ボタンが消えないようにするため。
  const serverAction = async (fn: () => Promise<any>, message: string, kind: 'start' | 'stop' | 'restart') => {
    // 楽観的遷移: start → starting、stop / restart → stopping
    const optimisticStatus = kind === 'start' ? 'starting' : 'stopping'
    // [TSK-01] ロールバック用に遷移前の実ステータス (直近ポーリング値) を保持
    const prevStatus = server?.status ?? 'stopped'
    setActionLoading(kind)
    setServer((prev) => (prev ? { ...prev, status: optimisticStatus } : null))
    try {
      await fn()
      toast.success(message)
      // [TSK-02] 成功直後に即時 1 回再取得し、続けて短周期ポーリングへ入る。
      loadServer(false)
      loadLiveStatus()
      setTimeout(() => { loadServer(false); loadLiveStatus() }, 1500)
    } catch (error: any) {
      toast.error(extractErrorMessage(error, t('server_detail.action_error'), t))
      // [TSK-01] 'stopped' 固定ロールバックを廃止し、遷移前の実ステータスへ復元する。
      //   (実態が starting/stopping のままの場合に強制終了ボタンが消えるのを防ぐ)
      setServer((prev) => (prev ? { ...prev, status: prevStatus } : null))
      loadLiveStatus()
    } finally {
      setActionLoading(null)
    }
  }

  // [改修⑥] 強制停止 (SIGKILL 相当) ハンドラ。
  //   通常の停止 (stop コマンド送信) が何らかの理由で失敗した際の救出手段。
  //   ワールド保存等を待たずにプロセスを即時 kill するため、実行前に
  //   データ損失の可能性を伝える確認ダイアログ (i18n) を挟む。
  const handleForceKill = async () => {
    if (!confirm(t('server_detail.force_kill_confirm'))) return
    // [TSK-01] 強制終了も actionLoading で二重送信を防ぎ、スピナーを表示する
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

  const restoreBackup = async (path: string) => {
    if (!confirm(t('server_detail.restore_confirm'))) return
    try {
      window.dispatchEvent(new CustomEvent('task-started'))
      await backupApi.restore(serverId, path)
      toast.success(t('server_detail.restore_success'))
    } catch (error: any) {
      toast.error(extractErrorMessage(error, t('server_detail.restore_error'), t))
    }
  }

  if (loadingServer) return <AppLayout requiredPermission="server.read" title=""><LoadingSpinner className="py-16" /></AppLayout>
  if (!server) return <AppLayout requiredPermission="server.read" title={t('server_detail.title')}><div className="card-puffy p-10 text-center text-gray-400">{t('server_detail.not_found')}</div></AppLayout>

  // [今回追加] 起動/停止/再起動ボタンは各ライフサイクル権限保持時のみ表示する。
  //   権限が無い場合はボタン自体を描画しない (無効化ではなく非表示)。
  //   最終的な強制はバックエンドの require_server_permission が行う。
  // [改修⑦] useAuth() 自体は早期 return より前で呼び出し済み (Hooks 順序違反の修正)。
  // [改修①] サーバー依存権限は対象サーバー単位で評価し、個別 deny をロールより優先。
  const canStart = hasServerPermission(PERM.LIFECYCLE_START, serverId)
  const canStop = hasServerPermission(PERM.LIFECYCLE_STOP, serverId)
  const canRestart = hasServerPermission(PERM.LIFECYCLE_RESTART, serverId)
  // [改修⑥] 強制停止権限 (server.lifecycle.force_stop)。
  //   停止/再起動ボタンの横に「強制停止」を出すかの判定に使う (ロール紐付け)。
  const canForceKill = hasServerPermission(PERM.LIFECYCLE_FORCE_STOP, serverId)
  const isRunning = server.status === 'running'
  const isStopped = ['stopped', 'crashed'].includes(server.status)
  // [TSK-03] starting (起動処理中) と stopping (停止処理中) を独立状態として扱い、
  //   starting 中は「強制終了のみ」操作可能とする (停止/再起動は running のみ)。
  const isStarting = server.status === 'starting'
  const isStopping = server.status === 'stopping'
  const isBedrock = server.server_type === 'bedrock'

  // [改修①] 現在表示すべき連続稼働秒数。
  // /status 応答の uptime_seconds を、取得時刻 (fetchedAt) からの経過秒で補間し、
  // 秒ティック (nowTick) による再描画で 1 秒単位の表示更新を実現する。
  const uptimeNow = (() => {
    if (!liveStatus || liveStatus.status !== 'running') return 0
    const base = liveStatus.uptime_seconds ?? 0
    const fetchedAt = liveStatus.fetchedAt ?? 0
    if (!fetchedAt) return base
    return base + Math.max(0, Math.floor((nowTick - fetchedAt) / 1000))
  })()

  // [今回改修①] ポート表示。
  //   Java 版: server-port (IPv4) のみを表示する。
  //   統合版 (Bedrock): server-port (IPv4) と server-portv6 (IPv6) の両方を、
  //   どちらが v4 / v6 か分かるようにラベル付きで表示する。
  //   server-portv6 が未設定 (null) の場合は従来挙動 (server-port + 1) を表示する。
  const portV4 = server.port
  const portV6 = server.port_secondary ?? server.port + 1

  // [改修②] 最終起動日時は、日付と時刻を 2 段に分けて表示する。
  //   これにより縦長スマホ (幅の狭い列レイアウト) でも 1 行あたりの文字数が
  //   カード幅を超えず、見切れなくなる。
  //   ホバー時にはフル日時 (年月日+秒) を title 属性 (tooltip) で確認できる。
  const lastStartedIso = liveStatus?.last_started_at ?? server.last_started_at ?? ''
  const lastStartedSplit = splitLastStartedLabel(lastStartedIso, tz, locale, t)
  const lastStartedTooltip = lastStartedIso ? toFullDateTimeLabel(lastStartedIso, tz, locale) : ''

  // [改修③⑤⑥] 上部情報パネルの並び順を
  // 「CPU 使用率 → メモリ使用量 → ポート → プレイヤー数 → 連続稼働時間 → 最終起動日時」
  // に変更した。旧「Java」項目は削除し、同じ位置 (4 番目) に
  // 「現在の参加人数 / 最大人数」のプレイヤー数を新設している。
  const infoItems: { icon: InfoIconName; label: string; value: string; subValue?: string; tooltip?: string; sameSizeSub?: boolean }[] = [
    // 1. CPU 使用率 (psutil 由来、サーバープロセス単位のリアルタイム値)。
    {
      icon: 'cpu',
      label: t('server_detail.cpu_usage'),
      value: t('server_detail.cpu_value', { value: (liveStatus?.cpu ?? 0).toFixed(1) }),
    },
    // 2. [改修①] メモリ使用量。
    //    旧実装は「{current} / {max} MB」を単一テンプレートで組み立てていたが、
    //    バックエンド上、現在使用量 (memory_mb) は必ず MB 数値、最大値 (max_memory)
    //    は JVM 由来の文字列 ("2G" / "512M" / "1024K" 等) で保持されており、
    //    値の単位が食い違ったまま MB を末尾に 1 度だけ付けると、
    //    「1500 MB / 2 MB」のようにユーザーが誤解する表示になり得た。
    //    そこで現在値・最大値を parseJvmMemoryToMb で MB 換算し、
    //    それぞれ formatMemoryValue で MB / GB を独立判定 → i18n テンプレート
    //    (memory_value_with_unit) で「値+単位」を各パーツに付ける方針に変更する。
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
    // 3. [改修③] ポート番号 (バックエンド側で server.properties と双方向同期済み)。
    //    旧実装は ":{portV4}" のようにポート番号の左に ":" を付けていたが、
    //    ラベル (「ポート」/「Port」) の直下に単独で表示される値であり、
    //    「host:port」のようなホストとの連結表記ではないため、
    //    先頭コロンは意味を持たず、むしろノイズになっていた。
    //    そのため純粋な番号 (portV4) のみを value に格納する。
    //    Bedrock 版で IPv4 / IPv6 を並記する subValue はそのまま残す。
    {
      icon: 'port',
      label: t('server_detail.port'),
      value: String(portV4),
      // 統合版のみ IPv4 / IPv6 の内訳を補足行として表示する。
      subValue: isBedrock
        ? t('server_detail.port_v4_v6', { v4: portV4, v6: portV6 })
        : undefined,
    },
    // 4. [改修⑥] プレイヤー数。削除した Java 項目と同じ位置に表示する。
    //    現在人数: 稼働中はバックエンドが list コマンドのログ解析で取得した人数、
    //    停止中・取得失敗時は "—"。最大人数: server.properties の max-players。
    {
      icon: 'players',
      label: t('server_detail.players'),
      value: liveStatus && liveStatus.status === 'running' && liveStatus.online_players != null
        ? t('server_detail.players_value', { online: liveStatus.online_players, max: liveStatus.max_players ?? '—' })
        : t('server_detail.players_unknown', { max: liveStatus?.max_players ?? '—' }),
    },
    // 5. [改修①] 連続稼働時間。秒ティックで補間された uptimeNow を使い、
    //    表示が 1 秒単位で更新される。停止中は "—"。
    {
      icon: 'uptime',
      label: t('server_detail.uptime'),
      value: liveStatus && liveStatus.status === 'running'
        ? formatUptime(uptimeNow, t)
        : t('server_detail.uptime_none'),
    },
    // 6. [改修②] 最終起動日時。
    //    要件:
    //      - ラベルは「最終起動日時 (Last Started)」とする (「最終起動」への短縮を戻す)。
    //      - 年 (YYYY) を必ず含め、時刻は「時:分:秒」まで表示する。
    //      - 日付側と時刻側のフォントサイズを揃える (subValue の縮小表示を廃止)。
    //      - 縦長スマホでも見切れないよう、日付と時刻は 2 段に分けて格納する。
    //    実装:
    //      - splitLastStartedLabel は「年月日 (必ず年入り)」と「時分秒」を返すよう変更済み。
    //      - InfoCard 側は sameSizeSub フラグにより subValue を value と同じサイズで描画。
    //      - ラベルの i18n キーも last_started_at (「最終起動日時」/「Last Started」) に戻す。
    //    未起動時は日付欄に "—" 相当 (last_started_never)、時刻欄は空。
    {
      icon: 'calendar',
      label: t('server_detail.last_started_at'),
      value: lastStartedIso ? lastStartedSplit.date : t('server_detail.last_started_never'),
      subValue: lastStartedIso ? lastStartedSplit.time : undefined,
      tooltip: lastStartedTooltip || undefined,
      sameSizeSub: true,
    },
  ]

  // [今回改修①] MOTD 表示ロジック。
  //   Java 版        : server.motd (§ 記法 + \\n 改行) を人間可読形式へ復元して
  //                    リッチプレビュー (色・装飾・改行反映) で表示する。
  //   Bedrock 版     : server-name は単一行の素テキストなので、そのまま表示する。
  //                    (改行や色装飾は非対応)
  //   ラベルもサーバー種別で切り替える (motd_title_java / motd_title_bedrock)。
  //   値が空文字の場合はプレースホルダ (motd_empty) を薄字で表示する。
  const rawMotd = server.motd || ''
  const motdDecoded = decodeStoredMotd(rawMotd, isBedrock)
  const motdLabel = isBedrock
    ? t('server_detail.motd_title_bedrock')
    : t('server_detail.motd_title_java')
  const motdPlaceholder = t('server_detail.motd_empty')

  return (
    <AppLayout requiredPermission="server.read" title={server.display_name || server.name}>
      <div className="space-y-6">
        {/* [改修②] サーバー一覧に戻るボタン。
            サーバー詳細画面には他ページ (コンソール等) からの戻り導線
            (BackButton → /servers/[id]) しかなく、別サーバーを操作したい場合に
            サイドバー経由でサーバー管理ページへ戻る必要があった。
            そのため画面最上位 (タイトルカードの直上) に /servers への導線を追加する。
            文言は i18n キー common.back_to_server_list を使用 (ja/en 対応)。
            デザインは既存の BackButton と同一スタイルに揃える。
            [今回改修 i18n] aria-label / title に補助説明文を追加。
              文言は新規 i18n キー common.back_to_server_list_hint を使用し、
              ja/en 両言語に対応する (スクリーンリーダー対応)。 */}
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

        {/* [今回改修②] サーバー詳細画面の上部ヘッダーカード。
            改修点:
              - 従来はアイコン+サーバー名を左、アクションボタン群を右に並べた
                単段レイアウトだったが、①の MOTD 表示エリアを新たに挟むため
                全体を「タイトル行」+「MOTD 行」+「情報グリッド」の
                3 セクション構造に整理する。
              - タイトル行は
                  [アイコン][サーバー名 + バッジ]  ─  [アクションボタン群]
                の左右 2 カラムを維持しつつ、狭幅では縦積みに切り替える。
              - MOTD 行はタイトル行の直下、情報グリッドの上に配置する。
                MOTD が未設定でもエリア自体は残し「(MOTD 未設定)」プレースホルダを表示する。
              - 全体のマージンを整え、情報グリッドとタイトル行の視覚的な距離を確保する。 */}
        <div className="card-puffy p-4 sm:p-6">
          {/* ── タイトル行 (サーバー名 / バッジ / アクション) ── */}
          <div className="flex flex-col justify-between gap-3 sm:gap-4 sm:flex-row sm:items-center">
            <div className="flex min-w-0 items-center gap-3 sm:gap-4">
              {/* [改修①-アイコン] 詳細画面のアイコンを、一覧画面と同じ
                  ServerIcon コンポーネントに統一する。
                  旧実装は絵文字 (🪨/📄/⚙️/🧵/🌿) で、一覧画面の SVG アイコンと
                  見た目が揃っていなかった。
                  server-icon.png が存在すればそれを、無い場合はエディション別 SVG を表示。
                  サイズは一覧 (56px) と同じく、モバイル 48px / デスクトップ 56px。 */}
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
                  <span className={cn('text-xs font-bold', STATUS_COLORS[server.status])}>● {t(`server.status.${server.status}`) || server.status}</span>
                </div>
              </div>
            </div>
            <div className="flex flex-wrap gap-2 sm:justify-end">
              {/* [改修⑥] 起動/停止/再起動ボタンのデザインをサーバーコンソール画面
                  (btn-puffy 系のパステルグラデ) に統一。アイコンサイズも 12 に揃える。 */}
              {/* [TSK-01] 起動ボタン。actionLoading 中は無効化しスピナー表示。
                  押下直後に status が 'starting' へ楽観遷移するため、
                  停止/再起動/強制終了が出るまで起動が再度押せない。 */}
              {isStopped && canStart && (
                <ActionButton disabled={!!actionLoading || !server.eula_accepted || !server.jar_ready || runningTasks.length > 0} onClick={() => serverAction(() => serverApi.start(serverId), t('server_detail.start_success'), 'start')} tone="green">
                  {actionLoading === 'start' ? <RefreshCw size={12} className="animate-spin" /> : <Play size={12} />} {t('server.action.start')}
                </ActionButton>
              )}
              {/* [TSK-03] running (稼働中): 停止・再起動・強制終了。 */}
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
                {/* [改修⑥] 強制停止ボタン。
                    停止失敗時 (stopping で固まった場合を含む) の救出手段として、
                    停止/再起動ボタンの横に配置する。
                    権限 server.lifecycle.force_stop 保持時のみ表示 (ロールに紐付け)。
                    最終的な強制はバックエンドの require_server_permission が行う。 */}
                {canForceKill && (
                  <ActionButton disabled={!!actionLoading} onClick={handleForceKill} tone="violet">
                    {actionLoading === 'force_kill' ? <RefreshCw size={12} className="animate-spin" /> : <Zap size={12} />} {t('server.action.force_kill')}
                  </ActionButton>
                )}
              </>}
              {/* [TSK-03] starting (起動処理中): 停止・再起動は非表示。
                  [TSK-02 改修] 遷移中表示はコンソール画面のデザインに統一し、
                  「処理中 (server_detail.processing)」+ RefreshCw スピナー (グレー系) とする。
                  [TSK-01 改修] 強制終了ボタンは強制終了自身の実行中のみ無効化し、
                  起動/停止アクション中 (actionLoading) でも押下可能とする
                  (救出手段を常に押せるようにする既存設計意図の徹底)。 */}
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
              {/* [TSK-03] stopping (停止処理中): 「停止処理中」表示 + 強制終了。 */}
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

          {/* [今回改修①] MOTD 表示エリア。
              サーバー名行の直下に配置し、Minecraft サーバーリスト風の見た目で MOTD を表示する。
              - Java 版         : server.motd を § 記法パーサ (MotdPreview) に流し込み、
                                  色・装飾・改行 (最大 2 行) を反映する。
                                  DB には保存形式 (§→\u00A7 / \\n / \\uXXXX) で入るため、
                                  decodeStoredMotd() で人間可読形式へ復元してから渡す。
              - Bedrock 版      : server-name は色・装飾を持たない単一行文字列なので、
                                  そのままの文字列を MotdPreview に渡すだけで
                                  素のテキストとして描画される (§ 記法未使用でも問題なし)。
              - 空 (未設定) の場合はプレースホルダ (motd_empty) を薄字で表示する。
              - ラベル (motd_title_java / motd_title_bedrock) はハードコードせず
                i18n キーから取得する (ja/en 対応)。
              - MessageSquare アイコンで「これはメッセージ表示エリア」であることを示す。
              - モバイルでもヘッダー全体が肥大化しないよう、MotdPreview の variant='inline'
                を使い、フラットな半透明背景で余白を抑える。 */}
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

          {/* [今回改修③] 情報グリッド。
              旧: grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 (デスクトップで 6 列 → 1 列が狭い)
                 → 文字が小さくなり、余白が多いのに情報が見切れやすかった。
              新: モバイル 1 列 / タブレット 2 列 / ラップトップ 3 列 / デスクトップ 6 列。
                 デスクトップの 6 列表示は維持しつつ、中間解像度 (sm/md) の
                 列数を減らすことで、1 カード当たりの横幅を広げて文字サイズを確保する。
              ギャップ (gap-3) は据え置き。カード内の余白は InfoCard 側で調整。 */}
          <div className="mt-4 sm:mt-5">
            {/* [今回改修] モバイルでは 6 枚を縦積みにせず、横スクロールのコンパクトカード列へ変更。
                これによりコンソール等の主要ボタンが初期表示で近くなり、
                詳細情報も 1 スワイプで確認できる。sm 以上では従来どおりグリッド表示。 */}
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

        {!server.eula_accepted && <div className="card-puffy border-2 border-pink-200 p-6 dark:border-pink-800/40">
          <h3 className="mb-3 flex items-center gap-2 text-lg font-black text-gray-800 dark:text-white"><CheckSquare size={20} className="text-pink-400" />{t('server_detail.eula_title')}</h3>
          <p className="mb-4 text-sm text-gray-500 dark:text-gray-400"><a href="https://aka.ms/MinecraftEULA" target="_blank" rel="noopener noreferrer" className="mx-1 font-semibold text-blue-500 underline">Minecraft EULA</a></p>
          <label className="group mb-4 flex cursor-pointer items-start gap-3"><input type="checkbox" checked={eulaChecked} onChange={(e) => setEulaChecked(e.target.checked)} className="sr-only" /><div className={cn('mt-0.5 flex h-6 w-6 items-center justify-center rounded-lg border-2 shadow-btn', eulaChecked ? 'border-transparent bg-gradient-to-br from-pastel-blue to-pastel-pink' : 'border-gray-300 bg-white group-hover:border-pink-300 dark:border-dream-border dark:bg-dream-surface')}>{eulaChecked && <span className="text-sm font-black text-white">✓</span>}</div><span className="text-sm font-semibold text-gray-700 dark:text-gray-200">{t('server_detail.eula_agree_label')}</span></label>
          <motion.button whileHover={{ scale: eulaChecked ? 1.03 : 1 }} whileTap={{ scale: eulaChecked ? 0.97 : 1 }} disabled={!eulaChecked || eulaAccepting} onClick={handleAcceptEula} className="btn-puffy flex items-center gap-2 px-6 py-2.5 text-sm font-black text-gray-700 disabled:cursor-not-allowed disabled:opacity-40"><CheckSquare size={16} />{eulaAccepting ? t('server_detail.eula_accepting') : t('server_detail.eula_btn')}</motion.button>
        </div>}

        {!server.jar_ready && <div className="card-puffy flex items-center gap-4 border-2 border-yellow-200 p-5 dark:border-yellow-800/40"><div className="flex-1"><p className="text-sm font-black text-gray-800 dark:text-white">{isBedrock ? t('server_detail.jar_missing_bedrock') : t('server_detail.jar_missing_java')}</p><p className="mt-0.5 text-xs text-gray-500">{isBedrock ? t('server_detail.jar_desc_bedrock') : t('server_detail.jar_desc_java')}</p></div><motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }} disabled={downloading} onClick={handleDownloadJar} className="btn-puffy flex items-center gap-2 px-4 py-2 text-sm font-bold text-gray-700 disabled:opacity-50"><Download size={14} />{downloading ? t('server_detail.downloading') : t('server_detail.download_btn')}</motion.button></div>}

        {/* [今回改修] dynmap_url を渡し、設定済みの場合はクイックリンクに
            「マップ (Dynmap/BlueMap)」が追加表示される (別タブで開く)。 */}
        <ServerQuickLinks serverId={serverId} t={t} dynmapUrl={server.dynmap_url} />
        <ServerBackupQuickPanel backups={backups} creatingBackup={creatingBackup} loadingBackups={loadingBackups} serverId={serverId} setCreatingBackup={setCreatingBackup} t={t} onRestore={restoreBackup} />
        <ServerMetricsPanel metrics={metrics} t={t} loading={metricsLoading} errorKey={metricsErrorKey} />
        {/* [第7回追加: F-14/F-16] JVM Heap・GC / Tile Entity・チャンク */}
        {!metricsLoading && !metricsErrorKey && metrics.length > 0 && (
          <JvmWorldPanel data={metrics} caps={metricsCaps} t={t} height={180} />
        )}
      </div>
    </AppLayout>
  )
}

// [今回改修①] DB に保存されている MOTD 保存形式を UI 表示用に復元する。
//   Java 版        : \u00A7 → §、リテラル \\n → 実改行、
//                    1.19 以下向けの \uXXXX エスケープも実文字へ戻す。
//   Bedrock 版     : 単一行素テキスト。改行は空白へ畳んで返す
//                    (server-name 仕様: 改行不可)。
//   OS 依存の処理は無く、Windows / Ubuntu / Termux で同一挙動。
//
// 依存を最小化するため lib/motd.ts の decodeMotdFromProperties を直接使うのではなく、
// このページ内に軽量な同等実装を置く (server-detail 用途で 1 箇所のみで使用)。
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

// [改修⑥] 起動/停止/再起動/強制停止ボタンのデザインをサーバーコンソール画面に統一。
//   旧実装は単色塗り (bg-green-400 等) + 大きめの角丸/余白で、コンソール側の
//   パステルグラデ (btn-puffy 系) と見た目が揃っていなかった。
//   コンソール側は globals.css 定義のアプリ共通デザイン言語なので、こちらに合わせる。
//   トーン: green=起動 / pink=停止 / default=再起動 / violet=強制停止 (警告色)。
function ActionButton({ children, disabled, onClick, tone }: { children: React.ReactNode, disabled?: boolean, onClick: () => void, tone: 'green' | 'pink' | 'default' | 'violet' }) {
  const toneCls = {
    green: 'btn-puffy btn-puffy-green',
    pink: 'btn-puffy btn-puffy-pink',
    default: 'btn-puffy',
    violet: 'btn-puffy btn-puffy-violet',
  }
  return <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }} disabled={disabled} onClick={onClick} className={cn('flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-bold text-gray-700 disabled:cursor-not-allowed disabled:opacity-50', toneCls[tone])}>{children}</motion.button>
}

// [改修③] 情報表示カード (InfoCard) を「読み取り専用の情報表示」であることが
// 一目でわかる見た目にリファインした。
//   旧デザインの問題点:
//     - 「shadow-btn」(ボタンと同じ浮き上がる影) と rounded-2xl の縁取りにより、
//       押下できる UI (ボタン / リンクカード) と誤認されやすかった。
//     - 実際、直下の ServerQuickLinks (押下可能なリンクカード) と
//       スタイルがほぼ同一であり、区別がつかなかった。
//   改修方針:
//     - 影 (shadow-btn) を廃止し、フラットな面で「持ち上がっていない」ことを示す。
//     - 枠線を主張の弱い破線 + 半透明色にし、下段リンクカードの実線枠と差別化。
//     - 背景も薄い pastel トーンで、押下ヒントとなる hover アニメーションを持たない。
//     - 角丸 (rounded-xl) やアイコン (パステルグラデ) 自体は他 UI と揃えて、
//       アプリ全体のデザイン言語から逸脱しないようにする。
//   これにより「上部 = 情報表示 (静的)」「下部 = ナビゲーション (押下可能)」の
//   役割の違いが視覚的に伝わり、誤タップの原因を排除できる。
const INFO_ICONS = {
  cpu: Cpu,
  memory: MemoryStick,
  port: Network,
  players: Users,
  uptime: Clock,
  calendar: Calendar,
} as const
type InfoIconName = keyof typeof INFO_ICONS

// [今回改修③] InfoCard のフォント・余白・アイコン寸法を一括で拡大した。
//   背景の設計課題:
//     - デスクトップで 6 列に敷き詰めていたため、1 カード当たりの横幅が狭く、
//       ラベル (text-[10px]) と値 (text-xs) が「小さすぎて視認しづらい」
//       状態になっていた。
//     - にもかかわらずカード内の縦余白は控えめで、実際は「文字はギチギチだが
//       余白は多い」というアンバランスな印象を与えていた。
//   改修:
//     - ラベル (label) を text-[10px] → text-xs へ引き上げ、常時読める大きさにする。
//     - 値 (value) を text-xs → text-base、フォントウェイトも font-black のまま維持し、
//       主役の情報が一目で把握できるようにする。
//     - subValue (最終起動日時の時刻など) も、sameSizeSub=true の場合は
//       値と同じ text-base で表示する。それ以外 (ポート補足など) は text-xs に。
//     - アイコンボックスを h-9 w-9 → h-10 w-10、アイコン自体も size=16 → 18 に。
//     - カード内の余白は px-3 py-2.5 → px-4 py-3、gap-2.5 → gap-3 と気持ち広げる。
//       (縦横バランスを整え、「余白のみが多い」印象を排除する)
//     - 中間解像度 (sm/md) では列数を減らして 1 カード当たりの横幅を確保する
//       (page.tsx 側のグリッドで対応済み)。
function InfoCard({ icon, label, value, subValue, tooltip, sameSizeSub, compact = false, className }: { icon: InfoIconName, label: string, value: string, subValue?: string, tooltip?: string, sameSizeSub?: boolean, compact?: boolean, className?: string }) {
  const Icon = INFO_ICONS[icon]
  return (
    // [改修③] ボタン風の見た目 (shadow-btn / 濃い実線ボーダー / hover 効果) を撤廃。
    // ・shadow-btn        → 削除 (フラットな面にして押せないことを示す)
    // ・border 実線 濃色  → border-dashed + 半透明 (静的表示であることを示す)
    // ・bg-white/70       → bg-*/40 系のさらに薄い面 (下段リンクカードとの差別化)
    // ・cursor / hover    → 何も付けない (押下対象でないことを明示)
    // [改修①②] min-w-0 + flex-1 は維持しつつ、value 側は truncate を外して
    // 折り返しを許容 (break-words + leading-tight) することで、
    // 縦長スマホでも文字が見切れない。
    // [今回改修] compact=true はモバイル横スクロール列専用。
    //   1 枚あたりの幅を抑えつつ、主要値は読めるサイズを維持する。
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
