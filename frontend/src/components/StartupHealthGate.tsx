'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Root application gate monitoring backend startup readiness and connectivity failures with backoff polling.
 * JA: バックエンドの起動待機および通信エラーをバックオフポーリングで監視し待機画面を切り替えるゲート。
 */
import { ReactNode, useCallback, useEffect, useRef, useState } from 'react'
import { usePathname } from 'next/navigation'
import SystemStatusScreen, { type SystemStatusMode } from '@/components/SystemStatusScreen'
import { checkSystemHealth, getIsSystemRestarting } from '@/lib/api'

const MIN_POLL_MS = 2500
const MAX_POLL_MS = 10000
const LAST_PATH_STORAGE_KEY = 'sectortail-last-path'

interface GateState {
  mode: 'ready' | SystemStatusMode
  phase: string
  diagnostic: string
  retryCount: number
}

const READY_STATE: GateState = {
  mode: 'ready',
  phase: 'ready',
  diagnostic: '',
  retryCount: 0,
}

/**
 * EN: Wrap routes to present pastel status screens during startup or outages with adaptive backoff recovery.
 * JA: 起動準備中や接続不能時に待機画面を描画し、段階的バックオフで負荷を抑えつつ自動復旧検知を行う。
 */
export default function StartupHealthGate({ children }: { children: ReactNode }) {
  const pathname = usePathname()
  const isOfflineRoute = pathname === '/~offline'

  const [gate, setGate] = useState<GateState>(READY_STATE)
  const [checking, setChecking] = useState(false)
  const [elapsedSec, setElapsedSec] = useState(0)
  const gateModeRef = useRef<GateState['mode']>('ready')
  const probeInFlightRef = useRef(false)
  const waitStartedAtRef = useRef<number | null>(null)
  const nextDelayMsRef = useRef<number>(MIN_POLL_MS)

  useEffect(() => {
    gateModeRef.current = gate.mode
  }, [gate.mode])

  useEffect(() => {
    if (typeof window === 'undefined' || !pathname || isOfflineRoute) return
    try {
      const fullPath = `${pathname}${window.location.search || ''}`
      sessionStorage.setItem(LAST_PATH_STORAGE_KEY, fullPath)
    } catch {
      // EN: Ignore storage restrictions cleanly. JA: ストレージ利用制限時は無視。
    }
  }, [pathname, isOfflineRoute])

  const runHealthProbe = useCallback(async (fromUnreachableEvent = false) => {
    if (isOfflineRoute || getIsSystemRestarting() || probeInFlightRef.current) return
    probeInFlightRef.current = true
    setChecking(true)
    try {
      const data = await checkSystemHealth()
      const validPayload = data && typeof data === 'object' && typeof data.status === 'string'
      if (!validPayload) throw new Error('INVALID_HEALTH_PAYLOAD')

      if (data.status === 'ok' && data.ready !== false) {
        const wasWaiting = gateModeRef.current !== 'ready'
        waitStartedAtRef.current = null
        nextDelayMsRef.current = MIN_POLL_MS
        setElapsedSec(0)
        setGate(READY_STATE)
        if (wasWaiting && typeof window !== 'undefined') {
          window.dispatchEvent(new CustomEvent('sectortail:server-recovered'))
        }
        return
      }
      if (waitStartedAtRef.current === null) waitStartedAtRef.current = Date.now()
      setGate(prev => ({
        mode: 'starting',
        phase: String(data.phase || 'starting'),
        diagnostic: `status=${data.status}`,
        retryCount: prev.mode === 'ready' ? 1 : prev.retryCount + 1,
      }))
    } catch (err: any) {
      if (getIsSystemRestarting()) return
      if (waitStartedAtRef.current === null) waitStartedAtRef.current = Date.now()
      const status = err?.response?.status
      const code = status
        ? `HTTP ${status}`
        : String(err?.code || (fromUnreachableEvent ? 'GATEWAY_ERROR' : 'ERR_NETWORK'))
      setGate(prev => ({
        mode: 'offline',
        phase: 'offline',
        diagnostic: code,
        retryCount: prev.mode === 'ready' ? 1 : prev.retryCount + 1,
      }))
    } finally {
      probeInFlightRef.current = false
      setChecking(false)
    }
  }, [isOfflineRoute])

  useEffect(() => {
    if (isOfflineRoute) return
    void runHealthProbe(false)

    const onUnreachable = (ev: Event) => {
      if (getIsSystemRestarting()) return
      const detailCode = String((ev as CustomEvent)?.detail?.code || 'HTTP 502')
      if (waitStartedAtRef.current === null) waitStartedAtRef.current = Date.now()
      nextDelayMsRef.current = MIN_POLL_MS
      setGate(prev => ({
        mode: prev.mode === 'starting' ? 'starting' : 'offline',
        phase: prev.mode === 'starting' ? prev.phase : 'offline',
        diagnostic: detailCode,
        retryCount: prev.retryCount || 1,
      }))
      void runHealthProbe(true)
    }
    const onBrowserOffline = () => {
      if (getIsSystemRestarting()) return
      if (waitStartedAtRef.current === null) waitStartedAtRef.current = Date.now()
      nextDelayMsRef.current = MIN_POLL_MS
      setGate(prev => ({
        mode: 'offline',
        phase: 'offline',
        diagnostic: 'NETWORK_OFFLINE',
        retryCount: prev.retryCount || 1,
      }))
    }
    const onBrowserOnline = () => {
      nextDelayMsRef.current = MIN_POLL_MS
      void runHealthProbe(false)
    }

    window.addEventListener('sectortail:server-unreachable', onUnreachable)
    window.addEventListener('offline', onBrowserOffline)
    window.addEventListener('online', onBrowserOnline)
    return () => {
      window.removeEventListener('sectortail:server-unreachable', onUnreachable)
      window.removeEventListener('offline', onBrowserOffline)
      window.removeEventListener('online', onBrowserOnline)
    }
  }, [isOfflineRoute, runHealthProbe])

  useEffect(() => {
    if (isOfflineRoute || gate.mode === 'ready') return
    let active = true
    let pollTimer: ReturnType<typeof setTimeout> | null = null
    nextDelayMsRef.current = MIN_POLL_MS

    const scheduleNext = () => {
      if (!active) return
      const waitMs = nextDelayMsRef.current
      nextDelayMsRef.current = Math.min(MAX_POLL_MS, waitMs * 2)
      pollTimer = setTimeout(async () => {
        await runHealthProbe(false)
        scheduleNext()
      }, waitMs)
    }
    scheduleNext()

    const elapsedTimer = setInterval(() => {
      if (waitStartedAtRef.current !== null) {
        setElapsedSec(Math.max(0, Math.floor((Date.now() - waitStartedAtRef.current) / 1000)))
      }
    }, 1000)

    return () => {
      active = false
      if (pollTimer) clearTimeout(pollTimer)
      clearInterval(elapsedTimer)
    }
  }, [isOfflineRoute, gate.mode, runHealthProbe])

  if (isOfflineRoute || gate.mode === 'ready' || getIsSystemRestarting()) {
    return <>{children}</>
  }

  return (
    <SystemStatusScreen
      mode={gate.mode}
      phase={gate.phase}
      diagnostic={gate.diagnostic}
      retryCount={gate.retryCount}
      elapsedSec={elapsedSec}
      checking={checking}
      onRetryNow={() => {
        nextDelayMsRef.current = MIN_POLL_MS
        void runHealthProbe(false)
      }}
    />
  )
}
