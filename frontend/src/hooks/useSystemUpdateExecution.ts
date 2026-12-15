'use client';
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook executing system update installation workflows, rollback checkpoints, and progress monitoring.
 * JA: システム更新のインストール、ロールバックチェックポイント、および進捗監視を実行するカスタムフック。
 */

import { useCallback, useEffect, useRef, useState } from 'react'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'
import {
  applySystemUpdate,
  applySystemUpdateZip,
  checkSystemHealth,
  getSystemUpdateStatus,
  rollbackSystemUpdate,
  setSystemRestarting,
} from '@/lib/api'
import { pauseNotificationPolling, resumeNotificationPolling } from '@/lib/notificationStore'
import { isReauthCancelled } from '@/lib/reauth'
import { extractErrorMessage } from '@/lib/utils'
import type { SystemUpdateJobStatus } from '@/types'

export type UpdateActionKind = 'online' | 'manual_zip' | 'rollback'
export type ExecutionPhase = 'idle' | 'starting' | 'running' | 'restarting' | 'reloading' | 'failed'

export interface ConfirmModalRequest {
  kind: UpdateActionKind
  currentVersion: string
  targetVersion: string
  filename?: string
  uploadToken?: string
}

const STATUS_POLL_MS = 1500
const HEALTH_POLL_MS = 2500
const POST_COMPLETION_GRACE_MS = 4500
const POST_DISCONNECT_GRACE_MS = 2500
const REQUIRED_HEALTH_STREAK = 2

export async function clearCachesAndReload(): Promise<void> {
  try {
    if (typeof window !== 'undefined' && 'caches' in window && window.caches) {
      const keys = await window.caches.keys()
      await Promise.all(keys.map((k) => window.caches.delete(k)))
    }
  } catch {
    // 非セキュアコンテキスト (LAN HTTP 等) で caches が利用不可の場合は無視
  }
  try {
    if (typeof navigator !== 'undefined' && 'serviceWorker' in navigator && navigator.serviceWorker) {
      const regs = await navigator.serviceWorker.getRegistrations()
      await Promise.all(regs.map((reg) => reg.update().catch(() => {})))
    }
  } catch {
    // SW 非対応環境では無視 (手動 register は AGENTS.md 規約により禁止)
  }
  if (typeof window !== 'undefined') {
    window.location.reload()
  }
}

export function useSystemUpdateExecution(options: {
  isAdmin: boolean
  onRefreshCheck?: () => Promise<unknown>
}) {
  const { isAdmin, onRefreshCheck } = options
  const { t } = useI18n()

  const [confirmRequest, setConfirmRequest] = useState<ConfirmModalRequest | null>(null)
  const [phase, setPhase] = useState<ExecutionPhase>('idle')
  const [job, setJob] = useState<SystemUpdateJobStatus | null>(null)
  const [restartElapsedSec, setRestartElapsedSec] = useState(0)
  const restartGraceMsRef = useRef<number>(POST_COMPLETION_GRACE_MS)
  const expectedVersionRef = useRef<string | null>(null)

  const enterRestarting = useCallback((fromCompletedState: boolean) => {
    restartGraceMsRef.current = fromCompletedState ? POST_COMPLETION_GRACE_MS : POST_DISCONNECT_GRACE_MS
    setSystemRestarting(true)
    pauseNotificationPolling()
    setRestartElapsedSec(0)
    setPhase('restarting')
  }, [])

  // ページ表示時に既に更新/ロールバックジョブが進行中であれば自動アタッチする
  useEffect(() => {
    if (!isAdmin) return
    let cancelled = false
    getSystemUpdateStatus({ silent: true })
      .then((st) => {
        if (!cancelled && st.status === 'running') {
          setJob(st)
          setSystemRestarting(true)
          pauseNotificationPolling()
          setPhase('running')
        }
      })
      .catch(() => {})
    return () => {
      cancelled = true
    }
  }, [isAdmin])

  useEffect(() => {
    return () => {
      setSystemRestarting(false)
      resumeNotificationPolling()
    }
  }, [])

  // 実行段階: バックエンド更新ジョブの進捗ポーリング (phase === 'running')
  useEffect(() => {
    if (phase !== 'running') return
    let active = true
    let timer: ReturnType<typeof setTimeout> | null = null

    const pollJob = async () => {
      if (!active) return
      try {
        const st = await getSystemUpdateStatus({ silent: true })
        if (!active) return
        setJob(st)
        if (st.status === 'completed') {
          enterRestarting(true)
          return
        }
        if (st.status === 'idle') {
          // EN: Fast restart or tab resume replaced the in-memory job with a fresh backend process.
          // JA: 高速再起動またはタブ復帰により新プロセスの初期状態になったため、ヘルス復帰待機へ遷移する。
          enterRestarting(false)
          return
        }
        if (st.status === 'failed') {
          setSystemRestarting(false)
          resumeNotificationPolling()
          setPhase('failed')
          void onRefreshCheck?.()
          return
        }
      } catch (err: any) {
        if (!active) return
        const code = err?.response?.status
        if (!code || code === 502 || code === 503 || code === 504) {
          enterRestarting(false)
          return
        }
      }
      if (active) {
        timer = setTimeout(() => void pollJob(), STATUS_POLL_MS)
      }
    }

    timer = setTimeout(() => void pollJob(), 600)
    return () => {
      active = false
      if (timer) clearTimeout(timer)
    }
  }, [phase, enterRestarting, onRefreshCheck])

  // EN: Execution stages: wait restart -> confirm health recovery -> clear cache -> auto reload.
    // JA: 実行段階: 再起動待機 -> ヘルスチェック復帰確認 -> キャッシュクリア -> 自動リロード
  useEffect(() => {
    if (phase !== 'restarting') return
    let active = true
    let pollTimer: ReturnType<typeof setTimeout> | null = null
    let okStreak = 0
    let sawDown = false
    const startedAt = Date.now()

    const elapsedInterval = setInterval(() => {
      if (active) setRestartElapsedSec(Math.floor((Date.now() - startedAt) / 1000))
    }, 1000)

    const pollHealth = async () => {
      if (!active) return
      try {
        const health = await checkSystemHealth()
        if (!active) return
        if (health && health.status === 'ok' && health.ready !== false) {
          const expected = expectedVersionRef.current
          const versionReady =
            !expected ||
            !health.version ||
            health.version === expected ||
            (sawDown && Date.now() - startedAt >= 45_000)
          if (versionReady) {
            okStreak += 1
            if (okStreak >= REQUIRED_HEALTH_STREAK) {
              setPhase('reloading')
              await clearCachesAndReload()
              return
            }
          } else {
            okStreak = 0
          }
        } else {
          sawDown = true
          okStreak = 0
        }
      } catch {
        sawDown = true
        okStreak = 0
      }
      if (active) {
        pollTimer = setTimeout(() => void pollHealth(), HEALTH_POLL_MS)
      }
    }

    pollTimer = setTimeout(() => void pollHealth(), restartGraceMsRef.current)
    return () => {
      active = false
      clearInterval(elapsedInterval)
      if (pollTimer) clearTimeout(pollTimer)
    }
  }, [phase])

  const openConfirmModal = useCallback((req: ConfirmModalRequest) => {
    setConfirmRequest(req)
  }, [])

  const closeConfirmModal = useCallback(() => {
    if (phase !== 'starting') setConfirmRequest(null)
  }, [phase])

  const executeConfirmed = useCallback(
    async (opts: { stopRunningServers: boolean; restoreDb: boolean }) => {
      if (!confirmRequest) return
      expectedVersionRef.current = confirmRequest.targetVersion || null
      setPhase('starting')
      try {
        const started =
          confirmRequest.kind === 'online'
            ? await applySystemUpdate({ stop_running_servers: opts.stopRunningServers })
            : confirmRequest.kind === 'manual_zip'
              ? await applySystemUpdateZip({
                  upload_token: confirmRequest.uploadToken || '',
                  stop_running_servers: opts.stopRunningServers,
                })
              : await rollbackSystemUpdate({
                  restore_db: opts.restoreDb,
                  stop_running_servers: opts.stopRunningServers,
                })

        // EN: Enable restart suppression only after the update job is accepted (202) and reauth has succeeded.
        // JA: 再認証と事前チェックを通過して 202 Accepted を受領した後にのみ再起動待機抑止を有効化する。
        setSystemRestarting(true)
        pauseNotificationPolling()
        setConfirmRequest(null)
        setJob({
          status: 'running',
          mode: started.mode,
          task_id: started.task_id,
          notification_id: started.notification_id,
          current_version: started.current_version,
          target_version: started.target_version,
          progress: 5,
          step: 'preflight',
          detail: '',
          error: null,
          rolled_back: false,
          updated_at: new Date().toISOString(),
        })
        if (typeof window !== 'undefined') {
          window.dispatchEvent(new CustomEvent('task-started'))
        }
        setPhase('running')
      } catch (err) {
        setSystemRestarting(false)
        resumeNotificationPolling()
        setPhase('idle')
        if (isReauthCancelled(err)) {
          return
        }
        toast.error(extractErrorMessage(err, t('update.error.start_failed'), t))
      }
    },
    [confirmRequest, t],
  )

  const dismissFailedOverlay = useCallback(() => {
    setPhase('idle')
    setJob(null)
  }, [])

  return {
    phase,
    job,
    confirmRequest,
    restartElapsedSec,
    isBusy: phase !== 'idle',
    openConfirmModal,
    closeConfirmModal,
    executeConfirmed,
    dismissFailedOverlay,
    triggerManualReload: clearCachesAndReload,
  }
}
