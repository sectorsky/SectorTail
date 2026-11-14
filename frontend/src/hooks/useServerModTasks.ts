'use client'

/**
 * EN: Custom hook polling background mod/plugin installation tasks, tracking fast completions and errors.
 * JA: Mod・プラグイン導入バックグラウンドタスクの進捗、高速完了、および失敗状態を追跡するカスタムフック。
 */

import { useCallback, useEffect, useRef, useState } from 'react'
import Cookies from 'js-cookie'
import { getApiBase } from '@/lib/api'
import {
  areModInstallTasksEqual,
  createModTaskTrackerState,
  MOD_TASK_DISPATCH_WINDOW_MS,
  MOD_TASK_POLL_FAST_MS,
  MOD_TASK_POLL_IDLE_MS,
  pruneExpiredRetainedTasks,
  reconcileModInstallTasks,
  registerDispatchedModTasks,
} from '@/lib/modTasks'
import type { ModInstallTask, ModTaskStartedDetail } from '@/types/mods'

interface UseServerModTasksOptions {
  onTaskSettled?: (settledTasks: ModInstallTask[]) => void
}

export function useServerModTasks(serverId: string, options?: UseServerModTasksOptions) {
  const [activeTasks, setActiveTasks] = useState<ModInstallTask[]>([])

  const onTaskSettledRef = useRef(options?.onTaskSettled)
  const serverIdRef = useRef(serverId)
  useEffect(() => {
    onTaskSettledRef.current = options?.onTaskSettled
    serverIdRef.current = serverId
  }, [options?.onTaskSettled, serverId])

  const trackerRef = useRef(createModTaskTrackerState())
  const visibleTasksRef = useRef<ModInstallTask[]>([])
  const pollTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const expiryTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const inFlightRef = useRef(false)
  const queuedImmediateRef = useRef(false)
  const fastPollUntilRef = useRef(0)
  const hasRunningRef = useRef(false)
  const disposedRef = useRef(false)

  const applyVisibleTasks = useCallback((nextVisible: ModInstallTask[]) => {
    if (!areModInstallTasksEqual(visibleTasksRef.current, nextVisible)) {
      visibleTasksRef.current = nextVisible
      setActiveTasks(nextVisible)
    }
  }, [])

  const scheduleExpiryFlush = useCallback(
    (nextExpiryMs: number | null) => {
      if (expiryTimerRef.current) {
        clearTimeout(expiryTimerRef.current)
        expiryTimerRef.current = null
      }
      if (nextExpiryMs === null || disposedRef.current) return

      expiryTimerRef.current = setTimeout(() => {
        if (disposedRef.current) return
        const { retainedVisible, nextExpiryMs: upcoming } = pruneExpiredRetainedTasks(
          trackerRef.current,
          Date.now()
        )
        const running = visibleTasksRef.current.filter((t) => t.status === 'running')
        const runningIds = new Set(running.map((t) => t.id))
        applyVisibleTasks([...running, ...retainedVisible.filter((t) => !runningIds.has(t.id))])
        scheduleExpiryFlush(upcoming)
      }, Math.max(20, nextExpiryMs + 20))
    },
    [applyVisibleTasks]
  )

  const dismissTask = useCallback(
    (taskId: string) => {
      trackerRef.current.retainedTasks.delete(taskId)
      const { retainedVisible, nextExpiryMs } = pruneExpiredRetainedTasks(
        trackerRef.current,
        Date.now()
      )
      const running = visibleTasksRef.current.filter((t) => t.status === 'running')
      const runningIds = new Set(running.map((t) => t.id))
      applyVisibleTasks([...running, ...retainedVisible.filter((t) => !runningIds.has(t.id))])
      scheduleExpiryFlush(nextExpiryMs)
    },
    [applyVisibleTasks, scheduleExpiryFlush]
  )

  const fetchTasksRef = useRef<() => Promise<void>>(async () => {})

  const fetchTasks = useCallback(async () => {
    if (disposedRef.current || !serverId) return
    if (inFlightRef.current) {
      queuedImmediateRef.current = true
      return
    }
    inFlightRef.current = true
    const requestServerId = serverId

    try {
      const token = Cookies.get('token')
      const res = await fetch(`${getApiBase()}/api/tasks/`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      })
      if (!res.ok || disposedRef.current || serverIdRef.current !== requestServerId) return

      const data = await res.json()
      const rawTasks: (ModInstallTask & { type?: string })[] = Array.isArray(data?.tasks)
        ? data.tasks
        : []
      const relevant: ModInstallTask[] = rawTasks
        .filter((task) => task.server_id === requestServerId && task.type === 'install')
        .map((task) => ({
          id: task.id,
          label: task.label,
          progress: typeof task.progress === 'number' ? task.progress : 0,
          status:
            task.status === 'done' || task.status === 'error' ? task.status : 'running',
          detail: task.detail,
          server_id: task.server_id,
          created_at: task.created_at,
        }))

      const result = reconcileModInstallTasks(trackerRef.current, relevant, Date.now())
      hasRunningRef.current = result.hasRunning
      if (!result.hasRunning && trackerRef.current.trackedIds.size === 0) {
        fastPollUntilRef.current = 0
      }

      applyVisibleTasks(result.visibleTasks)
      scheduleExpiryFlush(result.nextExpiryMs)

      if (result.settledTasks.length > 0) {
        onTaskSettledRef.current?.(result.settledTasks)
      }
    } catch {
      // EN: Ignore transient polling errors cleanly so periodic retries continue undisturbed.
      // JA: 一時的なポーリング失敗は握りつぶし、後続の定期再取得を妨げない。
    } finally {
      inFlightRef.current = false
      if (!disposedRef.current && serverIdRef.current === requestServerId) {
        if (queuedImmediateRef.current) {
          queuedImmediateRef.current = false
          void fetchTasksRef.current()
        } else {
          if (pollTimerRef.current) clearTimeout(pollTimerRef.current)
          const useFastPoll =
            hasRunningRef.current ||
            trackerRef.current.trackedIds.size > 0 ||
            Date.now() < fastPollUntilRef.current
          pollTimerRef.current = setTimeout(
            () => {
              void fetchTasksRef.current()
            },
            useFastPoll ? MOD_TASK_POLL_FAST_MS : MOD_TASK_POLL_IDLE_MS
          )
        }
      }
    }
  }, [serverId, applyVisibleTasks, scheduleExpiryFlush])

  useEffect(() => {
    fetchTasksRef.current = fetchTasks
  }, [fetchTasks])

  useEffect(() => {
    disposedRef.current = false
    trackerRef.current = createModTaskTrackerState()
    visibleTasksRef.current = []
    hasRunningRef.current = false
    fastPollUntilRef.current = 0
    queuedImmediateRef.current = false
    setActiveTasks([])

    void fetchTasks()

    const handleTaskStarted = (event: Event) => {
      const detail = (event as CustomEvent<ModTaskStartedDetail | undefined>).detail
      if (detail?.serverId && detail.serverId !== serverId) return

      if (Array.isArray(detail?.taskIds) && detail.taskIds.length > 0) {
        registerDispatchedModTasks(trackerRef.current, detail.taskIds)
      }
      fastPollUntilRef.current = Date.now() + MOD_TASK_DISPATCH_WINDOW_MS
      if (pollTimerRef.current) {
        clearTimeout(pollTimerRef.current)
        pollTimerRef.current = null
      }
      void fetchTasks()
    }

    const handleVisibilityChange = () => {
      if (typeof document !== 'undefined' && !document.hidden) {
        void fetchTasks()
      }
    }

    window.addEventListener('task-started', handleTaskStarted)
    document.addEventListener('visibilitychange', handleVisibilityChange)
    return () => {
      disposedRef.current = true
      if (pollTimerRef.current) clearTimeout(pollTimerRef.current)
      if (expiryTimerRef.current) clearTimeout(expiryTimerRef.current)
      window.removeEventListener('task-started', handleTaskStarted)
      document.removeEventListener('visibilitychange', handleVisibilityChange)
    }
  }, [serverId, fetchTasks])

  return { activeTasks, dismissTask }
}
