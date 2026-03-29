import type { Metadata, Viewport } from 'next'
import { Nunito } from 'next/font/google'
import './globals.css'
import { Suspense } from 'react'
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
  description:  'Minecraft server management platform',
  manifest:    '/manifest.json',
  appleWebApp: {
    capable:        true,
    statusBarStyle: 'default',
    title:          'Sector-Tail',
  },
}

export const viewport: Viewport = {
  themeColor:   '#BDE0FE',
  width:        'device-width',
  initialScale: 1,
  // フォルダブル端末対応: viewport-fit=cover でノッチ/折り目領域の計算を正確に
  viewportFit:  'cover',
}

/**
 * ローディングフォールバック（ゆめかわデザイン）
 * Suspense 境界が発動したときに表示するスケルトン UI。
 */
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
      <head>
        <link rel="manifest" href="/manifest.json" />
        <link rel="apple-touch-icon" href="/images/icon-pwa.svg" />
      </head>
      {/*
        suppressHydrationWarning on <body>:
        The Sidebar reads localStorage on mount and toggles the 'dark' class,
        causing a className mismatch between SSR and CSR hydration.

        Provider order:
          1. I18nProvider     - language data (outermost)
          2. SettingsProvider - timezone / app settings
          3. AuthProvider     - authentication state

        Suspense boundary:
          ページコンポーネントが重い非同期処理をする場合に
          ルートレイアウト全体をブロックしないようにする。
          フォルダブル端末では画面変形時に再レンダリングが発生しやすく、
          Suspense 境界がないとメインスレッドが長時間ブロックされる。
      */}
      <body className={`${nunito.variable} font-sans antialiased`} suppressHydrationWarning>
        <I18nProvider>
          <SettingsProvider>
            <AuthProvider>
              {/*
                Suspense でページコンテンツを包む。
                各ページの非同期コンポーネントがサスペンドしても
                layout.js チャンクのロードをブロックしない。
              */}
              <Suspense fallback={<PageSkeleton />}>
                {children}
              </Suspense>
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
        {/*
          Service Worker 登録。
          sw.js は v2 に更新され Network-First 戦略を採用している。
          旧 v1 キャッシュは activate イベントで自動削除される。
        */}
        <script dangerouslySetInnerHTML={{
          __html: `
            if ('serviceWorker' in navigator) {
              window.addEventListener('load', function() {
                navigator.serviceWorker.register('/sw.js')
                  .then(function(reg) {
                    // 新しい SW が待機中の場合は即座に有効化
                    if (reg.waiting) {
                      reg.waiting.postMessage({ type: 'SKIP_WAITING' });
                    }
                    reg.addEventListener('updatefound', function() {
                      var newWorker = reg.installing;
                      if (newWorker) {
                        newWorker.addEventListener('statechange', function() {
                          if (newWorker.state === 'installed' && navigator.serviceWorker.controller) {
                            // 新しい SW がインストールされたら即座に制御を引き継ぐ
                            newWorker.postMessage({ type: 'SKIP_WAITING' });
                          }
                        });
                      }
                    });
                  })
                  .catch(function(err) {
                    console.warn('[SW] Registration failed:', err);
                  });

                // SW の更新が完了したらページをリロード（チャンクキャッシュ不整合を解消）
                var refreshing = false;
                navigator.serviceWorker.addEventListener('controllerchange', function() {
                  if (!refreshing) {
                    refreshing = true;
                    window.location.reload();
                  }
                });
              });
            }
          `
        }} />
      </body>
    </html>
  )
}
