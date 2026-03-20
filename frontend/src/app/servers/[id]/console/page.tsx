'use client'
/**
 * console/page.tsx — 統合修正版
 *
 * [Fix③] ログ重複表示の完全修正:
 *   - historyLoadedRef を useRef(false) で保持し、マウント時のみ false にリセット。
 *   - connect() の依存配列から serverStopped を除去することで、
 *     serverStopped 変化のたびに connect が再生成→useEffect 再実行→
 *     historyLoadedRef が再リセット→ history が再適用される問題を解消。
 *   - serverStopped は ref でも管理し、クロージャ内で常に最新値を参照できるようにする。
 *
 * [Fix④] ボタン状態同期の修正:
 *   - serverApi.get() で 3 秒ごとにサーバー状態をポーリングする。
 *   - WebSocket の server_stopped イベントに加え、API ポーリングでも
 *     serverStatus を更新することで、サーバー再起動後に「起動中 → 停止中」
 *     表示がスタックするバグを解消。
 *   - serverStatus ('running'|'stopped'|'starting'|'stopping'|'crashed'|null) を
 *     状態管理し、ボタン表示をこれに連動させる。
 */
import { useEffect, useRef, useState, useCallback } from 'react'
import { useParams } from 'next/navigation'
import AppLayout from '@/components/layout/AppLayout'
import BackButton from '@/components/BackButton'
import Cookies from 'js-cookie'
import {
  Send, Terminal, Trash2, Download,
  Play, Square, RotateCcw, RefreshCw,
} from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { serverApi } from '@/lib/api'
import toast from 'react-hot-toast'

type ServerStatus = 'running' | 'stopped' | 'starting' | 'stopping' | 'crashed' | 'lost' | null

function getWsBase(): string {
  if (typeof window === 'undefined') return 'ws://localhost:11443'
  const proto = window.location.protocol === 'https:' ? 'wss' : 'ws'
  const host = process.env.NEXT_PUBLIC_API_URL
    ? process.env.NEXT_PUBLIC_API_URL.replace(/^https?/, proto)
    : `${proto}://${window.location.hostname}:11443`
  return host
}

const LOG_COLORS: Array<[RegExp, string]> = [
  [/\[ERROR\]|error/i,        'text-red-400'],
  [/\[WARN\]|warn/i,          'text-yellow-400'],
  [/\[INFO\]|info/i,          'text-green-400'],
  [/\[Sector-Tail\]/,         'text-cyan-400'],
  [/joined the game/,         'text-emerald-400'],
  [/left the game/,           'text-orange-300'],
  [/issued server command/,   'text-purple-300'],
]

function lineColor(line: string): string {
  for (const [re, cls] of LOG_COLORS) {
    if (re.test(line)) return cls
  }
  return 'text-gray-300'
}

const MAX_LOGS = 2000
const RECONNECT_DELAY_MS = 4000
const STATUS_POLL_MS     = 3000

export default function ConsolePage() {
  const params   = useParams()
  const serverId = params.id as string
  const { t } = useI18n()

  const [logs,         setLogs]         = useState<string[]>([])
  const [cmd,          setCmd]          = useState('')
  const [cmdHistory,   setCmdHistory]   = useState<string[]>([])
  const [historyIdx,   setHistoryIdx]   = useState(-1)
  const [connected,    setConnected]    = useState(false)
  // [Fix④] サーバー状態を API ポーリングで管理
  const [serverStatus, setServerStatus] = useState<ServerStatus>(null)
  const [actionLoading, setActionLoading] = useState<'start'|'stop'|'restart'|null>(null)

  const wsRef          = useRef<WebSocket | null>(null)
  const logsEndRef     = useRef<HTMLDivElement>(null)
  const reconnectTimer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const pollTimer      = useRef<ReturnType<typeof setInterval> | null>(null)
  const unmountedRef   = useRef(false)
  const autoScroll     = useRef(true)

  // [Fix③] history メッセージフラグ — useEffect の依存配列に影響しない ref で管理
  const historyLoadedRef  = useRef(false)
  // [Fix③] serverStopped を ref でも保持してクロージャから最新値を参照できるようにする
  const serverStoppedRef  = useRef(false)

  // serverStatus から導出する boolean
  const serverStopped = serverStatus !== null &&
    (serverStatus === 'stopped' || serverStatus === 'crashed' || serverStatus === 'lost')
  const serverRunning = serverStatus === 'running'

  // [Fix④] API ポーリングでサーバー状態を同期
  const pollStatus = useCallback(async () => {
    if (unmountedRef.current) return
    try {
      const res = await serverApi.get(serverId)
      const status: ServerStatus = res.data?.status ?? null
      setServerStatus(status)

      // stopped/crashed になったら WebSocket 再接続タイマーも止める
      const isStopped = status === 'stopped' || status === 'crashed' || status === 'lost'
      serverStoppedRef.current = isStopped
      if (isStopped && reconnectTimer.current) {
        clearTimeout(reconnectTimer.current)
        reconnectTimer.current = null
      }
    } catch {
      // API エラーは無視（サーバー落ちている可能性もある）
    }
  }, [serverId])

  // [Fix③] connect の依存配列から serverStopped を除去
  // serverStoppedRef.current を参照することでクロージャ問題を回避
  const connect = useCallback(() => {
    if (unmountedRef.current) return
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) return

    const token  = Cookies.get('token') || ''
    const wsBase = getWsBase()
    const url    = `${wsBase}/api/console/${serverId}/ws?token=${token}`
    const ws     = new WebSocket(url)
    wsRef.current = ws

    ws.onopen = () => {
      if (unmountedRef.current) return
      setConnected(true)
    }

    ws.onclose = () => {
      if (unmountedRef.current) return
      setConnected(false)
      // [Fix③] serverStoppedRef で最新値を参照（クロージャの古い値問題を解消）
      if (!serverStoppedRef.current) {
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
          // [Fix③] historyLoadedRef が false のときのみ history を適用
          // connect() が再生成されても ref は変わらないため重複適用されない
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
          // WebSocket からの停止通知も状態に反映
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
  }, [serverId])  // [Fix③] serverStopped を依存配列から除去

  useEffect(() => {
    unmountedRef.current = false
    // [Fix③] マウント時のみ historyLoadedRef をリセット
    historyLoadedRef.current = false
    serverStoppedRef.current = false

    connect()
    pollStatus()

    // [Fix④] 定期的に API でサーバー状態をポーリング
    pollTimer.current = setInterval(pollStatus, STATUS_POLL_MS)

    return () => {
      unmountedRef.current = true
      if (reconnectTimer.current) clearTimeout(reconnectTimer.current)
      if (pollTimer.current)      clearInterval(pollTimer.current)
      wsRef.current?.close()
      wsRef.current = null
    }
  }, [connect, pollStatus])

  useEffect(() => {
    if (autoScroll.current) logsEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [logs])

  const sendCommand = (e: React.FormEvent) => {
    e.preventDefault()
    const trimmed = cmd.trim()
    if (!trimmed || !wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) return
    wsRef.current.send(JSON.stringify({ type: 'command', command: trimmed }))
    setCmdHistory(prev => [trimmed, ...prev.slice(0, 49)])
    setHistoryIdx(-1)
    setCmd('')
  }

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'ArrowUp') {
      e.preventDefault()
      const idx = Math.min(historyIdx + 1, cmdHistory.length - 1)
      setHistoryIdx(idx); setCmd(cmdHistory[idx] || '')
    } else if (e.key === 'ArrowDown') {
      e.preventDefault()
      const idx = Math.max(historyIdx - 1, -1)
      setHistoryIdx(idx); setCmd(idx === -1 ? '' : cmdHistory[idx] || '')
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

  // [Fix④] 操作ハンドラ — 完了後に pollStatus を呼んで即座にボタン状態を同期
  const handleStart = async (e: React.MouseEvent) => {
    e.preventDefault()
    if (actionLoading) return
    setActionLoading('start')
    setServerStatus('starting')
    try {
      await serverApi.start(serverId)
      toast.success(t('server_detail.start_success'))
      serverStoppedRef.current = false
      // 起動後に WS 再接続 + 状態ポーリング
      setTimeout(() => {
        historyLoadedRef.current = false
        connect()
        pollStatus()
      }, 2000)
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || t('server_detail.action_error'))
      await pollStatus()  // 失敗時も状態を復元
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
      toast.error(err?.response?.data?.detail || t('server_detail.action_error'))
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
      setTimeout(pollStatus, 3000)
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || t('server_detail.action_error'))
      await pollStatus()
    } finally {
      setActionLoading(null)
    }
  }

  // ボタン表示ロジック — serverStatus に基づく
  const isTransitioning = serverStatus === 'starting' || serverStatus === 'stopping'

  return (
    <AppLayout title={t('console.title')}>
      <div className="space-y-4">

        <BackButton serverId={serverId} />

        {/* ── ヘッダー ── */}
        <div className="flex items-center justify-between flex-wrap gap-2">
          <div className="flex items-center gap-3 flex-wrap">
            <Terminal size={20} className="text-gray-500" />
            <h2 className="font-black text-gray-800 dark:text-white">{t('console.title')}</h2>

            {/* [Fix④] ステータスバッジ — serverStatus 連動 */}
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
                {connected ? t('console.connected') : t('console.reconnecting')}
              </span>
            )}
          </div>

          <div className="flex gap-2 flex-wrap">
            {/* [Fix④] ボタン — serverStatus に完全連動 */}
            {serverStopped ? (
              <button
                onClick={handleStart}
                disabled={!!actionLoading}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl btn-puffy btn-puffy-green text-gray-700 font-bold text-xs disabled:opacity-50"
              >
                {actionLoading === 'start'
                  ? <RefreshCw size={12} className="animate-spin" />
                  : <Play size={12} />
                }
                {t('server.action.start')}
              </button>
            ) : isTransitioning ? (
              <span className="flex items-center gap-1.5 text-xs text-gray-400 font-semibold px-2 animate-pulse">
                <RefreshCw size={12} className="animate-spin" />
                {t('server_detail.processing')}
              </span>
            ) : (
              <>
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
              </>
            )}

            <button
              onClick={downloadLogs}
              disabled={logs.length === 0}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold text-gray-400 hover:bg-gray-100 dark:hover:bg-dream-surface transition-colors disabled:opacity-50"
            >
              <Download size={13} /> {t('console.save_logs')}
            </button>
            <button
              onClick={() => setLogs([])}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold text-gray-400 hover:bg-gray-100 dark:hover:bg-dream-surface transition-colors"
            >
              <Trash2 size={13} /> {t('console.clear')}
            </button>
          </div>
        </div>

        {/* ── コンソールウィンドウ ── */}
        <div className="card-puffy p-0 overflow-hidden">
          <div
            className="bg-gray-950 rounded-3xl p-4 min-h-96 max-h-[600px] overflow-y-auto font-mono text-sm"
            onScroll={e => {
              const el = e.currentTarget
              autoScroll.current = el.scrollHeight - el.scrollTop - el.clientHeight < 100
            }}
          >
            {serverStopped && logs.length === 0 ? (
              <p className="text-gray-500">{t('console.server_offline_hint')}</p>
            ) : logs.length === 0 ? (
              <p className="text-gray-600">
                {connected ? t('console.no_logs_connected') : t('console.no_logs_connecting')}
              </p>
            ) : (
              logs.map((line, i) => (
                <div
                  key={i}
                  className={`leading-relaxed whitespace-pre-wrap break-all ${lineColor(line)}`}
                >
                  {line}
                </div>
              ))
            )}
            <div ref={logsEndRef} />
          </div>
        </div>

        {/* ── コマンド入力 ── */}
        <form onSubmit={sendCommand} className="flex gap-3">
          <input
            value={cmd}
            onChange={e => setCmd(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={t('console.placeholder')}
            disabled={!connected}
            className="flex-1 px-4 py-3 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-mono font-semibold focus:outline-none focus:border-pastel-blue bg-white disabled:opacity-60"
          />
          <button
            type="submit"
            disabled={!connected}
            className="px-6 py-3 btn-puffy text-gray-700 font-bold rounded-2xl flex items-center gap-2 disabled:opacity-50"
          >
            <Send size={16} /> {t('common.send')}
          </button>
        </form>

        {cmdHistory.length > 0 && (
          <div className="flex flex-wrap gap-2">
            <span className="text-xs text-gray-400 font-semibold">{t('console.history')}</span>
            {cmdHistory.slice(0, 5).map((c, i) => (
              <button
                key={i}
                onClick={() => setCmd(c)}
                className="text-xs px-3 py-1 rounded-full bg-pastel-blue/20 text-blue-600 dark:text-blue-300 hover:bg-pastel-blue/40 font-mono transition-colors"
              >
                {c}
              </button>
            ))}
          </div>
        )}
      </div>
    </AppLayout>
  )
}
