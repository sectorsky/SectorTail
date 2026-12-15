// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shared notification store managing polling, unread counts, and optimistic state updates.
 * JA: ポーリング制御、未読カウント、および楽観的更新を管理する通知センター共有ストア。
 */

import toast from 'react-hot-toast'
import { notificationApi, resolveBuiltinMessage, isDocumentHidden, isBackgroundNetworkError } from '@/lib/api'
import type { NotificationItem } from '@/components/NotificationCenter'

const POLL_INTERVAL_RUNNING = 1500
//  アイドル間隔を 5000ms → 3000ms に短縮 (タスク反映遅延の改善。
// サーバー負荷への配慮として 3000ms 未満にはしない。バックオフ上限 60s は維持)
const POLL_INTERVAL_IDLE = 3000
const POLL_INTERVAL_REALTIME_SAFETY = 30000
//  連続失敗時の指数バックオフ (上限 60 秒)
const BACKOFF_STEPS_MS = [5000, 10000, 30000, 60000]
const FAILURE_TOAST_THRESHOLD = 5

export const EMPTY_NOTIFICATIONS: NotificationItem[] = []

let snapshot: NotificationItem[] = EMPTY_NOTIFICATIONS
const listeners = new Set<() => void>()
let started = false
let stopped = false
let inFlight = false
let hasRunning = false
let consecutiveFailures = 0
let stopToastShown = false
let timer: ReturnType<typeof setTimeout> | null = null
//  フェッチ進行中に即時リフレッシュ要求が届いた場合の予約フラグ
let queuedImmediate = false
// システム更新の再起動待機中は不要なネットワークエラーを防ぐため一時停止する
let pausedForRestart = false
let realtimeConnected = false

/**
 * EN: Adjust notification polling cadence between WebSocket-backed safety sync and active HTTP polling fallback.
 * JA: WebSocket 接続状態に応じて通知ポーリング周期（長周期セーフティ同期 ⇔ 通常ポーリング）を切り替える。
 */
export function setRealtimeNotificationsConnected(connected: boolean): void {
  if (realtimeConnected === connected) return
  realtimeConnected = connected
  if (started && !stopped && !pausedForRestart && !inFlight) {
    scheduleNext()
  }
}

export function pauseNotificationPolling(): void {
  pausedForRestart = true
  if (timer) {
    clearTimeout(timer)
    timer = null
  }
}

export function resumeNotificationPolling(): void {
  if (!pausedForRestart) return
  pausedForRestart = false
  consecutiveFailures = 0
  stopToastShown = false
  if (started && !stopped) {
    void pollOnce()
  }
}

export function getNotificationsSnapshot(): NotificationItem[] {
  return snapshot
}

export function subscribeNotifications(cb: () => void): () => void {
  listeners.add(cb)
  return () => { listeners.delete(cb) }
}

function emit() {
  listeners.forEach((cb) => cb())
}

function notificationsAreEqual(a: NotificationItem[], b: NotificationItem[]): boolean {
  if (a.length !== b.length) return false
  for (let i = 0; i < a.length; i++) {
    const x = a[i], y = b[i]
    if (
      x.id !== y.id || x.status !== y.status || x.progress !== y.progress ||
      x.message !== y.message || x.detail !== y.detail || x.title !== y.title ||
      Boolean(x.is_read) !== Boolean(y.is_read)
    ) return false
  }
  return true
}

function dispatchCompletionEvents(prev: NotificationItem[], next: NotificationItem[]) {
  try {
    if (typeof window === 'undefined') return
    const wasRunning = new Set(
      prev.filter((n) => n.status === 'running' || n.status === 'cancelling').map((n) => n.id),
    )
    const justCompleted = next.filter(
      (n) => wasRunning.has(n.id) && (
        n.status === 'success' || n.status === 'failed' || n.status === 'cancelled'
      ),
    )
    if (justCompleted.length > 0) {
      window.dispatchEvent(new CustomEvent('task-completed', { detail: { items: justCompleted } }))
    }
  } catch { /* noop */ }
}

function currentInterval(): number {
  if (consecutiveFailures > 0) {
    return BACKOFF_STEPS_MS[Math.min(consecutiveFailures - 1, BACKOFF_STEPS_MS.length - 1)]
  }
  if (realtimeConnected) {
    return POLL_INTERVAL_REALTIME_SAFETY
  }
  return hasRunning ? POLL_INTERVAL_RUNNING : POLL_INTERVAL_IDLE
}

function scheduleNext() {
  if (stopped) return
  if (timer) clearTimeout(timer)
  timer = setTimeout(() => { void pollOnce() }, currentInterval())
}

async function pollOnce() {
  if (stopped || pausedForRestart || inFlight || isDocumentHidden()) return
  inFlight = true
  try {
    const res = await notificationApi.list({ limit: 50 })
    consecutiveFailures = 0
    stopToastShown = false
    const next = (res.data ?? []) as NotificationItem[]
    dispatchCompletionEvents(snapshot, next)
    hasRunning = next.some((n) => n.status === 'running' || n.status === 'cancelling')
    // 同一スナップショットなら state 更新をスキップ (不要な再レンダ抑止)
    if (!notificationsAreEqual(snapshot, next)) {
      snapshot = next
      emit()
    }
  } catch (e: any) {
    const status = e?.response?.status
    if (status === 401) {
      //  401 を受けたら即座に停止する。 のインターセプタが
      // ログイン画面へ遷移させるため、これ以上の再試行は無意味かつログ汚染。
      stopped = true
      if (timer) { clearTimeout(timer); timer = null }
      return
    }
    if (isBackgroundNetworkError(e)) {
      // バックグラウンド移行または復帰直後の通信遮断エラーは失敗カウント加算やエラー通知を行わない
      return
    }
    consecutiveFailures += 1
    if (consecutiveFailures >= FAILURE_TOAST_THRESHOLD && !stopToastShown) {
      stopToastShown = true
      toast.error(resolveBuiltinMessage('common.polling_stopped'))
    }
  } finally {
    inFlight = false
  }
  //  フェッチ進行中に refreshNotificationsNow() が呼ばれていた場合は
  // 直後にもう一度 pollOnce を実行し、最新のタスク状態を即座に反映する。
  if (queuedImmediate) {
    queuedImmediate = false
    if (!stopped) {
      if (timer) { clearTimeout(timer); timer = null }
      void pollOnce()
      return
    }
  }
  scheduleNext()
}

/**
 * EN: Start or resume notification polling on mount, task completion, or window focus.
 * JA: マウント時、タスク完了時、またはウィンドウフォーカス復帰時にポーリングを開始・再開する。
 */
export function startNotificationPolling() {
  if (typeof window === 'undefined') return
  if (started && !stopped) return
  started = true
  stopped = false
  stopToastShown = false
  consecutiveFailures = 0
  void pollOnce()
}

/**
 * EN: Trigger immediate notification refresh upon task dispatch, resetting polling interval.
 * JA: タスク起動時などに即座に通知を再取得し、ポーリング間隔を再スケジュールする。
 */
export function refreshNotificationsNow() {
  if (typeof window === 'undefined') return
  if (!started || stopped) {
    startNotificationPolling()
    return
  }
  if (inFlight) {
    queuedImmediate = true
    return
  }
  if (timer) { clearTimeout(timer); timer = null }
  void pollOnce()
}

//  再開トリガの登録 (モジュール読み込み時に 1 回だけ)。
if (typeof window !== 'undefined') {
  window.addEventListener('task-completed', () => startNotificationPolling())
  //  'task-started' を発火する全操作 (アップロード・削除等を含む) で
  // 即時リフレッシュを行う (明示呼び出しと併用。連続呼び出しは inFlight /
  // queuedImmediate ガードにより最大 2 回のフェッチに収まる)。
  window.addEventListener('task-started', () => refreshNotificationsNow())
  document.addEventListener('visibilitychange', () => {
    if (!isDocumentHidden()) refreshNotificationsNow()
  })
}

/**
 * EN: Mark a single notification as read optimistically and persist to the backend.
 * JA: 指定された通知を楽観的に既読化し、バックエンドへ永続化する。
 */
export async function markNotificationRead(id: string): Promise<void> {
  if (!id) return
  let changed = false
  snapshot = snapshot.map((n) => {
    if (n.id === id && !n.is_read) {
      changed = true
      return { ...n, is_read: true }
    }
    return n
  })
  if (changed) emit()
  try {
    await notificationApi.markRead(id)
  } catch {
    void pollOnce()
  }
}

/**
 * EN: Mark all visible notifications as read optimistically and persist to the backend.
 * JA: 閲覧可能なすべての通知を楽観的に既読化し、バックエンドへ一括保存する。
 */
export async function markAllNotificationsRead(): Promise<void> {
  let changed = false
  snapshot = snapshot.map((n) => {
    if (!n.is_read) {
      changed = true
      return { ...n, is_read: true }
    }
    return n
  })
  if (changed) emit()
  try {
    await notificationApi.markAllRead()
  } catch {
    void pollOnce()
  }
}

/**
 * EN: Delete a single finished notification optimistically and sync with the backend store.
 * JA: 指定された終了済み通知をストアから楽観的に除去し、バックエンド削除と同期する。
 */
export async function deleteNotificationItem(id: string): Promise<boolean> {
  if (!id) return false
  const prev = snapshot
  const next = prev.filter((n) => n.id !== id)
  if (next.length !== prev.length) {
    snapshot = next
    hasRunning = next.some((n) => n.status === 'running' || n.status === 'cancelling')
    emit()
  }
  try {
    await notificationApi.delete(id)
    return true
  } catch (err) {
    snapshot = prev
    hasRunning = prev.some((n) => n.status === 'running' || n.status === 'cancelling')
    emit()
    void pollOnce()
    throw err
  }
}

/**
 * EN: Clear finished notifications permitted for the active user and refresh the notification snapshot.
 * JA: 権限範囲内の終了済み通知を一括削除し、通知スナップショットを即時再取得する。
 */
export async function clearFinishedNotifications(
  params?: { type?: string; status?: string; server_id?: string; keyword?: string },
): Promise<number> {
  const res = await notificationApi.clearFinished(params)
  refreshNotificationsNow()
  return Number(res.data?.deleted ?? 0)
}
