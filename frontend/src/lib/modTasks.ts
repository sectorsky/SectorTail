// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Helpers for dispatching mod installation task events and reconciling fast or completed download tasks.
 * JA: Mod・プラグイン導入タスクイベントの発行および高速完了を含むタスク状態統合ヘルパー。
 */

import type { ModInstallTask, ModTaskStartedDetail } from '@/types/mods'

export const MOD_TASK_DONE_TTL_MS = 4000
export const MOD_TASK_ERROR_TTL_MS = 10000
export const MOD_TASK_POLL_FAST_MS = 350
export const MOD_TASK_POLL_IDLE_MS = 2500
export const MOD_TASK_DISPATCH_WINDOW_MS = 10000

export interface RetainedModTask {
  task: ModInstallTask
  expiresAt: number
}

export interface ModTaskTrackerState {
  baselineInitialized: boolean
  trackedIds: Set<string>
  seenRunningIds: Set<string>
  knownSettledIds: Set<string>
  retainedTasks: Map<string, RetainedModTask>
}

export interface ReconcileModTasksResult {
  visibleTasks: ModInstallTask[]
  settledTasks: ModInstallTask[]
  hasRunning: boolean
  nextExpiryMs: number | null
}

/**
 * EN: Create an isolated initial tracker state for a server mods page session.
 * JA: サーバーの Mod ページセッション向けに初期化されたタスク追跡状態を生成する。
 */
export function createModTaskTrackerState(): ModTaskTrackerState {
  return {
    baselineInitialized: false,
    trackedIds: new Set<string>(),
    seenRunningIds: new Set<string>(),
    knownSettledIds: new Set<string>(),
    retainedTasks: new Map<string, RetainedModTask>(),
  }
}

/**
 * EN: Safely parse task_id from a fetch response JSON body when present.
 * JA: fetch レスポンスの JSON ボディから利用可能な task_id を安全に抽出する。
 */
export async function readTaskIdFromResponse(res: Response): Promise<string | null> {
  const data = await res.json().catch(() => null)
  return typeof data?.task_id === 'string' && data.task_id.length > 0 ? data.task_id : null
}

/**
 * EN: Dispatch a window task-started event carrying serverId and spawned background task IDs.
 * JA: サーバー ID と生成されたバックグラウンドタスク ID 群を含む task-started イベントを発行する。
 */
export function dispatchModTaskStarted(serverId: string, taskIds: string[]): void {
  if (typeof window === 'undefined') return
  window.dispatchEvent(
    new CustomEvent<ModTaskStartedDetail>('task-started', {
      detail: { serverId, taskIds },
    })
  )
}

/**
 * EN: Register newly dispatched task IDs so fast completions cannot be missed before the first poll.
 * JA: 初回ポーリング前の高速完了を取りこぼさないよう発行直後のタスク ID 群を登録する。
 */
export function registerDispatchedModTasks(state: ModTaskTrackerState, taskIds: string[]): void {
  for (const id of taskIds) {
    if (typeof id === 'string' && id.length > 0) {
      state.trackedIds.add(id)
    }
  }
}

/**
 * EN: Purge expired retained tasks and return remaining visible tasks plus the next expiration delay.
 * JA: 保持期限切れの完了・失敗タスクを除去し、表示中の残タスクと次回期限までの待機時間を返す。
 */
export function pruneExpiredRetainedTasks(
  state: ModTaskTrackerState,
  now: number
): { retainedVisible: ModInstallTask[]; nextExpiryMs: number | null } {
  let minRemaining: number | null = null
  const retainedVisible: ModInstallTask[] = []

  for (const [id, entry] of state.retainedTasks.entries()) {
    const remaining = entry.expiresAt - now
    if (remaining <= 0) {
      state.retainedTasks.delete(id)
      continue
    }
    retainedVisible.push(entry.task)
    if (minRemaining === null || remaining < minRemaining) {
      minRemaining = remaining
    }
  }

  return { retainedVisible, nextExpiryMs: minRemaining }
}

/**
 * EN: Reconcile polled backend install tasks with tracked/retained UI state and emit newly settled tasks once.
 * JA: バックエンドから取得した導入タスクと追跡・保持状態を統合し、新規完了/失敗タスクを 1 度だけ返す。
 */
export function reconcileModInstallTasks(
  state: ModTaskTrackerState,
  serverTasks: ModInstallTask[],
  now: number
): ReconcileModTasksResult {
  const runningTasks: ModInstallTask[] = []
  const finishedTasks: ModInstallTask[] = []
  const serverIds = new Set<string>()

  for (const task of serverTasks) {
    serverIds.add(task.id)
    if (task.status === 'running') {
      runningTasks.push(task)
      state.seenRunningIds.add(task.id)
      state.retainedTasks.delete(task.id)
    } else {
      finishedTasks.push(task)
    }
  }

  const settledTasks: ModInstallTask[] = []
  for (const task of finishedTasks) {
    if (state.knownSettledIds.has(task.id)) {
      const existing = state.retainedTasks.get(task.id)
      if (existing) existing.task = task
      continue
    }

    const wasTrackedOrRunning = state.trackedIds.has(task.id) || state.seenRunningIds.has(task.id)
    state.knownSettledIds.add(task.id)
    state.trackedIds.delete(task.id)
    state.seenRunningIds.delete(task.id)

    // EN: Ignore historical finished tasks already present on initial mount unless explicitly dispatched this session.
    // JA: 初回マウント時点で既に終了していた過去タスクは、今セッションで開始指定されたものを除き無視する。
    if (!state.baselineInitialized && !wasTrackedOrRunning) {
      continue
    }

    const ttl = task.status === 'error' ? MOD_TASK_ERROR_TTL_MS : MOD_TASK_DONE_TTL_MS
    state.retainedTasks.set(task.id, { task, expiresAt: now + ttl })
    settledTasks.push(task)
  }

  // EN: Prune finished IDs evicted from backend history to keep memory bounded across long sessions.
  // JA: バックエンド履歴から押し出された完了済み ID を整理し、長時間利用時のメモリ増加を防ぐ。
  if (state.baselineInitialized) {
    for (const id of state.knownSettledIds) {
      if (!serverIds.has(id) && !state.retainedTasks.has(id)) {
        state.knownSettledIds.delete(id)
      }
    }
  }
  state.baselineInitialized = true

  const runningIds = new Set(runningTasks.map((t) => t.id))
  const { retainedVisible, nextExpiryMs } = pruneExpiredRetainedTasks(state, now)
  const visibleTasks = [
    ...runningTasks,
    ...retainedVisible.filter((t) => !runningIds.has(t.id)),
  ]

  return {
    visibleTasks,
    settledTasks,
    hasRunning: runningTasks.length > 0,
    nextExpiryMs,
  }
}

/**
 * EN: Compare two task arrays by UI-visible fields to skip redundant React state updates during idle polling.
 * JA: 画面描画に関わる各項目を比較し、アイドルポーリング中の不要な再レンダリングを抑止する。
 */
export function areModInstallTasksEqual(a: ModInstallTask[], b: ModInstallTask[]): boolean {
  if (a.length !== b.length) return false
  for (let i = 0; i < a.length; i++) {
    const x = a[i]
    const y = b[i]
    if (
      x.id !== y.id ||
      x.status !== y.status ||
      x.progress !== y.progress ||
      x.detail !== y.detail ||
      x.label !== y.label
    ) {
      return false
    }
  }
  return true
}
