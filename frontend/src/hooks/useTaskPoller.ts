'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Periodic polling hook and type contract for tracking active background tasks.
 * JA: 実行中バックグラウンドタスクの進捗・件数を定期ポーリング取得するカスタムフック。
 */

import { useCallback, useEffect, useRef, useState } from 'react'

import { useRealtime } from '@/contexts/RealtimeContext'
import api, { isBackgroundNetworkError, isDocumentHidden } from '@/lib/api'

export interface BgTask {
  id: string
  label: string
  type: string
  progress: number
  status: 'running' | 'cancelling' | 'cancelled' | 'done' | 'error'
  detail?: string
  server_id?: string
  created_at: string
}

/**
 * EN: Poll GET /tasks/ every 2s while tab is visible and react to task-started events.
 * JA: タブ可視時に 2 秒間隔で GET /tasks/ をポーリングし、task-started イベントにも即時追従する。
 */
export function useTaskPoller() {
  const { connected, subscribe } = useRealtime()
  const [tasks, setTasks] = useState<BgTask[]>([])
  const inFlightRef = useRef(false)
  const debounceTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  const poll = useCallback(async () => {
    if (isDocumentHidden() || inFlightRef.current) return
    inFlightRef.current = true
    try {
      const res = await api.get('/tasks/')
      setTasks(res.data.tasks ?? [])
    } catch (err) {
      if (!isBackgroundNetworkError(err)) {
        // EN: Preserve previous task snapshot on transient polling failures.
        // JA: 一時的なポーリング失敗時は直近のタスク一覧を保持する。
      }
    } finally {
      inFlightRef.current = false
    }
  }, [])

  useEffect(() => {
    const intervalMs = connected ? 15000 : 2000
    void poll()
    let timer = setInterval(poll, intervalMs)

    const handleVisibilityChange = () => {
      if (!isDocumentHidden()) {
        clearInterval(timer)
        void poll()
        timer = setInterval(poll, intervalMs)
      }
    }

    const handleTaskStarted = () => {
      void poll()
      setTimeout(() => { void poll() }, 500)
      setTimeout(() => { void poll() }, 1500)
    }

    const unsubscribe = subscribe('notifications', (ev) => {
      if (ev.event !== 'task.progress') return
      if (debounceTimerRef.current) return
      debounceTimerRef.current = setTimeout(() => {
        debounceTimerRef.current = null
        void poll()
      }, 250)
    })

    window.addEventListener('task-started', handleTaskStarted)
    document.addEventListener('visibilitychange', handleVisibilityChange)

    return () => {
      clearInterval(timer)
      if (debounceTimerRef.current) {
        clearTimeout(debounceTimerRef.current)
        debounceTimerRef.current = null
      }
      unsubscribe()
      window.removeEventListener('task-started', handleTaskStarted)
      document.removeEventListener('visibilitychange', handleVisibilityChange)
    }
  }, [connected, poll, subscribe])

  return { tasks, runningCount: tasks.filter((t) => t.status === 'running' || t.status === 'cancelling').length }
}
