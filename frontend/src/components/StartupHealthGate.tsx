'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Root application gate monitoring backend startup readiness and connectivity failures with backoff polling.
 * JA: バックエンドの起動待機および通信エラーをバックオフポーリングで監視し待機画面を切り替えるゲート。
 */
import { Fragment, ReactNode, useCallback, useEffect, useRef, useState } from 'react'
import { usePathname } from 'next/navigation'
import SystemStatusScreen, { type SystemStatusMode } from '@/components/SystemStatusScreen'
import { OverlayRootContext } from '@/components/ui/overlayRoot'
import { checkSystemHealth, getIsSystemRestarting } from '@/lib/api'

const MIN_POLL_MS = 2500
const MAX_POLL_MS = 10000
const LAST_PATH_STORAGE_KEY = 'sectortail-last-path'
// EN: A page opened this shortly before an outage may have failed to load, so it is loaded again afterwards.
// JA: 接続が切れる直前のこの時間内に開いたページは、読み込みに失敗している場合があるため、復旧後に読み込み直す。
const PAGE_LOAD_MS = 5000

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
  const pageOpenedAtRef = useRef(0)
  const [pageKey, setPageKey] = useState(0)
  const [reached, setReached] = useState(false)

  useEffect(() => {
    pageOpenedAtRef.current = Date.now()
  }, [pathname, pageKey])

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
        const waitedSince = waitStartedAtRef.current
        waitStartedAtRef.current = null
        nextDelayMsRef.current = MIN_POLL_MS
        setElapsedSec(0)
        setGate(READY_STATE)
        setReached(true)
        if (wasWaiting && waitedSince !== null && waitedSince - pageOpenedAtRef.current < PAGE_LOAD_MS) {
          setPageKey((key) => key + 1)
        }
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

    // EN: One slow or failed request does not mean the server is down, so leave the decision to the health probe.
    // JA: 1 件の遅延や失敗だけでは、サーバーが止まったとは限らないため、判断はヘルスチェックに任せる。
    const onUnreachable = () => {
      if (getIsSystemRestarting()) return
      nextDelayMsRef.current = MIN_POLL_MS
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

  const waitingFor = isOfflineRoute || gate.mode === 'ready' || getIsSystemRestarting() ? null : gate.mode

  // EN: The page stays in place under the waiting screen, so open dialogs and unsaved input are still there afterwards.
  //     A page that has never reached the server has nothing to keep, and would take the missing answers for a sign-out.
  // JA: ページは待機画面の下にそのまま残す。開いていたダイアログや入力中の内容は、復旧後もそのまま使える。
  //     一度もサーバーに接続できていないページは残すものがなく、応答がないことをログアウトと誤解するため、表示しない。
  return (
    <>
      {(reached || !waitingFor) && <Fragment key={pageKey}>{children}</Fragment>}
      {waitingFor && (
        <Cover>
          <SystemStatusScreen
            mode={waitingFor}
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
        </Cover>
      )}
    </>
  )
}

/**
 * EN: Covers everything, including dialogs, and keeps the keyboard away from what lies underneath. Only a native modal
 *     dialog does both without knowing how the page is built.
 * JA: ダイアログも含めて全体を覆い、下にある画面をキーボードでも操作できないようにする。ページの作りに関係なく両方を
 *     満たせるのは、ブラウザ標準のモーダルダイアログだけである。
 */
function Cover({ children }: { children: ReactNode }) {
  const [dialog, setDialog] = useState<HTMLDialogElement | null>(null)
  useEffect(() => {
    if (!dialog) return
    const focused = document.activeElement
    // EN: Browsers close a modal dialog on the second Escape even when the first one was refused.
    // JA: ブラウザは、1 回目の Escape を無効にしても、2 回目でモーダルダイアログを閉じる。
    const reopen = () => dialog.showModal()
    // EN: Dialogs of the page underneath listen for Escape on the document or the window. Keys pressed here end at the
    //     document, and those pressed while nothing is focused do not get anywhere.
    // JA: 下にあるページのダイアログは、document や window で Escape を待ち受けている。ここで押したキーは document で
    //     止め、何も選択されていないときに押したキーは、どこにも届かないようにする。
    const keepKeys = (event: KeyboardEvent) => event.stopPropagation()
    const dropKeys = (event: KeyboardEvent) => {
      if (dialog.contains(event.target as Node)) return
      event.stopPropagation()
      if (event.key === 'Escape') event.preventDefault()
    }
    dialog.showModal()
    dialog.addEventListener('close', reopen)
    document.addEventListener('keydown', keepKeys)
    window.addEventListener('keydown', dropKeys, true)
    return () => {
      dialog.removeEventListener('close', reopen)
      document.removeEventListener('keydown', keepKeys)
      window.removeEventListener('keydown', dropKeys, true)
      dialog.close()
      if (focused instanceof HTMLElement && focused.isConnected) focused.focus({ preventScroll: true })
    }
  }, [dialog])
  return (
    <dialog
      ref={setDialog}
      tabIndex={-1}
      onCancel={(event) => event.preventDefault()}
      className="m-0 h-full max-h-none w-full max-w-none overflow-y-auto border-0 bg-transparent p-0 outline-none"
    >
      <OverlayRootContext.Provider value={dialog}>{children}</OverlayRootContext.Provider>
    </dialog>
  )
}
