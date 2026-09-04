'use client'
/**
 * バックアップ履歴 / プロファイル状態を管理するカスタムフック。
 *
 * 旧 `app/servers/[id]/backup/page.tsx` のロード / ポーリング / トースト抑制
 * 関連ロジックをまとめて取り出したもの。 page 側はこのフックの返り値だけを
 * 使ってレンダリングに集中する。
 *
 * ──────────────────────────────────────────────────────────────────
 * 今回 (バックアップ履歴の上書き・重複表示問題) の修正点
 * ──────────────────────────────────────────────────────────────────
 *
 * バックエンドの ``backup_history.list_backups`` が
 * 「1 ``Backup`` row = 1 履歴カード」 (集約しない) になったため、
 *
 *   - 各カードは ``backup.id`` (UUID) を一意キーとして持つ
 *   - ``setBackups(...)`` は通常どおり API レスポンスで全置換 (= 並びは
 *     ``created_at DESC`` のまま)
 *
 * とすれば、 React の差分計算が安定して動く。明示的な ``unshift`` /
 * ``concat`` を実装する必要は無い (= 既存カードを **意図せず置き換える**
 * 経路はもう存在しない)。リアルタイム反映の責務は引き続き
 * ``startPolling`` / ``task-completed`` イベントが担当する。
 */
import { useCallback, useEffect, useRef, useState } from 'react'
import toast from 'react-hot-toast'

import { useI18n } from '@/contexts/I18nContext'
import { backupApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'
import { Backup, BackupProfile } from '@/types'

const LOAD_ERROR_TOAST_ID = 'backup-load-error'
const POLL_INTERVAL_BASE_MS = 4000
const POLL_INTERVAL_MAX_MS = 60_000
const TOAST_REMINDER_EVERY = 5
const POLL_DURATION_AFTER_TASK_MS = 5 * 60 * 1000

export interface UseBackupHistoryResult {
  profiles: BackupProfile[]
  backups: Backup[]
  loading: boolean
  /** API を 1 度だけ叩き、 profiles / backups を最新に更新する。 */
  load: (silent?: boolean) => Promise<boolean>
  /** バックアップ実行直後など、追加で短期間ポーリングを始めたいときに呼ぶ。 */
  startPolling: (durationMs?: number) => void
  /** ポーリングを即時停止する。 */
  stopPolling: () => void
}

export function useBackupHistory(serverId: string): UseBackupHistoryResult {
  const { t } = useI18n()
  const [profiles, setProfiles] = useState<BackupProfile[]>([])
  const [backups, setBackups] = useState<Backup[]>([])
  const [loading, setLoading] = useState(true)

  // ── トースト抑制 / adaptive polling 用 refs ──
  const consecutiveFailureRef = useRef<number>(0)
  const lastLoadOkRef = useRef<boolean>(true)
  const pollTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const pollExpiryRef = useRef<number>(0)

  /**
   * 履歴 + プロファイル一覧を取得して state にセットする。
   * `silent=true` のときも初回失敗 / N 回ごとはトーストを出す
   * (トースト爆発を防ぎつつ、見えない問題化も防ぐ)。
   */
  const load = useCallback(async (silent: boolean = false): Promise<boolean> => {
    try {
      const [profileRes, backupRes] = await Promise.all([
        backupApi.listProfiles(serverId),
        backupApi.list(serverId),
      ])
      setProfiles(profileRes.data)
      // 不具合修正: 1 row = 1 カードで返ってくるため、そのまま全置換で OK。
      // React の key は backup.id (= UUID) を使うので、再描画でカードが
      // 入れ替わったり古いカードが上書きされる経路は発生しない。
      setBackups(backupRes.data.backups)

      if (consecutiveFailureRef.current >= TOAST_REMINDER_EVERY) {
        toast.dismiss(LOAD_ERROR_TOAST_ID)
      }
      consecutiveFailureRef.current = 0
      lastLoadOkRef.current = true
      return true
    } catch (err: any) {
      consecutiveFailureRef.current += 1
      lastLoadOkRef.current = false
      // eslint-disable-next-line no-console
      console.warn(
        '[backup] load failed (count=' + consecutiveFailureRef.current + '):',
        err?.response?.status, err?.message,
      )
      const shouldNotify =
        consecutiveFailureRef.current === 1 ||
        consecutiveFailureRef.current % TOAST_REMINDER_EVERY === 0
      if (shouldNotify) {
        const detail = extractErrorMessage(err, t('backup.load_error'))
        toast.error(detail || t('backup.load_error'), {
          id: LOAD_ERROR_TOAST_ID,
          duration: 4000,
        })
      }
      return false
    } finally {
      setLoading(false)
    }
  }, [serverId, t])

  // ── adaptive polling ──
  const computePollInterval = useCallback((): number => {
    const f = consecutiveFailureRef.current
    if (f <= 1) return POLL_INTERVAL_BASE_MS
    if (f === 2) return POLL_INTERVAL_BASE_MS * 2
    if (f === 3) return POLL_INTERVAL_BASE_MS * 4
    if (f === 4) return Math.min(POLL_INTERVAL_BASE_MS * 8, POLL_INTERVAL_MAX_MS)
    return POLL_INTERVAL_MAX_MS
  }, [])

  const stopPolling = useCallback(() => {
    if (pollTimerRef.current) {
      clearTimeout(pollTimerRef.current)
      pollTimerRef.current = null
    }
  }, [])

  const scheduleNextPoll = useCallback(() => {
    if (Date.now() > pollExpiryRef.current) {
      stopPolling()
      return
    }
    const delay = computePollInterval()
    pollTimerRef.current = setTimeout(async () => {
      await load(true)
      scheduleNextPoll()
    }, delay)
  }, [computePollInterval, load, stopPolling])

  const startPolling = useCallback(
    (durationMs: number = POLL_DURATION_AFTER_TASK_MS) => {
      pollExpiryRef.current = Date.now() + durationMs
      if (pollTimerRef.current) return
      scheduleNextPoll()
    },
    [scheduleNextPoll],
  )

  // 初回ロード
  useEffect(() => {
    load(false)
  }, [load])

  // task イベントによる自動ポーリング
  useEffect(() => {
    const onStarted = () => startPolling()
    const onCompleted = () => {
      // 完了直後は DB コミット遅延の保険として短時間ポーリング継続
      load(true)
      startPolling(15 * 1000)
    }
    if (typeof window !== 'undefined') {
      window.addEventListener('task-started', onStarted as any)
      window.addEventListener('task-completed', onCompleted as any)
    }
    return () => {
      if (typeof window !== 'undefined') {
        window.removeEventListener('task-started', onStarted as any)
        window.removeEventListener('task-completed', onCompleted as any)
      }
      stopPolling()
    }
  }, [load, startPolling, stopPolling])

  return { profiles, backups, loading, load, startPolling, stopPolling }
}

/**
 * "Other" プロファイルを表す内部キー。バックエンドが
 * ロケール非依存の固定キー ``__other__`` を採用しているのに合わせて、
 * フロントもこの定数で識別する。
 */
export const OTHER_PROFILE_KEY = '__other__'
const LEGACY_OTHER_NAMES = new Set(['その他', 'Other', 'Otros', '其他', '기타'])

export function isOtherProfileName(name?: string | null): boolean {
  if (!name) return false
  if (name === OTHER_PROFILE_KEY) return true
  return LEGACY_OTHER_NAMES.has(name)
}

/**
 * プロファイル名 (= バックエンドの内部キー or 表示名) を、
 * UI 上でユーザーが読む文字列に解決するヘルパー。
 */
export function useResolveProfileName() {
  const { t } = useI18n()
  return (rawName?: string | null, fallback?: string) => {
    if (isOtherProfileName(rawName)) return t('backup.other_profile')
    return rawName || fallback || t('backup.no_profile')
  }
}
