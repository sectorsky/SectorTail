// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Server list shared by the sidebar, the server header, and pickers. It survives page changes, so names and
 *     states appear at once instead of after another request.
 * JA: サイドバー・サーバーのヘッダー・選択欄で共有するサーバー一覧。画面を移動しても保持するため、
 *     名前や状態が再取得を待たずにすぐ表示される。
 */
import { isDocumentHidden, serverApi } from '@/lib/api'
import type { MinecraftServer } from '@/types'

export interface ServerListSnapshot {
  servers: MinecraftServer[]
  loaded: boolean
  /** EN: The first request finished, even if it failed. JA: 最初の取得が、失敗も含めて終わったかどうか。 */
  settled: boolean
}

const EMPTY: ServerListSnapshot = { servers: [], loaded: false, settled: false }
const MIN_INTERVAL_MS = 1000

let snapshot: ServerListSnapshot = EMPTY
let inFlight: Promise<void> | null = null
let rerun = false
let lastFetchedAt = 0
let ownerId: string | null = null
const listeners = new Set<() => void>()

export const getServerListSnapshot = (): ServerListSnapshot => snapshot
export const getEmptyServerList = (): ServerListSnapshot => EMPTY

export function subscribeServerList(listener: () => void): () => void {
  listeners.add(listener)
  return () => {
    listeners.delete(listener)
  }
}

function publish(next: ServerListSnapshot): void {
  snapshot = next
  listeners.forEach((listener) => listener())
}

/**
 * EN: Icon revision per server, so a replaced icon is fetched again wherever it is shown.
 * JA: サーバーごとのアイコンの版数。アイコンを差し替えたときに、表示中のすべての場所で取得し直す。
 */
const iconRevisions = new Map<string, number>()

export const getServerIconRevision = (serverId: string): number => iconRevisions.get(serverId) ?? 0

export function notifyServerIconChanged(serverId: string): void {
  iconRevisions.set(serverId, getServerIconRevision(serverId) + 1)
  listeners.forEach((listener) => listener())
}

/**
 * EN: Drop the list when a different account signs in, so nobody sees servers they cannot access.
 * JA: 別のアカウントに切り替わったら一覧を破棄し、アクセスできないサーバーが見えないようにする。
 */
export function setServerListOwner(userId: string | null): void {
  if (ownerId === userId) return
  ownerId = userId
  lastFetchedAt = 0
  publish(EMPTY)
}

export function refreshServerList({ force = false }: { force?: boolean } = {}): Promise<void> {
  if (inFlight) {
    rerun = rerun || force
    return inFlight
  }
  if (!force && (isDocumentHidden() || Date.now() - lastFetchedAt < MIN_INTERVAL_MS)) return Promise.resolve()
  const requestedBy = ownerId
  inFlight = serverApi
    .list()
    .then((res) => {
      if (requestedBy === ownerId) publish({ servers: Array.isArray(res.data) ? res.data : [], loaded: true, settled: true })
    })
    .catch(() => {
      // EN: Keep the last known list; the next refresh recovers. JA: 直前の一覧を維持し、次回の更新で回復させる。
      if (requestedBy === ownerId && !snapshot.settled) publish({ ...snapshot, settled: true })
    })
    .finally(() => {
      inFlight = null
      lastFetchedAt = Date.now()
      if (rerun) {
        rerun = false
        void refreshServerList({ force: true })
      }
    })
  return inFlight
}
