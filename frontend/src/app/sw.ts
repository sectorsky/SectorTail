// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Serwist service worker managing offline precaching, gateway-error fallback, and live API routing.
 * JA: オフライン事前キャッシュ、502 等ゲートウェイ異常時の専用画面フォールバック、および API 直通制御を担うサービスワーカー。
 */

import { defaultCache } from '@serwist/next/worker'
import type { PrecacheEntry, SerwistGlobalConfig, StrategyHandler } from 'serwist'
import { NetworkOnly, Serwist, Strategy } from 'serwist'

declare global {
  interface WorkerGlobalScope extends SerwistGlobalConfig {
    __SW_MANIFEST: (PrecacheEntry | string)[] | undefined
  }
}

declare const self: ServiceWorkerGlobalScope

const OFFLINE_FALLBACK_URL = '/~offline'
const OFFLINE_FALLBACK_CACHE = 'sectortail-offline-fallback-v1'
const GATEWAY_ERROR_STATUSES = new Set([502, 503, 504])

const EMERGENCY_OFFLINE_HTML = `<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>SectorTail - Offline</title>
<style>
  :root { color-scheme: light dark; }
  body {
    margin: 0; min-height: 100vh; display: flex; align-items: center; justify-content: center;
    padding: 20px; font-family: system-ui, sans-serif;
    background: Canvas; color: CanvasText;
  }
  main {
    max-width: 420px; width: 100%; border-radius: 24px; padding: 32px 24px; text-align: center;
    border: 1px solid GrayText;
  }
  h1 { font-size: 20px; margin: 0 0 12px; }
  p { font-size: 14px; line-height: 1.6; color: GrayText; margin: 0 0 20px; }
  button {
    border: 1px solid GrayText; border-radius: 14px; padding: 10px 20px;
    font-size: 14px; font-weight: 700; cursor: pointer; background: ButtonFace; color: ButtonText;
  }
</style>
</head>
<body>
  <main role="status" aria-live="polite">
    <h1 id="t">サーバーに接続できません</h1>
    <p id="d">SectorTail サーバーが停止中、または通信エラーが発生しています。復旧後に自動で再接続します。</p>
    <button type="button" id="b" onclick="window.location.reload()">今すぐ再接続</button>
  </main>
<script>
  try {
    var lang = localStorage.getItem('sector-tail-lang') || navigator.language || 'ja';
    if (String(lang).toLowerCase().indexOf('en') === 0) {
      document.getElementById('t').textContent = 'Cannot Connect to Server';
      document.getElementById('d').textContent = 'The SectorTail server appears stopped or unreachable. Reconnecting automatically once ready.';
      document.getElementById('b').textContent = 'Reconnect Now';
    }
  } catch (e) {}
  setInterval(function() {
    fetch('/api/system/health?_t=' + Date.now(), { cache: 'no-store' })
      .then(function(r) { return r.ok ? r.json() : null; })
      .then(function(d) { if (d && d.status === 'ok' && d.ready !== false) window.location.reload(); })
      .catch(function() {});
  }, 2500);
</script>
</body>
</html>`

/**
 * EN: Resolve the precached dedicated offline route or emergency fallback markup when unreachable.
 * JA: サーバー停止・502 応答時に事前キャッシュ済み /~offline または緊急フォールバック応答を返却します。
 */
async function resolveOfflineResponse(serwistInstance: Serwist): Promise<Response> {
  try {
    const precached = await serwistInstance.matchPrecache(OFFLINE_FALLBACK_URL)
    if (precached) return precached
  } catch {
    // EN: Continue to runtime fallback cache lookup. / JA: ランタイムフォールバックキャッシュを参照する。
  }
  try {
    const fallbackCache = await caches.open(OFFLINE_FALLBACK_CACHE)
    const cachedOffline = await fallbackCache.match(OFFLINE_FALLBACK_URL)
    if (cachedOffline) return cachedOffline
    const anyCached = await caches.match(OFFLINE_FALLBACK_URL)
    if (anyCached) return anyCached
  } catch {
    // EN: Fall back to emergency standalone HTML below. / JA: 下段の緊急 HTML を使用する。
  }
  return new Response(EMERGENCY_OFFLINE_HTML, {
    status: 200,
    headers: {
      'Content-Type': 'text/html; charset=utf-8',
      'Cache-Control': 'no-store',
    },
  })
}

let serwistRef: Serwist | null = null

/**
 * EN: Navigation strategy converting gateway errors (502/503/504) and network failures into the offline UI.
 * JA: ページ遷移時の 502/503/504 ゲートウェイエラーおよびネットワーク遮断を専用オフライン UI へ置換する戦略クラス。
 */
class NavigationOfflineStrategy extends Strategy {
  protected async _handle(request: Request, handler: StrategyHandler): Promise<Response> {
    try {
      const response = await handler.fetch(request)
      if (response && !GATEWAY_ERROR_STATUSES.has(response.status)) {
        return response
      }
    } catch {
      // EN: Network unreachable; serve dedicated offline page.
      // JA: ネットワーク到達不能時は専用オフライン画面を返す。
    }
    if (serwistRef) {
      return resolveOfflineResponse(serwistRef)
    }
    return new Response(EMERGENCY_OFFLINE_HTML, {
      status: 200,
      headers: {
        'Content-Type': 'text/html; charset=utf-8',
        'Cache-Control': 'no-store',
      },
    })
  }
}

const serwist = new Serwist({
  precacheEntries: self.__SW_MANIFEST,
  skipWaiting: true,
  clientsClaim: true,
  navigationPreload: true,
  fallbacks: {
    entries: [
      {
        url: OFFLINE_FALLBACK_URL,
        matcher({ request }) {
          return request.destination === 'document'
        },
      },
    ],
  },
  runtimeCaching: [
    // EN: Never serve stale cached responses for health checks, authentication, licenses, or live APIs, and avoid artificial timeouts on slow downloads or exports.
    // JA: ヘルスチェック・認証・ライセンス・API 全般でキャッシュの偽陽性を防ぎ、時間のかかるダウンロードやエクスポートが 10 秒で中断されないようタイムアウトなしでネットワーク直通にする。
    {
      matcher: ({ sameOrigin, url: { pathname } }) => sameOrigin && pathname.startsWith('/api/'),
      method: 'GET',
      handler: new NetworkOnly(),
    },
    // EN: Intercept top-level page navigations so HTTP 502/503/504 or refused connections show /~offline.
    // JA: ブラウザ/PWA ナビゲーション時の 502/503/504 や接続拒否を捕捉し専用オフライン画面を配信する。
    {
      matcher: ({ request, sameOrigin, url: { pathname } }) =>
        sameOrigin && request.mode === 'navigate' && !pathname.startsWith('/api/'),
      method: 'GET',
      handler: new NavigationOfflineStrategy(),
    },
    // EN: Keep unhashed Next.js static JS chunks off CacheFirst storage so development bundles stay fresh.
    // JA: コンテンツハッシュを持たない /_next/static/ 配下の JS チャンクを CacheFirst 対象外としネットワーク直通にする。
    {
      matcher: ({ sameOrigin, url: { pathname } }) =>
        sameOrigin &&
        pathname.startsWith('/_next/static/') &&
        pathname.endsWith('.js') &&
        !/-[0-9a-f]{8,}\.js$/i.test(pathname),
      method: 'GET',
      handler: new NetworkOnly(),
    },
    ...defaultCache,
  ],
})

serwistRef = serwist

// EN: Eagerly cache the dedicated offline route during Service Worker installation for first-run resiliency.
// JA: ユーザーが一度も未訪問でも確実に専用オフライン画面を表示できるよう、SW インストール時に /~offline を事前取得する。
self.addEventListener('install', (event) => {
  event.waitUntil(
    caches
      .open(OFFLINE_FALLBACK_CACHE)
      .then((cache) => cache.add(new Request(OFFLINE_FALLBACK_URL, { cache: 'reload' })))
      .catch(() => undefined),
  )
})

serwist.addEventListeners()
