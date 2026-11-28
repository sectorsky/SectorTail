'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom React hook managing state, virtual overrides, and execution for the Scheduler Dry-Run Simulator.
 * JA: スケジューラー・ドライラン・シミュレーターの入力状態・仮想上書き条件・診断実行を管理するカスタムフック。
 */

import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  schedulerApi,
  type SchedulerDryRunPayload,
  type SchedulerDryRunResponse,
} from '@/lib/api'

/**
 * EN: Allowed virtual server lifecycle statuses selectable inside the dry-run simulator.
 * JA: ドライラン・シミュレーターで選択可能な仮想サーバー稼働状態一覧。
 */
export type MockServerStatus = '' | 'running' | 'stopped' | 'starting' | 'stopping' | 'crashed' | 'error'

/**
 * EN: Options accepted by useSchedulerDryRun hook.
 * JA: useSchedulerDryRun フックが受け取る初期化オプション。
 */
export interface UseSchedulerDryRunOptions {
  serverId?: string
  initialProfileId?: string | null
  onLoadError?: () => void
  onRunError?: (err: unknown) => void
}

/**
 * EN: Encapsulates profile loading, virtual runtime/event overrides, and dry-run API invocation.
 * JA: プロファイル一覧読込、仮想ランタイム・イベント上書き、およびドライラン API 実行をカプセル化するフック。
 */
export function useSchedulerDryRun({
  serverId,
  initialProfileId,
  onLoadError,
  onRunError,
}: UseSchedulerDryRunOptions) {
  const [profiles, setProfiles] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [running, setRunning] = useState(false)
  const [selectedProfileId, setSelectedProfileId] = useState<string>('')
  const [bypassConditions, setBypassConditions] = useState(false)
  const [mockServerStatus, setMockServerStatus] = useState<MockServerStatus>('')
  const [mockPlayerCount, setMockPlayerCount] = useState('')
  const [mockTps, setMockTps] = useState('')
  const [mockMaintenanceMode, setMockMaintenanceMode] = useState<'' | 'true' | 'false'>('')
  const [simulatedNow, setSimulatedNow] = useState('')
  const [mockEvents, setMockEvents] = useState<string[]>([])
  const [traceResult, setTraceResult] = useState<SchedulerDryRunResponse | null>(null)

  const loadProfiles = useCallback(async () => {
    setLoading(true)
    try {
      const res = await schedulerApi.listProfiles(serverId)
      const list = Array.isArray(res.data) ? res.data : []
      setProfiles(list)
      setSelectedProfileId((prev) => {
        if (prev && list.some((p: any) => p.id === prev)) return prev
        if (initialProfileId && list.some((p: any) => p.id === initialProfileId)) return initialProfileId
        return list[0]?.id || ''
      })
    } catch {
      onLoadError?.()
    } finally {
      setLoading(false)
    }
  }, [serverId, initialProfileId, onLoadError])

  useEffect(() => {
    loadProfiles()
  }, [loadProfiles])

  const selectedProfile = useMemo(
    () => profiles.find((p) => p.id === selectedProfileId) || null,
    [profiles, selectedProfileId],
  )

  const toggleMockEvent = useCallback((eventKey: string) => {
    setMockEvents((prev) =>
      prev.includes(eventKey) ? prev.filter((item) => item !== eventKey) : [...prev, eventKey],
    )
  }, [])

  const resetOverrides = useCallback(() => {
    setBypassConditions(false)
    setMockServerStatus('')
    setMockPlayerCount('')
    setMockTps('')
    setMockMaintenanceMode('')
    setSimulatedNow('')
    setMockEvents([])
  }, [])

  const executeDryRun = useCallback(async () => {
    if (!selectedProfileId || running) return
    setRunning(true)
    try {
      const payload: SchedulerDryRunPayload = {
        bypass_conditions: bypassConditions,
        mock_events: mockEvents,
      }
      if (mockServerStatus) payload.mock_server_status = mockServerStatus
      if (mockPlayerCount.trim() !== '') {
        const parsed = Number(mockPlayerCount)
        if (!Number.isNaN(parsed)) payload.mock_player_count = Math.max(0, Math.round(parsed))
      }
      if (mockTps.trim() !== '') {
        const parsed = Number(mockTps)
        if (!Number.isNaN(parsed)) payload.mock_tps = Math.min(20, Math.max(0, parsed))
      }
      if (mockMaintenanceMode === 'true') payload.mock_maintenance_mode = true
      if (mockMaintenanceMode === 'false') payload.mock_maintenance_mode = false
      if (simulatedNow.trim()) {
        const dt = new Date(simulatedNow)
        if (!Number.isNaN(dt.getTime())) payload.simulated_now = dt.toISOString()
      }
      const res = await schedulerApi.dryRun(selectedProfileId, payload)
      setTraceResult(res.data)
    } catch (err) {
      onRunError?.(err)
    } finally {
      setRunning(false)
    }
  }, [
    selectedProfileId,
    running,
    bypassConditions,
    mockEvents,
    mockServerStatus,
    mockPlayerCount,
    mockTps,
    mockMaintenanceMode,
    simulatedNow,
    onRunError,
  ])

  return {
    profiles,
    loading,
    running,
    selectedProfileId,
    setSelectedProfileId,
    selectedProfile,
    bypassConditions,
    setBypassConditions,
    mockServerStatus,
    setMockServerStatus,
    mockPlayerCount,
    setMockPlayerCount,
    mockTps,
    setMockTps,
    mockMaintenanceMode,
    setMockMaintenanceMode,
    simulatedNow,
    setSimulatedNow,
    mockEvents,
    toggleMockEvent,
    resetOverrides,
    executeDryRun,
    traceResult,
    reloadProfiles: loadProfiles,
  }
}
