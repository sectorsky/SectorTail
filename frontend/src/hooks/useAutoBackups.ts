'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Automations that back up one server, whichever screen they were created on. The value is null while loading
 *     and when the user may not read automations.
 * JA: 1 台のサーバーをバックアップするオートメーション。作成した画面は問わない。読み込み中と、オートメーションの
 *     閲覧権限がない場合は null になる。
 */
import { useCallback, useEffect, useState } from 'react'
import { useAuth } from '@/contexts/AuthContext'
import { automationApi } from '@/lib/api'
import type { Automation } from '@/lib/automation'
import { findAutoBackups } from '@/lib/autoBackup'
import { logger } from '@/lib/logger'
import { PERM } from '@/lib/permissions'

export function useAutoBackups(serverId: string) {
  const { user, hasServerPermission } = useAuth()
  const canRead = hasServerPermission(PERM.AUTOMATION_READ, serverId)
  const canSetUp = hasServerPermission(PERM.AUTOMATION_WRITE, serverId) && hasServerPermission(PERM.BACKUP_CREATE, serverId)
  const isAdmin = user?.role === 'admin'
  const [automations, setAutomations] = useState<Automation[] | null>(null)

  const reload = useCallback(async () => {
    if (!canRead) return
    try {
      const lists = await Promise.all([automationApi.list(serverId), ...(isAdmin ? [automationApi.list()] : [])])
      setAutomations(findAutoBackups(lists.flatMap((res) => res.data), serverId))
    } catch (err) {
      logger.warn('[auto_backup] automations unavailable', err)
    }
  }, [canRead, isAdmin, serverId])
  useEffect(() => { void reload() }, [reload])

  return { automations, canSetUp, reload }
}
