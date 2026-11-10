/**
 * EN: Next.js configuration for SectorTail frontend web application.
 * JA: SectorTail フロントエンド Web アプリケーション向け Next.js 設定。
 */
const fs = require('fs')
const path = require('path')
const withSerwistInit = require('@serwist/next').default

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

const withSerwist = withSerwistInit({
  swSrc: 'src/app/sw.ts',
  swDest: 'public/sw.js',
  disable: process.env.NODE_ENV !== 'production',
})

/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  env: {
    NEXT_PUBLIC_LOG_LEVEL:
      (process.env.NEXT_PUBLIC_LOG_LEVEL || '').trim().toUpperCase() || 'INFO',
  },
  experimental: {
    middlewareClientMaxBodySize: '1024mb',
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
    return [
      {
        // EN: Enforce no-store cache policy on pages and API responses while sparing static assets.
        // JA: 静的アセットを除外したページおよびAPIレスポンスに対して no-store キャッシュ方針を適用する。
        source: '/((?!_next/static|_next/image|favicon.ico).*)',
        headers: [
          { key: 'Cache-Control',          value: 'no-store, must-revalidate' },
          { key: 'Pragma',                 value: 'no-cache' },
          { key: 'X-Content-Type-Options', value: 'nosniff' },
          { key: 'X-Frame-Options',        value: 'DENY' },
          { key: 'Referrer-Policy',        value: 'strict-origin-when-cross-origin' },
        ],
      },
    ]
  },

  /**
   * EN: Rewrite /api/* requests to backend server (port 11443) for seamless same-origin communication.
   * JA: 同一オリジン通信を実現するため、/api/* リクエストをバックエンド (ポート 11443) へ転送する。
   */
  async rewrites() {
    const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:11443'
    return [
      {
        source: '/api/:path*',
        destination: `${apiUrl}/api/:path*`,
      },
    ]
  },

  webpack(config, { isServer, dev }) {
    if (isServer) {
      config.externals = [
        ...(Array.isArray(config.externals) ? config.externals : []),
        '@xterm/xterm',
        '@xterm/addon-fit',
      ]
    }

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

module.exports = withSerwist(nextConfig)
