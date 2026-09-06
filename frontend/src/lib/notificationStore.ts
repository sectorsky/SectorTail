/**
 * [F-105] 通知ポーリング共有ストア (シングルトン)。
 *
 * 背景 (不具合⑦): Header (useNotificationPoller 1.5s/5s) と Sidebar
 * (pollTasks 3s) が同一 API (/api/notifications) を 2 系統でポーリングし、
 * catch で 401 を握りつぶして無限再試行するため、バックエンドログに
 * 307/401 が湧き続ける状態だった。本ストアでポーリングを 1 系統に統合し、
 *   - 401 受信時: 即座に停止 (task-completed / visibilitychange / 再ログインで再開)
 *   - 連続失敗時: 指数バックオフ (5s → 10s → 30s → 上限 60s) + 一時停止通知
 * を行う。純ロジック変更のため Windows / Ubuntu / Termux の互換性影響なし。
 */
import toast from 'react-hot-toast'
import { notificationApi, resolveBuiltinMessage } from '@/lib/api'
import type { NotificationItem } from '@/components/NotificationCenter'

const POLL_INTERVAL_RUNNING = 1500
const POLL_INTERVAL_IDLE = 5000
// [F-105] 連続失敗時の指数バックオフ (上限 60 秒)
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
      x.message !== y.message || x.detail !== y.detail || x.title !== y.title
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
  return hasRunning ? POLL_INTERVAL_RUNNING : POLL_INTERVAL_IDLE
}

function scheduleNext() {
  if (stopped) return
  if (timer) clearTimeout(timer)
  timer = setTimeout(() => { void pollOnce() }, currentInterval())
}

async function pollOnce() {
  if (stopped || inFlight) return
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
      // [F-105] 401 を受けたら即座に停止する。F-104 のインターセプタが
      // ログイン画面へ遷移させるため、これ以上の再試行は無意味かつログ汚染。
      stopped = true
      if (timer) { clearTimeout(timer); timer = null }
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
  scheduleNext()
}

/**
 * ポーリング開始 / 再開。Header / Sidebar のマウント時・task-completed
 * イベント・タブ復帰 (visibilitychange) ・再ログイン後に呼ばれる。
 * 401 で停止中でも再開できるよう stopped フラグをリセットする。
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

// [F-105] 再開トリガの登録 (モジュール読み込み時に 1 回だけ)。
if (typeof window !== 'undefined') {
  window.addEventListener('task-completed', () => startNotificationPolling())
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) startNotificationPolling()
  })
}
