'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Full-screen translucent loading overlay shown briefly during route transitions.
 * JA: ルート遷移中に一時表示される半透明ローディングオーバーレイ。
 */
import { useEffect, useRef, useState } from 'react'
import { usePathname } from 'next/navigation'
import { motion, AnimatePresence } from 'framer-motion'
import { useI18n } from '@/contexts/I18nContext'
import { PuffySpinnerVisual } from '@/components/LoadingSpinner'

/**
 * EN: Listens for navigation-start events and clears when pathname changes or timeout elapses.
 * JA: navigation-start イベントを購読し、パス変更またはタイムアウトで自動消去するコンポーネント。
 */
export default function NavigationOverlay() {
  const { t } = useI18n()
  const pathname = usePathname()
  const [navigating, setNavigating] = useState(false)
  const prevPathRef = useRef(pathname)
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  useEffect(() => {
    if (prevPathRef.current === pathname) return
    prevPathRef.current = pathname
    if (timerRef.current) clearTimeout(timerRef.current)
    const hideTimer = window.setTimeout(() => setNavigating(false), 0)
    return () => window.clearTimeout(hideTimer)
  }, [pathname])

  useEffect(() => {
    const handleNavStart = () => {
      if (timerRef.current) clearTimeout(timerRef.current)
      setNavigating(true)
      timerRef.current = setTimeout(() => setNavigating(false), 3000)
    }
    window.addEventListener('navigation-start', handleNavStart)
    return () => {
      window.removeEventListener('navigation-start', handleNavStart)
      if (timerRef.current) clearTimeout(timerRef.current)
    }
  }, [])

  return (
    <AnimatePresence>
      {navigating && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.15 }}
          className="fixed inset-0 z-[9999] flex items-center justify-center bg-white/60 dark:bg-gray-900/60 backdrop-blur-sm pointer-events-none"
        >
          <motion.div
            initial={{ scale: 0.8, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            exit={{ scale: 0.8, opacity: 0 }}
            className="flex flex-col items-center gap-3 p-6 rounded-3xl bg-white/90 dark:bg-dream-surface/90 shadow-puffy"
          >
            {/* EN: Shared visual spinner without embedded logo. JA: ロゴを含まない共通スピナー視覚要素。 */}
            <PuffySpinnerVisual sizeClass="w-12 h-12" />
            <p className="text-sm font-black text-gray-600 dark:text-gray-300">
              {t('common.loading')}
            </p>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  )
}
