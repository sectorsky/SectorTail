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
 *   - 以前あった「読み込み中」文字アニメーションを復活。
 *   - layout.tsx は SSR 経由でも描画されるため、ここでは
 *     ハードコード文言を避けつつもクライアント側で言語判定する余地が無い。
 *     SSR 安全な共通文言として `Loading…` (英) と `読み込み中` (日) を併記し、
 *     CSS でブラウザ言語にあわせて出し分ける (`html[lang]`)。
 *   - 文字部分自体が無い旧実装のバグを潰し、ロゴ + 文字 + 3 点ドットの 3 段
 *     構成を再現する。
 */
function PageSkeleton() {
  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-light dark:bg-gradient-dark">
      <div className="text-center">
        <div className="w-16 h-16 mx-auto mb-4 bg-gradient-to-br from-pastel-blue to-pastel-pink rounded-3xl shadow-puffy flex items-center justify-center text-3xl animate-bounce">
          🌿
        </div>
        {/*
          不具合①: 「読み込み中」文字アニメーション。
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
        <div className="flex gap-1.5 justify-center mt-3">
          <div className="w-2 h-2 bg-pastel-pink rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
          <div className="w-2 h-2 bg-pastel-blue rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
          <div className="w-2 h-2 bg-pastel-pink rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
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
