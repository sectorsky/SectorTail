'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook encapsulating server console lifecycle commands and log export/clear actions.
 * JA: コンソール画面のサーバー起動・停止・再起動・強制終了およびログ保存/消去処理を提供するカスタムフック。
 */

import { useState } from 'react'
import toast from 'react-hot-toast'

import { stripAnsi } from '@/lib/ansiParser'
import { consoleApi, serverApi } from '@/lib/api'
import { isReauthCancelled } from '@/lib/reauth'
import { extractErrorMessage, resolveLaunchMessage } from '@/lib/utils'
import type { ConsoleServerStatus } from '@/hooks/useConsoleConnection'

interface UseConsoleActionsParams {
  serverId: string
  t: (key: string, params?: Record<string, string | number>) => string
  logs: string[]
  setLogs: React.Dispatch<React.SetStateAction<string[]>>
  setServerStatus: React.Dispatch<React.SetStateAction<ConsoleServerStatus>>
  setConnected: React.Dispatch<React.SetStateAction<boolean>>
  serverStoppedRef: React.MutableRefObject<boolean>
  historyLoadedRef: React.MutableRefObject<boolean>
  wsRef: React.MutableRefObject<WebSocket | null>
  resetWsFallback: () => void
  connect: (opts?: { ignoreFallback?: boolean }) => void
  pollStatus: () => Promise<void>
}

export function useConsoleActions({
  serverId,
  t,
  logs,
  setLogs,
  setServerStatus,
  setConnected,
  serverStoppedRef,
  historyLoadedRef,
  wsRef,
  resetWsFallback,
  connect,
  pollStatus,
}: UseConsoleActionsParams) {
  const [actionLoading, setActionLoading] = useState<'start' | 'stop' | 'restart' | 'force_kill' | null>(null)
  const [confirmForceKill, setConfirmForceKill] = useState(false)
  const [confirmClearShared, setConfirmClearShared] = useState(false)
  const [clearingShared, setClearingShared] = useState(false)

  const downloadLogs = () => {
    const cleanText = logs.map((l) => stripAnsi(l)).join('\n')
    const blob = new Blob([cleanText], { type: 'text/plain' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `console_${serverId}_${new Date().toISOString().slice(0, 10)}.log`
    a.click()
    URL.revokeObjectURL(url)
  }

  const clearLocalView = () => setLogs([])

  const confirmClearSharedLogs = async () => {
    setClearingShared(true)
    try {
      await consoleApi.clearLogs(serverId)
      setLogs([])
      setConfirmClearShared(false)
      toast.success(t('console.cleared_shared'))
    } catch (err: any) {
      toast.error(extractErrorMessage(err, t('common.error'), t))
    } finally {
      setClearingShared(false)
    }
  }

  const runLifecycle = async (action: 'start' | 'stop' | 'restart', fn: () => Promise<any>, successKey: string) => {
    if (actionLoading) return
    setActionLoading(action)
    setServerStatus(action === 'start' ? 'starting' : 'stopping')
    try {
      toast.success(resolveLaunchMessage(await fn(), t(successKey), t))
      if (action !== 'stop') {
        serverStoppedRef.current = false
        setLogs([])
        historyLoadedRef.current = false
        resetWsFallback()
        wsRef.current?.close()
        wsRef.current = null
        setTimeout(() => {
          connect()
          void pollStatus()
        }, action === 'start' ? 2000 : 3000)
      } else {
        await pollStatus()
      }
    } catch (err: any) {
      toast.error(extractErrorMessage(err, t('server_detail.action_error'), t))
      await pollStatus()
    } finally {
      setActionLoading(null)
    }
  }

  const executeForceStop = async () => {
    if (actionLoading === 'force_kill') return
    setActionLoading('force_kill')
    try {
      await serverApi.forceKill(serverId)
      toast.success(t('server_detail.force_kill_success'))
      setConfirmForceKill(false)
      setServerStatus('stopped')
      serverStoppedRef.current = true
      setConnected(false)
      await pollStatus()
    } catch (err: any) {
      if (isReauthCancelled(err)) return
      toast.error(extractErrorMessage(err, t('server_detail.force_kill_error'), t))
      await pollStatus()
    } finally {
      setActionLoading(null)
    }
  }

  return {
    actionLoading,
    confirmForceKill,
    setConfirmForceKill,
    confirmClearShared,
    setConfirmClearShared,
    clearingShared,
    downloadLogs,
    clearLocalView,
    confirmClearSharedLogs,
    handleStart: (e: React.MouseEvent) => {
      e.preventDefault()
      void runLifecycle('start', () => serverApi.start(serverId), 'server_detail.start_success')
    },
    handleStop: (e: React.MouseEvent) => {
      e.preventDefault()
      void runLifecycle('stop', () => serverApi.stop(serverId), 'server_detail.stop_success')
    },
    handleRestart: (e: React.MouseEvent) => {
      e.preventDefault()
      void runLifecycle('restart', () => serverApi.restart(serverId), 'server_detail.restart_success')
    },
    handleForceStop: (e: React.MouseEvent) => {
      e.preventDefault()
      if (actionLoading !== 'force_kill') setConfirmForceKill(true)
    },
    executeForceStop,
  }
}
