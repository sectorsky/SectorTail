'use client'
import { useEffect, useRef, useState, useCallback } from 'react'
import { useParams } from 'next/navigation'
import AppLayout from '@/components/layout/AppLayout'
import BackButton from '@/components/BackButton'
import Cookies from 'js-cookie'
import { Terminal, Trash2, Download, Play, Square, RotateCcw, RefreshCw, Zap } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { useServerPageTitle } from '@/hooks/useServerPageTitle'
import { serverApi, consoleApi, getWsBase } from '@/lib/api'
// [改修⑥] ライフサイクル権限 (ロール紐付け) に基づくボタン表示制御。
import { useAuth } from '@/contexts/AuthContext'
import { PERM } from '@/lib/permissions'
import { extractErrorMessage } from '@/lib/utils'
import toast from 'react-hot-toast'
import ConsoleViewer from '@/components/console/ConsoleViewer'
import ConsoleInput from '@/components/console/ConsoleInput'

type ServerStatus = 'running' | 'stopped' | 'starting' | 'stopping' | 'crashed' | 'lost' | null

// Fix (HTTPS support): WebSocket base URL resolution is unified in getWsBase() of @/lib/api.
//   - Under HTTPS  -> wss://<same origin>        (assumes nginx Proxy Manager also proxies WebSocket)
//   - HTTP dev     -> ws://<hostname>:11443      (preserves the previous behavior)

const MAX_LOGS = 2000
const RECONNECT_DELAY_MS = 4000
const STATUS_POLL_MS     = 3000
// [TSK-04] HTTP フォールバック中の WS 再試行間隔 (8 秒)。
//   バックグラウンドでも負荷にならない程度の周期で WS 復帰を試みる。
const WS_RETRY_MS        = 8000

export default function ConsolePage() {
  const params   = useParams()
  const serverId = params.id as string
  const { t } = useI18n()
  // [改修①] ページタイトルを「サーバー名 - ページ名」形式で表示する。
  // 文言・並び順は i18n キー common.server_page_title で管理。
  const { title: pageTitle } = useServerPageTitle(serverId, 'console.title')

  // [改修⑥] 起動/停止/再起動/強制停止ボタンの表示制御を、
  // サーバー詳細画面と同じライフサイクル権限 (ロール紐付け) 判定に統一する。
  // 強制停止は server.lifecycle.force_stop 権限保持時のみ表示する。
  // 最終的な強制はバックエンドの require_server_permission が行う。
  // [改修①] サーバー依存権限は対象サーバー単位で評価し、個別 deny をロールより優先。
  const { hasServerPermission } = useAuth()
  const canStart      = hasServerPermission(PERM.LIFECYCLE_START, serverId)
  const canStop       = hasServerPermission(PERM.LIFECYCLE_STOP, serverId)
  const canRestart    = hasServerPermission(PERM.LIFECYCLE_RESTART, serverId)
  const canForceKill  = hasServerPermission(PERM.LIFECYCLE_FORCE_STOP, serverId)
  // [今回追加] コンソール書き込み (コマンド送信 / ログクリア) 権限。
  const canConsoleWrite = hasServerPermission(PERM.CONSOLE_WRITE, serverId)

  const [logs,         setLogs]         = useState<string[]>([])
  const [connected,    setConnected]    = useState(false)
  // [F-153] WS 未接続時の HTTP ポーリングモード (表示用 state)。
  const [wsFallback,   setWsFallback]   = useState(false)
  const [serverStatus, setServerStatus] = useState<ServerStatus>(null)
  const [serverType,   setServerType]   = useState<string>('vanilla')
  // [改修⑥] actionLoading に 'force_kill' を追加 (強制停止の二重送信防止)。
  const [actionLoading, setActionLoading] = useState<'start'|'stop'|'restart'|'force_kill'|null>(null)
  // [改修①] コンソール画面でもサーバー詳細画面と同じ起動可否判定を使う。
  //   - jarReady    : 起動ファイル (jar / 実行ファイル / argfile・run.sh) の実在
  //   - eulaAccepted: EULA 同意済みか
  // バックエンドの GET /servers/{id} が返す jar_ready / eula_accepted を保持する。
  const [jarReady, setJarReady] = useState<boolean>(true)
  const [eulaAccepted, setEulaAccepted] = useState<boolean>(true)

  const wsRef          = useRef<WebSocket | null>(null)
  const reconnectTimer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const pollTimer      = useRef<ReturnType<typeof setInterval> | null>(null)
  const unmountedRef   = useRef(false)
  // [F-153] HTTP ポーリングフォールバック用の制御 ref 群。
  const wsFallbackRef      = useRef(false)
  const wsAttemptsRef      = useRef(0)
  const wasConnectedRef    = useRef(false)
  const fallbackToastRef   = useRef(false)
  const logPollTimer       = useRef<ReturnType<typeof setInterval> | null>(null)
  const wsConnectTimeout   = useRef<ReturnType<typeof setTimeout> | null>(null)
  // [TSK-04] フォールバック中の WS 再試行タイマー /
  //   再試行関数 (connect ↔ tryReconnectWs ↔ enterHttpFallback の
  //   相互参照を TDZ なしで解決するため ref 経由で保持)。
  const wsRetryTimer       = useRef<ReturnType<typeof setInterval> | null>(null)
  const tryReconnectWsRef  = useRef<() => void>(() => {})

  const historyLoadedRef  = useRef(false)
  const serverStoppedRef  = useRef(false)
  const prevStatusRef     = useRef<ServerStatus>(null)

  const serverStopped = serverStatus !== null &&
    (serverStatus === 'stopped' || serverStatus === 'crashed' || serverStatus === 'lost')

  // ── [F-153] HTTP ポーリングフォールバック ──────────────────────────
  // WS が接続できない環境 (LAN で 11443 番ポート未開放等) でも、既存の
  // HTTP API (consoleApi) でコンソールを動作させる。consoleApi は axios
  // 経由のため Next.js rewrites (同一オリジン :3000) で到達できる。
  const stopLogPolling = useCallback(() => {
    if (logPollTimer.current) {
      clearInterval(logPollTimer.current)
      logPollTimer.current = null
    }
  }, [])

  // [TSK-04] フォールバック中の WS 再試行タイマー停止。
  const stopWsRetry = useCallback(() => {
    if (wsRetryTimer.current) {
      clearInterval(wsRetryTimer.current)
      wsRetryTimer.current = null
    }
  }, [])

  const refreshLogsHttp = useCallback(async () => {
    if (unmountedRef.current) return
    try {
      const res = await consoleApi.getLogs(serverId, 500)
      const d: any = res.data
      const lines: string[] = Array.isArray(d) ? d : (d?.logs ?? d?.lines ?? [])
      setLogs(lines.slice(-MAX_LOGS))
    } catch { /* noop (次のポーリングで再試行) */ }
  }, [serverId])

  const enterHttpFallback = useCallback(() => {
    if (wsFallbackRef.current || unmountedRef.current) return
    wsFallbackRef.current = true
    setWsFallback(true)
    setConnected(false)
    if (!fallbackToastRef.current) {
      fallbackToastRef.current = true
      // [F-153] i18n キー console.ws_fallback でポーリングモード移行を通知
      toast(t('console.ws_fallback'))
    }
    void refreshLogsHttp()
    stopLogPolling()
    logPollTimer.current = setInterval(() => { void refreshLogsHttp() }, STATUS_POLL_MS)
    // [TSK-04] HTTP ポーリング開始と並行して WS 再試行タイマーを起動する。
    //   成功次第 onopen 内の resetWsFallback() がポーリングを停止し WS へ復帰する。
    stopWsRetry()
    wsRetryTimer.current = setInterval(() => { tryReconnectWsRef.current() }, WS_RETRY_MS)
  }, [refreshLogsHttp, stopLogPolling, stopWsRetry, t])

  // [F-153] 起動 / 再起動などで WS 接続をやり直す際はフォールバックを解除する。
  const resetWsFallback = useCallback(() => {
    wsFallbackRef.current = false
    wsAttemptsRef.current = 0
    setWsFallback(false)
    stopLogPolling()
    // [TSK-04] WS 再試行タイマーも併せて停止する
    stopWsRetry()
  }, [stopLogPolling, stopWsRetry])

  const connect = useCallback((opts?: { ignoreFallback?: boolean }) => {
    // [F-153] HTTP フォールバック中は通常経路では WS 再接続を試みない。
    // [TSK-04] ただしフォールバック中のバックグラウンド再試行 (tryReconnectWs) は
    //   ignoreFallback=true を指定してこのガードを明示的に回避する。
    if (wsFallbackRef.current && !opts?.ignoreFallback) return
    if (unmountedRef.current) return
    if (wsRef.current && (wsRef.current.readyState === WebSocket.OPEN || wsRef.current.readyState === WebSocket.CONNECTING)) return

    const token  = Cookies.get('token') || ''
    const wsBase = getWsBase()
    const url    = `${wsBase}/api/console/${serverId}/ws?token=${token}`
    const ws     = new WebSocket(url)
    wsRef.current = ws

    // [F-153] 接続保留 (LAN 経路不通等で応答が返らない) に対するタイムアウト。
    // 8 秒で切断し onclose → フォールバック判定へ進ませる (無限 CONNECTING 防止)。
    wsConnectTimeout.current = setTimeout(() => {
      if (ws.readyState === WebSocket.CONNECTING) ws.close()
    }, 8000)

    ws.onopen = () => {
      if (unmountedRef.current) return
      // [F-153] 接続成功: 試行カウンタと接続タイムアウトをリセット
      wsAttemptsRef.current = 0
      wasConnectedRef.current = true
      if (wsConnectTimeout.current) {
        clearTimeout(wsConnectTimeout.current)
        wsConnectTimeout.current = null
      }
      // [TSK-04] HTTP フォールバック中に WS が復帰した場合:
      //   HTTP ポーリングを停止してフォールバックを解除し、ログをクリアして
      //   history を受け直す。復帰トーストは i18n キー console.ws_restored を使用。
      if (wsFallbackRef.current) {
        resetWsFallback()
        historyLoadedRef.current = false
        setLogs([])
        toast(t('console.ws_restored'))
      }
      setConnected(true)
    }

    ws.onclose = (ev: CloseEvent) => {
      if (wsConnectTimeout.current) {
        clearTimeout(wsConnectTimeout.current)
        wsConnectTimeout.current = null
      }
      // [今回追加] 権限拒否 (close code 4003) の場合は再接続しない
      if (ev && ev.code === 4003) { setConnected(false); return }
      // [TSK-03] サーバー停止中 (close code 4004) の場合は再接続・HTTP フォールバックを
      // 行わず「サーバー停止中」表示へ遷移する。onmessage より先に onclose が発火する
      // ケースでも誤ってフォールバックへ落ちないようにする。
      if (ev && ev.code === 4004) {
        serverStoppedRef.current = true
        setServerStatus('stopped')
        setConnected(false)
        toast(t('console.server_stopped_notice'))
        return
      }
      if (unmountedRef.current) return
      // [F-153] 確立済み接続の切断は i18n キーで通知する
      if (wasConnectedRef.current) {
        wasConnectedRef.current = false
        toast(t('console.ws_disconnected'))
      }
      setConnected(false)
      if (!serverStoppedRef.current) {
        // [F-153] 再接続は最大 2 回まで。超過したら HTTP ポーリングモードへ
        // 移行し、失敗を握りつぶした無限再試行は行わない (不具合⑦と同原則)。
        wsAttemptsRef.current += 1
        if (wsAttemptsRef.current >= 2) {
          enterHttpFallback()
          return
        }
        reconnectTimer.current = setTimeout(() => {
          if (!unmountedRef.current) connect()
        }, RECONNECT_DELAY_MS)
      }
    }

    ws.onerror = () => { ws.close() }

    ws.onmessage = (e) => {
      if (unmountedRef.current) return
      try {
        const data = JSON.parse(e.data)

        if (data.type === 'history') {
          if (!historyLoadedRef.current) {
            historyLoadedRef.current = true
            setLogs(data.messages ?? [])
          }
          return
        }

        if (data.type === 'log') {
          setLogs(prev => {
            const next = [...prev, data.message]
            return next.length > MAX_LOGS ? next.slice(-MAX_LOGS) : next
          })
          return
        }

        if (data.type === 'server_stopped') {
          serverStoppedRef.current = true
          setServerStatus('stopped')
          setConnected(false)
          if (reconnectTimer.current) {
            clearTimeout(reconnectTimer.current)
            reconnectTimer.current = null
          }
          return
        }
      } catch {}
    }
  }, [serverId, enterHttpFallback, resetWsFallback, t])

  // [TSK-04] HTTP フォールバック中のバックグラウンド WS 再試行。
  //   connect() 冒頭の wsFallbackRef ガードを ignoreFallback で回避して接続を試みる。
  //   サーバー停止中 (close code 4004 受信済み) は既存仕様どおり接続しない。
  const tryReconnectWs = useCallback(() => {
    if (unmountedRef.current) return
    if (!wsFallbackRef.current) return
    if (serverStoppedRef.current) return
    if (wsRef.current && (wsRef.current.readyState === WebSocket.OPEN || wsRef.current.readyState === WebSocket.CONNECTING)) return
    connect({ ignoreFallback: true })
  }, [connect])
  // connect ↔ tryReconnectWs ↔ enterHttpFallback の相互参照を
  // TDZ (一時的デッドゾーン) なしで解決するため ref 経由で公開する。
  tryReconnectWsRef.current = tryReconnectWs

  const pollStatus = useCallback(async () => {
    if (unmountedRef.current) return
    try {
      const res = await serverApi.get(serverId)
      const status: ServerStatus = res.data?.status ?? null
      setServerStatus(status)
      setServerType(res.data?.server_type ?? 'vanilla')
      // [改修①] 起動可否も詳細画面と揃えてポーリングで取得する。
      setJarReady(res.data?.jar_ready ?? true)
      setEulaAccepted(res.data?.eula_accepted ?? true)

      const isStopped = status === 'stopped' || status === 'crashed' || status === 'lost'
      serverStoppedRef.current = isStopped

      // When the status changes from stopped to starting, try reconnecting
      if (prevStatusRef.current && prevStatusRef.current !== 'starting' && status === 'starting') {
         historyLoadedRef.current = false
         setLogs([]) // Clear logs
         if (wsRef.current) {
           wsRef.current.close()
           wsRef.current = null
         }
         resetWsFallback()
         connect()
      }
      prevStatusRef.current = status

      if (isStopped && reconnectTimer.current) {
        clearTimeout(reconnectTimer.current)
        reconnectTimer.current = null
      }
    } catch {
    }
  }, [serverId, connect, resetWsFallback])

  useEffect(() => {
    unmountedRef.current = false
    historyLoadedRef.current = false
    serverStoppedRef.current = false

    connect()
    pollStatus()

    pollTimer.current = setInterval(pollStatus, STATUS_POLL_MS)

    // [TSK-04] フォアグラウンド復帰 (visibilitychange) / ネットワーク復帰 (online) を
    //   トリガーに、フォールバック中なら即時 WS 再試行を行う。
    //   ブラウザ標準 API のみ使用 (OS 依存コードなし・Termux 上のブラウザでも動作)。
    const onVisibilityChange = () => {
      if (document.visibilityState === 'visible') tryReconnectWsRef.current()
    }
    const onOnline = () => tryReconnectWsRef.current()
    document.addEventListener('visibilitychange', onVisibilityChange)
    window.addEventListener('online', onOnline)

    return () => {
      unmountedRef.current = true
      if (reconnectTimer.current) clearTimeout(reconnectTimer.current)
      if (pollTimer.current)      clearInterval(pollTimer.current)
      if (wsConnectTimeout.current) clearTimeout(wsConnectTimeout.current)
      document.removeEventListener('visibilitychange', onVisibilityChange)
      window.removeEventListener('online', onOnline)
      stopLogPolling()
      stopWsRetry()
      wsRef.current?.close()
      wsRef.current = null
    }
  }, [connect, pollStatus, stopLogPolling, stopWsRetry])

  const handleSendCommand = async (cmd: string) => {
    // [F-153] HTTP フォールバックモードでは REST API でコマンドを送信し、
    // 直後にログを再取得して反映を速める。
    if (wsFallbackRef.current) {
      try {
        await consoleApi.sendCommand(serverId, cmd)
        setTimeout(() => { void refreshLogsHttp() }, 500)
      } catch (e: any) {
        toast.error(extractErrorMessage(e, t('console.command_send_failed'), t))
      }
      return
    }
    if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) return
    wsRef.current.send(JSON.stringify({ type: 'command', command: cmd }))
  }

  const downloadLogs = () => {
    const blob = new Blob([logs.join('\n')], { type: 'text/plain' })
    const url  = URL.createObjectURL(blob)
    const a    = document.createElement('a')
    a.href     = url
    a.download = `console_${serverId}_${new Date().toISOString().slice(0, 10)}.log`
    a.click()
    URL.revokeObjectURL(url)
  }

  const clearLogs = async () => {
    setLogs([])
    try {
      await consoleApi.clearLogs(serverId)
    } catch {}
  }

  const handleStart = async (e: React.MouseEvent) => {
    e.preventDefault()
    if (actionLoading) return
    setActionLoading('start')
    setServerStatus('starting')
    try {
      await serverApi.start(serverId)
      toast.success(t('server_detail.start_success'))
      serverStoppedRef.current = false
      setLogs([])
      historyLoadedRef.current = false
      resetWsFallback()
      if (wsRef.current) {
        wsRef.current.close()
        wsRef.current = null
      }
      setTimeout(() => {
        connect()
        pollStatus()
      }, 2000)
    } catch (err: any) {
      // [TSK-04] i18n キー生表示を防ぐため extractErrorMessage に t を必ず渡す
      toast.error(extractErrorMessage(err, t('server_detail.action_error'), t))
      await pollStatus()
    } finally {
      setActionLoading(null)
    }
  }

  const handleStop = async (e: React.MouseEvent) => {
    e.preventDefault()
    if (actionLoading) return
    setActionLoading('stop')
    setServerStatus('stopping')
    try {
      await serverApi.stop(serverId)
      toast.success(t('server_detail.stop_success'))
      await pollStatus()
    } catch (err: any) {
      // [TSK-04] i18n キー生表示を防ぐため extractErrorMessage に t を必ず渡す
      toast.error(extractErrorMessage(err, t('server_detail.action_error'), t))
      await pollStatus()
    } finally {
      setActionLoading(null)
    }
  }

  const handleRestart = async (e: React.MouseEvent) => {
    e.preventDefault()
    if (actionLoading) return
    setActionLoading('restart')
    setServerStatus('stopping')
    try {
      await serverApi.restart(serverId)
      toast.success(t('server_detail.restart_success'))
      serverStoppedRef.current = false
      setLogs([])
      historyLoadedRef.current = false
      resetWsFallback()
      if (wsRef.current) {
        wsRef.current.close()
        wsRef.current = null
      }
      setTimeout(() => {
        connect()
        pollStatus()
      }, 3000)
    } catch (err: any) {
      // [TSK-04] i18n キー生表示を防ぐため extractErrorMessage に t を必ず渡す
      toast.error(extractErrorMessage(err, t('server_detail.action_error'), t))
      await pollStatus()
    } finally {
      setActionLoading(null)
    }
  }

  // [改修⑥] 強制停止 (SIGKILL 相当) ハンドラ。
  //   通常の停止が何らかの理由で失敗した際の救出手段。
  //   ワールド保存等を待たずプロセスを即時 kill するため、実行前に
  //   データ損失の可能性を伝える確認ダイアログ (i18n) を挟む。
  const handleForceStop = async (e: React.MouseEvent) => {
    e.preventDefault()
    // [TSK-01 改修] 二重送信を防ぐのは強制終了自身の実行中のみとし、
    // 起動/停止/再起動アクション中でも救出手段として強制終了を許可する。
    if (actionLoading === 'force_kill') return
    if (!confirm(t('server_detail.force_kill_confirm'))) return
    setActionLoading('force_kill')
    try {
      await serverApi.forceKill(serverId)
      toast.success(t('server_detail.force_kill_success'))
      setServerStatus('stopped')
      serverStoppedRef.current = true
      setConnected(false)
      await pollStatus()
    } catch (err: any) {
      toast.error(extractErrorMessage(err, t('server_detail.force_kill_error'), t))
      await pollStatus()
    } finally {
      setActionLoading(null)
    }
  }

  // [TSK-05] starting / stopping を別状態として扱う。
  //   starting 中でも強制終了を救出手段として表示できるようにするための分割。
  const isStarting = serverStatus === 'starting'
  const isStopping = serverStatus === 'stopping'
  const isTransitioning = isStarting || isStopping

  return (
    <AppLayout requiredPermission="server.console.read" title={pageTitle}>
      <div className="space-y-4">

        <BackButton serverId={serverId} />

        <div className="flex items-center justify-between flex-wrap gap-2">
          <div className="flex items-center gap-3 flex-wrap">
            <Terminal size={20} className="text-gray-500" />
            <h2 className="font-black text-gray-800 dark:text-white">{t('console.title')}</h2>

            {serverStopped ? (
              <span className="flex items-center gap-1.5 text-xs font-bold px-3 py-1 rounded-full bg-gray-100 text-gray-500 dark:bg-dream-surface dark:text-gray-400">
                <span className="w-1.5 h-1.5 rounded-full bg-gray-400" />
                {t('console.server_offline')}
              </span>
            ) : isTransitioning ? (
              <span className="flex items-center gap-1.5 text-xs font-bold px-3 py-1 rounded-full bg-yellow-100 text-yellow-600 dark:bg-yellow-900/30 dark:text-yellow-400">
                <span className="w-1.5 h-1.5 rounded-full bg-yellow-400 animate-pulse" />
                {t(`server.status.${serverStatus ?? 'starting'}`)}
              </span>
            ) : (
              <span className={`flex items-center gap-1.5 text-xs font-bold px-3 py-1 rounded-full ${
                connected
                  ? 'bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400'
                  : 'bg-yellow-100 text-yellow-600 dark:bg-yellow-900/30 dark:text-yellow-400'
              }`}>
                <span className={`w-1.5 h-1.5 rounded-full ${
                  connected ? 'bg-green-500 animate-pulse' : 'bg-yellow-400 animate-pulse'
                }`} />
                {connected ? t('console.connected') : wsFallback ? t('console.ws_fallback') : t('console.reconnecting')}
              </span>
            )}
          </div>

          <div className="flex gap-2 flex-wrap">
            {/* [改修⑥] 各ライフサイクルボタンは権限保持時のみ表示する
                (サーバー詳細画面と同じ判定・同じデザインに統一)。 */}
            {serverStopped ? (
              canStart && (
                <button
                  onClick={handleStart}
                  // [改修①] 詳細画面と同様に、起動ファイル未配置 / EULA 未同意では起動不可にする。
                  disabled={!!actionLoading || !jarReady || !eulaAccepted}
                  className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl btn-puffy btn-puffy-green text-gray-700 font-bold text-xs disabled:opacity-50"
                >
                  {actionLoading === 'start'
                    ? <RefreshCw size={12} className="animate-spin" />
                    : <Play size={12} />
                  }
                  {t('server.action.start')}
                </button>
              )
            ) : isTransitioning ? (
              <>
                <span className="flex items-center gap-1.5 text-xs text-gray-400 font-semibold px-2 animate-pulse">
                  <RefreshCw size={12} className="animate-spin" />
                  {t('server_detail.processing')}
                </span>
                {/* [改修⑥] 停止処理 (stopping) が何らかの理由で完了しない場合の救出手段として、
                    停止処理中でも「強制停止」ボタンを操作可能にする。
                    権限 server.lifecycle.force_stop 保持時のみ表示 (ロールに紐付け)。 */}
                {/* [TSK-05] starting / stopping の両方で強制終了を表示可能にする。
                    (旧実装は stopping 限定で、starting 中に救出手段がなかった) */}
                {(isStarting || isStopping) && canForceKill && (
                  <button
                    onClick={handleForceStop}
                    // [TSK-01 改修] 強制終了自身の実行中のみ無効化し、
                    // 起動/停止アクション中の actionLoading には連動させない。
                    disabled={actionLoading === 'force_kill'}
                    className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl btn-puffy btn-puffy-violet text-gray-700 font-bold text-xs disabled:opacity-50"
                  >
                    {actionLoading === 'force_kill'
                      ? <RefreshCw size={12} className="animate-spin" />
                      : <Zap size={12} />
                    }
                    {t('server.action.force_kill')}
                  </button>
                )}
              </>
            ) : (
              <>
                {canStop && (
                  <button
                    onClick={handleStop}
                    disabled={!!actionLoading || !connected}
                    className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl btn-puffy btn-puffy-pink text-gray-700 font-bold text-xs disabled:opacity-50"
                  >
                    {actionLoading === 'stop'
                      ? <RefreshCw size={12} className="animate-spin" />
                      : <Square size={12} />
                    }
                    {t('server.action.stop')}
                  </button>
                )}
                {canRestart && (
                  <button
                    onClick={handleRestart}
                    disabled={!!actionLoading || !connected}
                    className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl btn-puffy text-gray-700 font-bold text-xs disabled:opacity-50"
                  >
                    {actionLoading === 'restart'
                      ? <RefreshCw size={12} className="animate-spin" />
                      : <RotateCcw size={12} />
                    }
                    {t('server.action.restart')}
                  </button>
                )}
                {/* [改修⑥] 強制停止ボタン。停止/再起動ボタンの横に配置する。
                    権限 server.lifecycle.force_stop 保持時のみ表示 (ロールに紐付け)。 */}
                {canForceKill && (
                  <button
                    onClick={handleForceStop}
                    disabled={!!actionLoading}
                    className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl btn-puffy btn-puffy-violet text-gray-700 font-bold text-xs disabled:opacity-50"
                  >
                    {actionLoading === 'force_kill'
                      ? <RefreshCw size={12} className="animate-spin" />
                      : <Zap size={12} />
                    }
                    {t('server.action.force_kill')}
                  </button>
                )}
              </>
            )}

            <button
              onClick={downloadLogs}
              disabled={logs.length === 0}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold text-gray-400 hover:bg-gray-100 dark:hover:bg-dream-surface transition-colors disabled:opacity-50"
            >
              <Download size={13} /> {t('console.save_logs')}
            </button>
            {/* [今回追加] ログクリアは server.console.write 権限保持時のみ表示 */}
            {canConsoleWrite && (
              <button
                onClick={clearLogs}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold text-gray-400 hover:bg-gray-100 dark:hover:bg-dream-surface transition-colors"
              >
                <Trash2 size={13} /> {t('console.clear')}
              </button>
            )}
          </div>
        </div>

        <ConsoleViewer logs={logs} serverStopped={serverStopped} connected={connected} serverType={serverType} />

        {/* [今回追加] コマンド入力は server.console.write 権限保持時のみ表示。
             権限が無くても WS の受信 (ログ閲覧) は可能で、
             送信はバックエンド側でも必ず拒否される。 */}
        {canConsoleWrite && (
          <ConsoleInput onSendCommand={handleSendCommand} connected={connected} />
        )}

      </div>
    </AppLayout>
  )
}
