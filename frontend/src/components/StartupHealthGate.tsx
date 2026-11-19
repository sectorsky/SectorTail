'use client'

/**
 * EN: Root application gate monitoring backend startup readiness and server connectivity failures.
 * JA: バックエンドの起動時ヘルスチェック状態と通信不能エラー (502 等) を監視し待機/オフライン画面を切り替えるゲート。
 */

import { ReactNode, useCallback, useEffect, useRef, useState } from 'react'
import { usePathname } from 'next/navigation'
import SystemStatusScreen, { type SystemStatusMode } from '@/components/SystemStatusScreen'
import { checkSystemHealth, getIsSystemRestarting } from '@/lib/api'

const POLL_INTERVAL_MS = 2500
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
 * EN: Wrap application routes to present dedicated Yumekawa status screens during startup or outages.
 * JA: 起動準備中およびサーバー停止/502 エラー時に専用画面を表示し、復帰検知で自動遷移するクライアントゲート。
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

  useEffect(() => {
    gateModeRef.current = gate.mode
  }, [gate.mode])

  // EN: Persist the last active application path so the offline fallback route can return accurately.
  // JA: オフラインページからの復旧時に元の画面へ戻れるよう直近アクセスパスを sessionStorage へ保存する。
  useEffect(() => {
    if (typeof window === 'undefined' || !pathname || isOfflineRoute) return
    try {
      const fullPath = `${pathname}${window.location.search || ''}`
      sessionStorage.setItem(LAST_PATH_STORAGE_KEY, fullPath)
    } catch {
      // EN: Ignore storage restrictions in private browsing environments.
      // JA: プライベートブラウザ等でストレージ利用が制限されている場合は無視する。
    }
  }, [pathname, isOfflineRoute])

  const runHealthProbe = useCallback(async (fromUnreachableEvent = false) => {
    if (isOfflineRoute || getIsSystemRestarting() || probeInFlightRef.current) return
    probeInFlightRef.current = true
    setChecking(true)
    try {
      const data = await checkSystemHealth()
      const validPayload = data && typeof data === 'object' && typeof data.status === 'string'
      if (!validPayload) {
        throw new Error('INVALID_HEALTH_PAYLOAD')
      }
      if (data.status === 'ok' && data.ready !== false) {
        const wasWaiting = gateModeRef.current !== 'ready'
        waitStartedAtRef.current = null
        setElapsedSec(0)
        setGate(READY_STATE)
        if (wasWaiting && typeof window !== 'undefined') {
          window.dispatchEvent(new CustomEvent('sectortail:server-recovered'))
        }
        return
      }
      if (waitStartedAtRef.current === null) {
        waitStartedAtRef.current = Date.now()
      }
      setGate((prev) => ({
        mode: 'starting',
        phase: String(data.phase || 'starting'),
        diagnostic: `status=${data.status}`,
        retryCount: prev.mode === 'ready' ? 1 : prev.retryCount + 1,
      }))
    } catch (err: any) {
      if (getIsSystemRestarting()) return
      if (waitStartedAtRef.current === null) {
        waitStartedAtRef.current = Date.now()
      }
      const status = err?.response?.status
      const code = status
        ? `HTTP ${status}`
        : String(err?.code || (fromUnreachableEvent ? 'GATEWAY_ERROR' : 'ERR_NETWORK'))
      setGate((prev) => ({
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

  // EN: Verify backend readiness on initial mount and subscribe to live API/browser outage signals.
  // JA: 初回マウント時のヘルス確認と、API 通信エラー・ブラウザ offline/online イベント購読を登録する。
  useEffect(() => {
    if (isOfflineRoute) return
    void runHealthProbe(false)

    const onUnreachable = (ev: Event) => {
      if (getIsSystemRestarting()) return
      const detailCode = String((ev as CustomEvent)?.detail?.code || 'HTTP 502')
      if (waitStartedAtRef.current === null) {
        waitStartedAtRef.current = Date.now()
      }
      setGate((prev) => ({
        mode: prev.mode === 'starting' ? 'starting' : 'offline',
        phase: prev.mode === 'starting' ? prev.phase : 'offline',
        diagnostic: detailCode,
        retryCount: prev.retryCount || 1,
      }))
      void runHealthProbe(true)
    }
    const onBrowserOffline = () => {
      if (getIsSystemRestarting()) return
      if (waitStartedAtRef.current === null) {
        waitStartedAtRef.current = Date.now()
      }
      setGate((prev) => ({
        mode: 'offline',
        phase: 'offline',
        diagnostic: 'NETWORK_OFFLINE',
        retryCount: prev.retryCount || 1,
      }))
    }
    const onBrowserOnline = () => {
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

  // EN: Poll health endpoint automatically while startup or offline gate screen is visible.
  // JA: 起動待機中またはオフライン画面の表示中は一定間隔で自動的にヘルスチェックを実行する。
  useEffect(() => {
    if (isOfflineRoute || gate.mode === 'ready') return
    const pollTimer = setInterval(() => {
      void runHealthProbe(false)
    }, POLL_INTERVAL_MS)
    const elapsedTimer = setInterval(() => {
      if (waitStartedAtRef.current !== null) {
        setElapsedSec(Math.max(0, Math.floor((Date.now() - waitStartedAtRef.current) / 1000)))
      }
    }, 1000)
    return () => {
      clearInterval(pollTimer)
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
      onRetryNow={() => void runHealthProbe(false)}
    />
  )
}
