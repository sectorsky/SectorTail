import type { Metadata, Viewport } from 'next'
import { Nunito } from 'next/font/google'
import { Suspense } from 'react'
import { Toaster } from 'react-hot-toast'

import './globals.css'
import { AuthProvider } from '@/contexts/AuthContext'
import { I18nProvider } from '@/contexts/I18nContext'
import { SettingsProvider } from '@/contexts/SettingsContext'

const nunito = Nunito({
  subsets: ['latin'],
  variable: '--font-nunito',
  weight: ['400', '500', '600', '700', '800', '900'],
})

export const metadata: Metadata = {
  title: 'Sector-Tail | Minecraft Server Manager',
  description: 'Minecraft server management platform',
  manifest: '/manifest.json',
  icons: {
    apple: '/images/icon-pwa.svg',
    icon: '/images/icon-pwa.svg',
  },
  appleWebApp: {
    capable: true,
    statusBarStyle: 'default',
    title: 'Sector-Tail',
  },
}

export const viewport: Viewport = {
  themeColor: '#BDE0FE',
  width: 'device-width',
  initialScale: 1,
  viewportFit: 'cover',
}

/**
 * 不具合①: Suspense フォールバックで使う起動スプラッシュ。
 *
 * 修正内容 (今回):
 *   - 旧実装は 3 点ドットを `className="animate-bounce" style={{ animationDelay: 'XXms' }}`
 *     で並べていたが、Tailwind v4 の `animate-bounce` は `animation` shorthand で
 *     展開されるため、一部環境で `style` の `animation-delay` が無効化され、
 *     3 ドットが完全に同期して動く → 視覚的に「静止しているように見える」状態だった。
 *   - そのため独自キーフレーム `loading-dot` (globals.css) と
 *     `loading-dot--1 / 2 / 3` クラスで delay を長手プロパティだけで指定する方式に変更。
 *   - ロゴ (`animate-bounce`) との干渉を避けるため、ドットは scale + opacity の
 *     アニメに切り替え、垂直バウンスはロゴだけが行うようにした。
 *   - `prefers-reduced-motion: reduce` 環境では opacity の緩いフェードのみに縮退。
 *   - 文言は SSR 安全性のため ja/en 併記し、`html[lang]` で出し分け (従来踏襲)。
 *   - ライト / ダーク両テーマで自然に見えるよう、ドット色は pastel-pink / blue を併用。
 */
function PageSkeleton() {
  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-light dark:bg-gradient-dark">
      <div className="text-center">
        <div className="w-16 h-16 mx-auto mb-4 bg-gradient-to-br from-pastel-blue to-pastel-pink rounded-3xl shadow-puffy flex items-center justify-center text-3xl animate-bounce">
          🌿
        </div>
        {/*
          不具合①: 「読み込み中」文字。
          SSR 段では navigator が無いため、`html[lang="ja"]` 等を CSS 切替に使う。
          フォールバックは英語表記「Loading」。
        */}
        <p
          className="font-bold text-gray-500 dark:text-gray-300 text-sm tracking-wide animate-pulse splash-loading-label"
          aria-live="polite"
          role="status"
        >
          <span className="splash-loading-label-ja">読み込み中</span>
          <span className="splash-loading-label-en">Loading</span>
        </p>
        {/*
          不具合①: 3 点ドットを独自 keyframe `loading-dot` で動かす。
          delay は CSS クラス側でのみ与え、shorthand とは衝突させない。
        */}
        <div
          className="flex gap-1.5 justify-center mt-3"
          aria-hidden="true"
        >
          <div className="w-2 h-2 bg-pastel-pink rounded-full loading-dot loading-dot--1" />
          <div className="w-2 h-2 bg-pastel-blue rounded-full loading-dot loading-dot--2" />
          <div className="w-2 h-2 bg-pastel-pink rounded-full loading-dot loading-dot--3" />
        </div>
      </div>
    </div>
  )
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ja" suppressHydrationWarning>
      <head>
        {/*
          不具合①: SSR スケルトンの「読み込み中」テキストを html[lang] に応じて切替。
          inline スタイルで配信し、グローバル CSS 改修不要にする。
        */}
        <style
          // eslint-disable-next-line react/no-danger
          dangerouslySetInnerHTML={{
            __html: `
              .splash-loading-label-en { display: none; }
              .splash-loading-label-ja { display: inline; }
              html[lang="en"] .splash-loading-label-ja,
              html[lang^="en-"] .splash-loading-label-ja { display: none; }
              html[lang="en"] .splash-loading-label-en,
              html[lang^="en-"] .splash-loading-label-en { display: inline; }
            `,
          }}
        />
      </head>
      <body className={`${nunito.variable} font-sans antialiased`} suppressHydrationWarning>
        <I18nProvider>
          <SettingsProvider>
            <AuthProvider>
              <Suspense fallback={<PageSkeleton />}>
                {children}
              </Suspense>
              <Toaster
                position="top-right"
                toastOptions={{
                  style: {
                    borderRadius: '16px',
                    fontFamily: 'var(--font-nunito)',
                    fontWeight: '600',
                  },
                }}
              />
            </AuthProvider>
          </SettingsProvider>
        </I18nProvider>
      </body>
    </html>
  )
}
