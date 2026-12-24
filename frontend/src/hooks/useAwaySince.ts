'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Moment from which the home screen reports what happened. It stays the same while a browser tab is in use, so
 *     the report does not empty itself on every refresh, and always reaches back at least half a day.
 * JA: ホームで出来事をまとめ始める時刻。更新のたびに空にならないよう、同じタブを使っている間は変えない。
 *     前回見たのが直前でも、少なくとも半日前からの出来事を対象にする。
 */
import { useEffect, useState } from 'react'
import { useUiPreferences } from '@/hooks/useUiPreferences'

const STORAGE_KEY = 'sector-tail-away-since'
const HOUR_MS = 60 * 60 * 1000

export function awaySince(homeSeenAt: string | null, now: number): string {
  const seen = homeSeenAt ? Date.parse(homeSeenAt) : now - 24 * HOUR_MS
  return new Date(Math.min(Number.isNaN(seen) ? now : seen, now - 12 * HOUR_MS)).toISOString()
}

export function useAwaySince(): string {
  const { preferences, update } = useUiPreferences()
  const [since] = useState(() => {
    try {
      return window.sessionStorage.getItem(STORAGE_KEY) || awaySince(preferences.home_seen_at, Date.now())
    } catch {
      return awaySince(preferences.home_seen_at, Date.now())
    }
  })

  useEffect(() => {
    try {
      if (window.sessionStorage.getItem(STORAGE_KEY)) return
      window.sessionStorage.setItem(STORAGE_KEY, since)
    } catch {
      // EN: Without storage every visit counts as a new one. JA: 保存できない環境では、開くたびに新しい訪問として扱う。
    }
    void update({ home_seen_at: new Date().toISOString() })
  }, [since, update])

  return since
}
