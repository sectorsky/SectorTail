// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Next.js configuration for SectorTail frontend web application.
 * JA: SectorTail フロントエンド Web アプリケーション向け Next.js 設定。
 */
const fs = require('fs')
const path = require('path')

// EN: Load .env from repository root to propagate NEXT_PUBLIC_* variables during direct next build/dev.
// JA: next build / next dev の直接実行時にも NEXT_PUBLIC_* を伝播させるため、ルートの .env をロードする。
const ROOT_ENV_PATH = path.resolve(__dirname, '..', '.env')
if (fs.existsSync(ROOT_ENV_PATH)) {
  try {
    require('dotenv').config({ path: ROOT_ENV_PATH, override: false })
  } catch (_) {
    // EN: If dotenv cannot be resolved, fallback to existing process.env.
    // JA: dotenv が解決できない場合は現在の process.env をそのまま利用する。
  }
}

/**
 * EN: Detect Android Termux environment.
 *     Termux runs within an Android app sandbox where filesystem operations (snapshot/rename)
 *     can fail with ENOENT/EACCES during webpack PackFileCacheStrategy. Memory cache is used on Termux.
 * JA: Android Termux 環境の判定。
 *     Termux 環境下では webpack のファイルキャッシュが ENOENT/EACCES を起こしやすいため、
 *     Termux 検出時のみメモリキャッシュへ切り替える (Windows/Ubuntu は既定の filesystem cache)。
 */
const IS_TERMUX = Boolean(
  process.env.TERMUX_VERSION
  || (process.env.PREFIX && process.env.PREFIX.indexOf('com.termux') >= 0)
)

/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  env: {
    NEXT_PUBLIC_LOG_LEVEL:
      (process.env.NEXT_PUBLIC_LOG_LEVEL || '').trim().toUpperCase() || 'INFO',
  },
  experimental: {
    proxyClientMaxBodySize: '1024mb',
    // EN: The proxy gives up after 30 seconds by default and answers with an error, although the work goes on. This matches
    //     the longest limit of the API client.
    // JA: 中継は既定では 30 秒であきらめ、処理が続いていてもエラーを返す。API クライアントの最長の制限時間に合わせる。
    proxyTimeout: 600_000,
  },

  /**
   * EN: Explicitly declare frontend directory as output file tracing root to prevent workspace ambiguity.
   * JA: ワークスペースルートの曖昧さを防止するため、frontend ディレクトリを追跡ルートとして明示する。
   */
  outputFileTracingRoot: path.resolve(__dirname),

  /**
   * EN: Allow local network origins and IP ranges for development Hot Module Replacement (HMR).
   * JA: 開発中の Hot Module Replacement (HMR) アクセスを許可するローカルオリジンおよびIPレンジ。
   */
  allowedDevOrigins: (() => {
    const origins = new Set([
      '10.*',
      '172.16.*', '172.17.*', '172.18.*', '172.19.*',
      '172.20.*', '172.21.*', '172.22.*', '172.23.*',
      '172.24.*', '172.25.*', '172.26.*', '172.27.*',
      '172.28.*', '172.29.*', '172.30.*', '172.31.*',
      '192.168.*'
    ]);
    if (process.env.NEXT_ALLOWED_ORIGINS) {
      process.env.NEXT_ALLOWED_ORIGINS.split(',').forEach(s => {
        if (s.trim()) origins.add(s.trim());
      });
    }
    if (process.env.CORS_ORIGINS) {
      process.env.CORS_ORIGINS.split(',').forEach(s => {
        try {
          const url = new URL(s.trim());
          origins.add(url.hostname);
        } catch (e) {
          if (s.trim()) origins.add(s.trim());
        }
      });
    }
    return Array.from(origins);
  })(),

  async headers() {
    const isDev = process.env.NODE_ENV !== 'production'
    const extraConnectSet = new Set()
    for (const envUrl of [process.env.NEXT_PUBLIC_API_URL, process.env.NEXT_PUBLIC_WS_URL]) {
      if (envUrl) {
        try {
          extraConnectSet.add(new URL(envUrl).origin)
        } catch {
          // EN: Ignore malformed optional override URLs when building CSP connect-src.
          // JA: 不正な任意環境変数 URL が指定された場合は CSP connect-src 構築時に無視する。
        }
      }
    }
    const extraConnect = Array.from(extraConnectSet).join(' ')
    const scriptSrc = isDev
      ? "'self' 'unsafe-inline' 'unsafe-eval' https://cdn.jsdelivr.net"
      : "'self' 'unsafe-inline' https://cdn.jsdelivr.net"
    const contentSecurityPolicy = [
      "default-src 'self'",
      `script-src ${scriptSrc}`,
      "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net",
      "font-src 'self' data: https://cdn.jsdelivr.net",
      "img-src 'self' data: blob: https:",
      `connect-src 'self' ws: wss: https://cdn.jsdelivr.net${extraConnect ? ` ${extraConnect}` : ''}`,
      "worker-src 'self' blob:",
      "manifest-src 'self' blob:",
      "frame-src 'self' blob:",
      "object-src 'none'",
      "base-uri 'self'",
      "form-action 'self'",
      "frame-ancestors 'none'",
    ].join('; ')

    const headerRules = [
      {
        // EN: Enforce no-store cache policy and defense-in-depth CSP headers on pages/API routes while sparing static assets.
        // JA: 静的アセットを除外したページおよびAPIレスポンスに対して no-store キャッシュ方針と多層防御 CSP ヘッダーを適用する。
        source: '/((?!_next/static|_next/image|favicon.ico).*)',
        headers: [
          { key: 'Cache-Control',           value: 'no-store, must-revalidate' },
          { key: 'Pragma',                  value: 'no-cache' },
          { key: 'X-Content-Type-Options',  value: 'nosniff' },
          { key: 'X-Frame-Options',         value: 'DENY' },
          { key: 'Referrer-Policy',         value: 'strict-origin-when-cross-origin' },
          { key: 'Content-Security-Policy', value: contentSecurityPolicy },
        ],
      },
    ]

    if (isDev) {
      // EN: Prevent proxies and browsers from caching unhashed Next.js dev JS chunks across updates.
      // JA: 開発サーバーのハッシュ無し JS チャンクがプロキシやブラウザにキャッシュ残留しないよう no-store を付与する。
      headerRules.push({
        source: '/_next/static/:path*',
        headers: [
          { key: 'Cache-Control', value: 'no-store, must-revalidate' },
          { key: 'Pragma',        value: 'no-cache' },
        ],
      })
    }

    return headerRules
  },

  /**
   * EN: Rewrite /api/* requests to the configured backend server (NEXT_PUBLIC_API_URL > APP_PORT > 11443).
   *     Never read process.env.PORT here because frontend/scripts/run-next.js sets PORT to FRONTEND_PORT.
   * JA: 同一オリジン通信を実現するため、/api/* リクエストを指定バックエンド (NEXT_PUBLIC_API_URL > APP_PORT > 11443) へ転送する。
   *     frontend/scripts/run-next.js が PORT に FRONTEND_PORT を設定するため、自己プロキシループ防止として PORT は参照しない。
   */
  async rewrites() {
    const rawPort = (process.env.APP_PORT || '11443').trim()
    const parsedPort = Number(rawPort)
    const backendPort =
      Number.isInteger(parsedPort) && parsedPort >= 1 && parsedPort <= 65535
        ? String(parsedPort)
        : '11443'
    const apiUrl = (process.env.NEXT_PUBLIC_API_URL || `http://localhost:${backendPort}`).replace(/\/+$/, '')
    return [
      {
        source: '/api/:path*',
        destination: `${apiUrl}/api/:path*`,
      },
    ]
  },

  webpack(config, { isServer, dev }) {

    /**
     * EN: On Termux, switch webpack caching strategy to in-memory to prevent filesystem snapshot errors.
     * JA: Termux 環境ではファイルシステムスナップショット障害を防ぐため、webpack キャッシュをメモリ型にする。
     */
    if (IS_TERMUX) {
      config.cache = { type: 'memory' }
      config.infrastructureLogging = {
        ...(config.infrastructureLogging || {}),
        level: 'error',
      }
    }

    return config
  },
}

const MAX_PRECACHED_FONT_BYTES = 512 * 1024

/**
 * EN: Export an async Next.js configuration factory loading the ESM `@serwist/next` plugin dynamically across Node 20+.
 * JA: Node 20 以降で ESM 専用 `@serwist/next` プラグインを動的読込するための非同期 Next.js 設定ファクトリをエクスポートする。
 */
module.exports = async () => {
  const { default: withSerwistInit } = await import('@serwist/next')
  const withSerwist = withSerwistInit({
    swSrc: 'src/app/sw.ts',
    swDest: 'public/sw.js',
    disable: process.env.NODE_ENV !== 'production',
    // EN: Do not reload the page when the network returns. That would end running uploads and discard unsaved input,
    //     and StartupHealthGate already notices when the server can be reached again.
    // JA: ネットワークが戻っても、ページを再読み込みしない。実行中のアップロードと入力中の内容が失われるため。
    //     サーバーに再びつながったことは、StartupHealthGate が検知する。
    reloadOnOnline: false,
    // EN: Leave the rarely used half of the Japanese font out of the install-time download. The browser fetches it
    //     when a character needs it, and runtime caching keeps it afterwards.
    // JA: 使用頻度の低い和文フォントは、Service Worker 導入時の一括取得から除く。必要な文字が現れたときに
    //     ブラウザが取得し、以降は実行時キャッシュから利用する。
    manifestTransforms: [
      async (entries) => ({
        manifest: entries.filter((entry) => !(entry.url.endsWith('.woff2') && entry.size > MAX_PRECACHED_FONT_BYTES)),
        warnings: [],
      }),
    ],
  })
  return withSerwist(nextConfig)
}
