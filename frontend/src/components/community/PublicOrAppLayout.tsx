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
import { Award, ChevronLeft, Heart } from 'lucide-react'
import AppLayout from '@/components/layout/AppLayout'
import LanguageSelector from '@/components/LanguageSelector'
import LoadingSpinner from '@/components/LoadingSpinner'
import ThemeToggle from '@/components/ThemeToggle'
import TabNav from '@/components/ui/TabNav'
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

  return (
    <div className="min-h-screen bg-gradient-light dark:bg-gradient-dark">
      <header className="border-b border-pastel-blue/30 bg-white/85 backdrop-blur-md dark:border-dream-border dark:bg-dream-surface/85">
        <div className="mx-auto flex max-w-4xl flex-wrap items-center justify-between gap-x-3 gap-y-2 px-4 py-2.5">
          <Link href={user ? '/security' : '/'} className="inline-flex min-h-11 items-center gap-2 rounded-2xl pr-3 text-sm font-bold text-gray-700 hover:bg-pastel-blue/20 dark:text-gray-200 dark:hover:bg-dream-border/40">
            <ChevronLeft size={21} aria-hidden="true" />
            <img src={appInfo.logo} alt="" className="h-8 w-8 object-contain" />
            {t('community.back_to_login')}
          </Link>
          <div className="flex items-center gap-2">
            <ThemeToggle />
            <LanguageSelector />
          </div>
        </div>
      </header>
      <main className="mx-auto w-full max-w-4xl space-y-5 px-4 py-6">
        <h1 className="sr-only">{title}</h1>
        <TabNav
          label={title}
          active={pathname}
          items={[
            { key: '/support', href: '/support', label: t('nav.support'), icon: Heart },
            { key: '/contributors', href: '/contributors', label: t('nav.contributors'), icon: Award },
          ]}
        />
        {children}
      </main>
    </div>
  )
}
