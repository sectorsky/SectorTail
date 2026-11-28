'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Sticky top navigation header providing page titles, notifications, and user settings.
 * JA: ページタイトル、通知センター、およびユーザー設定を提供する固定トップヘッダー。
 */
import { Moon, Sun, Bell, UserCog, Search } from 'lucide-react'
import { useState, useEffect } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { NotificationCenter, useNotificationPoller } from '@/components/NotificationCenter'
import UserSettingsModal from '@/components/users/UserSettingsModal'
import { useI18n } from '@/contexts/I18nContext'
import { appInfo } from '@/lib/appInfo'

/**
 * EN: Props for Header component.
 * JA: Header コンポーネントのプロパティ定義。
 */
interface HeaderProps {
  /**
   * EN: Optional page title overriding default application name.
   * JA: 既定のアプリ名を上書きする任意のページタイトル。
   */
  title?: string
  /**
   * EN: Optional callback to trigger user settings modal from parent layout.
   * JA: 親レイアウトからユーザー設定モーダルを開くための任意コールバック。
   */
  onOpenSettings?: () => void
  /**
   * EN: Optional callback to open the Cmd+K / Ctrl+K command palette.
   * JA: Cmd+K / Ctrl+K コマンドパレットを開くための任意コールバック。
   */
  onOpenCommandPalette?: () => void
}

export default function Header({ title, onOpenSettings, onOpenCommandPalette }: HeaderProps) {
  const { t } = useI18n()
  const [dark, setDark] = useState(false)
  const [mounted, setMounted] = useState(false)
  const [taskOpen, setTaskOpen] = useState(false)
  // EN: Open state of the current user settings modal.
  // JA: ユーザー自身の設定・パスワード変更モーダルの開閉状態。
  const [settingsOpen, setSettingsOpen] = useState(false)

  const { notifications, runningCount, unreadCount } = useNotificationPoller()
  const attentionCount = runningCount > 0 ? runningCount : unreadCount

  useEffect(() => {
    const initTimer = window.setTimeout(() => {
      setMounted(true)
      const saved = localStorage.getItem('theme')
      const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches
      const nextDark = saved === 'dark' || (!saved && prefersDark)
      document.documentElement.classList.toggle('dark', nextDark)
      setDark(nextDark)
    }, 0)

    const handleThemeChange = (e: Event) => {
      const detail = (e as CustomEvent<{ dark: boolean }>).detail
      if (detail && typeof detail.dark === 'boolean') {
        document.documentElement.classList.toggle('dark', detail.dark)
        setDark(detail.dark)
      }
    }
    window.addEventListener('theme-change', handleThemeChange)
    return () => {
      window.clearTimeout(initTimer)
      window.removeEventListener('theme-change', handleThemeChange)
    }
  }, [])

  const toggleTheme = () => {
    const next = !dark
    setDark(next)
    document.documentElement.classList.toggle('dark', next)
    localStorage.setItem('theme', next ? 'dark' : 'light')
    window.dispatchEvent(new CustomEvent('theme-change', { detail: { dark: next } }))
  }

  return (
    <>
      <header className="sticky top-0 z-30 flex h-14 lg:h-16 items-center justify-between gap-3 px-4 lg:px-6 bg-white/80 dark:bg-dream-surface/80 backdrop-blur-md border-b border-pastel-blue/20 dark:border-dream-border">
        <h1 className="text-lg lg:text-xl font-black text-gray-800 dark:text-white ml-12 lg:ml-0 truncate">
          {title !== undefined && title !== '' ? title : title === undefined ? appInfo.name : ''}
        </h1>

        <div className="flex items-center gap-1.5 flex-shrink-0">
          {onOpenCommandPalette && (
            <button
              type="button"
              onClick={onOpenCommandPalette}
              aria-label={t('command_palette.trigger')}
              title={t('command_palette.trigger')}
              className="flex items-center gap-2 px-2.5 py-1.5 lg:min-w-[210px] lg:justify-between lg:px-3.5 lg:py-2 rounded-xl bg-pastel-blue/15 hover:bg-pastel-blue/30 dark:bg-dream-surface dark:hover:bg-dream-border/40 border border-pastel-blue/30 dark:border-dream-border text-xs font-bold text-gray-600 dark:text-gray-200 transition-colors"
            >
              <span className="flex items-center gap-2">
                <Search size={15} className="text-gray-500 dark:text-gray-300" />
                <span className="hidden md:inline">{t('command_palette.trigger')}</span>
              </span>
              <kbd className="hidden sm:inline-block px-1.5 py-0.5 rounded-md text-[10px] font-black bg-white/80 dark:bg-dream-bg text-gray-500 dark:text-gray-300 border border-pastel-blue/20 dark:border-dream-border">
                Ctrl K
              </kbd>
            </button>
          )}
          {mounted && (
            <div className="relative">
              <motion.button
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                onClick={() => setTaskOpen(v => !v)}
                className={[
                  'relative flex items-center gap-1.5 px-3 py-2 rounded-xl',
                  'font-bold text-xs transition-colors',
                  attentionCount > 0
                    ? 'bg-gradient-to-r from-pastel-blue/80 to-pastel-pink/80 text-gray-700 shadow-btn'
                    : 'hover:bg-pastel-blue/20 dark:hover:bg-dream-surface text-gray-500 dark:text-gray-300',
                ].join(' ')}
                aria-label={t('notifications.title')}
                title={t('notifications.title')}
              >
                <Bell
                  size={16}
                  className={runningCount > 0 ? 'animate-pulse text-blue-600' : unreadCount > 0 ? 'text-pink-500' : ''}
                />
                <AnimatePresence>
                  {attentionCount > 0 && (
                    <motion.span
                      key={attentionCount}
                      initial={{ scale: 0.5, opacity: 0 }}
                      animate={{ scale: 1, opacity: 1 }}
                      exit={{ scale: 0.5, opacity: 0 }}
                      transition={{ type: 'spring', damping: 15, stiffness: 400 }}
                      className="min-w-[18px] h-[18px] px-1 rounded-full text-[10px] font-black bg-gradient-to-br from-pastel-blue to-pastel-pink text-gray-700 flex items-center justify-center shadow-btn"
                    >
                      {attentionCount > 9 ? '9+' : attentionCount}
                    </motion.span>
                  )}
                </AnimatePresence>
              </motion.button>
            </div>
          )}

          {/* EN: User settings (language and password). JA: ユーザー設定（言語・パスワード）。 */}
          {mounted && (
            <button
              onClick={() => (onOpenSettings ? onOpenSettings() : setSettingsOpen(true))}
              className="p-2.5 rounded-xl hover:bg-pastel-blue/20 dark:hover:bg-dream-surface transition-colors"
              aria-label={t('user_settings')}
              title={t('user_settings')}
            >
              {/* EN: UserCog icon clearly indicating personal settings. JA: ユーザー設定であることが伝わる UserCog アイコン。 */}
              <UserCog size={18} className="text-gray-500 dark:text-gray-300" />
            </button>
          )}

          {!mounted ? (
            <div className="p-2.5 w-[38px] h-[38px]" aria-hidden />
          ) : (
            <button
              onClick={toggleTheme}
              className="p-2.5 rounded-xl hover:bg-pastel-blue/20 dark:hover:bg-dream-surface transition-colors"
              aria-label={dark ? t('nav.switch_to_light_mode') : t('nav.switch_to_dark_mode')}
            >
              {dark
                ? <Sun  size={18} className="text-yellow-400" />
                : <Moon size={18} className="text-gray-500"   />
              }
            </button>
          )}
        </div>
      </header>

      {!onOpenSettings && (
        <UserSettingsModal open={settingsOpen} onClose={() => setSettingsOpen(false)} />
      )}

      <NotificationCenter
        open={taskOpen}
        onClose={() => setTaskOpen(false)}
        notifications={notifications}
      />
    </>
  )
}
