'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Client utility unregistering Service Workers in development and purging stale caches in production.
 * JA: 開発環境で Service Worker とキャッシュを無条件解除し、本番環境で不要キャッシュと非 Serwist ワーカーを整理するユーティリティ。
 */

import { useEffect } from 'react'

const PURGE_FLAG = 'sector-tail-sw-purged'
const PURGE_VERSION = 'v3'
const STALE_RUNTIME_CACHES = new Set([
  'next-static-js-assets',
  'static-js-assets',
  'apis',
  'pages-rsc',
  'pages-rsc-prefetch',
  'pages',
])

function isCurrentSwRegistration(reg: ServiceWorkerRegistration): boolean {
  const urls = [reg.active?.scriptURL, reg.installing?.scriptURL, reg.waiting?.scriptURL]
  return urls.some((u) => typeof u === 'string' && u.endsWith('/sw.js'))
}

/**
 * EN: Unregister all Service Workers in non-production builds or maintain clean /sw.js state in production.
 * JA: 非本番ビルドでは全 Service Worker と CacheStorage を解除・削除し、本番環境では /sw.js を最新化して不要キャッシュを消去する。
 */
export default function SwCleanup() {
  useEffect(() => {
    if (typeof navigator === 'undefined' || !('serviceWorker' in navigator)) return
    const isProduction = process.env.NODE_ENV === 'production'

    if (!isProduction) {
      ;(async () => {
        try {
          if (typeof window !== 'undefined' && 'caches' in window && window.caches) {
            const keys = await window.caches.keys()
            await Promise.all(keys.map((key) => window.caches.delete(key).catch(() => false)))
          }
          const regs = await navigator.serviceWorker.getRegistrations()
          await Promise.all(regs.map((reg) => reg.unregister().catch(() => false)))
        } catch {
          /* noop */
        }
      })()
      return
    }

    try {
      if (localStorage.getItem(PURGE_FLAG) === PURGE_VERSION) return
    } catch {
      /* noop */
    }
    ;(async () => {
      try {
        if (typeof window !== 'undefined' && 'caches' in window && window.caches) {
          const keys = await window.caches.keys()
          await Promise.all(
            keys
              .filter((key) => STALE_RUNTIME_CACHES.has(key))
              .map((key) => window.caches.delete(key).catch(() => false)),
          )
        }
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
