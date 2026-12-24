'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook managing live WebSocket console streaming, HTTP polling fallback, lifecycle controls, and log actions.
 * JA: ライブコンソールの WebSocket 接続、HTTP ポーリングフォールバック、サーバー起動/停止操作、およびログ操作を担うカスタムフック。
 */

import { useCallback, useEffect, useRef, useState } from 'react'
import toast from 'react-hot-toast'

import {
  appendConsoleLog,
  buildConsoleWsUrl,
  clearIntervalRef,
  clearTimeoutRef,
  type ConsoleServerStatus,
  deriveConsoleServerMeta,
  extractHttpLogLines,
  isStoppedServerStatus,
  parseConsoleWsEvent,
  RECONNECT_DELAY_MS,
  STATUS_POLL_MS,
  WS_RETRY_MS,
} from '@/hooks/consoleConnectionUtils'
import { useConsoleActions } from '@/hooks/useConsoleActions'
import { consoleApi, getWsBase, serverApi } from '@/lib/api'
import { isProxyServerType } from '@/lib/serverTypes'
import { extractErrorMessage } from '@/lib/utils'

export type { ConsoleServerStatus }

export function useConsoleConnection(
  serverId: string,
  t: (key: string, params?: Record<string, string | number>) => string,
) {
  const [logs, setLogs] = useState<string[]>([])
  const [connected, setConnected] = useState(false)
  const [wsFallback, setWsFallback] = useState(false)
  const [serverStatus, setServerStatus] = useState<ConsoleServerStatus>(null)
  const [serverType, setServerType] = useState<string>('vanilla')
  const [jarReady, setJarReady] = useState<boolean>(false)
  const [eulaAccepted, setEulaAccepted] = useState<boolean>(false)
  const [metaLoaded, setMetaLoaded] = useState<boolean>(false)

  const wsRef = useRef<WebSocket | null>(null)
  const connectingRef = useRef(false)
  const reconnectTimer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const pollTimer = useRef<ReturnType<typeof setInterval> | null>(null)
  const unmountedRef = useRef(false)
  const wsFallbackRef = useRef(false)
  const wsAttemptsRef = useRef(0)
  const wasConnectedRef = useRef(false)
  const fallbackToastRef = useRef(false)
  const logPollTimer = useRef<ReturnType<typeof setInterval> | null>(null)
  const wsConnectTimeout = useRef<ReturnType<typeof setTimeout> | null>(null)
  const wsRetryTimer = useRef<ReturnType<typeof setInterval> | null>(null)
  const tryReconnectWsRef = useRef<() => void>(() => {})
  const historyLoadedRef = useRef(false)
  const serverStoppedRef = useRef(false)
  const prevStatusRef = useRef<ConsoleServerStatus>(null)

  const serverStopped = isStoppedServerStatus(serverStatus)

  const stopLogPolling = useCallback(() => clearIntervalRef(logPollTimer), [])
  const stopWsRetry = useCallback(() => clearIntervalRef(wsRetryTimer), [])

  const refreshLogsHttp = useCallback(async () => {
    if (unmountedRef.current) return
    try {
      const res = await consoleApi.getLogs(serverId, 500)
      setLogs(extractHttpLogLines(res.data))
    } catch { /* retry on next tick */ }
  }, [serverId])

  const enterHttpFallback = useCallback(() => {
    if (wsFallbackRef.current || unmountedRef.current) return
    wsFallbackRef.current = true
    setWsFallback(true)
    setConnected(false)
    if (!fallbackToastRef.current) {
      fallbackToastRef.current = true
      toast(t('console.ws_fallback'))
    }
    void refreshLogsHttp()
    stopLogPolling()
    logPollTimer.current = setInterval(() => { void refreshLogsHttp() }, STATUS_POLL_MS)
    stopWsRetry()
    wsRetryTimer.current = setInterval(() => { tryReconnectWsRef.current() }, WS_RETRY_MS)
  }, [refreshLogsHttp, stopLogPolling, stopWsRetry, t])

  const resetWsFallback = useCallback(() => {
    wsFallbackRef.current = false
    wsAttemptsRef.current = 0
    setWsFallback(false)
    stopLogPolling()
    stopWsRetry()
  }, [stopLogPolling, stopWsRetry])

  const connect = useCallback(async (opts?: { ignoreFallback?: boolean }) => {
    if (wsFallbackRef.current && !opts?.ignoreFallback) return
    if (unmountedRef.current || connectingRef.current) return
    if (wsRef.current && (wsRef.current.readyState === WebSocket.OPEN || wsRef.current.readyState === WebSocket.CONNECTING)) return

    connectingRef.current = true
    let ticket = ''
    try {
      const ticketRes = await consoleApi.issueWsTicket(serverId)
      ticket = String(ticketRes.data?.ticket || '')
    } catch (err: any) {
      connectingRef.current = false
      if (unmountedRef.current) return
      const status = err?.response?.status
      if (status === 401 || status === 403) {
        setConnected(false)
        clearTimeoutRef(reconnectTimer)
        toast.error(extractErrorMessage(err, t('console.ws_ticket_failed'), t))
        return
      }
      if (!serverStoppedRef.current) {
        wsAttemptsRef.current += 1
        if (wsAttemptsRef.current >= 2) {
          enterHttpFallback()
          return
        }
        reconnectTimer.current = setTimeout(() => {
          if (!unmountedRef.current) void connect()
        }, RECONNECT_DELAY_MS)
      }
      return
    }
    connectingRef.current = false
    if (unmountedRef.current || !ticket) return
    if (wsFallbackRef.current && !opts?.ignoreFallback) return
    if (wsRef.current && (wsRef.current.readyState === WebSocket.OPEN || wsRef.current.readyState === WebSocket.CONNECTING)) return

    const ws = new WebSocket(buildConsoleWsUrl(getWsBase(), serverId, ticket))
    wsRef.current = ws
    wsConnectTimeout.current = setTimeout(() => {
      if (ws.readyState === WebSocket.CONNECTING) ws.close()
    }, 8000)

    ws.onopen = () => {
      if (unmountedRef.current) return
      wsAttemptsRef.current = 0
      wasConnectedRef.current = true
      clearTimeoutRef(wsConnectTimeout)
      if (wsFallbackRef.current) {
        resetWsFallback()
        historyLoadedRef.current = false
        setLogs([])
        toast(t('console.ws_restored'))
      }
      setConnected(true)
    }

    ws.onclose = (ev: CloseEvent) => {
      clearTimeoutRef(wsConnectTimeout)
      if (ev && (ev.code === 4001 || ev.code === 4003)) { setConnected(false); return }
      if (ev && ev.code === 4004) {
        serverStoppedRef.current = true
        setServerStatus('stopped')
        setConnected(false)
        // EN: Show how the last run ended, which explains a crash without opening another page.
        // JA: 前回の終わり方を表示し、別の画面を開かなくてもクラッシュの様子が分かるようにする。
        void refreshLogsHttp()
        return
      }
      if (unmountedRef.current) return
      if (wasConnectedRef.current) {
        wasConnectedRef.current = false
        toast(t('console.ws_disconnected'))
      }
      setConnected(false)
      if (!serverStoppedRef.current) {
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
      const evt = parseConsoleWsEvent(e.data)
      if (!evt) return
      if (evt.type === 'history') {
        if (!historyLoadedRef.current) {
          historyLoadedRef.current = true
          setLogs(evt.messages)
        }
        return
      }
      if (evt.type === 'log') {
        setLogs((prev) => appendConsoleLog(prev, evt.message))
        return
      }
      if (evt.type === 'server_stopped') {
        serverStoppedRef.current = true
        setServerStatus('stopped')
        setConnected(false)
        clearTimeoutRef(reconnectTimer)
      }
    }
  }, [enterHttpFallback, refreshLogsHttp, resetWsFallback, serverId, t])

  const tryReconnectWs = useCallback(() => {
    if (unmountedRef.current || !wsFallbackRef.current || serverStoppedRef.current) return
    if (wsRef.current && (wsRef.current.readyState === WebSocket.OPEN || wsRef.current.readyState === WebSocket.CONNECTING)) return
    connect({ ignoreFallback: true })
  }, [connect])

  useEffect(() => {
    tryReconnectWsRef.current = tryReconnectWs
  }, [tryReconnectWs])

  const pollStatus = useCallback(async () => {
    if (unmountedRef.current) return
    try {
      const res = await serverApi.get(serverId)
      const meta = deriveConsoleServerMeta(res.data)
      setServerStatus(meta.status)
      setServerType(meta.serverType)
      setJarReady(meta.jarReady)
      setEulaAccepted(meta.eulaAccepted)
      setMetaLoaded(true)

      const isStopped = isStoppedServerStatus(meta.status)
      serverStoppedRef.current = isStopped
      // EN: The server is started from the page header, so detect a launch here even when it finishes between two polls.
      // JA: 起動はページ上部のボタンから行われるため、確認の合間に起動が終わった場合もここで検知する。
      const previous = prevStatusRef.current
      const launched = previous !== null && !isStopped
        && (isStoppedServerStatus(previous) || (previous !== 'starting' && meta.status === 'starting'))
      const socketState = wsRef.current?.readyState
      const socketAlive = socketState === WebSocket.OPEN || socketState === WebSocket.CONNECTING
      if (launched || (previous !== null && !isStopped && !socketAlive && !wsFallbackRef.current)) {
        historyLoadedRef.current = false
        setLogs([])
        wsRef.current?.close()
        wsRef.current = null
        resetWsFallback()
        connect()
      }
      prevStatusRef.current = meta.status
      if (isStopped) clearTimeoutRef(reconnectTimer)
    } catch {
      setMetaLoaded(true)
    }
  }, [connect, resetWsFallback, serverId])

  useEffect(() => {
    unmountedRef.current = false
    historyLoadedRef.current = false
    serverStoppedRef.current = false
    connect()
    void pollStatus()
    pollTimer.current = setInterval(pollStatus, STATUS_POLL_MS)

    const onVisibilityChange = () => {
      if (document.visibilityState === 'visible') tryReconnectWsRef.current()
    }
    const onOnline = () => tryReconnectWsRef.current()
    document.addEventListener('visibilitychange', onVisibilityChange)
    window.addEventListener('online', onOnline)

    return () => {
      unmountedRef.current = true
      clearTimeoutRef(reconnectTimer)
      clearIntervalRef(pollTimer)
      clearTimeoutRef(wsConnectTimeout)
      document.removeEventListener('visibilitychange', onVisibilityChange)
      window.removeEventListener('online', onOnline)
      stopLogPolling()
      stopWsRetry()
      wsRef.current?.close()
      wsRef.current = null
    }
  }, [connect, pollStatus, stopLogPolling, stopWsRetry])

  const handleSendCommand = async (cmd: string) => {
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

  const actions = useConsoleActions({
    serverId,
    t,
    logs,
    setLogs,
  })

  return {
    logs,
    connected,
    wsFallback,
    serverStatus,
    serverType,
    isProxy: isProxyServerType(serverType),
    serverStopped,
    isStarting: serverStatus === 'starting',
    isStopping: serverStatus === 'stopping',
    isTransitioning: serverStatus === 'starting' || serverStatus === 'stopping',
    canInteract: connected || serverStatus === 'running',
    jarReady,
    eulaAccepted,
    metaLoaded,
    handleSendCommand,
    ...actions,
  }
}
