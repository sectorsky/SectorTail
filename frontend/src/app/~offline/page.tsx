'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Dedicated PWA and Service Worker fallback page displayed on server outage or HTTP 502 errors.
 * JA: PWA 起動時やサーバー停止・502 等エラー時に Service Worker が表示する専用オフライン復旧ページ。
 */

import { useCallback, useEffect, useRef, useState } from 'react'
import SystemStatusScreen, { type SystemStatusMode } from '@/components/SystemStatusScreen'
import { checkSystemHealth } from '@/lib/api'

const POLL_INTERVAL_MS = 2500
const LAST_PATH_STORAGE_KEY = 'sectortail-last-path'

function resolveReturnPath(): string {
  if (typeof window === 'undefined') return '/dashboard'
  try {
    const saved = sessionStorage.getItem(LAST_PATH_STORAGE_KEY) || ''
    if (saved.startsWith('/') && !saved.startsWith('//') && saved !== '/~offline') {
      return saved
    }
  } catch {
    // EN: Fallback to dashboard if sessionStorage access fails.
    // JA: sessionStorage が参照できない場合は既定のダッシュボードへ遷移する。
  }
  return '/dashboard'
}

/**
 * EN: OfflineRoutePage renders the dedicated server-down UI and redirects upon health recovery.
 * JA: サーバー停止時専用オフライン UI を描画し、再起動およびヘルス復旧を検知して元画面へ復帰します。
 */
export default function OfflineRoutePage() {
  const [mode, setMode] = useState<SystemStatusMode>('offline')
  const [phase, setPhase] = useState<string>('offline')
  const [diagnostic, setDiagnostic] = useState<string>('OFFLINE')
  const [retryCount, setRetryCount] = useState(0)
  const [elapsedSec, setElapsedSec] = useState(0)
  const [checking, setChecking] = useState(false)
  const startedAtRef = useRef<number | null>(null)
  const probingRef = useRef(false)

  const checkRecovery = useCallback(async () => {
    if (probingRef.current) return
    probingRef.current = true
    setChecking(true)
    try {
      const data = await checkSystemHealth()
      const valid = data && typeof data === 'object' && typeof data.status === 'string'
      if (!valid) {
        throw new Error('INVALID_HEALTH_PAYLOAD')
      }
      if (data.status === 'ok' && data.ready !== false) {
        window.location.replace(resolveReturnPath())
        return
      }
      setMode('starting')
      setPhase(String(data.phase || 'starting'))
      setDiagnostic(`status=${data.status}`)
      setRetryCount((c) => c + 1)
    } catch (err: any) {
      const status = err?.response?.status
      setMode('offline')
      setPhase('offline')
      setDiagnostic(status ? `HTTP ${status}` : String(err?.code || 'ERR_NETWORK'))
      setRetryCount((c) => c + 1)
    } finally {
      probingRef.current = false
      setChecking(false)
    }
  }, [])

  useEffect(() => {
    startedAtRef.current = Date.now()
    void checkRecovery()
    const pollId = setInterval(() => {
      void checkRecovery()
    }, POLL_INTERVAL_MS)
    const elapsedId = setInterval(() => {
      if (startedAtRef.current !== null) {
        setElapsedSec(Math.max(0, Math.floor((Date.now() - startedAtRef.current) / 1000)))
      }
    }, 1000)
    const onOnline = () => void checkRecovery()
    window.addEventListener('online', onOnline)
    return () => {
      clearInterval(pollId)
      clearInterval(elapsedId)
      window.removeEventListener('online', onOnline)
    }
  }, [checkRecovery])

  return (
    <SystemStatusScreen
      mode={mode}
      phase={phase}
      diagnostic={diagnostic}
      retryCount={retryCount}
      elapsedSec={elapsedSec}
      checking={checking}
      onRetryNow={() => void checkRecovery()}
    />
  )
}
