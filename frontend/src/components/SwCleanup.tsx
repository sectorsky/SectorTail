'use client'

/**
 * EN: Client utility purging obsolete non-Serwist Service Workers while keeping /sw.js up to date.
 * JA: 旧形式の Service Worker 登録のみを解除し、正規の /sw.js オフライン基盤を最新状態に保つユーティリティ。
 */

import { useEffect } from 'react'

const PURGE_FLAG = 'sector-tail-sw-purged'
const PURGE_VERSION = 'v2'

function isCurrentSwRegistration(reg: ServiceWorkerRegistration): boolean {
  const urls = [reg.active?.scriptURL, reg.installing?.scriptURL, reg.waiting?.scriptURL]
  return urls.some((u) => typeof u === 'string' && u.endsWith('/sw.js'))
}

/**
 * EN: Preserve the Serwist /sw.js registration (updating it) and remove any legacy worker scripts once.
 * JA: 正規の /sw.js は維持・更新し、それ以外の旧 Service Worker 登録だけを 1 度だけクリーンアップします。
 */
export default function SwCleanup() {
  useEffect(() => {
    if (typeof navigator === 'undefined' || !('serviceWorker' in navigator)) return
    try {
      if (localStorage.getItem(PURGE_FLAG) === PURGE_VERSION) return
    } catch {
      /* noop */
    }
    ;(async () => {
      try {
        const regs = await navigator.serviceWorker.getRegistrations()
        await Promise.all(
          regs.map((r) =>
            isCurrentSwRegistration(r)
              ? r.update().catch(() => {})
              : r.unregister().catch(() => false),
          ),
        )
        localStorage.setItem(PURGE_FLAG, PURGE_VERSION)
      } catch {
        /* noop */
      }
    })()
  }, [])
  return null
}
