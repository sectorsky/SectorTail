'use client'
/**
 * AppVersionBadge — フッター・サイドバー共通のバージョン表示＆更新通知バッジ
 *
 * 仕様:
 *   1. 一般ユーザー (!isAdmin):
 *      - /system/update/check API は呼び出さない (403 防止)。
 *      - appInfo.version を用いて Muted カラーでクリック不可のテキスト表示とする。
 *   2. 管理者 (isAdmin) + 更新あり (has_update === true):
 *      - パステルアンバー系の強調バッジ + スパークルアイコン + パルスドットで
 *        `v0.1.0 → v0.2.0 (更新あり)` を表示し、クリックで `/admin/update` へ遷移。
 *   3. 管理者 (isAdmin) + 更新なし / オフライン (has_update === false):
 *      - 落ち着いた Muted カラーで `v0.1.0` を表示し、クリックで `/admin/update` へ遷移可能。
 *      - ホバー時の控えめなアンダーラインとツールチップ「更新の確認・手動更新画面へ」を備える。
 */
import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { Sparkles } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { useSystemUpdateCheck } from '@/hooks/useSystemUpdateCheck'
import { appInfo } from '@/lib/appInfo'

interface AppVersionBadgeProps {
  variant?: 'footer' | 'sidebar'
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

  // 1. 一般ユーザー (!isAdmin): クリック不可の Muted テキスト
  if (!isAdmin) {
    return (
      <span className="inline-flex items-center font-semibold text-xs text-gray-400 dark:text-gray-500 select-text">
        {prefix}v{appInfo.version}
      </span>
    )
  }

  // 2. 管理者 + 更新あり (パターンA): 強調ハイライトバッジ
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

  // 3. 管理者 + 更新なし / オフライン (パターンB): 落ち着いた Muted リンク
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
