'use client';
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook and shared store managing system update availability checks and release notifications.
 * JA: システム更新の確認、最新リリース情報の取得、および通知を管理する共有ストア＆フック。
 */

import { useCallback, useEffect, useState } from 'react'
import { useAuth } from '@/contexts/AuthContext'
import { checkSystemUpdate, isDocumentHidden } from '@/lib/api'
import type { SystemUpdateCheckResponse } from '@/types'

const AUTO_REFRESH_STALE_MS = 30 * 60 * 1000 // 30分

interface SharedState {
  userId: string | null
  info: SystemUpdateCheckResponse | null
  loading: boolean
  error: unknown
  lastFetchedAt: number
}

let shared: SharedState = {
  userId: null,
  info: null,
  loading: false,
  error: null,
  lastFetchedAt: 0,
}

let inFlightPromise: Promise<SystemUpdateCheckResponse | null> | null = null
const subscribers = new Set<() => void>()

function emitChange(): void {
  subscribers.forEach((cb) => cb())
}

function resetSharedForUser(userId: string | null): void {
  if (shared.userId === userId) return
  shared = {
    userId,
    info: null,
    loading: false,
    error: null,
    lastFetchedAt: 0,
  }
  inFlightPromise = null
  emitChange()
}

async function performCheck(
  userId: string,
  force: boolean,
  silent: boolean,
): Promise<SystemUpdateCheckResponse | null> {
  if (inFlightPromise && !force) {
    return inFlightPromise
  }

  shared = { ...shared, userId, loading: true, error: null }
  emitChange()

  const req = checkSystemUpdate(force, { silent })
    .then((data) => {
      if (shared.userId === userId) {
        shared = {
          userId,
          info: data,
          loading: false,
          error: null,
          lastFetchedAt: Date.now(),
        }
        emitChange()
      }
      return data
    })
    .catch((err) => {
      if (shared.userId === userId) {
        shared = {
          ...shared,
          loading: false,
          error: err,
        }
        emitChange()
      }
      if (!silent) {
        throw err
      }
      return null
    })
    .finally(() => {
      if (inFlightPromise === req) {
        inFlightPromise = null
      }
    })

  inFlightPromise = req
  return req
}

export interface UseSystemUpdateCheckResult {
  isAdmin: boolean
  info: SystemUpdateCheckResponse | null
  loading: boolean
  error: unknown
  refresh: (force?: boolean, options?: { silent?: boolean }) => Promise<SystemUpdateCheckResponse | null>
}

export function useSystemUpdateCheck(options?: {
  /**
 * EN: If false, skip automatic background fetch on mount and only subscribe to shared state.
 * JA: false指定時はマウント時の自動取得を行わず共有状態のみを購読する。
 */
  autoFetch?: boolean
}): UseSystemUpdateCheckResult {
  const { user } = useAuth()
  // EN: Defer privileged update polling until mandatory initial password rotation finishes.
  // JA: 初期パスワード変更強制が完了するまで管理者向け更新確認フェッチを抑止する。
  const isAdmin = Boolean(user && user.is_active && user.role === 'admin' && !user.must_change_password)
  const activeAdminId = isAdmin && user ? user.id : null
  const autoFetch = options?.autoFetch ?? true

  const [, setTick] = useState(0)

  useEffect(() => {
    const listener = () => setTick((n) => n + 1)
    subscribers.add(listener)
    return () => {
      subscribers.delete(listener)
    }
  }, [])

  useEffect(() => {
    resetSharedForUser(activeAdminId)
  }, [activeAdminId])

  useEffect(() => {
    if (!activeAdminId || !autoFetch) return

    const maybeAutoCheck = () => {
      if (isDocumentHidden()) return
      const isStale = Date.now() - shared.lastFetchedAt > AUTO_REFRESH_STALE_MS
      if (!shared.info || isStale) {
        void performCheck(activeAdminId, false, true)
      }
    }

    maybeAutoCheck()

    const onVisibility = () => {
      if (!isDocumentHidden()) {
        maybeAutoCheck()
      }
    }
    document.addEventListener('visibilitychange', onVisibility)
    return () => document.removeEventListener('visibilitychange', onVisibility)
  }, [activeAdminId, autoFetch])

  const refresh = useCallback(
    async (force = true, refreshOpts?: { silent?: boolean }) => {
      if (!activeAdminId) return null
      return performCheck(activeAdminId, force, Boolean(refreshOpts?.silent))
    },
    [activeAdminId],
  )

  return {
    isAdmin,
    info: isAdmin ? shared.info : null,
    loading: isAdmin ? shared.loading : false,
    error: isAdmin ? shared.error : null,
    refresh,
  }
}
