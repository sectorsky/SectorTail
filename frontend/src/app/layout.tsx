/**
 * app/layout.tsx — ルートレイアウト（Server Component）
 *
 * 【修正内容】
 * - <body> にも suppressHydrationWarning を追加。
 *   ダークモード切替時に className が SSR/CSR で差異を生じることがあり、
 *   これが二次的なハイドレーションエラーを引き起こしていた。
 * - Provider の順序・構成は変更なし。
 *
 * Provider 順序:
 *   1. I18nProvider   — 言語ファイルを配信（最外側）
 *   2. SettingsProvider — タイムゾーン等のアプリ設定
 *   3. AuthProvider   — 認証状態
 */
import type { Metadata, Viewport } from 'next'
import { Nunito } from 'next/font/google'
import './globals.css'
import { AuthProvider }     from '@/contexts/AuthContext'
import { I18nProvider }     from '@/contexts/I18nContext'
import { SettingsProvider } from '@/contexts/SettingsContext'
import { Toaster }          from 'react-hot-toast'

const nunito = Nunito({
  subsets:  ['latin'],
  variable: '--font-nunito',
  weight:   ['400', '500', '600', '700', '800', '900'],
})

export const metadata: Metadata = {
  title:       'Sector-Tail | Minecraft Server Manager',
  description: 'かわいく・直感的にMinecraftサーバーを管理するプラットフォーム',
  manifest:    '/manifest.json',
  appleWebApp: {
    capable:         true,
    statusBarStyle:  'default',
    title:           'Sector-Tail',
  },
}

export const viewport: Viewport = {
  themeColor:   '#BDE0FE',
  width:        'device-width',
  initialScale: 1,
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ja" suppressHydrationWarning>
      <head>
        <link rel="manifest"         href="/manifest.json" />
        <link rel="apple-touch-icon" href="/images/icon-192.png" />
      </head>
      {/*
        suppressHydrationWarning を body にも付与。
        Sidebar がダークモードクラスを localStorage から読んで classList を変更するため
        SSR 時と CSR 時で className が異なることがあり、React の hydration 差分警告が
        発生する。suppressHydrationWarning でその差分を許容する。
      */}
      <body className={`${nunito.variable} font-sans antialiased`} suppressHydrationWarning>
        <I18nProvider>
          <SettingsProvider>
            <AuthProvider>
              {children}
              <Toaster
                position="top-right"
                toastOptions={{
                  style: {
                    borderRadius: '16px',
                    fontFamily:   'var(--font-nunito)',
                    fontWeight:   '600',
                  },
                }}
              />
            </AuthProvider>
          </SettingsProvider>
        </I18nProvider>
        <script dangerouslySetInnerHTML={{
          __html: `
            if ('serviceWorker' in navigator) {
              window.addEventListener('load', () => {
                navigator.serviceWorker.register('/sw.js');
              });
            }
          `
        }} />
      </body>
    </html>
  )
}
