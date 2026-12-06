'use client';
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook managing server backup history lists, profile states, and status polling.
 * JA: サーバーバックアップ履歴一覧、プロファイル状態、および状態ポーリングを管理するカスタムフック。
 */

import { useCallback, useEffect, useRef, useState } from 'react'
import toast from 'react-hot-toast'

import { useI18n } from '@/contexts/I18nContext'
import { backupApi } from '@/lib/api'
import { logger } from '@/lib/logger'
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
  /**
 * EN: Query API once to update profiles and backups to latest state.
 * JA: APIを一度呼び出してプロファイルおよびバックアップ一覧を最新に更新する。
 */
  load: (silent?: boolean) => Promise<boolean>
  /**
 * EN: Trigger short-interval status polling following backup execution.
 * JA: バックアップ実行直後などに短期間のポーリングを開始する。
 */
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
   * EN: Fetch backup history and profile list into state, throttling toasts to prevent spam.
   * JA: 履歴およびプロファイル一覧を取得してstateへ設定し、過度なトースト通知を抑制する。
   */
  const load = useCallback(async (silent: boolean = false): Promise<boolean> => {
    try {
      const [profileRes, backupRes] = await Promise.all([
        backupApi.listProfiles(serverId),
        backupApi.list(serverId),
      ])
      setProfiles(profileRes.data)
      // EN: Replace list cleanly because each row corresponds 1:1 to a card keyed by immutable backup UUID.
      // JA: 1 レコードが 1 カードに対応し React key に不変の backup.id (UUID) を用いるため一覧をそのまま置換する。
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

      logger.warn(
        '[backup] load failed (count=' + consecutiveFailureRef.current + '):',
        err?.response?.status, err?.message,
      )
      const shouldNotify =
        !silent ||
        consecutiveFailureRef.current === 1 ||
        consecutiveFailureRef.current % TOAST_REMINDER_EVERY === 0
      if (shouldNotify) {
        const detail = extractErrorMessage(err, t('backup.load_error'), t)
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
 * EN: Internal key representing Other profile, aligning with backend locale-independent identifier.
 * JA: ロケール非依存のバックエンド固定キーと協調するOtherプロファイル識別用定数。
 */
export const OTHER_PROFILE_KEY = '__other__'
const LEGACY_OTHER_NAMES = new Set(['その他', 'Other', 'Otros', '其他', '기타'])

export function isOtherProfileName(name?: string | null): boolean {
  if (!name) return false
  if (name === OTHER_PROFILE_KEY) return true
  return LEGACY_OTHER_NAMES.has(name)
}

/**
 * EN: Helper resolving internal profile name key to human-readable UI label.
 * JA: 内部プロファイル名キーを可読なUI表示用文字列へ解決するヘルパー。
 */
export function useResolveProfileName() {
  const { t } = useI18n()
  return (rawName?: string | null, fallback?: string) => {
    if (isOtherProfileName(rawName)) return t('backup.other_profile')
    return rawName || fallback || t('backup.no_profile')
  }
}
