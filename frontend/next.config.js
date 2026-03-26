/**
 * next.config.js
 *
 * 【クラッシュ修正】
 * next-pwa は package.json に依存として存在するが、next.config.js で
 * withPWA() ラッパーとして初期化されていないと、webpack が孤立したチャンクを
 * 生成することがある。これが "Cannot read properties of undefined (reading 'call')"
 * の二次的原因になり得るため、next-pwa の干渉を明示的に排除する。
 * PWA 機能は public/sw.js の手書き ServiceWorker で引き続き動作する。
 */

/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,

  // キャッシュ残存対策
  async headers() {
    return [
      {
        source: '/((?!_next/static).*)',
        headers: [
          { key: 'Cache-Control', value: 'no-store, must-revalidate' },
          { key: 'Pragma',        value: 'no-cache' },
        ],
      },
      {
        source: '/_next/static/(.*)',
        headers: [
          { key: 'Cache-Control', value: 'public, max-age=31536000, immutable' },
        ],
      },
    ]
  },

  async rewrites() {
    const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:11443'
    return [
      {
        source: '/api/:path*',
        destination: `${apiUrl}/api/:path*`,
      },
    ]
  },

  // webpack バンドル設定: ブラウザ専用モジュールの SSR 時の誤読み込みを防ぐ
  webpack(config, { isServer }) {
    if (isServer) {
      // サーバー側では xterm などのブラウザ専用ライブラリをバンドルしない
      config.externals = [
        ...(Array.isArray(config.externals) ? config.externals : []),
        'xterm',
        'xterm-addon-fit',
      ]
    }
    return config
  },
}

module.exports = nextConfig
