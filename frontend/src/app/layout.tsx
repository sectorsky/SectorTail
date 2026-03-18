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
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ja" suppressHydrationWarning>
      <head>
        <link rel="manifest"         href="/manifest.json" />
        <link rel="apple-touch-icon" href="/images/icon-192.png" />
      </head>
      {/*
        suppressHydrationWarning on <body>:
        The Sidebar reads localStorage on mount and toggles the 'dark' class,
        causing a className mismatch between SSR and CSR hydration.
        This attribute suppresses that harmless mismatch warning.

        Provider order:
          1. I18nProvider     - language data (outermost)
          2. SettingsProvider - timezone / app settings
          3. AuthProvider     - authentication state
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
