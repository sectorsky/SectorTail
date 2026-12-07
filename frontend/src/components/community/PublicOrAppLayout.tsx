'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Adaptive wrapper rendering authenticated pages inside AppLayout and unauthenticated visits in a pastel standalone shell.
 * JA: ログイン済み環境では AppLayout 内に、未ログイン時はログインへ戻れるパステル専用シェル内に描画する共通ラッパー。
 */
import type { ReactNode } from 'react'
import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { ArrowLeft, Award, Heart } from 'lucide-react'
import AppLayout from '@/components/layout/AppLayout'
import LanguageSelector from '@/components/LanguageSelector'
import LoadingSpinner from '@/components/LoadingSpinner'
import ThemeToggle from '@/components/ThemeToggle'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { appInfo } from '@/lib/appInfo'

export default function PublicOrAppLayout({
  title,
  children,
}: {
  title: string
  children: ReactNode
}) {
  const { user, isLoading } = useAuth()
  const { t } = useI18n()
  const pathname = usePathname()

  if (isLoading) {
    return <LoadingSpinner fullPage />
  }

  // EN: Use full AppLayout only for signed-in users who do not need forced password rotation.
  // JA: 強制パスワード変更が不要なログイン済みユーザーには標準の AppLayout を適用する。
  if (user && !user.must_change_password) {
    return (
      <AppLayout title={title} maxWidth="form">
        {children}
      </AppLayout>
    )
  }

  const isSupport = pathname === '/support'
  const isContributors = pathname === '/contributors'

  return (
    <div className="min-h-screen bg-gradient-light dark:bg-gradient-dark relative overflow-x-hidden">
      <div className="pointer-events-none fixed inset-0 overflow-hidden">
        <div className="absolute -left-16 top-16 h-64 w-64 rounded-full bg-pastel-pink/30 blur-3xl dark:bg-dream-neon-pink/10" />
        <div className="absolute -right-16 bottom-16 h-72 w-72 rounded-full bg-pastel-blue/30 blur-3xl dark:bg-dream-neon-blue/10" />
      </div>

      <header className="relative z-10 border-b border-pastel-blue/25 bg-white/75 backdrop-blur-md dark:border-dream-border dark:bg-dream-surface/80">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <Link
              href={user ? '/security' : '/'}
              className="btn-puffy inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-black text-gray-700 dark:text-white"
            >
              <ArrowLeft size={14} />
              <span>{t('community.back_to_login')}</span>
            </Link>
            <div className="flex items-center gap-2">
              <img src={appInfo.logo} alt={t('common.logo_alt')} className="h-7 w-7 object-contain" />
              <span className="text-sm font-black text-gray-800 dark:text-white">{appInfo.name}</span>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Link
              href="/support"
              className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-black transition-all ${
                isSupport
                  ? 'bg-gradient-to-r from-pastel-pink to-pastel-purple text-gray-800 shadow-btn dark:text-white'
                  : 'text-gray-600 hover:bg-pastel-pink/20 dark:text-gray-300 dark:hover:bg-dream-bg'
              }`}
            >
              <Heart size={13} />
              <span>{t('nav.support')}</span>
            </Link>
            <Link
              href="/contributors"
              className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-black transition-all ${
                isContributors
                  ? 'bg-gradient-to-r from-pastel-blue to-pastel-purple text-gray-800 shadow-btn dark:text-white'
                  : 'text-gray-600 hover:bg-pastel-blue/20 dark:text-gray-300 dark:hover:bg-dream-bg'
              }`}
            >
              <Award size={13} />
              <span>{t('nav.contributors')}</span>
            </Link>
            <ThemeToggle />
            <LanguageSelector />
          </div>
        </div>
      </header>

      <main className="relative z-10 mx-auto w-full max-w-5xl px-4 py-6 sm:px-6 lg:py-8">
        {children}
      </main>
    </div>
  )
}
