'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook managing server overview data, telemetry polling, EULA/JAR setup, and lifecycle actions.
 * JA: サーバー詳細情報・テレメトリの動的ポーリング、EULA/JAR 準備、およびライフサイクル操作を管理するフック。
 */
import { useCallback, useEffect, useRef, useState } from 'react'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'
import { useRealtime } from '@/contexts/RealtimeContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import api, { backupApi, metricsApi, serverApi } from '@/lib/api'
import { logger } from '@/lib/logger'
import { refreshNotificationsNow } from '@/lib/notificationStore'
import { isReauthCancelled } from '@/lib/reauth'
import { toTzLabel } from '@/lib/serverDetailFormat'
import { extractErrorMessage, resolveLaunchMessage, langToBcp47 } from '@/lib/utils'
import type { Backup, Metric, MetricsCapabilities, MinecraftServer, ServerStatusInfo } from '@/types'

const FAST_POLL_MS = 2500
const NORMAL_POLL_MS = 10000

/**
 * EN: Encapsulates all state and API side effects for `/servers/[id]`.
 * JA: `/servers/[id]` 画面に必要な状態管理・定期ポーリング・操作ハンドラを集約。
 */
export function useServerDetail(serverId: string) {
  const { t, lang } = useI18n()
  const { connected, subscribe } = useRealtime()
  const locale = langToBcp47(lang)
  const { timezone } = useAppSettings()

  const [server, setServer] = useState<MinecraftServer | null>(null)
  const [metrics, setMetrics] = useState<(Metric & { time: string })[]>([])
  const [metricsLoading, setMetricsLoading] = useState(true)
  const [metricsErrorKey, setMetricsErrorKey] = useState<string | null>(null)
  const [metricsCaps, setMetricsCaps] = useState<MetricsCapabilities | null>(null)
  const [backups, setBackups] = useState<Backup[]>([])
  const [loadingServer, setLoadingServer] = useState(true)
  const [loadingBackups, setLoadingBackups] = useState(true)
  const [eulaChecked, setEulaChecked] = useState(false)
  const [eulaAccepting, setEulaAccepting] = useState(false)
  const [creatingBackup, setCreatingBackup] = useState(false)
  const [restoreTarget, setRestoreTarget] = useState<Backup | null>(null)
  const [downloading, setDownloading] = useState(false)
  const [runningTasks, setRunningTasks] = useState<Array<{ id: string; server_id?: string; status?: string; type?: string }>>([])
  const [liveStatus, setLiveStatus] = useState<ServerStatusInfo | null>(null)
  const [nowTick, setNowTick] = useState(() => Date.now())
  const [actionLoading, setActionLoading] = useState<null | 'start' | 'stop' | 'restart' | 'force_kill'>(null)
  const [forceKillConfirmOpen, setForceKillConfirmOpen] = useState(false)

  const loadServer = useCallback(async (silent = false) => {
    try {
      const res = await serverApi.get(serverId)
      setServer(res.data)
    } catch {
      if (!silent) toast.error(t('server_detail.fetch_error'))
    } finally {
      setLoadingServer(false)
    }
  }, [serverId, t])

  const loadMetrics = useCallback(async (silent = false) => {
    if (!silent) setMetricsLoading(true)
    try {
      const res = await metricsApi.get(serverId, 1)
      setMetrics(res.data.metrics.map((item: Metric) => ({ ...item, time: toTzLabel(item.sampled_at || item.timestamp, timezone, locale) })))
      setMetricsErrorKey(null)
      metricsApi.capabilities(serverId).then(r => setMetricsCaps(r.data)).catch(() => setMetricsCaps(null))
    } catch (err) {
      const status = (err as { response?: { status?: number } })?.response?.status
      setMetricsErrorKey(status === 403 ? 'forbidden' : 'error')
    } finally {
      setMetricsLoading(false)
    }
  }, [serverId, timezone, locale])

  const loadBackups = useCallback(async () => {
    try {
      const res = await backupApi.list(serverId)
      setBackups(res.data.backups ?? [])
    } catch {
      // EN: Keep empty backup list when permissions or fetch fail gracefully. JA: 取得失敗時は空配列のまま維持。
    } finally {
      setLoadingBackups(false)
    }
  }, [serverId])

  const loadLiveStatus = useCallback(async () => {
    try {
      const res = await serverApi.getStatus(serverId)
      setLiveStatus({ ...res.data, fetchedAt: Date.now() })
    } catch {
      // EN: Ignore transient live-status poll failures cleanly. JA: 一時的な状態取得失敗は無視。
    }
  }, [serverId])

  useEffect(() => {
    const pollTasks = async () => {
      try {
        const res = await api.get('/tasks/')
        const tasks: Array<{ id: string; server_id?: string; status?: string; type?: string }> = res.data.tasks ?? []
        setRunningTasks(tasks.filter(item => item.server_id === serverId && item.status === 'running' && ['download', 'install'].includes(item.type || '')))
      } catch {
        // EN: Background task poll error ignored. JA: バックグラウンドタスク取得失敗は無視。
      }
    }
    void pollTasks()
    const timer = setInterval(() => void pollTasks(), connected ? 15000 : 2000)
    const unsubTasks = subscribe('notifications', (ev) => {
      if (ev.event === 'task.progress' && (!ev.server_id || ev.server_id === serverId)) {
        void pollTasks()
      }
    })
    return () => {
      clearInterval(timer)
      unsubTasks()
    }
  }, [connected, serverId, subscribe])

  const pollInterval = actionLoading !== null || server?.status === 'starting' || server?.status === 'stopping' ? FAST_POLL_MS : NORMAL_POLL_MS
  const wsDebounceRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  useEffect(() => {
    void loadServer(false)
    void loadMetrics()
    void loadBackups()
    void loadLiveStatus()
    const effectiveInterval = connected ? Math.max(pollInterval, 30000) : pollInterval
    const timer = setInterval(() => {
      void loadServer(true)
      void loadMetrics(true)
      void loadLiveStatus()
    }, effectiveInterval)

    const onRealtimeMatch = (ev: { server_id: string | null }) => {
      if (ev.server_id && ev.server_id !== serverId) return
      if (wsDebounceRef.current) return
      wsDebounceRef.current = setTimeout(() => {
        wsDebounceRef.current = null
        void loadServer(true)
        void loadMetrics(true)
        void loadLiveStatus()
      }, 500)
    }

    const unsubStatus = subscribe('server_status', onRealtimeMatch)
    const unsubMetrics = subscribe('metrics', onRealtimeMatch)
    return () => {
      clearInterval(timer)
      if (wsDebounceRef.current) {
        clearTimeout(wsDebounceRef.current)
        wsDebounceRef.current = null
      }
      unsubStatus()
      unsubMetrics()
    }
  }, [connected, loadBackups, loadLiveStatus, loadMetrics, loadServer, pollInterval, serverId, subscribe])

  useEffect(() => {
    const tick = setInterval(() => {
      if (liveStatus?.status === 'running') setNowTick(Date.now())
    }, 1000)
    return () => clearInterval(tick)
  }, [liveStatus?.status])

  const handleAcceptEula = async () => {
    if (!eulaChecked) return toast.error(t('server_detail.eula_check_error'))
    setEulaAccepting(true)
    try {
      await serverApi.acceptEula(serverId)
      toast.success(t('server_detail.eula_success'))
      await loadServer(false)
    } catch (error: unknown) {
      toast.error(extractErrorMessage(error, t('server_detail.eula_error'), t))
    } finally {
      setEulaAccepting(false)
    }
  }

  const handleDownloadJar = async () => {
    setDownloading(true)
    try {
      await serverApi.downloadJar(serverId)
      toast.success(server?.server_type === 'bedrock' ? t('server_detail.dl_success_bedrock') : t('server_detail.dl_success_java'))
      setTimeout(() => void loadServer(false), 3000)
    } catch (error: unknown) {
      toast.error(extractErrorMessage(error, t('server_detail.dl_error'), t))
    } finally {
      setDownloading(false)
    }
  }

  const serverAction = async (fn: () => Promise<unknown>, message: string, kind: 'start' | 'stop' | 'restart') => {
    const optimisticStatus = kind === 'start' ? 'starting' : 'stopping'
    const prevStatus = server?.status ?? 'stopped'
    setActionLoading(kind)
    setServer(prev => (prev ? { ...prev, status: optimisticStatus } : null))
    try {
      toast.success(resolveLaunchMessage(await fn(), message, t))
      void loadServer(false)
      void loadLiveStatus()
      setTimeout(() => { void loadServer(false); void loadLiveStatus() }, 1500)
    } catch (error: unknown) {
      toast.error(extractErrorMessage(error, t('server_detail.action_error'), t))
      setServer(prev => (prev ? { ...prev, status: prevStatus } : null))
      void loadLiveStatus()
    } finally {
      setActionLoading(null)
    }
  }

  const confirmForceKill = async () => {
    setActionLoading('force_kill')
    try {
      await serverApi.forceKill(serverId)
      toast.success(t('server_detail.force_kill_success'))
      setForceKillConfirmOpen(false)
      void loadServer(false)
      setTimeout(() => void loadServer(false), 1500)
      void loadLiveStatus()
    } catch (error: unknown) {
      if (isReauthCancelled(error)) return
      toast.error(extractErrorMessage(error, t('server_detail.force_kill_error'), t))
    } finally {
      setActionLoading(null)
    }
  }

  const openRestoreModal = useCallback(async (backup: Backup) => {
    try {
      const res = await backupApi.list(serverId, { checkExistence: true })
      const found = (res.data?.backups || []).find(
        (b: Backup) => (backup.id && b.id === backup.id) || b.path === backup.path,
      )
      if (found) { setRestoreTarget(found); return }
    } catch (err) {
      logger.warn('[server_detail] enrich existence before restore failed', err)
    }
    setRestoreTarget(backup)
  }, [serverId])

  const handleRestore = async (params: { path: string; options: unknown; source: unknown; profile_id?: string }) => {
    await backupApi.restore(serverId, params.path, params.options, { profile_id: params.profile_id, source: params.source })
    toast.success(t('server_detail.restore_success'))
    setRestoreTarget(null)
    window.dispatchEvent(new CustomEvent('task-started'))
    refreshNotificationsNow()
  }

  return {
    timezone,
    locale,
    server,
    metrics,
    metricsLoading,
    metricsErrorKey,
    metricsCaps,
    backups,
    loadingServer,
    loadingBackups,
    eulaChecked,
    setEulaChecked,
    eulaAccepting,
    creatingBackup,
    setCreatingBackup,
    restoreTarget,
    setRestoreTarget,
    downloading,
    runningTasks,
    liveStatus,
    nowTick,
    actionLoading,
    forceKillConfirmOpen,
    setForceKillConfirmOpen,
    handleAcceptEula,
    handleDownloadJar,
    serverAction,
    confirmForceKill,
    openRestoreModal,
    handleRestore,
    loadServer,
  }
}
