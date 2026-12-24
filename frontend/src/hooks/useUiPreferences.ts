'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Account-level display preferences, applied immediately and saved in the background.
 * JA: アカウント単位の表示設定。画面へすぐに反映し、保存は裏で行う。
 */
import { useCallback, useContext } from 'react'
import { AuthContext, type UiPreferences } from '@/contexts/AuthContext'
import { userApi } from '@/lib/api'
import { logger } from '@/lib/logger'

const DEFAULT_PREFERENCES: UiPreferences = { advanced_open: false, dismissed_guides: [], home_seen_at: null, overview_layout: null, overview_presets: [] }

export function useUiPreferences() {
  const auth = useContext(AuthContext)
  const setUser = auth?.setUser
  const preferences = auth?.user?.ui_preferences ?? DEFAULT_PREFERENCES

  const update = useCallback(
    async (patch: Partial<UiPreferences>): Promise<boolean> => {
      setUser?.((current) =>
        current
          ? { ...current, ui_preferences: { ...DEFAULT_PREFERENCES, ...current.ui_preferences, ...patch } }
          : current,
      )
      try {
        await userApi.updateMyUiPreferences(patch)
        return true
      } catch (err) {
        // EN: A display preference is not worth interrupting the user for; it stays applied until the next reload.
        // JA: 表示設定の保存失敗で操作を中断させない。次に読み込むまでは画面上の設定を維持する。
        logger.warn('[ui] failed to save display preferences', err)
        return false
      }
    },
    [setUser],
  )

  const dismissGuide = useCallback(
    (id: string) => update({ dismissed_guides: [...new Set([...preferences.dismissed_guides, id])] }),
    [preferences.dismissed_guides, update],
  )

  return { preferences, update, dismissGuide }
}
