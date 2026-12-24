'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook encapsulating ServerCard lifecycle, force-kill, and quick EULA confirmation actions.
 * JA: ServerCard の電源操作、強制停止、およびクイック EULA 同意ロジックを分離するカスタムフック。
 */

import { useState } from 'react'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'
import { serverApi } from '@/lib/api'
import { isReauthCancelled } from '@/lib/reauth'
import { extractErrorMessage, resolveLaunchMessage } from '@/lib/utils'
import type { MinecraftServer } from '@/types'

/**
 * EN: Manage lifecycle action state, player-online warnings, and EULA confirmation handlers for ServerCard.
 * JA: サーバーカード向けの起動・停止・再起動、プレイヤー確認、強制停止、および EULA 同意ハンドラーを提供する。
 */
export function useServerCardActions(server: MinecraftServer, onRefresh: () => void) {
  const { t } = useI18n()
  const [actionLoading, setActionLoading] = useState<'start' | 'stop' | 'restart' | 'force_kill' | 'eula' | 'cancel_download' | 'retry_download' | null>(null)
  const [confirmKill, setConfirmKill] = useState(false)
  const [confirmEula, setConfirmEula] = useState(false)
  const [confirmStart, setConfirmStart] = useState(false)
  const [confirmPower, setConfirmPower] = useState<{ action: 'stop' | 'restart'; count: number } | null>(null)

  const runLifecycle = async (action: 'start' | 'stop' | 'restart') => {
    if (actionLoading) return
    setActionLoading(action)
    try {
      const response = await serverApi[action](server.id)
      toast.success(resolveLaunchMessage(response, t(`server_detail.${action}_success`), t))
      setTimeout(onRefresh, 1500)
    } catch (err: any) {
      toast.error(extractErrorMessage(err, t('server_detail.action_error'), t))
      onRefresh()
    } finally {
      setActionLoading(null)
    }
  }

  // EN: Starting during a backup is allowed, but the copy may then contain half-written files, so ask first.
  // JA: 保存中でも起動はできるが、書き込み途中のファイルが保存に混ざるおそれがあるため、先に確認する。
  const requestStart = async () => {
    if (actionLoading) return
    const status = await serverApi.status(server.id).catch(() => null)
    if (status?.data?.backup_running) {
      setConfirmStart(true)
      return
    }
    await runLifecycle('start')
  }

  const requestStopOrRestart = async (action: 'stop' | 'restart') => {
    if (actionLoading) return
    // EN: Ask for the current figure: the one in the list may be a few seconds old. JA: 一覧の人数は数秒前のことがあるため、最新の人数を確認する。
    const status = await serverApi.status(server.id).catch(() => null)
    const count: number = status?.data?.online_players ?? server.online_players ?? 0
    if (count >= 1) {
      setConfirmPower({ action, count })
      return
    }
    await runLifecycle(action)
  }

  const executeForceKill = async () => {
    if (actionLoading === 'force_kill') return
    setActionLoading('force_kill')
    try {
      await serverApi.forceKill(server.id)
      toast.success(t('server_detail.force_kill_success'))
      setConfirmKill(false)
      onRefresh()
      setTimeout(onRefresh, 1500)
    } catch (error: any) {
      if (isReauthCancelled(error)) return
      toast.error(extractErrorMessage(error, t('server_detail.force_kill_error'), t))
      onRefresh()
    } finally {
      setActionLoading(null)
    }
  }

  const executeAcceptEula = async () => {
    if (actionLoading === 'eula') return
    setActionLoading('eula')
    try {
      await serverApi.acceptEula(server.id)
      toast.success(t('server_detail.eula_accepted_toast'))
      setConfirmEula(false)
      onRefresh()
    } catch (error: any) {
      toast.error(extractErrorMessage(error, t('server_detail.action_error'), t))
    } finally {
      setActionLoading(null)
    }
  }

  const executeCancelDownload = async () => {
    if (actionLoading === 'cancel_download') return
    setActionLoading('cancel_download')
    try {
      await serverApi.cancelDownload(server.id)
      toast.success(t('servers.download_cancelled_toast'))
      window.dispatchEvent(new Event('task-started'))
      onRefresh()
    } catch (error: any) {
      toast.error(extractErrorMessage(error, t('notifications.cancel_failed'), t))
    } finally {
      setActionLoading(null)
    }
  }

  const executeRetryDownload = async () => {
    if (actionLoading) return
    setActionLoading('retry_download')
    try {
      await serverApi.downloadJar(server.id)
      toast.success(t('servers.retry_download_started'))
      window.dispatchEvent(new Event('task-started'))
      onRefresh()
    } catch (error: any) {
      toast.error(extractErrorMessage(error, t('notifications.retry_failed'), t))
    } finally {
      setActionLoading(null)
    }
  }

  return {
    actionLoading,
    confirmKill,
    setConfirmKill,
    confirmEula,
    setConfirmEula,
    confirmStart,
    setConfirmStart,
    confirmPower,
    setConfirmPower,
    runLifecycle,
    requestStart,
    requestStopOrRestart,
    executeForceKill,
    executeAcceptEula,
    executeCancelDownload,
    executeRetryDownload,
  }
}
