'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Thin progress bar at the top of the window while the next page loads. It never covers the current page.
 * JA: 次の画面を読み込むあいだ、画面上端に表示する細い進行バー。表示中の画面を覆わない。
 */
import { useEffect, useState } from 'react'
import { usePathname } from 'next/navigation'
import { AnimatePresence, motion } from 'framer-motion'
import { useI18n } from '@/contexts/I18nContext'

const SHOW_AFTER_MS = 150
const GIVE_UP_MS = 5000

export default function NavigationProgress() {
  const { t } = useI18n()
  const pathname = usePathname()
  const [visible, setVisible] = useState(false)

  useEffect(() => {
    let showTimer = 0
    let hideTimer = 0
    const start = () => {
      window.clearTimeout(showTimer)
      window.clearTimeout(hideTimer)
      showTimer = window.setTimeout(() => setVisible(true), SHOW_AFTER_MS)
      hideTimer = window.setTimeout(() => setVisible(false), GIVE_UP_MS)
    }
    window.addEventListener('navigation-start', start)
    return () => {
      window.removeEventListener('navigation-start', start)
      window.clearTimeout(showTimer)
      window.clearTimeout(hideTimer)
      setVisible(false)
    }
  }, [pathname])

  return (
    <AnimatePresence>
      {visible && (
        <motion.div
          role="progressbar"
          aria-label={t('common.loading')}
          initial={{ scaleX: 0, opacity: 1 }}
          animate={{ scaleX: 0.9 }}
          exit={{ scaleX: 1, opacity: 0 }}
          transition={{ duration: 1.2, ease: 'easeOut' }}
          className="fixed inset-x-0 top-0 z-[9999] h-1 origin-left bg-gradient-to-r from-pastel-blue via-pastel-pink to-pastel-purple"
        />
      )}
    </AnimatePresence>
  )
}
