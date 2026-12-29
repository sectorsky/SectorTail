// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Brings a backup that is stored elsewhere into a temporary local file and reports the progress.
 * JA: 別の場所にあるバックアップを一時的なローカルのファイルへ取り出し、進み具合を伝える。
 */
import { useCallback, useEffect, useRef, useState } from 'react'
import { backupApi } from '@/lib/api'
import { refreshNotificationsNow } from '@/lib/notificationStore'
import { sourceBody } from '@/lib/restoreSource'
import { LocalizedApiError } from '@/lib/utils'
import type { Backup, FetchState, RestoreSource } from '@/types'

const POLL_MS = 1000

export function fetchPercent(state: Pick<FetchState, 'received_bytes' | 'total_bytes'>): number {
  return state.total_bytes > 0 ? Math.min(99, Math.floor((state.received_bytes / state.total_bytes) * 100)) : 0
}

export function useFetchedBackup(serverId: string) {
  const [progress, setProgress] = useState<{ backupId: string; percent: number } | null>(null)
  const mounted = useRef(true)
  useEffect(() => {
    mounted.current = true
    return () => { mounted.current = false }
  }, [])

  /** EN: Resolves to false when the page was left meanwhile. JA: 途中で画面を離れた場合は false を返す。 */
  const fetchBackup = useCallback(async (backup: Backup, source: RestoreSource): Promise<boolean> => {
    const body = sourceBody(backup, source)
    const show = (state: FetchState) => setProgress({ backupId: backup.id ?? backup.path, percent: fetchPercent(state) })
    try {
      let state: FetchState = (await backupApi.fetch(serverId, body)).data
      refreshNotificationsNow()
      while (state.state === 'running') {
        if (!mounted.current) return false
        show(state)
        await new Promise((resolve) => setTimeout(resolve, POLL_MS))
        state = (await backupApi.fetchState(serverId, body)).data
      }
      if (state.state !== 'ready') throw new LocalizedApiError(state.error || 'i18n:backup.preview_source_error')
      return mounted.current
    } finally {
      if (mounted.current) setProgress(null)
    }
  }, [serverId])

  return { progress, fetchBackup }
}
