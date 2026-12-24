// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Root application layout wrapping fonts, global providers, and localized viewport metadata.
 * JA: フォント、グローバルプロバイダー、およびローカライズされたビューポートメタデータを統括するルートレイアウト。
 */

import type { Metadata, Viewport } from 'next'
import { Nunito } from 'next/font/google'
import localFont from 'next/font/local'
import { Suspense } from 'react'
import { Toaster } from 'react-hot-toast'

import './globals.css'
import ClientErrorLogger from '@/components/ClientErrorLogger'
import DynamicManifest from '@/components/DynamicManifest'
import PwaHeaderColor from '@/components/PwaHeaderColor'
import StartupHealthGate from '@/components/StartupHealthGate'
import SwCleanup from '@/components/SwCleanup'
import { AuthProvider } from '@/contexts/AuthContext'
import { I18nProvider } from '@/contexts/I18nContext'
import { RealtimeProvider } from '@/contexts/RealtimeContext'
import { SettingsProvider } from '@/contexts/SettingsContext'
import { appInfo } from '@/lib/appInfo'

const nunito = Nunito({
  subsets: ['latin'],
  variable: '--font-nunito',
  weight: ['500', '700', '800'],
})

/**
 * EN: Bundled Rounded M+ 1c for Japanese text, so offline installations render the same typeface.
 *     Built by scripts/build_ui_fonts.py.
 * JA: 和文用に同梱する Rounded M+ 1c。オフライン環境でも同じ書体で表示できる。
 *     scripts/build_ui_fonts.py で生成する。
 */
const rounded = localFont({
  src: [
    { path: './fonts/rounded-ui-500.woff2', weight: '400 500' },
    { path: './fonts/rounded-ui-700.woff2', weight: '600 700' },
    { path: './fonts/rounded-ui-800.woff2', weight: '800 900' },
  ],
  variable: '--font-rounded',
  preload: false,
  adjustFontFallback: false,
})

const roundedExt = localFont({
  src: [
    { path: './fonts/rounded-ext-500.woff2', weight: '400 500' },
    { path: './fonts/rounded-ext-700.woff2', weight: '600 700' },
    { path: './fonts/rounded-ext-800.woff2', weight: '800 900' },
  ],
  variable: '--font-rounded-ext',
  preload: false,
  adjustFontFallback: false,
})

export const metadata: Metadata = {
  title: `${appInfo.name} | Minecraft Server Manager`,
  description: 'Minecraft server management platform',
  /**
   * EN: Static fallback path for Web App Manifest, dynamically localized by DynamicManifest.
   * JA: Web アプリケーションマニフェストの静的フォールバックパス（DynamicManifest により動的に多言語化）。
   */
  manifest: '/manifest.json',
  icons: {
    /**
     * EN: Favicon icon definitions for browser tabs and shortcuts.
     * JA: ブラウザタブおよびショートカット用のファビコン定義。
     */
    icon: [
      { url: '/images/logo.svg', type: 'image/svg+xml' },
      { url: '/images/icon-192.png', sizes: '192x192', type: 'image/png' },
    ],
    /**
     * EN: Specify PNG apple-touch-icon for iOS Home Screen bookmarking.
     * JA: iOSホーム画面追加用アイコンとしてPNG形式のapple-touch-iconを指定。
     */
    apple: [
      { url: '/images/apple-touch-icon-120.png', sizes: '120x120' },
      { url: '/images/apple-touch-icon-152.png', sizes: '152x152' },
      { url: '/images/apple-touch-icon-167.png', sizes: '167x167' },
      { url: '/images/apple-touch-icon-180.png', sizes: '180x180' },
    ],
  },
  appleWebApp: {
    capable: true,
    statusBarStyle: 'default',
    title: appInfo.name,
  },
}

export const viewport: Viewport = {
  /**
   * EN: Viewport themeColor configuration tailored for light and dark color schemes.
   * JA: ライト・ダーク各配色に応じたビューポート themeColor の設定。
   * design-allow: Viewport API requires literal HEX values (CSS variables are not supported).
   */
  themeColor: [
    { media: '(prefers-color-scheme: light)', color: '#F8FBFF' }, // design-allow: Viewport API requires literal HEX values
    { media: '(prefers-color-scheme: dark)', color: '#2B2D42' }, // design-allow: Viewport API requires literal HEX values
  ],
  /**
   * EN: Color scheme support indicating compatibility with both light and dark modes.
   * JA: ライト・ダーク両モードへの追従を明示する color-scheme 指定。
   */
  colorScheme: 'light dark',
  width: 'device-width',
  initialScale: 1,
  viewportFit: 'cover',
}

/**
 * EN: Startup splash fallback rendered inside Suspense boundary using pure CSS loading dots.
 * JA: ピュアCSSのloading-dotを用いて描画されるSuspense境界用スプラッシュスクリーン。
 */
function PageSkeleton() {
  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-light dark:bg-gradient-dark">
      <div className="text-center">
        {/*
          EN: Animated application logo rendered inside puffy card container for light and dark themes.
          JA: ライト・ダーク両テーマに適応するパフィカードコンテナ内で描画されるアニメーションロゴ。
        */}
        <div className="card-puffy p-4 rounded-3xl animate-bounce inline-block mb-4">
          <img src="/images/logo.svg" alt="" className="w-16 h-16 pointer-events-none drop-shadow-md object-contain" />
          {/* EN: Screen-reader labels switched via document lang selectors. / JA: ドキュメント言語に応じて切り替わるスクリーンリーダー用ラベル。 */}
          <span className="sr-only splash-logo-alt-ja">{appInfo.name} ロゴ</span>
          <span className="sr-only splash-logo-alt-en">{appInfo.name} logo</span>
        </div>
        {/*
          EN: Localized loading text presented before client-side hydration completes.
          JA: クライアント側ハイドレーション完了前に表示されるローカライズローディング文字列。
        */}
        <p
          className="font-bold text-gray-500 dark:text-gray-400 text-sm tracking-wide animate-pulse splash-loading-label"
          aria-live="polite"
          role="status"
        >
          <span className="splash-loading-label-ja">読み込み中</span>
          <span className="splash-loading-label-en">Loading</span>
        </p>
        {/*
          EN: Three-dot pulse animation indicator using pure CSS classes.
          JA: ピュアCSSクラスを用いた3点ドットパルスインジケーター。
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
    // EN: The font variables belong on <html>, because the theme resolves --font-sans at :root.
    // JA: テーマの --font-sans は :root で解決されるため、書体の変数は <html> に設定する。
    <html
      lang="ja"
      className={`${nunito.variable} ${rounded.variable} ${roundedExt.variable}`}
      suppressHydrationWarning
    >
      <head>
        {/*
          EN: Blocking inline theme initializer preventing flash of unstyled content on startup.
          JA: 起動時のスタイルチラつきを防止し即座に配色を反映するブロッキングインラインテーマ初期化処理。
        */}
        <script
          dangerouslySetInnerHTML={{
            __html: `
              (function() {
                try {
                  var saved = localStorage.getItem('theme');
                  if (saved === 'dark' || (!saved && window.matchMedia('(prefers-color-scheme: dark)').matches)) {
                    document.documentElement.classList.add('dark');
                  } else {
                    document.documentElement.classList.remove('dark');
                  }
                } catch (e) {}
              })();
            `,
          }}
        />
        {/*
          EN: Inline styles dynamically switching fallback labels based on html[lang].
          JA: html[lang] に応じてフォールバック表示を制御するインラインスタイル。
        */}
        <style
          dangerouslySetInnerHTML={{
            __html: `
              .splash-loading-label-en { display: none; }
              .splash-loading-label-ja { display: inline; }
              html[lang="en"] .splash-loading-label-ja,
              html[lang^="en-"] .splash-loading-label-ja { display: none; }
              html[lang="en"] .splash-loading-label-en,
              html[lang^="en-"] .splash-loading-label-en { display: inline; }
              .splash-logo-alt-en { display: none; }
              html[lang="en"] .splash-logo-alt-ja,
              html[lang^="en-"] .splash-logo-alt-ja { display: none; }
            `,
          }}
        />
      </head>
      <body className="font-sans antialiased" suppressHydrationWarning>
        <I18nProvider>
          <ClientErrorLogger />
          {/* EN: PWA manifest internationalization controller. / JA: PWAマニフェスト多言語化コントローラー。 */}
          <DynamicManifest />
          {/* EN: Dynamic PWA header color synchronizer. / JA: PWAヘッダー色の動的同期コンポーネント。 */}
          <PwaHeaderColor />
          {/* EN: Service worker cache sanitizer for initial application load. / JA: アプリケーション初期ロード用Service Workerキャッシュ整合化処理。 */}
          <SwCleanup />
          <AuthProvider>
            <SettingsProvider>
              <RealtimeProvider>
                <StartupHealthGate>
                  <Suspense fallback={<PageSkeleton />}>
                    {children}
                  </Suspense>
                </StartupHealthGate>
              </RealtimeProvider>
              <Toaster
                position="top-right"
                containerStyle={{ zIndex: 10050 }}
                toastOptions={{
                  style: {
                    borderRadius: '16px',
                    fontFamily: 'var(--font-sans)',
                    fontWeight: '500',
                  },
                }}
              />
            </SettingsProvider>
          </AuthProvider>
        </I18nProvider>
      </body>
    </html>
  )
}
