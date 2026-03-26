'use client'
import { useEffect, useRef, useState, useCallback } from 'react'
import { useParams } from 'next/navigation'
import AppLayout from '@/components/layout/AppLayout'
import BackButton from '@/components/BackButton'
import Cookies from 'js-cookie'
import { Terminal, Trash2, Download, Play, Square, RotateCcw, RefreshCw } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { serverApi, consoleApi } from '@/lib/api'
import toast from 'react-hot-toast'
import ConsoleViewer from '@/components/console/ConsoleViewer'
import ConsoleInput from '@/components/console/ConsoleInput'

type ServerStatus = 'running' | 'stopped' | 'starting' | 'stopping' | 'crashed' | 'lost' | null

function getWsBase(): string {
  if (typeof window === 'undefined') return 'ws://localhost:11443'
  const proto = window.location.protocol === 'https:' ? 'wss' : 'ws'
  const host = process.env.NEXT_PUBLIC_API_URL
    ? process.env.NEXT_PUBLIC_API_URL.replace(/^https?/, proto)
    : `${proto}://${window.location.hostname}:11443`
  return host
}

const MAX_LOGS = 2000
const RECONNECT_DELAY_MS = 4000
const STATUS_POLL_MS     = 3000

export default function ConsolePage() {
  const params   = useParams()
  const serverId = params.id as string
  const { t } = useI18n()

  const [logs,         setLogs]         = useState<string[]>([])
  const [connected,    setConnected]    = useState(false)
  const [serverStatus, setServerStatus] = useState<ServerStatus>(null)
  const [serverType,   setServerType]   = useState<string>('vanilla')
  const [actionLoading, setActionLoading] = useState<'start'|'stop'|'restart'|null>(null)

  const wsRef          = useRef<WebSocket | null>(null)
  const reconnectTimer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const pollTimer      = useRef<ReturnType<typeof setInterval> | null>(null)
  const unmountedRef   = useRef(false)

  const historyLoadedRef  = useRef(false)
  const serverStoppedRef  = useRef(false)
  const prevStatusRef     = useRef<ServerStatus>(null)

  const serverStopped = serverStatus !== null &&
    (serverStatus === 'stopped' || serverStatus === 'crashed' || serverStatus === 'lost')

  const connect = useCallback(() => {
    if (unmountedRef.current) return
    if (wsRef.current && (wsRef.current.readyState === WebSocket.OPEN || wsRef.current.readyState === WebSocket.CONNECTING)) return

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
  }, [serverId])

  const pollStatus = useCallback(async () => {
    if (unmountedRef.current) return
    try {
      const res = await serverApi.get(serverId)
      const status: ServerStatus = res.data?.status ?? null
      setServerStatus(status)
      setServerType(res.data?.server_type ?? 'vanilla')

      const isStopped = status === 'stopped' || status === 'crashed' || status === 'lost'
      serverStoppedRef.current = isStopped

      // ステータスが stopped -> starting に変わった場合、再接続を試みる
      if (prevStatusRef.current && prevStatusRef.current !== 'starting' && status === 'starting') {
         historyLoadedRef.current = false
         setLogs([]) // ログをクリア
         if (wsRef.current) {
           wsRef.current.close()
           wsRef.current = null
         }
         connect()
      }
      prevStatusRef.current = status

      if (isStopped && reconnectTimer.current) {
        clearTimeout(reconnectTimer.current)
        reconnectTimer.current = null
      }
    } catch {
    }
  }, [serverId, connect])

  useEffect(() => {
    unmountedRef.current = false
    historyLoadedRef.current = false
    serverStoppedRef.current = false

    connect()
    pollStatus()

    pollTimer.current = setInterval(pollStatus, STATUS_POLL_MS)

    return () => {
      unmountedRef.current = true
      if (reconnectTimer.current) clearTimeout(reconnectTimer.current)
      if (pollTimer.current)      clearInterval(pollTimer.current)
      wsRef.current?.close()
      wsRef.current = null
    }
  }, [connect, pollStatus])

  const handleSendCommand = (cmd: string) => {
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
      if (wsRef.current) {
        wsRef.current.close()
        wsRef.current = null
      }
      setTimeout(() => {
        connect()
        pollStatus()
      }, 2000)
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || t('server_detail.action_error'))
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
      setLogs([])
      historyLoadedRef.current = false
      if (wsRef.current) {
        wsRef.current.close()
        wsRef.current = null
      }
      setTimeout(() => {
        connect()
        pollStatus()
      }, 3000)
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || t('server_detail.action_error'))
      await pollStatus()
    } finally {
      setActionLoading(null)
    }
  }

  const isTransitioning = serverStatus === 'starting' || serverStatus === 'stopping'

  return (
    <AppLayout title={t('console.title')}>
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
                {connected ? t('console.connected') : t('console.reconnecting')}
              </span>
            )}
          </div>

          <div className="flex gap-2 flex-wrap">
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
              onClick={clearLogs}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold text-gray-400 hover:bg-gray-100 dark:hover:bg-dream-surface transition-colors"
            >
              <Trash2 size={13} /> {t('console.clear')}
            </button>
          </div>
        </div>

        <ConsoleViewer logs={logs} serverStopped={serverStopped} connected={connected} serverType={serverType} />

        <ConsoleInput onSendCommand={handleSendCommand} connected={connected} />

      </div>
    </AppLayout>
  )
}
