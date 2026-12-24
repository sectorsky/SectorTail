'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Page wrapper applying the width preset and permission gate. It also draws the application frame, unless an
 *     enclosing layout (such as a server's) has already drawn it.
 * JA: 画面の最大幅と権限制御を適用するラッパー。共通の枠も描画するが、サーバー画面のように外側のレイアウトが
 *     すでに枠を描画している場合は、中身だけを描画する。
 */
import type { ReactNode } from 'react'
import { usePathname } from 'next/navigation'
import AppShell, { useAppShell } from '@/components/layout/AppShell'
import type { HeaderBackLink } from '@/components/layout/Header'
import PermissionGate from '@/components/PermissionGate'
import { useI18n } from '@/contexts/I18nContext'

/**
 * EN: Maximum desktop width presets applied to page content.
 * JA: 画面の内容に適用するデスクトップ向け最大幅プリセット。
 */
export type AppLayoutMaxWidth = 'narrow' | 'form' | 'standard' | 'wide' | 'full'

const MAX_WIDTH_CLASSES: Record<AppLayoutMaxWidth, string> = {
  narrow: 'mx-auto w-full max-w-4xl',
  form: 'mx-auto w-full max-w-5xl',
  standard: 'mx-auto w-full max-w-7xl',
  wide: 'mx-auto w-full max-w-[1600px]',
  full: 'w-full',
}

// EN: Pages opened from the settings hub, which get a link back to it.
// JA: 設定の入口から開く画面。入口へ戻るリンクを表示する。
const SETTINGS_SECTIONS = ['/admin', '/security', '/support', '/contributors']

interface AppLayoutProps {
  children: ReactNode
  title?: string
  /**
   * EN: Required permission key to view content (only login required if omitted).
   * JA: 表示に必要な権限キー（未指定時はログインのみで閲覧可能）。
   */
  requiredPermission?: string
  /**
   * EN: When true, restricts view access strictly to administrator accounts.
   * JA: true の場合、管理者ロール (role === 'admin') のみにアクセスを限定。
   */
  adminOnly?: boolean
  maxWidth?: AppLayoutMaxWidth
  back?: HeaderBackLink
}

export default function AppLayout({
  children,
  title,
  requiredPermission,
  adminOnly = false,
  maxWidth = 'standard',
  back,
}: AppLayoutProps) {
  const framed = useAppShell() !== null
  const pathname = usePathname()
  const { t } = useI18n()
  const content = (
    <div className={MAX_WIDTH_CLASSES[maxWidth]}>
      {/* EN: Granular UI permission gating with ultimate enforcement at API endpoints. JA: 機能単位権限による表示制御（最終強制は API）。 */}
      <PermissionGate permission={requiredPermission} adminOnly={adminOnly}>
        {children}
      </PermissionGate>
    </div>
  )
  if (framed) return content

  const fromSettings = SETTINGS_SECTIONS.some((section) => pathname === section || pathname.startsWith(`${section}/`))
  return (
    <AppShell title={title} back={back ?? (fromSettings ? { href: '/settings', label: t('nav.settings_hub') } : undefined)}>
      {content}
    </AppShell>
  )
}
