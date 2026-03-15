/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // Bug Fix ③: Next.jsのリワイトはサーバーサイドで動作するため、
  // ここでは内部通信用としてlocalhostで問題なし。
  // フロントエンドのapi.tsで動的にAPI_BASEを構築するため、
  // このリライトはSSR/API Routes経由の場合のみ使用される。
  async rewrites() {
    const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:11443'
    return [
      {
        source: '/api/:path*',
        destination: `${apiUrl}/api/:path*`,
      },
    ]
  },
}

module.exports = nextConfig