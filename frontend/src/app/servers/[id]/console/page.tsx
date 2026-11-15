'use client'

/**
 * EN: Live server console terminal page (/servers/[id]/console) with WebSocket streaming, HTTP polling fallback, and command execution.
 * JA: WebSocketストリーミング、HTTPポーリングフォールバック、およびコマンド実行を備えたサーバーコンソール画面 (/servers/[id]/console)。
 */

import { useEffect, useRef, useState, useCallback } from 'react'
import { useParams } from 'next/navigation'
import Link from 'next/link'
import AppLayout from '@/components/layout/AppLayout'
import BackButton from '@/components/BackButton'
import Cookies from 'js-cookie'
import { Terminal, Trash2, Download, Play, Square, RotateCcw, RefreshCw, Zap, FileText } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { useServerPageTitle } from '@/hooks/useServerPageTitle'
import { serverApi, consoleApi, getWsBase } from '@/lib/api'
// EN: Authentication context for lifecycle and console permissions.
// JA: ライフサイクルおよびコンソール権限判定用の認証コンテキスト。
import { useAuth } from '@/contexts/AuthContext'
import { PERM } from '@/lib/permissions'
import { extractErrorMessage } from '@/lib/utils'
import toast from 'react-hot-toast'
import ConsoleViewer from '@/components/console/ConsoleViewer'
import ConsoleInput from '@/components/console/ConsoleInput'

type ServerStatus = 'running' | 'stopped' | 'starting' | 'stopping' | 'crashed' | 'lost' | null

// EN: WebSocket base URL resolution via getWsBase() in @/lib/api handles both secure and standard protocols.
// JA: @/lib/api の getWsBase() によるWebSocketベースURL解決（セキュアおよび標準プロトコルの両対応）。

const MAX_LOGS = 2000
const RECONNECT_DELAY_MS = 4000
const STATUS_POLL_MS     = 3000
// EN: WebSocket retry interval (8 seconds) while operating in HTTP polling fallback mode.
// JA: HTTPポーリングフォールバック稼働時のWebSocket再接続試行間隔（8秒）。
const WS_RETRY_MS        = 8000

/**
 * EN: Server console page component.
 * JA: サーバーコンソールページコンポーネント。
 */
export default function ConsolePage() {
  const params   = useParams()
  const serverId = params.id as string
  const { t } = useI18n()
  // ページタイトルを「サーバー名 - ページ名」形式で表示する。
  // 文言・並び順は i18n キー common.server_page_title で管理。
  const { title: pageTitle } = useServerPageTitle(serverId, 'console.title')

  // 起動/停止/再起動/強制停止ボタンの表示制御を、
  // サーバー詳細画面と同じライフサイクル権限 (ロール紐付け) 判定に統一する。
  // 強制停止は server.lifecycle.force_stop 権限保持時のみ表示する。
  // 最終的な強制はバックエンドの require_server_permission が行う。
  // EN: Evaluate server-scoped permissions prioritizing server overrides.
  // JA: サーバー個別設定を優先したサーバー単位の権限評価。
  const { hasServerPermission } = useAuth()
  const canStart      = hasServerPermission(PERM.LIFECYCLE_START, serverId)
  const canStop       = hasServerPermission(PERM.LIFECYCLE_STOP, serverId)
  const canRestart    = hasServerPermission(PERM.LIFECYCLE_RESTART, serverId)
  const canForceKill  = hasServerPermission(PERM.LIFECYCLE_FORCE_STOP, serverId)
  // EN: Console write permission for command dispatch and log clear.
  // JA: コマンド送信およびログ消去のためのコンソール書き込み権限。
  const canConsoleWrite = hasServerPermission(PERM.CONSOLE_WRITE, serverId)

  const [logs,         setLogs]         = useState<string[]>([])
  const [connected,    setConnected]    = useState(false)
  // EN: Fallback state flag indicating HTTP polling mode when WebSocket connection fails.
  // JA: WebSocket接続不能時にHTTPポーリングモードで稼働中であることを示すステートフラグ。
  const [wsFallback,   setWsFallback]   = useState(false)
  const [serverStatus, setServerStatus] = useState<ServerStatus>(null)
  const [serverType,   setServerType]   = useState<string>('vanilla')
  const [actionLoading, setActionLoading] = useState<'start'|'stop'|'restart'|'force_kill'|null>(null)
  const [jarReady, setJarReady] = useState<boolean>(true)
  const [eulaAccepted, setEulaAccepted] = useState<boolean>(true)

  const wsRef          = useRef<WebSocket | null>(null)
  const reconnectTimer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const pollTimer      = useRef<ReturnType<typeof setInterval> | null>(null)
  const unmountedRef   = useRef(false)
  // EN: State refs managing HTTP polling fallback loop and connection status.
  // JA: HTTPポーリングフォールバックのポーリング間隔および接続状態を管理するRef群。
  const wsFallbackRef      = useRef(false)
  const wsAttemptsRef      = useRef(0)
  const wasConnectedRef    = useRef(false)
  const fallbackToastRef   = useRef(false)
  const logPollTimer       = useRef<ReturnType<typeof setInterval> | null>(null)
  const wsConnectTimeout   = useRef<ReturnType<typeof setTimeout> | null>(null)
  const wsRetryTimer       = useRef<ReturnType<typeof setInterval> | null>(null)
  const tryReconnectWsRef  = useRef<() => void>(() => {})

  const historyLoadedRef  = useRef(false)
  const serverStoppedRef  = useRef(false)
  const prevStatusRef     = useRef<ServerStatus>(null)

  const serverStopped = serverStatus !== null &&
    (serverStatus === 'stopped' || serverStatus === 'crashed' || serverStatus === 'lost')

  // EN: HTTP polling fallback handler fetching logs incrementally via REST API when WebSocket is blocked.
  // JA: WebSocketが遮断されている環境でREST API経由で差分ログを取得するHTTPポーリングフォールバック。
  const stopLogPolling = useCallback(() => {
    if (logPollTimer.current) {
      clearInterval(logPollTimer.current)
      logPollTimer.current = null
    }
  }, [])

  // EN: Stop background WebSocket reconnect timer during fallback mode.
  // JA: フォールバック中のバックグラウンドWebSocket再試行タイマーを停止。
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
    } catch { /* EN: Retry on next polling tick. / JA: 次回ポーリングで再試行。 */ }
  }, [serverId])

  const enterHttpFallback = useCallback(() => {
    if (wsFallbackRef.current || unmountedRef.current) return
    wsFallbackRef.current = true
    setWsFallback(true)
    setConnected(false)
    if (!fallbackToastRef.current) {
      fallbackToastRef.current = true
      // EN: Notify user of degradation to HTTP polling mode.
      // JA: HTTPポーリングモードへの移行をトースト通知。
      toast(t('console.ws_fallback'))
    }
    void refreshLogsHttp()
    stopLogPolling()
    logPollTimer.current = setInterval(() => { void refreshLogsHttp() }, STATUS_POLL_MS)
    // EN: Initiate periodic background WebSocket reconnection attempts.
    // JA: バックグラウンドでの定期的なWebSocket再接続試行を開始。
    stopWsRetry()
    wsRetryTimer.current = setInterval(() => { tryReconnectWsRef.current() }, WS_RETRY_MS)
  }, [refreshLogsHttp, stopLogPolling, stopWsRetry, t])

  // EN: Reset fallback state upon server restart or explicit reconnection.
  // JA: サーバー起動・再起動時または再接続時にフォールバックモードをリセット。
  const resetWsFallback = useCallback(() => {
    wsFallbackRef.current = false
    wsAttemptsRef.current = 0
    setWsFallback(false)
    stopLogPolling()
    stopWsRetry()
  }, [stopLogPolling, stopWsRetry])

  const connect = useCallback((opts?: { ignoreFallback?: boolean }) => {
    // EN: Suppress standard connection attempts while in fallback mode unless explicitly requested.
    // JA: 明示的な再接続要求を除きフォールバックモード中は通常の接続試行を抑制。
    if (wsFallbackRef.current && !opts?.ignoreFallback) return
    if (unmountedRef.current) return
    if (wsRef.current && (wsRef.current.readyState === WebSocket.OPEN || wsRef.current.readyState === WebSocket.CONNECTING)) return

    const token  = Cookies.get('token') || ''
    const wsBase = getWsBase()
    const url    = `${wsBase}/api/console/${serverId}/ws?token=${token}`
    const ws     = new WebSocket(url)
    wsRef.current = ws

    // EN: Connection timeout (8s) preventing infinite CONNECTING state on unresponsive networks.
    // JA: 応答のないネットワークで接続中状態が無限に続くのを防ぐタイムアウト（8秒）。
    wsConnectTimeout.current = setTimeout(() => {
      if (ws.readyState === WebSocket.CONNECTING) ws.close()
    }, 8000)

    ws.onopen = () => {
      if (unmountedRef.current) return
      // EN: Reset attempts counter and timeout upon successful connection.
      // JA: 接続成功: 試行カウンタとタイムアウトタイマーをリセット。
      wsAttemptsRef.current = 0
      wasConnectedRef.current = true
      if (wsConnectTimeout.current) {
        clearTimeout(wsConnectTimeout.current)
        wsConnectTimeout.current = null
      }
      // EN: When restored from fallback, clear logs and re-fetch message history.
      // JA: フォールバックからの復帰時はログを初期化して履歴を再取得。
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
      // EN: Do not retry if closed due to permission refusal (code 4003).
      // JA: 権限拒否（コード 4003）による切断の場合は再接続しない。
      if (ev && ev.code === 4003) { setConnected(false); return }
      // EN: Transition to stopped state on code 4004 without triggering fallback.
      // JA: サーバー停止（コード 4004）時はフォールバックに移行せず停止状態へ遷移。
      if (ev && ev.code === 4004) {
        serverStoppedRef.current = true
        setServerStatus('stopped')
        setConnected(false)
        toast(t('console.server_stopped_notice'))
        return
      }
      if (unmountedRef.current) return
      // EN: Notify user of disconnect event. / JA: 切断発生をユーザーに通知。
      if (wasConnectedRef.current) {
        wasConnectedRef.current = false
        toast(t('console.ws_disconnected'))
      }
      setConnected(false)
      if (!serverStoppedRef.current) {
        // EN: Switch to HTTP polling mode if reconnection attempts exceed threshold.
        // JA: 再試行回数が上限を超過した場合はHTTPポーリングモードへ切り替え。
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

  // HTTP フォールバック中のバックグラウンド WS 再試行。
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
  useEffect(() => {
    tryReconnectWsRef.current = tryReconnectWs
  }, [tryReconnectWs])

  const pollStatus = useCallback(async () => {
    if (unmountedRef.current) return
    try {
      const res = await serverApi.get(serverId)
      const status: ServerStatus = res.data?.status ?? null
      setServerStatus(status)
      setServerType(res.data?.server_type ?? 'vanilla')
      // 起動可否も詳細画面と揃えてポーリングで取得する。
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

    // フォアグラウンド復帰 (visibilitychange) / ネットワーク復帰 (online) を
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
    // EN: Use open WebSocket when ready; otherwise dispatch via REST API so fallback polling works seamlessly.
    // JA: WebSocket 接続中は即時送信し、切断中や HTTP ポーリング待機中は REST API 経由でコマンドを実行する。
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: 'command', command: cmd }))
      return
    }
    try {
      await consoleApi.sendCommand(serverId, cmd)
      setTimeout(() => { void refreshLogsHttp() }, 500)
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('console.command_send_failed'), t))
    }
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
      // i18n キー生表示を防ぐため extractErrorMessage に t を必ず渡す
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
      // i18n キー生表示を防ぐため extractErrorMessage に t を必ず渡す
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
      // i18n キー生表示を防ぐため extractErrorMessage に t を必ず渡す
      toast.error(extractErrorMessage(err, t('server_detail.action_error'), t))
      await pollStatus()
    } finally {
      setActionLoading(null)
    }
  }

  // 強制停止 (SIGKILL 相当) ハンドラ。
  //   通常の停止が何らかの理由で失敗した際の救出手段。
  //   ワールド保存等を待たずプロセスを即時 kill するため、実行前に
  //   データ損失の可能性を伝える確認ダイアログ (i18n) を挟む。
  const handleForceStop = async (e: React.MouseEvent) => {
    e.preventDefault()
    // 二重送信を防ぐのは強制終了自身の実行中のみとし、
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

  // starting / stopping を別状態として扱う。
  //   starting 中でも強制終了を救出手段として表示できるようにするための分割。
  const isStarting = serverStatus === 'starting'
  const isStopping = serverStatus === 'stopping'
  const isTransitioning = isStarting || isStopping
  const canInteract = connected || serverStatus === 'running'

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
            {/* EN: Lifecycle action buttons: start, stop, restart, and force kill.
                JA: 起動・停止・再起動・強制停止のライフサイクル操作ボタン群。 */}
            {serverStopped ? (
              canStart && (
                <button
                  onClick={handleStart}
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
                {(isStarting || isStopping) && canForceKill && (
                  <button
                    onClick={handleForceStop}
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
                    disabled={!!actionLoading || !canInteract}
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
                    disabled={!!actionLoading || !canInteract}
                    className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl btn-puffy text-gray-700 font-bold text-xs disabled:opacity-50"
                  >
                    {actionLoading === 'restart'
                      ? <RefreshCw size={12} className="animate-spin" />
                      : <RotateCcw size={12} />
                    }
                    {t('server.action.restart')}
                  </button>
                )}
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

            {/* EN: Quick link to historical log archives and crash reports viewer (/servers/[id]/logs).
                JA: 過去ログアーカイブ・クラッシュレポート閲覧画面 (/servers/[id]/logs) へのクイック移動ボタン。 */}
            <Link
              href={`/servers/${serverId}/logs`}
              className="flex items-center gap-1.5 rounded-xl border border-pastel-blue/50 bg-pastel-blue/15 px-3 py-1.5 text-xs font-bold text-gray-700 shadow-btn transition-all hover:-translate-y-0.5 hover:bg-pastel-blue/25 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200"
            >
              <FileText size={13} />
              {t('console.open_log_archives')}
            </Link>

            <button
              onClick={downloadLogs}
              disabled={logs.length === 0}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold text-gray-400 hover:bg-gray-100 dark:hover:bg-dream-surface transition-colors disabled:opacity-50"
            >
              <Download size={13} /> {t('console.save_logs')}
            </button>
            {/* EN: Clear log buffer button shown when user has console write permission. / JA: コンソール書き込み権限保持時のみログ消去ボタンを表示。 */}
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

        <ConsoleViewer logs={logs} serverStopped={serverStopped} connected={connected || wsFallback} serverType={serverType} />

        {/* EN: Command input bar shown when user has console write permission. / JA: コンソール書き込み権限保持時のみコマンド入力バーを表示。 */}
        {canConsoleWrite && (
          <ConsoleInput onSendCommand={handleSendCommand} connected={connected} canSend={canInteract} />
        )}

      </div>
    </AppLayout>
  )
}
