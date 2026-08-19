'use client'
import { Moon, Sun, Bell, KeyRound } from 'lucide-react'
import { useState, useEffect } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { NotificationCenter, useNotificationPoller } from '@/components/NotificationCenter'
import PasswordChangeModal from '@/components/users/PasswordChangeModal'
import { useI18n } from '@/contexts/I18nContext'

interface HeaderProps {
  title?: string
}

export default function Header({ title }: HeaderProps) {
  const { t } = useI18n()
  const[dark,        setDark]        = useState(false)
  const [mounted,     setMounted]     = useState(false)
  const [taskOpen,    setTaskOpen]    = useState(false)
  // [今回追加] 自分自身のパスワード変更モーダルの開閉状態
  const [pwOpen,      setPwOpen]       = useState(false)

  const { notifications, runningCount } = useNotificationPoller()

  useEffect(() => {
    setMounted(true)
    const saved = localStorage.getItem('theme')
    if (saved === 'dark') {
      document.documentElement.classList.add('dark')
      setDark(true)
    } else if (saved === 'light') {
      document.documentElement.classList.remove('dark')
      setDark(false)
    } else {
      const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches
      if (prefersDark) {
        document.documentElement.classList.add('dark')
        setDark(true)
      }
    }
  },[])

  const toggleTheme = () => {
    const next = !dark
    setDark(next)
    document.documentElement.classList.toggle('dark', next)
    localStorage.setItem('theme', next ? 'dark' : 'light')
    window.dispatchEvent(new CustomEvent('theme-change', { detail: { dark: next } }))
  }

  return (
    <>
      <header className="sticky top-0 z-30 flex items-center justify-between px-4 lg:px-6 py-3 lg:py-4 bg-white/80 dark:bg-dream-surface/80 backdrop-blur-md border-b border-pastel-blue/20 dark:border-dream-border min-h-[56px]">
        <h1 className="text-lg lg:text-xl font-black text-gray-800 dark:text-white ml-12 lg:ml-0 truncate">
          {title !== undefined && title !== '' ? title : title === undefined ? 'Sector-Tail' : ''}
        </h1>

        <div className="flex items-center gap-1 flex-shrink-0">
          {mounted && (
            <div className="relative">
              <motion.button
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                onClick={() => setTaskOpen(v => !v)}
                className={[
                  'relative flex items-center gap-1.5 px-3 py-2 rounded-xl',
                  'font-bold text-xs transition-colors',
                  runningCount > 0
                    ? 'bg-gradient-to-r from-pastel-blue/80 to-pastel-pink/80 text-gray-700 shadow-btn'
                    : 'hover:bg-pastel-blue/20 dark:hover:bg-dream-surface text-gray-500 dark:text-gray-300',
                ].join(' ')}
                aria-label={t('notifications.title')}
                title={t('notifications.title')}
              >
                <Bell
                  size={16}
                  className={runningCount > 0 ? 'animate-pulse text-blue-600' : ''}
                />
                <AnimatePresence>
                  {runningCount > 0 && (
                    <motion.span
                      key={runningCount}
                      initial={{ scale: 0.5, opacity: 0 }}
                      animate={{ scale: 1, opacity: 1 }}
                      exit={{ scale: 0.5, opacity: 0 }}
                      transition={{ type: 'spring', damping: 15, stiffness: 400 }}
                      className="min-w-[18px] h-[18px] px-1 rounded-full text-[10px] font-black bg-gradient-to-br from-pastel-blue to-pastel-pink text-gray-700 flex items-center justify-center shadow-btn"
                    >
                      {runningCount > 9 ? '9+' : runningCount}
                    </motion.span>
                  )}
                </AnimatePresence>
              </motion.button>
            </div>
          )}

          {/* [今回追加] パスワード変更ボタン (ログイン中ユーザー自身) */}
          {mounted && (
            <button
              onClick={() => setPwOpen(true)}
              className="p-2.5 rounded-xl hover:bg-pastel-blue/20 dark:hover:bg-dream-surface transition-colors"
              aria-label={t('users.change_my_password')}
              title={t('users.change_my_password')}
            >
              <KeyRound size={18} className="text-gray-500" />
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

      <PasswordChangeModal open={pwOpen} onClose={() => setPwOpen(false)} />

      <NotificationCenter
        open={taskOpen}
        onClose={() => setTaskOpen(false)}
        notifications={notifications}
      />
    </>
  )
}
