'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom React hook managing state, virtual overrides, and execution for the Automation Dry-Run Simulator.
 * JA: オートメーション・ドライラン・シミュレーターの入力状態・仮想上書き条件・診断実行を管理するカスタムフック。
 */

import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  automationApi,
  type AutomationDryRunPayload,
  type AutomationDryRunResponse,
} from '@/lib/api'
import { collectConditionLeaves, RECENT_EVENT_CATEGORY, STATE_CHANGED, type Automation } from '@/lib/automation'

/**
 * EN: Allowed virtual server lifecycle statuses selectable inside the dry-run simulator.
 * JA: ドライラン・シミュレーターで選択可能な仮想サーバー稼働状態一覧。
 */
export type MockServerStatus = '' | 'running' | 'stopped' | 'starting' | 'stopping' | 'crashed' | 'error'

/**
 * EN: Options accepted by useAutomationDryRun hook.
 * JA: useAutomationDryRun フックが受け取る初期化オプション。
 */
export interface UseAutomationDryRunOptions {
  serverId?: string
  groupId?: string
  initialProfileId?: string | null
  onLoadError?: () => void
  onRunError?: (err: unknown) => void
}

/**
 * EN: Encapsulates profile loading, virtual runtime/event overrides, and dry-run API invocation.
 * JA: プロファイル一覧読込、仮想ランタイム・イベント上書き、およびドライラン API 実行をカプセル化するフック。
 */
export function useAutomationDryRun({
  serverId,
  groupId,
  initialProfileId,
  onLoadError,
  onRunError,
}: UseAutomationDryRunOptions) {
  const [profiles, setProfiles] = useState<Automation[]>([])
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
  const [mockEventValue, setMockEventValue] = useState('')
  const [traceResult, setTraceResult] = useState<AutomationDryRunResponse | null>(null)

  const loadProfiles = useCallback(async () => {
    setLoading(true)
    try {
      const res = await automationApi.list(groupId ? { groupId } : serverId)
      const list = Array.isArray(res.data) ? res.data : []
      setProfiles(list)
      setSelectedProfileId((prev) => {
        if (prev && list.some((p) => p.id === prev)) return prev
        if (initialProfileId && list.some((p) => p.id === initialProfileId)) return initialProfileId
        return list[0]?.id || ''
      })
    } catch {
      onLoadError?.()
    } finally {
      setLoading(false)
    }
  }, [serverId, groupId, initialProfileId, onLoadError])

  useEffect(() => {
    loadProfiles()
  }, [loadProfiles])

  const selectedProfile = useMemo(
    () => profiles.find((p) => p.id === selectedProfileId) || null,
    [profiles, selectedProfileId],
  )

  // EN: Offer the events this automation listens for or checks, so every button is relevant to the test.
  // JA: 検証に関係するものだけを選べるよう、このオートメーションが待ち受け・参照するイベントを候補にする。
  const eventOptions = useMemo(() => {
    if (!selectedProfile) return []
    const { trigger, conditions } = selectedProfile
    const kinds = trigger.type === 'event' ? trigger.events.map((spec) => spec.kind) : []
    kinds.push(...collectConditionLeaves(conditions).filter((l) => l.category === RECENT_EVENT_CATEGORY).map((l) => l.kind))
    return [...new Set(kinds)].filter((kind) => kind !== STATE_CHANGED && kind !== 'log.line')
  }, [selectedProfile])

  // EN: Start from the most likely question, "what happens when its event occurs?".
  // JA: 最も知りたい「イベントが発生したらどうなるか」を初期状態にする。
  useEffect(() => {
    setMockEvents(eventOptions.slice(0, 1))
  }, [eventOptions])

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
    setMockEventValue('')
  }, [])

  const executeDryRun = useCallback(async () => {
    if (!selectedProfileId || running) return
    setRunning(true)
    try {
      const payload: AutomationDryRunPayload = {
        bypass_conditions: bypassConditions,
        mock_events: mockEvents,
        mock_event_value: mockEventValue.trim(),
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
      const res = await automationApi.dryRun(selectedProfileId, payload)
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
    mockEventValue,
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
    eventOptions,
    toggleMockEvent,
    mockEventValue,
    setMockEventValue,
    resetOverrides,
    executeDryRun,
    traceResult,
    reloadProfiles: loadProfiles,
  }
}

export type AutomationDryRunState = ReturnType<typeof useAutomationDryRun>
