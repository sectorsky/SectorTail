'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook managing dashboard overview polling, configurable refresh interval, layout editing, and inline actions.
 * JA: ダッシュボード概要の更新間隔制御、ユーザー別レイアウト編集、およびインライン運用操作を統括するカスタムフック。
 */

import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import toast from 'react-hot-toast'
import { useRealtime } from '@/contexts/RealtimeContext'
import { useAwaySince } from '@/hooks/useAwaySince'
import { dashboardApi, isBackgroundNetworkError, isDocumentHidden, automationApi, serverApi } from '@/lib/api'
import { buildPresetDraftLayout, moveEnabledWidget, reorderEnabledWidgets } from '@/lib/dashboardLayoutUtils'
import { markNotificationRead } from '@/lib/notificationStore'
import { isReauthCancelled } from '@/lib/reauth'
import { extractErrorMessage, resolveLaunchMessage } from '@/lib/utils'
import {
  DashboardCatalogItem,
  DashboardLayoutItem,
  DashboardOverview,
  DashboardPresetId,
  DashboardWidgetId,
} from '@/types'

export const DASHBOARD_REFRESH_INTERVALS = [0, 5, 10, 30, 60] as const
export type DashboardRefreshInterval = (typeof DASHBOARD_REFRESH_INTERVALS)[number]
const REFRESH_STORAGE_KEY = 'sectortail.dashboard.refreshIntervalSec'

function readSavedRefreshInterval(): DashboardRefreshInterval {
  if (typeof window === 'undefined') return 10
  try {
    const raw = Number(window.localStorage.getItem(REFRESH_STORAGE_KEY))
    if ((DASHBOARD_REFRESH_INTERVALS as readonly number[]).includes(raw)) return raw as DashboardRefreshInterval
  } catch {}
  return 10
}

interface UseDashboardOptions {
  t: (key: string, params?: Record<string, string | number>) => string
}

/**
 * EN: Manage dashboard layout persistence, configurable polling interval, drag-reorder, and quick operations.
 * JA: ダッシュボード配置の保存・自動更新間隔設定・並べ替え編集およびクイック操作の実行状態を提供するフック。
 */
export function useDashboard({ t }: UseDashboardOptions) {
  const { connected, subscribe } = useRealtime()
  const since = useAwaySince()
  const [layout, setLayout] = useState<DashboardLayoutItem[]>([])
  const [catalog, setCatalog] = useState<DashboardCatalogItem[]>([])
  const [presets, setPresets] = useState<DashboardPresetId[]>(['home', 'cockpit', 'monitoring', 'minimal', 'all'])
  const [overview, setOverview] = useState<DashboardOverview | null>(null)
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [lastUpdatedAt, setLastUpdatedAt] = useState<number | null>(null)
  const [refreshIntervalSec, setRefreshIntervalSecState] = useState<DashboardRefreshInterval>(readSavedRefreshInterval)

  const [isEditing, setIsEditing] = useState(false)
  const [draftLayout, setDraftLayout] = useState<DashboardLayoutItem[]>([])
  const [savingLayout, setSavingLayout] = useState(false)
  const [draggedWidgetId, setDraggedWidgetId] = useState<DashboardWidgetId | null>(null)
  const [dragOverWidgetId, setDragOverWidgetId] = useState<DashboardWidgetId | null>(null)
  const [busyServerIds, setBusyServerIds] = useState<Record<string, boolean>>({})
  const [busyConfirmIds, setBusyConfirmIds] = useState<Record<string, boolean>>({})
  const [busyNotifIds, setBusyNotifIds] = useState<Record<string, boolean>>({})

  const tRef = useRef(t)
  useEffect(() => { tRef.current = t }, [t])
  const isEditingRef = useRef(isEditing)
  useEffect(() => { isEditingRef.current = isEditing }, [isEditing])

  const activeLayout = isEditing ? draftLayout : layout
  const enabledWidgets = useMemo(() => activeLayout.filter((item) => item.enabled), [activeLayout])
  const hiddenWidgets = useMemo(() => activeLayout.filter((item) => !item.enabled), [activeLayout])

  const enabledIdsRef = useRef<DashboardWidgetId[]>([])
  useEffect(() => { enabledIdsRef.current = layout.filter((i) => i.enabled).map((i) => i.id) }, [layout])

  const reqSeqRef = useRef(0)

  const loadOverview = useCallback(async (widgetIds?: DashboardWidgetId[], silent = false) => {
    // EN: Pause background polling while tab is hidden or edit mode is active to protect draft edits.
    // JA: 非表示タブやレイアウト編集中の背景ポーリングを停止し、編集中レイアウトの上書きを防ぐ。
    if (silent && (isDocumentHidden() || isEditingRef.current)) return
    const targetIds = widgetIds ?? enabledIdsRef.current
    const seq = ++reqSeqRef.current
    if (!silent) setRefreshing(true)
    try {
      const res = await dashboardApi.overview(targetIds, since)
      if (seq === reqSeqRef.current) {
        setOverview(res.data)
        setLastUpdatedAt(Date.now())
      }
    } catch (e: any) {
      if (!isBackgroundNetworkError(e) && !silent) {
        toast.error(extractErrorMessage(e, tRef.current('dashboard.load_error'), tRef.current))
      }
    } finally {
      if (seq === reqSeqRef.current) {
        setRefreshing(false)
        setLoading(false)
      }
    }
  }, [since])

  useEffect(() => {
    let active = true
    const init = async () => {
      try {
        const res = await dashboardApi.getLayout()
        if (!active) return
        setLayout(res.data.items)
        setCatalog(res.data.catalog)
        setPresets(res.data.presets)
        const initialIds = res.data.items.filter((i) => i.enabled).map((i) => i.id)
        enabledIdsRef.current = initialIds
        await loadOverview(initialIds, false)
      } catch (e: any) {
        if (active && !isBackgroundNetworkError(e)) {
          toast.error(extractErrorMessage(e, tRef.current('dashboard.load_error'), tRef.current))
        }
        if (active) setLoading(false)
      }
    }
    void init()
    return () => { active = false }
  }, [loadOverview])

  useEffect(() => {
    if (refreshIntervalSec <= 0) return
    // EN: Stretch HTTP polling cadence to a 60s safety sync while WebSocket push is active.
    // JA: WebSocket 接続中は HTTP ポーリングを 60 秒以上のセーフティ再同期へ緩和し、切断時は通常周期に戻す。
    const baseMs = refreshIntervalSec * 1000
    const ms = connected ? Math.max(baseMs, 60000) : baseMs
    let timer = setInterval(() => { void loadOverview(enabledIdsRef.current, true) }, ms)
    let debounceTimer: ReturnType<typeof setTimeout> | null = null

    const triggerDebouncedRefresh = () => {
      if (debounceTimer) return
      debounceTimer = setTimeout(() => {
        debounceTimer = null
        void loadOverview(enabledIdsRef.current, true)
      }, 500)
    }

    const unsubStatus = subscribe('server_status', triggerDebouncedRefresh)
    const unsubAlerts = subscribe('dashboard_alerts', triggerDebouncedRefresh)
    const unsubMetrics = subscribe('metrics', triggerDebouncedRefresh)

    const onVis = () => {
      if (!isDocumentHidden()) {
        clearInterval(timer)
        void loadOverview(enabledIdsRef.current, true)
        timer = setInterval(() => { void loadOverview(enabledIdsRef.current, true) }, ms)
      }
    }
    document.addEventListener('visibilitychange', onVis)
    return () => {
      clearInterval(timer)
      if (debounceTimer) clearTimeout(debounceTimer)
      unsubStatus()
      unsubAlerts()
      unsubMetrics()
      document.removeEventListener('visibilitychange', onVis)
    }
  }, [connected, refreshIntervalSec, loadOverview, subscribe])

  const setRefreshIntervalSec = useCallback((sec: DashboardRefreshInterval) => {
    setRefreshIntervalSecState(sec)
    try { window.localStorage.setItem(REFRESH_STORAGE_KEY, String(sec)) } catch {}
  }, [])

  const startEditing = useCallback(() => {
    setDraftLayout(layout.map((i) => ({ ...i })))
    setDraggedWidgetId(null)
    setDragOverWidgetId(null)
    setIsEditing(true)
  }, [layout])

  const cancelEditing = useCallback(() => {
    if (savingLayout) return
    setIsEditing(false)
    setDraftLayout([])
    setDraggedWidgetId(null)
    setDragOverWidgetId(null)
  }, [savingLayout])

  const toggleWidget = useCallback((id: DashboardWidgetId) => {
    setDraftLayout((prev) => prev.map((item) => (item.id === id ? { ...item, enabled: !item.enabled } : item)))
  }, [])

  const toggleWidth = useCallback((id: DashboardWidgetId) => {
    setDraftLayout((prev) =>
      prev.map((item) => (item.id === id ? { ...item, width: item.width === 'full' ? 'half' : 'full' } : item)),
    )
  }, [])

  const moveWidget = useCallback((id: DashboardWidgetId, delta: -1 | 1) => {
    setDraftLayout((prev) => moveEnabledWidget(prev, id, delta))
  }, [])

  const handleDragStart = useCallback((id: DashboardWidgetId) => setDraggedWidgetId(id), [])
  const handleDragOver = useCallback(
    (targetId: DashboardWidgetId) => {
      if (!draggedWidgetId || draggedWidgetId === targetId) return
      setDragOverWidgetId(targetId)
    },
    [draggedWidgetId],
  )
  const handleDrop = useCallback(
    (targetId: DashboardWidgetId) => {
      if (draggedWidgetId && draggedWidgetId !== targetId) {
        setDraftLayout((prev) => reorderEnabledWidgets(prev, draggedWidgetId, targetId))
      }
      setDraggedWidgetId(null)
      setDragOverWidgetId(null)
    },
    [draggedWidgetId],
  )
  const handleDragEnd = useCallback(() => { setDraggedWidgetId(null); setDragOverWidgetId(null) }, [])
  const applyPresetDraft = useCallback(
    (presetId: DashboardPresetId) => { setDraftLayout(buildPresetDraftLayout(presetId, catalog)) },
    [catalog],
  )

  const saveLayout = useCallback(async () => {
    if (savingLayout || !isEditing) return
    setSavingLayout(true)
    try {
      const res = await dashboardApi.saveLayout({ items: draftLayout })
      setLayout(res.data.items); setCatalog(res.data.catalog); setPresets(res.data.presets)
      const nextIds = res.data.items.filter((i) => i.enabled).map((i) => i.id)
      enabledIdsRef.current = nextIds
      setIsEditing(false); setDraftLayout([])
      toast.success(t('dashboard.layout_saved'))
      await loadOverview(nextIds, false)
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('dashboard.layout_save_failed'), t))
    } finally { setSavingLayout(false) }
  }, [draftLayout, isEditing, loadOverview, savingLayout, t])

  const runServerPowerAction = useCallback(
    async (serverId: string, action: 'start' | 'stop' | 'restart') => {
      if (busyServerIds[serverId]) return
      setBusyServerIds((prev) => ({ ...prev, [serverId]: true }))
      try {
        toast.success(resolveLaunchMessage(await serverApi[action](serverId), t('dashboard.action_success'), t))
        await loadOverview(enabledIdsRef.current, false)
      } catch (e: any) {
        toast.error(extractErrorMessage(e, t('dashboard.action_failed'), t))
      } finally {
        setBusyServerIds((prev) => ({ ...prev, [serverId]: false }))
      }
    },
    [busyServerIds, loadOverview, t],
  )

  const decideAutomationConfirmation = useCallback(
    async (confirmationId: string, decision: 'approve' | 'reject') => {
      if (busyConfirmIds[confirmationId]) return
      setBusyConfirmIds((prev) => ({ ...prev, [confirmationId]: true }))
      try {
        if (decision === 'approve') { await automationApi.approveConfirmation(confirmationId); toast.success(t('dashboard.triage_confirm_approved')) }
        else { await automationApi.rejectConfirmation(confirmationId); toast.success(t('dashboard.triage_confirm_rejected')) }
        await loadOverview(enabledIdsRef.current, false)
      } catch (e: any) {
        if (!isReauthCancelled(e)) toast.error(extractErrorMessage(e, t('dashboard.action_failed'), t))
      } finally {
        setBusyConfirmIds((prev) => ({ ...prev, [confirmationId]: false }))
      }
    },
    [busyConfirmIds, loadOverview, t],
  )

  const acknowledgeFailedNotification = useCallback(
    async (notificationId: string) => {
      if (!notificationId || busyNotifIds[notificationId]) return
      setBusyNotifIds((prev) => ({ ...prev, [notificationId]: true }))
      try {
        await markNotificationRead(notificationId)
        toast.success(t('dashboard.triage_notif_acknowledged'))
        await loadOverview(enabledIdsRef.current, false)
      } catch (e: any) {
        toast.error(extractErrorMessage(e, t('dashboard.action_failed'), t))
      } finally {
        setBusyNotifIds((prev) => ({ ...prev, [notificationId]: false }))
      }
    },
    [busyNotifIds, loadOverview, t],
  )

  return {
    layout, presets, overview, loading, refreshing, lastUpdatedAt, refreshIntervalSec, setRefreshIntervalSec,
    isEditing, enabledWidgets, hiddenWidgets, savingLayout, draggedWidgetId, dragOverWidgetId,
    busyServerIds, busyConfirmIds, busyNotifIds,
    refresh: () => void loadOverview(enabledIdsRef.current, false),
    startEditing, cancelEditing, saveLayout, toggleWidget, toggleWidth,
    movePrev: (id: DashboardWidgetId) => moveWidget(id, -1),
    moveNext: (id: DashboardWidgetId) => moveWidget(id, 1),
    handleDragStart, handleDragOver, handleDrop, handleDragEnd, applyPresetDraft,
    runServerPowerAction, decideAutomationConfirmation, acknowledgeFailedNotification,
  }
}
