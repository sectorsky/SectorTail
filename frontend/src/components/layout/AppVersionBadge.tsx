'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Version display and update notification badge shared across footer and sidebar.
 * JA: フッターおよびサイドバーで共通利用されるバージョン表示および更新通知バッジ。
 */
import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { Sparkles } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { useSystemUpdateCheck } from '@/hooks/useSystemUpdateCheck'
import { appInfo } from '@/lib/appInfo'

/**
 * EN: Props for AppVersionBadge component.
 * JA: AppVersionBadge コンポーネントのプロパティ定義。
 */
interface AppVersionBadgeProps {
  /**
   * EN: Render placement variant ('footer' or 'sidebar').
   * JA: 配置バリアント（'footer' または 'sidebar'）。
   */
  variant?: 'footer' | 'sidebar'
  /**
   * EN: Callback invoked when navigating to the update page.
   * JA: 更新画面へ遷移する際に呼び出されるコールバック。
   */
  onNavigate?: () => void
}

export default function AppVersionBadge({
  variant = 'footer',
  onNavigate,
}: AppVersionBadgeProps) {
  const { t } = useI18n()
  const pathname = usePathname()
  const { isAdmin, info } = useSystemUpdateCheck()

  const currentVersion = info?.current_version || appInfo.version
  const latestVersion = info?.latest_version || currentVersion
  const hasUpdate = Boolean(isAdmin && info?.has_update)
  const prefix = `${appInfo.name} `
  const highlightPrefix = variant === 'footer' ? `${appInfo.name} ` : ''

  const handleAdminClick = () => {
    if (pathname !== '/admin/update') {
      window.dispatchEvent(new CustomEvent('navigation-start'))
    }
    onNavigate?.()
  }

  // EN: Standard users (!isAdmin): Non-clickable muted version text.
  // JA: 一般ユーザー: クリック不可の淡色テキスト表示。
  if (!isAdmin) {
    return (
      <span className="inline-flex items-center font-semibold text-xs text-gray-400 dark:text-gray-500 select-text">
        {prefix}v{appInfo.version}
      </span>
    )
  }

  // EN: Administrators with available updates: Highlighted update badge.
  // JA: 管理者かつ更新あり: 強調更新バッジ表示。
  if (hasUpdate) {
    return (
      <Link
        href="/admin/update"
        onClick={handleAdminClick}
        title={t('update.footer_admin_tooltip')}
        className="inline-flex max-w-full items-center gap-1.5 rounded-full border border-amber-300/80 dark:border-dream-neon-yellow/50 bg-pastel-yellow/80 dark:bg-dream-neon-yellow/15 px-2.5 py-0.5 text-xs font-black text-amber-800 dark:text-dream-neon-yellow shadow-sm hover:scale-[1.02] transition-all"
      >
        <span
          className="h-2 w-2 rounded-full bg-amber-500 dark:bg-dream-neon-yellow animate-pulse flex-shrink-0"
          aria-hidden="true"
        />
        <Sparkles size={13} className="flex-shrink-0" />
        <span className="truncate">
          {highlightPrefix}v{currentVersion} → v{latestVersion} ({t('update.badge_available')})
        </span>
      </Link>
    )
  }

  // EN: Administrators with no pending updates: Subtle navigation link.
  // JA: 管理者かつ更新なし / オフライン: 控えめな遷移リンク。
  return (
    <Link
      href="/admin/update"
      onClick={handleAdminClick}
      title={t('update.footer_admin_tooltip')}
      className="inline-flex items-center font-semibold text-xs text-gray-400 dark:text-gray-500 hover:text-gray-600 dark:hover:text-gray-300 hover:underline decoration-dotted underline-offset-4 transition-colors"
    >
      {prefix}v{currentVersion}
    </Link>
  )
}
