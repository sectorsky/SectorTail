/**
 * Service Worker for Sector-Tail PWA
 *
 * 【ChunkLoadError 修正】
 * 旧実装の Cache-First 戦略が問題の核心だった。
 *
 * 問題の仕組み:
 *   1. SW が `/_next/static/chunks/app/layout.js` を古いバージョンでキャッシュ
 *   2. Next.js が新ビルドでチャンクのハッシュを更新しても SW が古いファイルを返し続ける
 *   3. ブラウザが古いチャンクを実行しようとするが新しいコードと不整合 → ChunkLoadError
 *
 * Galaxy Z Fold 7 でのみ・不安定に発生した理由:
 *   - フォルダブル特有の画面展開/折畳が新しいチャンクのリクエストを誘発しやすい
 *   - 他の端末は SW が未インストール or キャッシュヒットタイミングが異なる
 *   - ローカルネットワーク越しのため fetch() タイムアウトも短い
 *
 * 修正方針:
 *   1. キャッシュバージョンを v2 に更新 → 旧 v1 キャッシュを強制破棄
 *   2. JS チャンク (_next/static) → Network-First（常に最新を取得・キャッシュも更新）
 *   3. API リクエスト (/api/) → キャッシュしない（従来通り）
 *   4. その他ページ → Stale-While-Revalidate（表示は速く、バックグラウンドで更新）
 *   5. activate 時に古いキャッシュを即座に削除し clients.claim() で制御を引き継ぐ
 */

const CACHE_NAME = 'sector-tail-v2'   // v1 → v2 でキャッシュ強制更新
const CACHE_STATIC = 'sector-tail-static-v2'

// ─── install ─────────────────────────────────────────────────────────────────
self.addEventListener('install', (event) => {
  // 新しい SW を即座にアクティブ化（waiting をスキップ）
  self.skipWaiting()
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => {
      // ルートのみ事前キャッシュ（チャンクは Network-First にするため含めない）
      return cache.addAll(['/'])
    }).catch(() => {
      // 事前キャッシュ失敗でも SW のインストールは続行
    })
  )
})

// ─── activate ────────────────────────────────────────────────────────────────
self.addEventListener('activate', (event) => {
  event.waitUntil(
    Promise.all([
      // 旧バージョンのキャッシュをすべて削除
      caches.keys().then((keys) =>
        Promise.all(
          keys
            .filter((k) => k !== CACHE_NAME && k !== CACHE_STATIC)
            .map((k) => {
              console.log('[SW] Deleting old cache:', k)
              return caches.delete(k)
            })
        )
      ),
      // 新しい SW がすべてのクライアント(タブ)を即座に制御する
      self.clients.claim(),
    ])
  )
})

// ─── fetch ───────────────────────────────────────────────────────────────────
self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url)

  // 1. API リクエスト → SW をバイパス（キャッシュしない）
  if (url.pathname.startsWith('/api/')) {
    return
  }

  // 2. _next/static チャンク → Network-First
  //    最新のビルド成果物を常に取得する。失敗時のみキャッシュを使用。
  //    これにより ChunkLoadError (古いチャンク返却) を防ぐ。
  if (url.pathname.startsWith('/_next/static/')) {
    event.respondWith(
      fetch(event.request)
        .then((response) => {
          // ネットワーク取得成功 → キャッシュを最新版で更新
          if (response && response.status === 200) {
            const cloned = response.clone()
            caches.open(CACHE_STATIC).then((cache) => {
              cache.put(event.request, cloned)
            })
          }
          return response
        })
        .catch(() => {
          // ネットワーク失敗 → キャッシュにフォールバック
          return caches.match(event.request)
        })
    )
    return
  }

  // 3. _next/image や manifest など → Network-First（キャッシュなし）
  if (url.pathname.startsWith('/_next/')) {
    return
  }

  // 4. ページナビゲーション → Stale-While-Revalidate
  //    即座にキャッシュを返しつつ、バックグラウンドでキャッシュを更新する
  if (event.request.mode === 'navigate') {
    event.respondWith(
      caches.open(CACHE_NAME).then((cache) =>
        cache.match(event.request).then((cached) => {
          const fetchPromise = fetch(event.request).then((response) => {
            if (response && response.status === 200) {
              cache.put(event.request, response.clone())
            }
            return response
          })
          return cached || fetchPromise
        })
      )
    )
    return
  }
})
