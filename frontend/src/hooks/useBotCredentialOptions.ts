'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook loading selectable Discord Bot credential sets (global + optional server scope).
 * JA: 選択可能な Discord Bot 資格情報セット（グローバル＋任意のサーバー専用）を取得するカスタムフック。
 */

import { useCallback, useEffect, useState } from 'react'
import { discordCredentialsApi } from '@/lib/api'
import { logger } from '@/lib/logger'
import type { DiscordCredentialSetSafe } from '@/lib/automation/taskTypes'

export function useBotCredentialOptions(
  serverId?: string | null,
  refreshEpoch = 0,
  enabled = true,
) {
  const [options, setOptions] = useState<DiscordCredentialSetSafe[]>([])
  const [loading, setLoading] = useState(false)
  const [loadFailed, setLoadFailed] = useState(false)

  const reload = useCallback(async () => {
    if (!enabled) {
      setOptions([])
      return
    }
    setLoading(true)
    setLoadFailed(false)
    try {
      const params: { server_id?: string; kind: 'bot' } = { kind: 'bot' }
      if (serverId) params.server_id = serverId
      const res = await discordCredentialsApi.listForTask(params)
      const list = Array.isArray(res.data) ? (res.data as DiscordCredentialSetSafe[]) : []
      setOptions(list.filter((item) => item.kind === 'bot'))
    } catch (err) {
      logger.debug('Failed to load Discord bot credential options', err)
      setOptions([])
      setLoadFailed(true)
    } finally {
      setLoading(false)
    }
  }, [enabled, serverId])

  useEffect(() => {
    void reload()
  }, [reload, refreshEpoch])

  return { options, loading, loadFailed, reload }
}
