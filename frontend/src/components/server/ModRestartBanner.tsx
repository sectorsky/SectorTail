'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Notice shown while a running server has mod or plugin changes that take effect after a restart.
 * JA: 起動中のサーバーに、再起動するまで反映されない Mod・プラグインの変更があることを伝える案内。
 */
import { motion } from 'framer-motion'
import { RotateCcw } from 'lucide-react'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'

export default function ModRestartBanner({ onRestart, restarting }: { onRestart: () => void; restarting: boolean }) {
  const { t } = useI18n()
  return (
    <motion.div
      role="status"
      initial={{ opacity: 0, y: -10 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -10 }}
      className="flex flex-col gap-3 rounded-3xl border border-amber-300/70 bg-amber-50 px-5 py-4 dark:border-amber-700/50 dark:bg-amber-900/20 sm:flex-row sm:items-center"
    >
      <p className="min-w-0 flex-1 text-sm font-bold text-amber-900 dark:text-dream-neon-yellow">{t('api.mods.restart_required_banner')}</p>
      <button type="button" onClick={onRestart} disabled={restarting} className="btn-puffy inline-flex min-h-11 shrink-0 items-center justify-center gap-2 px-5 text-sm">
        {restarting ? <LoadingSpinner size="sm" hideText className="py-0" /> : <RotateCcw size={16} aria-hidden="true" />}
        {t('api.mods.restart_now_btn')}
      </button>
    </motion.div>
  )
}
