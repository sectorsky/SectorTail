const withSerwistInit = require('@serwist/next').default

const withSerwist = withSerwistInit({
  swSrc: 'src/app/sw.ts',
  swDest: 'public/sw.js',
  disable: process.env.NODE_ENV !== 'production',
})

/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,

  async headers() {
    return [
      {
        // [Fix②] /_next/static/(.*) へのカスタム Cache-Control を削除。
        // Next.js 16 は開発中の静的チャンクのキャッシュを内部で管理しており、
        // 上書きすると "Custom Cache-Control headers detected" 警告が発生し
        // HMR やチャンクのロードに悪影響を与える。
        // 静的チャンク以外のページ・API レスポンスに対してのみ no-store を適用する。
        source: '/((?!_next/static|_next/image|favicon.ico).*)',
        headers: [
          // ページ・API レスポンスは常に最新を返す（キャッシュ最小化方針）
          { key: 'Cache-Control', value: 'no-store, must-revalidate' },
          { key: 'Pragma',        value: 'no-cache' },
        ],
      },
      // [Fix②] /_next/static のヘッダールールを削除。
      // Next.js が自動で適切なキャッシュ設定（max-age=31536000, immutable）を付与する。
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

  webpack(config, { isServer }) {
    if (isServer) {
      config.externals = [
        ...(Array.isArray(config.externals) ? config.externals : []),
        '@xterm/xterm',
        '@xterm/addon-fit',
      ]
    }
    return config
  },
}

module.exports = withSerwist(nextConfig)
