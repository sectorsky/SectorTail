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

function PageSkeleton() {
  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-light dark:bg-gradient-dark">
      <div className="text-center">
        <div className="w-16 h-16 mx-auto mb-4 bg-gradient-to-br from-pastel-blue to-pastel-pink rounded-3xl shadow-puffy flex items-center justify-center text-3xl animate-bounce">
          🌿
        </div>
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
        {/*
          [Fix③] 手動 navigator.serviceWorker.register('/sw.js') を完全削除。
          ─────────────────────────────────────────────────────────────────────
          問題: next-pwa → @serwist/next への移行後も、旧来の手動 SW 登録スクリプトが
                layout.tsx に残存していた。
                @serwist/next は next.config.js の disable: NODE_ENV !== 'production' に
                より開発中は SW をビルドしない。
                このため開発環境では public/sw.js が存在しないにも関わらず
                手動登録が走り → GET /sw.js 404 → SW 登録失敗 → 繰り返しリトライ
                という連鎖が GET / の無限ループの一因となっていた。

          解決: SW の登録は @serwist/next が本番ビルド時に自動で行う。
                開発中は Serwist が無効（"○ (serwist) Serwist is disabled."）のため
                手動登録コード自体が不要。layout.tsx からは完全に削除する。
        */}
      </body>
    </html>
  )
}
