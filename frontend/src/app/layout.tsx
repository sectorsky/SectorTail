import type { Metadata, Viewport } from 'next'
import { Nunito } from 'next/font/google'
import { Suspense } from 'react'
import { Toaster } from 'react-hot-toast'

import './globals.css'
import ClientErrorLogger from '@/components/ClientErrorLogger'
import DynamicManifest from '@/components/DynamicManifest'
import PwaHeaderColor from '@/components/PwaHeaderColor'
import SwCleanup from '@/components/SwCleanup'
import { AuthProvider } from '@/contexts/AuthContext'
import { I18nProvider } from '@/contexts/I18nContext'
import { SettingsProvider } from '@/contexts/SettingsContext'
import { appInfo } from '@/lib/appInfo'

const nunito = Nunito({
  subsets: ['latin'],
  variable: '--font-nunito',
  weight: ['400', '500', '600', '700', '800', '900'],
})

export const metadata: Metadata = {
  title: `${appInfo.name} | Minecraft Server Manager`,
  description: 'Minecraft server management platform',
  /**
   * [今回修正: PWA manifest の i18n 対応]
   * 静的フォールバックとして /manifest.json を出力する。
   * (Metadata API の manifest は文字列のみ受け付けるため単純なパス指定。)
   * クライアント側の DynamicManifest (components/DynamicManifest.tsx) が
   * `<link rel="manifest">` を検出し、表示言語 (ja/en) に応じて
   * Blob URL 版 manifest に差し替える。
   */
  manifest: '/manifest.json',
  icons: {
    // favicon 系: 既存の SVG ロゴを維持 (PNG fallback として 192px を併記)
    icon: [
      { url: '/images/logo.svg', type: 'image/svg+xml' },
      { url: '/images/icon-192.png', sizes: '192x192', type: 'image/png' },
    ],
    /**
     * [今回修正] apple-touch-icon を PNG 化。
     * iOS (Safari / ホーム画面追加) は SVG の apple-touch-icon を
     * サポートしないため、従来の /images/icon-pwa.svg 参照では
     * ホーム画面アイコンが表示されなかった。
     * iPhone の主要サイズ (120/152/167/180) を個別参照する。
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
   * [今回修正] theme-color をライト / ダークのモード別指定に変更。
   * 従来は単一値 #BDE0FE (pastel-blue) で、PWA 実行時のヘッダー色・
   * ステータスバー色が実際のページ背景色と一致していなかった。
   * Next.js App Router の Viewport API は media 属性付きの配列指定を
   * サポートするため、prefers-color-scheme で出し分ける。
   * design-allow: Viewport API は HEX 実値が必須 (CSS 変数不可)。
   *   light: #F8FBFF = @theme --color-bg (DESIGN.md page-bg)
   *   dark : #2B2D42 = @theme --color-dream-bg (DESIGN.md dream-bg)
   */
  themeColor: [
    { media: '(prefers-color-scheme: light)', color: '#F8FBFF' }, // design-allow: Viewport API は HEX 実値が必須 (CSS 変数不可)
    { media: '(prefers-color-scheme: dark)', color: '#2B2D42' }, // design-allow: Viewport API は HEX 実値が必須 (CSS 変数不可)
  ],
  /**
   * [今回追加] color-scheme を light dark に指定。
   * UA (ブラウザ UI / フォームコントロール等) がライト・ダーク
   * 両テーマに追従できることを明示する。
   */
  colorScheme: 'light dark',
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
        {/* [改修①] ロゴ背景 (グラデーション + 角丸 + 影) の表示領域を削除し、
            旧 logo.svg から icon-pwa.svg に差し替えてコンテナ (w-16 h-16)
            いっぱいに表示する。バウンスアニメーションはコンテナ側に残す。
            [i18n] alt は SSR 段で t() が使えないため、aria-label を持つ
            言語別 <span> を兄弟要素として配置し、CSS (html[lang]) で表示
            切替することで代替テキストを多言語化する。
            (data/lang/*.json の common.logo_alt と同一文言) */}
        <div className="w-16 h-16 mx-auto mb-4 animate-bounce">
          <img src={appInfo.logo} alt="" className="h-full w-full object-contain" />
          {/* display 切替で非アクティブ側はアクセシビリティツリーからも除外される */}
          <span className="sr-only splash-logo-alt-ja">{appInfo.name} ロゴ</span>
          <span className="sr-only splash-logo-alt-en">{appInfo.name} logo</span>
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
           
          dangerouslySetInnerHTML={{
            __html: `
              .splash-loading-label-en { display: none; }
              .splash-loading-label-ja { display: inline; }
              html[lang="en"] .splash-loading-label-ja,
              html[lang^="en-"] .splash-loading-label-ja { display: none; }
              html[lang="en"] .splash-loading-label-en,
              html[lang^="en-"] .splash-loading-label-en { display: inline; }
              /* [i18n] ロゴ代替テキスト (sr-only) も同じ html[lang] 規則で切替。
                 非アクティブ側は display:none でアクセシビリティツリーから除外される。 */
              .splash-logo-alt-en { display: none; }
              html[lang="en"] .splash-logo-alt-ja,
              html[lang^="en-"] .splash-logo-alt-ja { display: none; }
            `,
          }}
        />
      </head>
      <body className={`${nunito.variable} font-sans antialiased`} suppressHydrationWarning>
        <I18nProvider>
          <ClientErrorLogger />
          {/* [今回追加] 表示言語に応じて manifest.json の name/description を
              Blob URL 版に差し替える (PWA manifest i18n) */}
          <DynamicManifest />
          {/* [②] PWA ヘッダー色を現在のテーマ (ページ背景色) に動的追従させる */}
          <PwaHeaderColor />
          {/* [F-152] 過去ビルドの Service Worker / キャッシュを 1 回限りでパージ
              (旧 SW による再読み込みループ = LAN アクセス時の永久ローディング対策) */}
          <SwCleanup />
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
