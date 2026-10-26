const fs = require('fs')
const path = require('path')
const withSerwistInit = require('@serwist/next').default

// リポジトリルート直下の .env を読み込み、NEXT_PUBLIC_* を Next.js へ確実に伝播させる
// (run-next.js 経由でない直接の next build / next dev 実行時にも同一挙動を保証)
const ROOT_ENV_PATH = path.resolve(__dirname, '..', '.env')
if (fs.existsSync(ROOT_ENV_PATH)) {
  try {
    require('dotenv').config({ path: ROOT_ENV_PATH, override: false })
  } catch (_) {
    // dotenv 未解決時は現在の process.env をそのまま利用する
  }
}

/**
 * [不具合3 修正] Termux (Android) 判定
 *
 * Termux の $PREFIX (/data/data/com.termux/files/usr) 配下は Android の
 * app sandbox 上にあり、rename/link/unlink 等の一部 FS 呼び出しが
 * ENOENT/EACCES を返しやすい。webpack v5 の PackFileCacheStrategy は
 * ビルド途中で snapshot -> tmp file -> rename を多用するため、Termux では
 *   <w> [webpack.cache.PackFileCacheStrategy] Caching failed for pack:
 *       Error: Unable to snapshot resolve dependencies
 * という警告が毎回出る。動作自体は続行できるが、ログが真っ赤になり
 * ビルドも遅くなるため、Termux 判定時のみ webpack cache を memory 型に
 * 落とす。Windows / Ubuntu では従来通り (デフォルト = filesystem cache)。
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
   * [Termux修正] outputFileTracingRoot
   *
   * リポジトリ直下と frontend/ の両方に package-lock.json があるため、
   * Next.js が「ワークスペースルートが不明確」という警告を出していた。
   * フロントエンドのルートはこのディレクトリ (frontend/) であることを
   * 明示して警告を黙らせる。ビルド・dev の実挙動への影響は無く、
   * Windows / Ubuntu の既存環境でも副作用はない。
   */
  outputFileTracingRoot: path.resolve(__dirname),

  /**
   * [Fix②] allowedDevOrigins — ローカルネットワーク経由アクセスの許可
   *
   * Next.js 16 はデフォルトで localhost 以外からの HMR WebSocket 接続をブロックする。
   * LAN 内の別端末（192.168.x.x 等）や ホスト名 経由でのアクセスを
   * 開発中に許可するため、環境変数 NEXT_ALLOWED_ORIGINS または
   * デフォルト値でワイルドカードプライベートレンジを許可する。
   *
   * 運用方針:
   *   - .env.local に NEXT_ALLOWED_ORIGINS=192.168.2.2,192.168.1.0/24 等を記載して管理
   *   - 未設定時は 192.168.x.x / 10.x.x.x / 172.16-31.x.x の全プライベート範囲を許可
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
    return[
      {
        // /_next/static への上書きを避け、ページ・API のみ no-store を適用
        source: '/((?!_next/static|_next/image|favicon.ico).*)',
        headers:[
          { key: 'Cache-Control', value: 'no-store, must-revalidate' },
          { key: 'Pragma',        value: 'no-cache' },
        ],
      },
    ]
  },

  /**
   * [Fix HTTPS] Next.js サーバが受けた /api/* リクエストをバックエンドへ転送する。
   *
   * これにより、フロントがクライアントから "同一オリジン" の /api/* を叩いただけで
   * バックエンド (11443) に到達するようになる。フロント側は getApiBase() で
   * HTTPS 時に同一オリジンを選ぶため、nginx Proxy Manager 配下で 11443 を
   * 公開しなくても、PM は Next.js (3000) だけを転送すれば付随して
   * バックエンドにも到達できる。
   *
   * コード上は以下の 3 ケースすべてをサポートする:
   *   1. localhost:3000 で next dev 起動 + バックエンド :11443
   *      → フロントは http なので getApiBase() = http://localhost:11443
   *        (rewrites も使われるが、直接叩いても動くよう CORS=*)
   *   2. nginx Proxy Manager 配下 https://<host>
   *      → フロントは https なので getApiBase() = https://<host>
   *        → /api/* は Next.js rewrites で バックエンドに転送される
   *   3. ローカル IP 直打ち http://192.168.x.x:3000
   *      → フロントは http なので getApiBase() = http://192.168.x.x:11443
   */
  async rewrites() {
    const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:11443'
    return[
      {
        source: '/api/:path*',
        destination: `${apiUrl}/api/:path*`,
      },
    ]
  },

  webpack(config, { isServer, dev }) {
    if (isServer) {
      config.externals =[
        ...(Array.isArray(config.externals) ? config.externals : []),
        '@xterm/xterm',
        '@xterm/addon-fit',
      ]
    }

    /**
     * [不具合3 修正] Termux では filesystem 型 webpack cache が
     * PackFileCacheStrategy の snapshot 取得で ENOENT/EACCES を起こし、
     *   <w> [webpack.cache.PackFileCacheStrategy] Caching failed for pack:
     *       Error: Unable to snapshot resolve dependencies
     * を大量に出す。動作継続は可能だが警告ノイズが酷いため、
     * Termux 判定時のみ cache を memory 型に切り替える。
     *
     * Windows / Ubuntu では IS_TERMUX=false なので条件に入らず、
     * Next.js 既定の filesystem cache がそのまま使われる (挙動不変)。
     */
    if (IS_TERMUX) {
      config.cache = { type: 'memory' }
      // infrastructureLogging を warn 以上に絞ることで、
      // 万一 PackFileCacheStrategy が呼ばれても標準出力を汚さない。
      config.infrastructureLogging = {
        ...(config.infrastructureLogging || {}),
        level: 'error',
      }
    }

    return config
  },
}

module.exports = withSerwist(nextConfig)