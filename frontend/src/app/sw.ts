/**
 * EN: Serwist service worker managing offline precaching, runtime asset caches, and push notifications.
 * JA: オフライン事前キャッシュ、ランタイムキャッシュ、およびプッシュ通知を制御するSerwistサービスワーカー。
 */

import { defaultCache } from '@serwist/next/worker'
import type { PrecacheEntry, SerwistGlobalConfig } from 'serwist'
import { NetworkOnly, Serwist } from 'serwist'

declare global {
  interface WorkerGlobalScope extends SerwistGlobalConfig {
    __SW_MANIFEST: (PrecacheEntry | string)[] | undefined
  }
}

declare const self: ServiceWorkerGlobalScope

const serwist = new Serwist({
  precacheEntries: self.__SW_MANIFEST,
  skipWaiting: true,
  clientsClaim: true,
  navigationPreload: true,
  runtimeCaching: defaultCache,
})

//  ライセンス配信 API は常にネットワークから最新を取得させる。
// defaultCache より先に評価させるため addEventListeners() の前に登録する
// (Serwist の runtimeCaching ルートより registerRoute() 直登録のルートが
// 先に評価される)。これによりライセンス JSON 再生成後も SW キャッシュに
// 古い応答が滞留せず、フロントの etag ポーリングが正しく更新を検知できる。
// @ts-ignore
serwist.registerRoute(
  /^\/api\/licenses\/.*/,
  // @ts-ignore
  new NetworkOnly(),
  'GET',
)

serwist.addEventListeners()
