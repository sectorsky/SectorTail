'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Theme mode toggle button switching between light and dark palette modes.
 * JA: ライトモードとダークモードの表示パレットを切り替えるテーマ切替ボタンコンポーネント。
 */

import { useEffect, useState } from 'react'
import { Sun, Moon } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'

/**
 * EN: ThemeToggle toggles dark class on html root and persists choice in localStorage.
 * JA: html ルート要素の dark クラスをトグルし、選択状態を localStorage へ保存します。
 */
export default function ThemeToggle() {
  const { t } = useI18n()
  const [mounted, setMounted] = useState(false)
  const [dark, setDark] = useState(false)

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

    const onThemeChange = (e: Event) => {
      const isDark = (e as CustomEvent).detail?.dark
      if (typeof isDark === 'boolean') {
        setDark(isDark)
      }
    }
    window.addEventListener('theme-change', onThemeChange)
    return () => window.removeEventListener('theme-change', onThemeChange)
  }, [])

  const toggleTheme = () => {
    const next = !dark
    setDark(next)
    document.documentElement.classList.toggle('dark', next)
    localStorage.setItem('theme', next ? 'dark' : 'light')
    window.dispatchEvent(new CustomEvent('theme-change', { detail: { dark: next } }))
  }

  if (!mounted) {
    return (
      <button className="flex items-center gap-2.5 px-3.5 py-2.5 rounded-2xl border-2 shadow-btn border-pastel-pink/50 bg-white dark:bg-dream-surface dark:border-pastel-pink/30 w-12 opacity-0" aria-hidden />
    )
  }

  return (
    <button
      onClick={toggleTheme}
      aria-label={dark ? t('nav.switch_to_light_mode') : t('nav.switch_to_dark_mode')}
      title={dark ? t('nav.switch_to_light_mode') : t('nav.switch_to_dark_mode')}
      className="flex items-center gap-2.5 px-3.5 py-2.5 rounded-2xl border-2 transition-all shadow-btn border-pastel-pink/50 bg-white hover:border-pastel-pink dark:bg-dream-surface dark:border-pastel-pink/30 dark:hover:border-pastel-pink"
    >
      {dark ? (
        <Sun size={18} className="text-yellow-400" />
      ) : (
        <Moon size={18} className="text-gray-500" />
      )}
    </button>
  )
}
