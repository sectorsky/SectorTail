'use client'

/**
 * EN: Client utility purging stale Service Worker registrations and Cache Storage instances once on startup.
 * JA: 起動時に古い Service Worker 登録および Cache Storage インスタンスを確実にパージするユーティリティ。
 */

import { useEffect } from 'react'

const PURGE_FLAG = 'sector-tail-sw-purged'
const PURGE_VERSION = 'v1'

/**
 * EN: SwCleanup unregisters persistent service workers to prevent cache pollution and reload loops.
 * JA: 永続化された Service Worker を解除し、キャッシュ汚染や無限リロードループを防止します。
 */
export default function SwCleanup() {
  useEffect(() => {
    if (typeof navigator === 'undefined' || !('serviceWorker' in navigator)) return
    try {
      if (localStorage.getItem(PURGE_FLAG) === PURGE_VERSION) return
    } catch { /* noop */ }
    ;(async () => {
      try {
        const regs = await navigator.serviceWorker.getRegistrations()
        await Promise.all(regs.map((r) => r.unregister()))
        if (typeof caches !== 'undefined') {
          const keys = await caches.keys()
          await Promise.all(keys.map((k) => caches.delete(k)))
        }
        localStorage.setItem(PURGE_FLAG, PURGE_VERSION)
      } catch { /* noop */ }
    })()
  }, [])
  return null
}
