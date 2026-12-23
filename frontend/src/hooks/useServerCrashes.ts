'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook loading a server's crash history and crash guard state, and removing the block on request.
 * JA: サーバーのクラッシュ履歴とクラッシュガードの状態を取得し、要求に応じて遮断を解除するカスタムフック。
 */

import { useCallback, useEffect, useState } from 'react'
import toast from 'react-hot-toast'

import { useI18n } from '@/contexts/I18nContext'
import { serverApi } from '@/lib/api'
import { logger } from '@/lib/logger'
import { extractErrorMessage } from '@/lib/utils'
import type { CrashGuardState, ServerCrashOverview, ServerStatus } from '@/types'

interface UseServerCrashesParams {
  serverId: string
  enabled: boolean
  status: ServerStatus
  guardState?: CrashGuardState
}

/**
 * EN: Reload whenever the server status or guard state changes, so the card follows the regular server polling.
 * JA: サーバーの状態またはガードの状態が変わるたびに再取得し、通常のサーバー更新に表示を追従させる。
 */
export function useServerCrashes({ serverId, enabled, status, guardState }: UseServerCrashesParams) {
  const { t } = useI18n()
  const [overview, setOverview] = useState<ServerCrashOverview | null>(null)
  const [fetchedAt, setFetchedAt] = useState(0)
  const [resetting, setResetting] = useState(false)

  const load = useCallback(async () => {
    if (!enabled) return
    try {
      const res = await serverApi.getCrashes(serverId)
      setOverview(res.data)
      setFetchedAt(Date.now())
    } catch (err) {
      logger.warn('[server_crashes] failed to load crash history', err)
    }
  }, [enabled, serverId])

  useEffect(() => {
    void load()
  }, [load, status, guardState])

  const resetGuard = useCallback(async () => {
    setResetting(true)
    try {
      await serverApi.resetCrashGuard(serverId)
      toast.success(t('crash.reset_success'))
      await load()
    } catch (err: unknown) {
      toast.error(extractErrorMessage(err, t('crash.reset_error'), t))
    } finally {
      setResetting(false)
    }
  }, [load, serverId, t])

  return { overview, fetchedAt, resetting, resetGuard }
}
