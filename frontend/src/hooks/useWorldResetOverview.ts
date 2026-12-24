'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Loads automated world reset reservations, plans, and history, and cancels a reservation.
 * JA: 自動ワールドリセットの予約・予定・履歴を取得し、予約を取り消すフック。
 */

import { useCallback, useEffect, useState } from 'react'
import toast from 'react-hot-toast'

import { useI18n } from '@/contexts/I18nContext'
import { serverApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'
import type { WorldResetOverview } from '@/types'

const RUNNING_REFRESH_MS = 5000

export function useWorldResetOverview(serverId: string | number) {
  const { t } = useI18n()
  const [overview, setOverview] = useState<WorldResetOverview | null>(null)
  const [loading, setLoading] = useState(true)
  const [cancelling, setCancelling] = useState(false)

  const load = useCallback(async () => {
    try {
      setOverview((await serverApi.getWorldResetOverview(serverId)).data)
    } catch (err) {
      toast.error(extractErrorMessage(err, t('common.error'), t))
    } finally {
      setLoading(false)
    }
  }, [serverId, t])

  useEffect(() => { void load() }, [load])

  const running = overview?.active?.status === 'running'
  useEffect(() => {
    if (!running) return
    const timer = setInterval(() => { void load() }, RUNNING_REFRESH_MS)
    return () => clearInterval(timer)
  }, [running, load])

  const cancelReservation = async (): Promise<boolean> => {
    setCancelling(true)
    try {
      await serverApi.cancelWorldResetReservation(serverId)
      toast.success(t('api.world_reset.reservation_cancelled'))
      return true
    } catch (err) {
      toast.error(extractErrorMessage(err, t('common.error'), t))
      return false
    } finally {
      setCancelling(false)
      void load()
    }
  }

  return { overview, loading, cancelling, cancelReservation }
}
